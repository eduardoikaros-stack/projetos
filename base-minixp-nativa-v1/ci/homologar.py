#!/usr/bin/env python3
"""Homologação em QEMU: BIOS x86/Atom N270, 512 MiB, disco descartável.

Não executar contra discos físicos. Só cria arquivos dentro de --saida NOVA.
Não aprova hardware físico; não envia nada ao Drive; não publica o disco de ensaio.
"""
import argparse
import base64
import ftplib
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import re
import secrets
import select
import shlex
import socket
import ssl
import subprocess
import time
import traceback


class VM:
    def __init__(self, iso, directory, password):
        self.iso, self.path, self.password = iso, directory, password
        self.redactions = [password]
        self.console = []
        self.serial = self.qmp = self.process = None
        self.buffer = b''
        self.disk = self.path / 'ensaio-descartavel.qcow2'
        subprocess.run(['qemu-img', 'create', '-f', 'qcow2', str(self.disk), '8G'], check=True)

    def start(self, live):
        for name in ('serial.sock', 'qmp.sock'):
            (self.path / name).unlink(missing_ok=True)
        command = ['qemu-system-x86_64', '-machine', 'pc', '-accel', 'tcg,thread=single',
                   '-cpu', 'n270', '-smp', '1', '-m', '512M', '-display', 'none', '-vga', 'std',
                   '-usb', '-device', 'usb-tablet',
                   '-drive', 'file=' + str(self.disk) + ',format=qcow2,if=ide',
                   '-serial', 'unix:' + str(self.path / 'serial.sock') + ',server=on,wait=off',
                   '-qmp', 'unix:' + str(self.path / 'qmp.sock') + ',server=on,wait=off',
                   '-monitor', 'none', '-netdev',
                   'user,id=n0,hostfwd=tcp:127.0.0.1:28443-:8443,hostfwd=tcp:127.0.0.1:22121-:2121' +
                   ''.join(',hostfwd=tcp:127.0.0.1:' + str(p) + '-:' + str(p) for p in range(30000, 30010)),
                   '-device', 'e1000,netdev=n0', '-no-reboot']
        if live:
            command += ['-boot', 'd', '-drive', 'file=' + str(self.iso) + ',format=raw,media=cdrom,readonly=on']
        else:
            command += ['-boot', 'c']
        self.qemu_log = (self.path / 'qemu.log').open('a')
        self.process = subprocess.Popen(command, stdout=self.qemu_log, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 30
        while not all((self.path / name).exists() for name in ('serial.sock', 'qmp.sock')):
            if self.process.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError('QEMU não criou o console: ' + (self.path / 'qemu.log').read_text())
            time.sleep(0.1)
        self.serial = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.serial.connect(str(self.path / 'serial.sock'))
        q = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        q.settimeout(20)
        q.connect(str(self.path / 'qmp.sock'))
        self.qmp = q.makefile('rwb', buffering=0)
        self.qmp_socket = q
        self.qmp.readline()
        self.q('qmp_capabilities')
        self.buffer = b''
        self.until(rb'login: ', 300)
        self.serial.sendall(b'root\n')
        if not live:
            self.until(rb'Password: ', 30)
            self.serial.sendall(self.password.encode() + b'\n')
        self.until(rb'[#] ', 45)
        self.cmd('stty -echo cs8 -parenb -istrip iutf8; export TERM=dumb')
        self.cmd('test "$(apk --print-arch)" = x86 && test "$(getconf LONG_BIT)" = 32')

    def until(self, expression, timeout):
        pattern = re.compile(expression)
        deadline = time.monotonic() + timeout
        while True:
            match = pattern.search(self.buffer)
            if match:
                data = self.buffer[:match.end()]
                self.buffer = self.buffer[match.end():]
                return data.decode(errors='replace')
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError('Console sem resposta para ' + repr(expression))
            ready, _, _ = select.select([self.serial], [], [], min(remaining, 2))
            if ready:
                data = self.serial.recv(65536)
                if not data:
                    raise RuntimeError('Console encerrou antes de concluir a operação')
                self.console.append(data.decode(errors='replace'))
                self.buffer += data

    def cmd(self, command, timeout=90):
        token = secrets.token_hex(8)
        end = '__FIM_' + token + '_'
        begin = '__INICIO_' + token + '__'
        wrapped = "/bin/sh -ec " + shlex.quote(command)
        line = ("PS1=''; printf '\\n" + begin + "\\n'; " + wrapped +
                "; __rc=$?; printf '\\n" + end + "%s__\\n' \"$__rc\"\n")
        self.serial.sendall(line.encode())
        self.until((r'\r?\n' + begin + r'\r?\n').encode(), timeout)
        result = self.until((r'\r?\n' + end + r'\d+__\r?\n').encode(), timeout)
        code = int(re.search(end + r'(\d+)__', result).group(1))
        if code:
            raise RuntimeError('Comando guest falhou (' + str(code) + '): ' + command + '\n' + result[-5000:])
        return result[:result.rfind(end)].strip()

    def q(self, execute, arguments=None):
        payload = {'execute': execute}
        if arguments is not None:
            payload['arguments'] = arguments
        self.qmp.write(json.dumps(payload).encode() + b'\n')
        while True:
            answer = json.loads(self.qmp.readline())
            if 'error' in answer:
                raise RuntimeError('QMP: ' + json.dumps(answer['error']))
            if 'return' in answer:
                return answer['return']

    def screenshot(self, name):
        from PIL import Image
        ppm = self.path / (name + '.ppm')
        self.q('screendump', {'filename': str(ppm)})
        with Image.open(ppm) as image:
            image.save(self.path / (name + '.png'))
        ppm.unlink()

    def stop(self, graceful=False):
        if self.process and self.process.poll() is None:
            if graceful:
                self.serial.sendall(b'sync; poweroff\n')
                self.process.wait(timeout=90)
            else:
                self.process.terminate()
                try:
                    self.process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=10)
        for obj in (self.serial, self.qmp):
            if obj:
                obj.close()
        if getattr(self, 'qmp_socket', None):
            self.qmp_socket.close()
        if getattr(self, 'qemu_log', None):
            self.qemu_log.close()
        self.serial = self.qmp = None

    def safe_text(self, text):
        for secret in self.redactions:
            text = text.replace(secret, '[REDACTED]')
        return re.sub(r'("senha"\s*:\s*)"[^"]*"', r'\1"[REDACTED]"', text)


