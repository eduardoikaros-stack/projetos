#!/usr/bin/env python3
"""Testes de geração e guardas. Não são testes de boot, pacotes ou hardware."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import preparar


class BaseNativa(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.out = preparar.generate(Path(self.temp.name) / 'nova')

    def tearDown(self):
        self.temp.cleanup()

    def read(self, name):
        return (self.out / 'rootfs' / name).read_text()

    def test_01_gera_todos_os_arquivos(self):
        actual = {str(p.relative_to(self.out / 'rootfs')) for p in (self.out / 'rootfs').rglob('*') if p.is_file()}
        self.assertEqual(actual, set(preparar.FILES))

    def test_02_nao_sobrescreve_diretorio(self):
        marker = self.out / 'arquivo-do-usuario'
        marker.write_text('preservar')
        with self.assertRaises(FileExistsError):
            preparar.generate(self.out)
        self.assertEqual(marker.read_text(), 'preservar')

    def test_03_recusa_destino_symlink(self):
        link = Path(self.temp.name) / 'atalho'
        link.symlink_to(self.out, target_is_directory=True)
        with self.assertRaises(FileExistsError):
            preparar.generate(link)

    def test_04_modos_executaveis(self):
        for name in preparar.FILES:
            mode = (self.out / 'rootfs' / name).stat().st_mode & 0o777
            self.assertEqual(mode, 0o755 if name in preparar.EXECUTABLES else 0o644)

    def test_05_sintaxe_shell(self):
        for name in preparar.EXECUTABLES:
            subprocess.run(['sh', '-n', str(self.out / 'rootfs' / name)], check=True)
        subprocess.run(['sh', '-n', str(self.out / 'instalar-no-alpine.sh')], check=True)

    def test_06_sessao_nativa_sem_navegador(self):
        text = self.read('usr/local/bin/minialpine-sessao')
        self.assertIn('exec dbus-run-session -- icewm-session', text)
        for forbidden in ('chromium', 'firefox', 'http://', '.html', '--kiosk'):
            self.assertNotIn(forbidden, text)

    def test_07_terminal_real(self):
        text = self.read('usr/local/bin/minialpine-terminal')
        self.assertIn("titulo='Terminal'", text)
        self.assertIn('exec xterm -T "$titulo" -e /bin/ash -l', text)
        self.assertNotIn('eval ', text)

    def test_08_teclado_abnt2(self):
        text = self.read('etc/X11/xorg.conf.d/40-minialpine-teclado.conf')
        self.assertIn('"XkbLayout" "br"', text)
        self.assertIn('"XkbModel" "abnt2"', text)
        self.assertNotIn('XkbVariant', text)

    def test_09_mouse_libinput(self):
        text = self.read('etc/X11/xorg.conf.d/41-minialpine-mouse.conf')
        self.assertIn('MatchIsPointer "on"', text)
        self.assertIn('Driver "libinput"', text)
        self.assertIn('setup-devd udev', preparar.installer())

    def test_10_pastas_no_boot_sem_apagar(self):
        text = self.read('etc/init.d/minialpine-pastas')
        self.assertIn('/var/lib/minialpine/LAN', text)
        self.assertIn('/var/lib/minialpine/FTP', text)
        self.assertIn('before lightdm', text)
        self.assertIn('need localmount', text)
        for forbidden in ('rm ', 'mkfs', 'chmod 777'):
            self.assertNotIn(forbidden, text)

    def test_11_rede_autenticada_na_instalacao_persistente(self):
        text = self.read('etc/icewm/menu')
        self.assertIn('HTTPS', text)
        self.assertIn('FTPS', text)
        self.assertIn('py3-pyftpdlib', preparar.PACKAGES)
        self.assertIn('rc-update add minialpine-rede default', preparar.installer())
        self.assertIn('command_user="minialpine:minialpine"', self.read('etc/init.d/minialpine-rede'))
        self.assertIn('live RAM-only não é aceito', self.read('etc/init.d/minialpine-rede'))
        self.assertNotIn('samba', preparar.PACKAGES)
        self.assertNotIn('vsftpd', preparar.PACKAGES)

    def test_12_instalador_exige_confirmacao(self):
        p = subprocess.run(['sh', str(self.out / 'instalar-no-alpine.sh')], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn('Leia LEIA-ME.md', p.stderr)

    def test_13_guardas_antes_da_instalacao(self):
        text = preparar.installer()
        install = text.index('apk add ')
        for guard in ('--confirmar-instalar', '/etc/alpine-release', 'apk --print-arch', 'raiz temporária', '1 GiB livre', 'arquivo já existe', 'usuário minialpine já existe'):
            self.assertLess(text.index(guard), install)

    def test_14_sem_root_na_sessao(self):
        self.assertIn('id -u', self.read('usr/local/bin/minialpine-sessao'))
        self.assertIn('autologin-user=minialpine', self.read('etc/lightdm/lightdm.conf.d/50-minialpine.conf'))
        self.assertIn('xserver-allow-tcp=false', self.read('etc/lightdm/lightdm.conf.d/50-minialpine.conf'))

    def test_15_plano_nao_aprova_boot(self):
        plan = json.loads((self.out / 'PLANO.json').read_text())
        self.assertEqual(plan['arquitetura_alvo'], 'x86 (32 bits)')
        self.assertEqual(plan['boot_iso'], 'NÃO CONSTRUÍDO')
        self.assertIn('NÃO TESTADA', plan['persistencia_apos_reboot'])

    def test_16_sem_formatacao_sem_tokens(self):
        text = preparar.installer()
        for forbidden in ('mkfs.', 'dd if=', 'ponte-token.txt', 'cloudflared', 'curl ', 'wget '):
            self.assertNotIn(forbidden, text)

    def test_17_sessao_registrada(self):
        self.assertIn('Exec=/usr/local/bin/minialpine-sessao', self.read('usr/share/xsessions/minialpine.desktop'))
        self.assertIn('user-session=minialpine', self.read('etc/lightdm/lightdm.conf.d/50-minialpine.conf'))
        self.assertIn('rc-update add lightdm default', preparar.installer())

    def test_18_menus_apontam_para_lancadores_existentes(self):
        for name in ('etc/icewm/menu', 'etc/icewm/toolbar'):
            for line in self.read(name).splitlines():
                if line.startswith('prog '):
                    self.assertTrue('/usr/local/bin/minialpine-terminal' in line or '/usr/local/bin/minialpine-rede' in line)
        self.assertIn('xterm', preparar.PACKAGES)
        self.assertIn('icewm', preparar.PACKAGES)


if __name__ == '__main__':
    unittest.main(verbosity=2)
