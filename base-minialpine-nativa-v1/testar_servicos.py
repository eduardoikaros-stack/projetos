#!/usr/bin/env python3
"""Integração por sockets reais no host. NÃO é boot, reboot do SO ou ensaio x86."""
import base64
import ftplib
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import select
import ssl
import subprocess
import sys
import tempfile
import unittest
import servicos


class Servicos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='minialpine-servicos-')
        cls.base = Path(cls.temp.name) / 'dados'
        cls.process = None
        cls.start()
        cls.state = cls.base / '.servicos'
        cls.identity = json.loads((cls.state / 'acesso.json').read_text())
        cls.context = ssl.create_default_context(cafile=str(cls.state / 'certificado.pem'))
        cls.headers = {'Authorization': 'Basic ' + base64.b64encode(
            ('minialpine:' + cls.identity['senha']).encode()).decode()}

    @classmethod
    def start(cls):
        cls.err = tempfile.TemporaryFile(mode='w+')
        cls.process = subprocess.Popen([sys.executable, str(Path(servicos.__file__)), 'executar',
                                        '--base', str(cls.base), '--host', '127.0.0.1',
                                        '--lan-port', '0', '--ftp-port', '0'],
                                       stdout=subprocess.PIPE, stderr=cls.err, text=True)
        ready, _, _ = select.select([cls.process.stdout], [], [], 30)
        line = cls.process.stdout.readline() if ready else ''
        if not line:
            cls.process.terminate()
            cls.process.wait(timeout=10)
            cls.err.seek(0)
            raise AssertionError('Serviço não iniciou: ' + cls.err.read())
        cls.ports = json.loads(line)

    @classmethod
    def stop(cls):
        if cls.process and cls.process.poll() is None:
            cls.process.terminate()
            cls.process.wait(timeout=15)
            if cls.process.returncode != 0:
                cls.err.seek(0)
                raise AssertionError('Encerramento falhou: ' + cls.err.read())
        if cls.process:
            cls.process.stdout.close()
            cls.process = None
        cls.err.close()

    @classmethod
    def tearDownClass(cls):
        cls.stop()
        cls.temp.cleanup()

    def request(self, path='/', headers=None, method='GET'):
        con = http.client.HTTPSConnection('localhost', self.ports['https_porta'],
                                           context=self.context, timeout=8)
        try:
            con.request(method, path, headers=self.headers if headers is None else headers)
            response = con.getresponse()
            return response.status, response.read(), dict(response.getheaders())
        finally:
            con.close()

    def ftp(self):
        con = ftplib.FTP_TLS(context=self.context, timeout=8)
        con.connect('localhost', self.ports['ftps_porta'])
        con.login(self.identity['usuario'], self.identity['senha'])
        con.prot_p()
        return con

    def test_01_lan_exige_autenticacao(self):
        self.assertEqual(self.request(headers={})[0], 401)
        self.assertEqual(self.request(headers={'Authorization': 'Basic errado'})[0], 401)
        self.assertEqual(self.request()[0], 200)

    def test_02_lan_baixa_bytes_reais(self):
        content = b'Arquivo LAN real\x00\xff\n'
        (self.base / 'LAN' / 'arquivo.bin').write_bytes(content)
        code, data, headers = self.request('/arquivo.bin')
        self.assertEqual((code, data), (200, content))
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(self.request('/arquivo.bin', method='HEAD')[1], b'')

    def test_03_lan_recusa_escrita(self):
        self.assertEqual(self.request('/invasao.txt', method='PUT')[0], 501)
        self.assertFalse((self.base / 'LAN' / 'invasao.txt').exists())

    def test_04_lan_recusa_travessia_ocultos_e_symlinks(self):
        (self.base / 'LAN' / 'atalho').symlink_to(self.state, target_is_directory=True)
        (self.base / 'LAN' / 'arquivo-link').symlink_to(self.state / 'acesso.json')
        (self.base / 'LAN' / '.oculto').write_text('nao listar')
        for path in ('/../.servicos/acesso.json', '/%2e%2e/.servicos/acesso.json',
                     '/atalho/acesso.json', '/arquivo-link', '/.oculto'):
            with self.subTest(path=path):
                code, body, _ = self.request(path)
                self.assertEqual(code, 404)
                self.assertNotIn(self.identity['senha'].encode(), body)
        listing = self.request()[1]
        self.assertNotIn(b'arquivo-link', listing)
        self.assertNotIn(b'.oculto', listing)
        self.assertNotIn(b'atalho', listing)

    def test_05_ftps_upload_download_e_hash(self):
        data = os.urandom(128 * 1024)
        with self.ftp() as ftp:
            ftp.storbinary('STOR prova.bin', io.BytesIO(data))
            received = io.BytesIO()
            ftp.retrbinary('RETR prova.bin', received.write)
        self.assertEqual(hashlib.sha256(data).digest(), hashlib.sha256(received.getvalue()).digest())
        self.assertEqual((self.base / 'FTP' / 'prova.bin').read_bytes(), data)

    def test_06_ftp_sem_tls_recusado(self):
        with ftplib.FTP() as ftp:
            ftp.connect('127.0.0.1', self.ports['ftps_porta'], timeout=8)
            with self.assertRaises(ftplib.error_perm):
                ftp.login('minialpine', self.identity['senha'])

    def test_07_ftps_dados_sem_protecao_recusados(self):
        with ftplib.FTP_TLS(context=self.context) as ftp:
            ftp.connect('localhost', self.ports['ftps_porta'], timeout=8)
            ftp.login('minialpine', self.identity['senha'])
            with self.assertRaises(ftplib.error_perm):
                ftp.retrlines('LIST')

    def test_08_ftps_anonimo_e_senha_errada_recusados(self):
        for user, password in (('anonymous', ''), ('minialpine', 'errada')):
            with ftplib.FTP_TLS(context=self.context) as ftp:
                ftp.connect('localhost', self.ports['ftps_porta'], timeout=8)
                with self.assertRaises(ftplib.error_perm):
                    ftp.login(user, password)

    def test_09_ftps_nao_escapa_da_pasta(self):
        (self.base / 'FTP' / 'fora').symlink_to(self.state, target_is_directory=True)
        with self.ftp() as ftp:
            for path in ('../.servicos/acesso.json', '/fora/acesso.json'):
                with self.assertRaises(ftplib.error_perm):
                    ftp.retrbinary('RETR ' + path, lambda _: self.fail('Segredo vazou'))

    def test_10_enderecos_publicos_recusados(self):
        for ip in ('127.0.0.1', '10.1.2.3', '192.168.4.5', '172.16.0.2'):
            self.assertTrue(servicos.local_address(ip))
        for ip in ('8.8.8.8', '1.1.1.1', '100.64.0.1', '224.1.1.1', '::1', 'invalido'):
            self.assertFalse(servicos.local_address(ip))

    def test_11_identidade_e_dados_apos_reinicio_do_processo(self):
        # Reinício DOS SERVIÇOS, não do sistema operacional.
        before = {p.name: p.read_bytes() for p in self.state.iterdir() if p.name != 'trava'}
        (self.base / 'LAN' / 'persistente.txt').write_text('continuou\n')
        (self.base / 'FTP' / 'persistente.txt').write_text('ftp continuou\n')
        type(self).stop()
        type(self).start()
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.state.iterdir() if p.name != 'trava'})
        self.assertEqual(self.request('/persistente.txt')[1], b'continuou\n')
        with self.ftp() as ftp:
            data = io.BytesIO()
            ftp.retrbinary('RETR persistente.txt', data.write)
            self.assertEqual(data.getvalue(), b'ftp continuou\n')

    def test_12_permissoes_dos_segredos(self):
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o700)
        for name in ('acesso.json', 'certificado.pem', 'chave.pem'):
            self.assertEqual((self.state / name).stat().st_mode & 0o777, 0o600)

    def test_13_identidade_parcial_nao_rotaciona(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp) / 'base'
            state = base / '.servicos'
            state.mkdir(parents=True)
            marker = state / 'acesso.json'
            marker.write_text('preservar')
            with self.assertRaisesRegex(RuntimeError, 'incompleta'):
                servicos.prepare(base)
            self.assertEqual(marker.read_text(), 'preservar')
            self.assertFalse((state / 'chave.pem').exists())

    def test_14_cli_nao_mostra_senha_ao_iniciar(self):
        self.assertNotIn(self.identity['senha'], json.dumps(self.ports))
        self.assertEqual(self.ports['estado'], 'ESCUTANDO_NAO_PROVA_CONECTIVIDADE_EXTERNA')


if __name__ == '__main__':
    unittest.main(verbosity=2)