def gui(vm, prefix):
    # Diagnóstico obtido do guest, não inferido de screenshot antigo.
    # ISO com mais pacotes pode demorar mais para bootar o desktop.
    deadline = time.monotonic() + 240
    while True:
        try:
            vm.cmd('pgrep -u minixp -x icewm >/dev/null && test -S /tmp/.X11-unix/X0')
            break
        except RuntimeError:
            if time.monotonic() > deadline:
                for f in ('/var/log/lightdm/lightdm.log', '/var/log/Xorg.0.log',
                          '/var/log/messages', '/var/log/boot.log'):
                    try:
                        vm.console.append('== ' + f + ' ==\n' + vm.cmd('tail -60 ' + f))
                    except RuntimeError:
                        pass
                for cmd in ('rc-service lightdm status || true',
                            'pgrep -a lightdm || true',
                            'pgrep -a Xorg || true',
                            'ls -la /var/log/lightdm/ 2>&1 || true',
                            'rc-service dbus status || true',
                            'cat /etc/inittab 2>&1 | grep -v "^#" | head -30',
                            'cat /etc/lightdm/lightdm.conf.d/50-minixp.conf 2>&1 || true',
                            'ls -la /usr/share/xsessions/ 2>&1 || true',
                            'ls -la /tmp/.X11-unix/ 2>&1 || true',
                            'rc-service lightdm log 2>&1 | tail -40 || true',
                            'dmesg 2>&1 | tail -25 || true',
                            'tail -40 /var/log/messages 2>&1 || true'):
                    try:
                        vm.console.append('>> ' + cmd + '\n' + vm.cmd(cmd))
                    except RuntimeError:
                        vm.console.append('>> ' + cmd + '\n(falha ao executar)')
                vm.screenshot(prefix + '-falha-desktop')
                raise
            time.sleep(3)
    vm.cmd('! apk info -e llvm21-libs')
    vm.cmd('apk add --no-cache xdotool xprop --repository https://dl-cdn.alpinelinux.org/alpine/v3.23/main '
           '--repository https://dl-cdn.alpinelinux.org/alpine/v3.23/community', timeout=240)
    env = vm.cmd("p=$(pgrep -u minixp -x icewm | head -1); tr '\\0' '\\n' </proc/$p/environ | grep -E '^(DISPLAY|XAUTHORITY)='")
    values = dict(line.strip().split('=', 1) for line in env.splitlines() if line.startswith(('DISPLAY=', 'XAUTHORITY=')))
    display = values.get('DISPLAY', ':0')
    authority = values.get('XAUTHORITY', '/home/minixp/.Xauthority')

    def x(command):
        script = 'export DISPLAY=' + shlex.quote(display) + ' XAUTHORITY=' + shlex.quote(authority) + '; ' + command
        return vm.cmd('su minixp -s /bin/sh -c ' + shlex.quote(script))

    layout = x('setxkbmap -query')
    if not re.search(r'layout:\s+br', layout) or not re.search(r'model:\s+abnt2', layout):
        raise AssertionError('Layout ABNT2 não aplicado: ' + layout)
    x('nohup xterm -T Terminal -geometry 80x20+80+100 -e /bin/ash >/tmp/minixp-terminal-teste.log 2>&1 </dev/null &')
    time.sleep(3)
    wid = re.findall(r'(?m)^\d+\r?$', x("xdotool search --onlyvisible --class XTerm | tail -1"))[-1].strip()
    x('xdotool windowactivate --sync ' + wid)
    # Digitação pelo XTest; o ç é produzido pelo scancode PS/2 real abaixo.
    before = "printf '"
    after = "' > /home/minixp/teclado-prova.txt"
    x('xdotool type --clearmodifiers --delay 30 -- ' + shlex.quote(before))
    vm.q('send-key', {'keys': [{'type': 'qcode', 'data': 'semicolon'}], 'hold-time': 100})
    time.sleep(0.3)
    x('xdotool type --clearmodifiers --delay 30 -- ' + shlex.quote(after))
    vm.q('send-key', {'keys': [{'type': 'qcode', 'data': 'ret'}], 'hold-time': 100})
    time.sleep(1)
    vm.cmd("test \"$(cat /home/minixp/teclado-prova.txt)\" = 'ç'")
    dimensions = [int(n) for n in re.findall(r'\d+', x('xdotool getdisplaygeometry').splitlines()[-1])]
    width, height = dimensions[:2]

    def mouse(px, py, down=None):
        events = [{'type': 'abs', 'data': {'axis': 'x', 'value': int(px * 32767 / (width - 1))}},
                  {'type': 'abs', 'data': {'axis': 'y', 'value': int(py * 32767 / (height - 1))}}]
        if down is not None:
            events.append({'type': 'btn', 'data': {'down': down, 'button': 'left'}})
        vm.q('input-send-event', {'events': events})
        time.sleep(0.3)

    def geometry():
        output = x('xdotool getwindowgeometry --shell ' + wid)
        return {key: int(value) for key, value in re.findall(r'(?m)^(X|Y|WIDTH|HEIGHT)=(\d+)', output)}

    old = geometry()
    pointer_before = x('xdotool getmouselocation --shell')
    # Sanity: a janela deve ser móvel por comando. Se nem windowmove move,
    # o problema é da janela/ambiente, não do mouse.
    x('xdotool windowmove ' + wid + ' ' + str(old['X'] + 200) + ' ' + str(old['Y'] + 80))
    time.sleep(0.5)
    moved = geometry()
    if abs(moved['X'] - old['X']) < 10 and abs(moved['Y'] - old['Y']) < 10:
        diagnostic = {'sanity_windowmove': 'NÃO MOVERA',
                      'janela_antes': old, 'janela_depois': moved,
                      'qemu_mice': vm.q('query-mice')}
        raise AssertionError('Janela não é móvel por comando: ' + json.dumps(diagnostic, ensure_ascii=False))
    x('xdotool windowmove ' + wid + ' ' + str(old['X']) + ' ' + str(old['Y']))
    time.sleep(0.5)
    # Garante foco na janela antes do arraste real.
    x('xdotool windowactivate --sync ' + wid)
    time.sleep(0.5)
    # Pressão dentro da barra de título da IceWM (início da janela + margem).
    # Arraste em pequenos passos, não um pulo, para o Xorg processar o
    # movimento com o botão pressionado.
    title_y = old['Y'] + 10
    sx, sy = old['X'] + 80, title_y
    tx, ty = old['X'] + 150, title_y + 45
    mouse(sx, sy)
    mouse(sx, sy, True)
    steps = 6
    for i in range(1, steps + 1):
        px = sx + (tx - sx) * i // steps
        py = sy + (ty - sy) * i // steps
        mouse(px, py)
        time.sleep(0.15)
    mouse(tx, ty, False)
    time.sleep(0.5)
    new = geometry()
    if abs(new['X'] - old['X']) < 10 and abs(new['Y'] - old['Y']) < 10:
        diagnostic = {'janela_antes': old, 'janela_depois': new,
                      'ponteiro_antes': pointer_before,
                      'ponteiro_depois': x('xdotool getmouselocation --shell'),
                      'qemu_mice': vm.q('query-mice'),
                      'dispositivos_guest': vm.cmd('cat /proc/bus/input/devices'),
                      'xorg_input': vm.cmd("grep -E 'libinput|mouse|Mouse|Tablet|USB|EE\\)' /var/log/Xorg.0.log || true")}
        raise AssertionError('Arraste USB não moveu a janela: ' + json.dumps(diagnostic, ensure_ascii=False))
    # Mostra saída de comandos reais no Terminal da captura.
    x('xdotool type --clearmodifiers -- ' + shlex.quote('id; uname -m; cat /etc/alpine-release; free -m'))
    vm.q('send-key', {'keys': [{'type': 'qcode', 'data': 'ret'}]})
    time.sleep(1)
    vm.screenshot(prefix + '-desktop')
    return {'icewm_uid_nao_root': True, 'teclado_abnt2': layout, 'scancode_cedilha': 'PASSOU',
            'arraste_mouse_usb': {'antes': old, 'depois': new},
            'terminal_xterm': True, 'memoria_real': vm.cmd('free -m')}


