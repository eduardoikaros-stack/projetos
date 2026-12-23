#!/usr/bin/env python3
"""LAN HTTPS somente leitura e FTP explícito com TLS obrigatório (FTPS).

Executar como usuário minialpine, nunca como root. Não é um desktop web nem MCP.
A identidade destes serviços é independente do token do MCP existente.
"""
import argparse
import base64
import contextlib
import fcntl
import hashlib
import hmac
import html
import http.server
import ipaddress
import json
import os
from pathlib import Path
import secrets
import signal
import socketserver
import ssl
import stat
import subprocess
import threading
from urllib.parse import quote, unquote, urlsplit

NETWORKS = tuple(ipaddress.ip_network(n) for n in
                 ('127.0.0.0/8', '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '169.254.0.0/16'))


def local_address(address):
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return any(ip in net for net in NETWORKS)


def real_directory(path, mode):
    path = Path(path)
    path.mkdir(mode=mode, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise RuntimeError('Diretório deve ser real e pertencer ao usuário do serviço: ' + str(path))
    path.chmod(mode)
    return path


def private_file(path):
    info = Path(path).lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise RuntimeError('Arquivo privado com dono, tipo ou permissões incorretos: ' + str(path))


def prepare(base):
    """Gera apenas na primeira execução. Ausência parcial é erro, nunca rotação implícita."""
    base = real_directory(Path(base).absolute(), 0o750)
    real_directory(base / 'LAN', 0o750)
    real_directory(base / 'FTP', 0o750)
    state = real_directory(base / '.servicos', 0o700)
    fd = os.open(state / 'trava', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        paths = [state / name for name in ('acesso.json', 'certificado.pem', 'chave.pem')]
        present = [p.exists() or p.is_symlink() for p in paths]
        if any(present) and not all(present):
            raise RuntimeError('Identidade incompleta: restaurar backup; não gerar outra automaticamente.')
        if not any(present):
            # Área privada, nomes reservados e sem substituir identidade preexistente.
            pending = state / 'nova-identidade'
            # Resíduo de prepare anterior que foi morto antes do cleanup:
            # remove antes de recriar, senão mkdir(exist_ok=False) falha.
            if pending.exists():
                for name in ('acesso.json', 'certificado.pem', 'chave.pem'):
                    with contextlib.suppress(FileNotFoundError):
                        (pending / name).unlink()
                pending.rmdir()
            pending.mkdir(mode=0o700, exist_ok=False)
            try:
                subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:3072', '-sha256',
                                '-nodes', '-days', '3650', '-subj', '/CN=minialpine-nativo',
                                '-addext', 'subjectAltName=DNS:minialpine-nativo,DNS:localhost,IP:127.0.0.1',
                                '-keyout', str(pending / 'chave.pem'),
                                '-out', str(pending / 'certificado.pem')],
                               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                identity = {'usuario': 'minialpine', 'senha': secrets.token_urlsafe(32)}
                (pending / 'acesso.json').write_text(json.dumps(identity) + '\n', encoding='utf-8')
                for path in paths:
                    source = pending / path.name
                    source.chmod(0o600)
                    with source.open('rb') as f:
                        os.fsync(f.fileno())
                    # link é exclusivo: não sobrescreve nem mesmo um link quebrado.
                    os.link(source, path)
            finally:
                for name in ('acesso.json', 'certificado.pem', 'chave.pem'):
                    with contextlib.suppress(FileNotFoundError):
                        (pending / name).unlink()
                pending.rmdir()
        for path in paths:
            private_file(path)
        identity = json.loads(paths[0].read_text())
        if identity.get('usuario') != 'minialpine' or len(identity.get('senha', '')) < 32:
            raise RuntimeError('Identidade local inválida; não substituir automaticamente.')
        # Confere se chave/certificado combinam sem desabilitar TLS.
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version = ssl.TLSVersion.TLSv1_2
        tls.load_cert_chain(paths[1], paths[2])
    return base, state, identity, tls


class LimitedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 8

    def __init__(self, address, handler, context):
        self.slots = threading.BoundedSemaphore(8)
        self.context = context
        super().__init__(address, handler)

    def verify_request(self, request, address):
        return local_address(address[0])

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            request.settimeout(10)
            # Handshake no worker limitado, não bloqueia a aceitação dos outros clientes.
            secure = self.context.wrap_socket(request, server_side=True)
            super().process_request_thread(secure, address)
        except (OSError, ssl.SSLError):
            self.shutdown_request(request)
        finally:
            self.slots.release()


def lan_handler(directory, identity):
    expected = ('Basic ' + base64.b64encode(
        (identity['usuario'] + ':' + identity['senha']).encode()).decode()).encode()
    root = Path(directory)

    class LAN(http.server.BaseHTTPRequestHandler):
        server_version = 'MiniAlpine-LAN'
        sys_version = ''

        def log_message(self, *args):
            # Não registrar URL, credenciais, cabeçalhos ou nomes de documentos.
            pass

        def do_HEAD(self):
            self.serve(head=True)

        def do_GET(self):
            self.serve(head=False)

        def serve(self, head):
            supplied = self.headers.get('Authorization', '').encode('utf-8')
            if len(supplied) > 512 or not hmac.compare_digest(supplied, expected):
                self.send_response(401)
                self.send_header('WWW-Authenticate', 'Basic realm="MiniAlpine LAN", charset="UTF-8"')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            try:
                raw = unquote(urlsplit(self.path).path, errors='strict')
                parts = [p for p in raw.split('/') if p]
                if any(p.startswith('.') or '\\' in p or '\0' in p for p in parts):
                    raise PermissionError('Caminho recusado')
                # Cada componente é aberto sem seguir symlinks, inclusive o último.
                fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                try:
                    for part in parts:
                        next_fd = os.open(part, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
                        os.close(fd)
                        fd = next_fd
                    info = os.fstat(fd)
                    if stat.S_ISDIR(info.st_mode):
                        entries = []
                        for name in sorted(os.listdir(fd)):
                            st = os.stat(name, dir_fd=fd, follow_symlinks=False)
                            if name.startswith('.') or not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
                                continue
                            suffix = '/' if stat.S_ISDIR(st.st_mode) else ''
                            entries.append('<li><a href="' + quote(name, safe='') + suffix + '">' +
                                           html.escape(name) + suffix + '</a></li>')
                        payload = ('<!doctype html><meta charset="utf-8"><title>LAN</title>'
                                   '<h1>Arquivos LAN — somente leitura</h1><ul>' + ''.join(entries) + '</ul>').encode()
                        # URLs de diretórios precisam terminar em / para links relativos corretos.
                        if not urlsplit(self.path).path.endswith('/'):
                            self.send_response(301)
                            self.send_header('Location', '/' + '/'.join(quote(p, safe='') for p in parts) + '/')
                            self.send_header('Content-Length', '0')
                            self.end_headers()
                            return
                        self.headers_ok(len(payload), 'text/html; charset=utf-8')
                        if not head:
                            self.wfile.write(payload)
                    elif stat.S_ISREG(info.st_mode):
                        self.headers_ok(info.st_size, 'application/octet-stream')
                        if not head:
                            with os.fdopen(os.dup(fd), 'rb') as source:
                                import shutil
                                shutil.copyfileobj(source, self.wfile)
                    else:
                        raise PermissionError('Tipo de arquivo recusado')
                finally:
                    os.close(fd)
            except (OSError, ValueError, UnicodeError):
                self.send_error(404, 'Arquivo indisponivel')

        def headers_ok(self, length, content_type):
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(length))
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'none'; frame-ancestors 'none'")
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()

    return LAN


def create_servers(base, state, identity, context, host='0.0.0.0', lan_port=8443, ftp_port=2121,
                   passive_ports=range(30000, 30010)):
    from pyftpdlib.authorizers import DummyAuthorizer
    from pyftpdlib.handlers import TLS_FTPHandler
    from pyftpdlib.servers import FTPServer
    from pyftpdlib.log import config_logging
    import logging
    config_logging(level=logging.ERROR)
    authorizer = DummyAuthorizer()
    authorizer.add_user(identity['usuario'], identity['senha'], str(base / 'FTP'), perm='elradfmwMT')

    class FTP(TLS_FTPHandler):
        certfile = str(state / 'certificado.pem')
        keyfile = str(state / 'chave.pem')
        tls_control_required = True
        tls_data_required = True
        permit_foreign_addresses = False
        permit_privileged_ports = False
        timeout = 60
        auth_failed_timeout = 2
        max_login_attempts = 3
        banner = 'MiniAlpine FTPS; autentique com TLS.'

        def on_connect(self):
            if not local_address(self.remote_ip):
                self.close_when_done()

    FTP.authorizer = authorizer
    FTP.passive_ports = list(passive_ports)
    # Mesmo mínimo no servidor FTPS e no HTTPS.
    from OpenSSL import SSL
    FTP.ssl_options = SSL.OP_NO_SSLv2 | SSL.OP_NO_SSLv3 | SSL.OP_NO_TLSv1 | SSL.OP_NO_TLSv1_1
    lan = LimitedHTTPServer((host, lan_port), lan_handler(base / 'LAN', identity), context)
    try:
        ftp = FTPServer((host, ftp_port), FTP)
        ftp.max_cons = 16
        ftp.max_cons_per_ip = 4
    except BaseException:
        lan.server_close()
        raise
    return lan, ftp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('acao', choices=('preparar', 'executar', 'acesso'))
    parser.add_argument('--base', type=Path, default=Path('/var/lib/minialpine'))
    parser.add_argument('--host', default='0.0.0.0')
    parser.add_argument('--lan-port', type=int, default=8443)
    parser.add_argument('--ftp-port', type=int, default=2121)
    args = parser.parse_args()
    if os.getuid() == 0:
        parser.exit(1, 'Recusado: execute como usuário minialpine, nunca como root.\n')
    os.umask(0o077)
    base, state, identity, context = prepare(args.base)
    if args.acao == 'acesso':
        cert_der = ssl.PEM_cert_to_DER_cert((state / 'certificado.pem').read_text())
        print('HTTPS LAN: https://IP-DA-MAQUINA:8443/ (somente leitura)')
        print('FTPS explícito: IP-DA-MAQUINA:2121; TLS obrigatório; pasta FTP com escrita.')
        print('Usuário:', identity['usuario'])
        print('Senha local:', identity['senha'])
        print('SHA256 do certificado:', hashlib.sha256(cert_der).hexdigest())
        print('Confira o certificado por canal confiável. Não exponha estes serviços na Internet.')
        return
    if args.acao == 'preparar':
        return
    lan, ftp = create_servers(base, state, identity, context, args.host, args.lan_port, args.ftp_port)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    thread = threading.Thread(target=lan.serve_forever, daemon=True)
    thread.start()
    print(json.dumps({'estado': 'ESCUTANDO_NAO_PROVA_CONECTIVIDADE_EXTERNA',
                      'https_porta': lan.server_port, 'ftps_porta': ftp.address[1]}), flush=True)
    try:
        while not stop.is_set():
            ftp.serve_forever(timeout=0.2, blocking=False, handle_exit=False)
            stop.wait(0.05)
    finally:
        ftp.close_all()
        lan.shutdown()
        lan.server_close()
        thread.join(timeout=5)


if __name__ == '__main__':
    main()