def network(vm, directory):
    # Garante a identidade/certificado (cria na primeira execução) e reinicia
    # o serviço para o executar rodar com a identidade já presente e servir.
    vm.console.append('>> diag apk: ' + vm.cmd('apk info -e py3-openssl py3-pyftpdlib 2>&1 || true'))
    try:
        vm.cmd("su minixp -s /bin/sh -c 'python3 /usr/local/lib/minixp/servicos.py acesso'", timeout=90)
    except RuntimeError as exc:
        vm.console.append('>> acesso FALHOU: ' + str(exc))
    # Capture o erro real do executar: para o serviço (libera flock) e roda
    # em foreground com timeout — a saída vai direto para o console.
    vm.cmd('rc-service minixp-rede stop', timeout=30)
    time.sleep(2)
    try:
        exec_out = vm.cmd('timeout 10 su minixp -s /bin/sh -c "python3 -u /usr/local/lib/minixp/servicos.py executar" 2>&1; echo "rc_executar=$?"',
                          timeout=30)
        vm.console.append('>> EXECUTAR foreground:\n' + exec_out)
    except RuntimeError as exc:
        vm.console.append('>> EXECUTAR foreground FALHOU: ' + str(exc))
    # Imita a invocação exata do supervise-daemon (env mínimo, cwd, python absoluto),
    # com o flock livre (serviço parado).
    try:
        sim = vm.cmd('timeout 8 su minixp -s /bin/sh -c "cd /var/lib/minixp && env -i /usr/bin/python3 /usr/local/lib/minixp/servicos.py executar" 2>&1; echo "rc_sim=$?"',
                     timeout=30)
        vm.console.append('>> EXECUTAR mimico supervise:\n' + sim)
    except RuntimeError as exc:
        vm.console.append('>> EXECUTAR mimico FALHOU: ' + str(exc))
    # Inicia o serviço e captura a saída do start e o log openrc.
    try:
        start_out = vm.cmd('rc-service minixp-rede start 2>&1; echo "rc_start=$?"', timeout=60)
        vm.console.append('>> START minixp-rede:\n' + start_out)
    except RuntimeError as exc:
        vm.console.append('>> START minixp-rede FALHOU: ' + str(exc))
    vm.console.append('>> LOG openrc:\n' + vm.cmd('rc-service minixp-rede log 2>&1 | tail -50 || true'))
    vm.console.append('>> LOG executar.out:\n' + vm.cmd('tail -40 /var/lib/minixp/executar.out 2>&1 || true'))
    vm.console.append('>> LOG executar.err:\n' + vm.cmd('tail -40 /var/lib/minixp/executar.err 2>&1 || true'))
    # Aguarda o executar abrir as portas 8443 (HTTPS) e 2121 (FTPS).
    portas = ''
    for _ in range(25):
        portas = vm.cmd('ss -tlnp 2>/dev/null | grep -E "8443|2121" || true')
        if '8443' in portas and '2121' in portas:
            break
        time.sleep(2)
    vm.console.append('>> portas minixp-rede:\n' + portas)
    vm.console.append('>> diag servicos:\n' + vm.cmd('pgrep -af servicos.py || true'))
    text = vm.cmd('cat /var/lib/minixp/.servicos/acesso.json')
    identity = json.loads(re.search(r'\{[^\r\n]+\}', text).group())
    vm.redactions.append(identity['senha'])
    certificate = vm.cmd('cat /var/lib/minixp/.servicos/certificado.pem')
    certificate = re.search(r'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----', certificate, re.S).group()
    ca = directory / 'certificado-publico-ensaio.pem'
    ca.write_text(certificate + '\n')
    context = ssl.create_default_context(cafile=str(ca))
    token = base64.b64encode((identity['usuario'] + ':' + identity['senha']).encode()).decode()
    vm.redactions.append(token)
    vm.cmd("su minixp -s /bin/sh -c \"printf 'LAN persistente\\n' > /var/lib/minixp/LAN/prova.txt\"")
    con = http.client.HTTPSConnection('127.0.0.1', 28443, context=context, timeout=15)
    con.request('GET', '/prova.txt', headers={'Authorization': 'Basic ' + token})
    response = con.getresponse()
    assert response.status == 200 and response.read() == b'LAN persistente\n'
    con.close()
    content = b'Arquivo enviado pelo cliente externo ao guest.\n' * 100
    with ftplib.FTP_TLS(context=context, timeout=15) as ftp:
        ftp.connect('127.0.0.1', 22121)
        ftp.login(identity['usuario'], identity['senha'])
        ftp.prot_p()
        ftp.storbinary('STOR enviado-pelo-host.txt', io.BytesIO(content))
        result = io.BytesIO()
        ftp.retrbinary('RETR enviado-pelo-host.txt', result.write)
        assert result.getvalue() == content
    return {'https_leitura_de_outro_sistema': True, 'ftps_upload_download_de_outro_sistema': True,
            'ftps_arquivo_sha256': hashlib.sha256(content).hexdigest(),
            'identidade_sha256': hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest(),
            'certificado_sha256': hashlib.sha256(ssl.PEM_cert_to_DER_cert(certificate)).hexdigest()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--iso', type=Path, required=True)
    p.add_argument('--saida', type=Path, required=True)
    args = p.parse_args()
    args.saida.mkdir(parents=True, exist_ok=False)
    vm = VM(args.iso.resolve(), args.saida.resolve(), secrets.token_urlsafe(24))
    result = {'aprovada': False, 'cpu_emulada': 'Intel Atom N270', 'ram_MiB': 512,
              'hardware_fisico_testado': False, 'mcp_integrado': False}
    try:
        vm.start(live=True)
        result['live'] = gui(vm, '01-live')
        vm.cmd('echo ' + shlex.quote('root:' + vm.password) + ' | chpasswd')
        vm.cmd("printf 'APAGAR /dev/sda\\n' | minixp-instalar --apagar-e-instalar /dev/sda", timeout=900)
        vm.stop(graceful=True)
        vm.start(live=False)
        result['instalado'] = gui(vm, '02-instalado')
        vm.cmd('apk add --no-cache tree', timeout=240)
        vm.cmd("su minixp -s /bin/sh -c \"printf 'documento persistente\\n' > /home/minixp/documento-prova.txt\"")
        result['rede_antes'] = network(vm, args.saida)
        vm.stop(graceful=True)
        vm.start(live=False)
        result['apos_desligar_e_iniciar_sem_iso'] = gui(vm, '03-reinicio')
        vm.cmd("test \"$(cat /home/minixp/documento-prova.txt)\" = 'documento persistente'; tree --version; apk info -e tree")
        assert vm.cmd('sha256sum /var/lib/minixp/FTP/enviado-pelo-host.txt').split()[0] == result['rede_antes']['ftps_arquivo_sha256']
        vm.cmd("test \"$(cat /var/lib/minixp/LAN/prova.txt)\" = 'LAN persistente'")
        result['rede_depois'] = network(vm, args.saida)
        assert result['rede_antes']['identidade_sha256'] == result['rede_depois']['identidade_sha256']
        assert result['rede_antes']['certificado_sha256'] == result['rede_depois']['certificado_sha256']
        result['persistencia_arquivos_e_programa_tree'] = True
        result['aprovada'] = True
        vm.stop(graceful=True)
    except Exception as exc:
        result['erro'] = vm.safe_text(str(exc))
        result['traceback'] = vm.safe_text(traceback.format_exc())
        if vm.qmp:
            try:
                vm.screenshot('falha-atual')
            except Exception:
                pass
        raise
    finally:
        vm.stop()
        (args.saida / 'CONSOLE-SANITIZADO.txt').write_text(vm.safe_text(''.join(vm.console)))
        (args.saida / 'HOMOLOGACAO.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        # Disco contém senha de ensaio/identidade, não é artefato de distribuição.
        vm.disk.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
