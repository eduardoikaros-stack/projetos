#!/usr/bin/env python3
"""Testes de empacotamento; não executam o boot nem instalam pacotes."""
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
import imagem


class ImagemPreparacao(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dest = Path(self.temp.name) / 'entrada'
        imagem.generate(self.dest)

    def tearDown(self):
        self.temp.cleanup()

    def archive(self):
        return tarfile.open(self.dest / 'minialpine-nativo.apkovl.tar.gz', 'r:gz')

    def test_01_overlay_reproduzivel(self):
        self.assertEqual(imagem.overlay_bytes(), imagem.overlay_bytes())

    def test_02_overlay_sem_caminhos_perigosos(self):
        with self.archive() as tar:
            for entry in tar.getmembers():
                self.assertFalse(entry.name.startswith('/'))
                self.assertNotIn('..', Path(entry.name).parts)
                self.assertEqual(entry.uid, 0)
                self.assertEqual(entry.gid, 0)
                if entry.issym():
                    self.assertTrue(entry.name.startswith('etc/runlevels/'))
                    self.assertTrue(entry.linkname.startswith('/etc/init.d/'))

    def test_03_usuario_antes_do_desktop(self):
        with self.archive() as tar:
            text = tar.extractfile('etc/init.d/minialpine-identidade').read().decode()
            self.assertIn('before minialpine-pastas lightdm', text)
            self.assertIn('adduser -D -u 1000', text)
            self.assertNotIn('passwd -d', text)
            for service in ('minialpine-identidade', 'minialpine-pastas', 'lightdm'):
                self.assertTrue(tar.getmember('etc/runlevels/default/' + service).issym())

    def test_04_aviso_RAM_visivel(self):
        with self.archive() as tar:
            self.assertIn('RAM', tar.extractfile('etc/motd').read().decode())
            self.assertIn('cat /etc/motd', tar.extractfile('etc/icewm/startup').read().decode())

    def test_05_pacotes_sem_desktop_web(self):
        for forbidden in ('chromium', 'firefox', 'nodejs', 'wine', 'samba', 'vsftpd'):
            self.assertNotIn(forbidden, imagem.LIVE_PACKAGES)
        with self.archive() as tar:
            world = tar.extractfile('etc/apk/world').read().decode().splitlines()
            self.assertEqual(world, list(imagem.LIVE_PACKAGES))

    def test_06_BIOS_32bits_sem_assinatura_desligada(self):
        text = imagem.profile()
        self.assertIn('arch="x86"', text)
        self.assertIn('grub_mod=""', text)
        self.assertIn('modloop_sign=yes', text)
        self.assertNotIn('--allow-untrusted', text)

    def test_07_sintaxe_scripts(self):
        for name in ('mkimg.minialpine.sh', 'genapkovl-minialpine.sh'):
            subprocess.run(['sh', '-n', str(self.dest / name)], check=True)
        for name in ('etc/init.d/minialpine-identidade', 'etc/icewm/startup'):
            p = Path(self.temp.name) / Path(name).name
            p.write_text(imagem.LIVE_FILES[name])
            subprocess.run(['sh', '-n', str(p)], check=True)

    def test_08_nao_sobrescreve_preparacao(self):
        before = (self.dest / 'PREPARACAO.json').read_bytes()
        with self.assertRaises(FileExistsError):
            imagem.generate(self.dest)
        self.assertEqual(before, (self.dest / 'PREPARACAO.json').read_bytes())

    def test_09_meta_nao_e_tamanho_real(self):
        plan = json.loads((self.dest / 'PREPARACAO.json').read_text())
        self.assertEqual(plan['meta_ISO_bytes'], 230_000_000)
        self.assertIsNone(plan['tamanho_ISO_real'])
        self.assertFalse(plan['persistencia_live'])

    def test_10_nao_confunde_overlay_com_ISO(self):
        with self.assertRaises(ValueError):
            imagem.measure(self.dest / 'minialpine-nativo.apkovl.tar.gz')
        fake = self.dest / 'falsa.iso'
        fake.write_bytes(b'\0' * 40000)
        with self.assertRaises(ValueError):
            imagem.measure(fake)

    def test_11_medicao_declara_limites(self):
        # Fixture de descritor ISO9660, deliberadamente NÃO bootável.
        fixture = bytearray(40000)
        fixture[32769:32774] = b'CD001'
        path = self.dest / 'fixture-nao-bootavel.iso'
        path.write_bytes(fixture)
        report = imagem.measure(path)
        self.assertEqual(report['bytes'], 40000)
        self.assertTrue(report['dentro_da_meta'])
        self.assertIn('não comprova boot', report['limite_da_verificacao'])
        self.assertNotIn('boot_testado', report)

    def test_12_modulos_antes_dos_servicos(self):
        self.assertIn('modloop', imagem.RUNLEVELS['sysinit'])
        self.assertIn('udev', imagem.RUNLEVELS['sysinit'])
        self.assertIn('lightdm-openrc', imagem.LIVE_PACKAGES)

    def test_13_ferramentas_modificadas_recusadas(self):
        with self.assertRaises(FileNotFoundError):
            imagem.verify_upstream(Path(self.temp.name) / 'ausente')
        upstream = Path(self.temp.name) / 'ferramentas'
        upstream.mkdir()
        manifest = json.loads(Path(imagem.__file__).with_name('FERRAMENTAS-OFICIAIS.json').read_text())
        for name in manifest['arquivos']:
            (upstream / name).write_text('# não é o script original\n')
        with self.assertRaisesRegex(RuntimeError, 'modificada'):
            imagem.verify_upstream(upstream)

    def test_14_gerador_apkovl_copia_sem_sobrescrever(self):
        work = Path(self.temp.name) / 'work'
        work.mkdir()
        import os
        env = dict(os.environ, MINIALPINE_APKOVL_ARCHIVE=str(self.dest / 'minialpine-nativo.apkovl.tar.gz'))
        cmd = ['sh', str(self.dest / 'genapkovl-minialpine.sh'), 'minialpine-nativo']
        subprocess.run(cmd, cwd=work, env=env, check=True)
        p = work / 'minialpine-nativo.apkovl.tar.gz'
        before = p.read_bytes()
        result = subprocess.run(cmd, cwd=work, env=env, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(before, p.read_bytes())


    def test_15_workspace_usa_helper_relativo(self):
        upstream = Path(self.temp.name) / 'oficiais-fixture'
        upstream.mkdir()
        for name in ('mkimage.sh', 'mkimage-yaml.sh', 'mkimg.base.sh', 'mkimg.standard.sh'):
            (upstream / name).write_text('# fixture de layout; não constrói imagem\n')
        destination = Path(self.temp.name) / 'construcao'
        scripts = imagem.stage_workspace(self.dest, upstream, destination)
        self.assertTrue((scripts / 'mkimg.minialpine.sh').is_file())
        self.assertTrue((destination / 'genapkovl-minialpine.sh').stat().st_mode & 0o111)
        with self.assertRaises(FileExistsError):
            imagem.stage_workspace(self.dest, upstream, destination)

    def test_16_gerador_compativel_com_funcoes_oficiais(self):
        upstream = Path(__file__).resolve().parent / 'ferramentas-oficiais'
        if not upstream.exists():
            self.skipTest('Cópias oficiais não disponíveis; teste não baixa rede automaticamente.')
        imagem.verify_upstream(upstream)
        destination = Path(self.temp.name) / 'layout-real'
        scripts = imagem.stage_workspace(self.dest, upstream, destination)
        image_files = Path(self.temp.name) / 'somente-overlay'
        image_files.mkdir()
        import os
        env = dict(os.environ, MINIALPINE_APKOVL_SCRIPT='genapkovl-minialpine.sh',
                   MINIALPINE_APKOVL_ARCHIVE=str(self.dest / 'minialpine-nativo.apkovl.tar.gz'),
                   OFICIAIS=str(scripts), DESTDIR=str(image_files))
        # Executa só as funções oficiais do overlay. fakeroot é dispensável nesta
        # cópia de bytes; nenhuma seção de kernel/APK/ISO é executada neste teste.
        script = r'''set -eu
scriptdir="$OFICIAIS"
ARCH=x86
. "$scriptdir/mkimg.base.sh"
. "$scriptdir/mkimg.standard.sh"
. "$scriptdir/mkimg.minialpine.sh"
profile_minialpine
[ "$apkovl" = genapkovl-minialpine.sh ]
[ -f "$apkovl" ]
msg() { :; }
checksum() { sha256sum | cut -d ' ' -f 1; }
fakeroot() { "$@"; }
build_section() {
    [ "$1" = apkovl ]
    shift
    build_apkovl "$@"
}
section_apkovl
'''
        subprocess.run(['sh', '-c', script], cwd=destination, env=env, check=True)
        self.assertEqual((image_files / 'minialpine-nativo.apkovl.tar.gz').read_bytes(),
                         (self.dest / 'minialpine-nativo.apkovl.tar.gz').read_bytes())

    def test_17_adaptacao_so_muda_selecao_firmware(self):
        source = Path(self.temp.name) / 'update-kernel-original'
        original = '#!/bin/sh\nPACKAGES="$PACKAGES linux-$FLAVOR linux-firmware"\nsign_modloop "$STAGING/$MODIMG"\n'
        source.write_text(original)
        script = imagem.limited_kernel_updater(source, Path(self.temp.name) / 'adaptado')
        adapted = script.read_text()
        self.assertIn('sign_modloop "$STAGING/$MODIMG"', adapted)
        self.assertEqual(source.read_text(), original)
        self.assertIn('linux-firmware-rtl_nic', adapted)
        self.assertNotIn('linux-$FLAVOR linux-firmware"', adapted)

    def test_18_adaptacao_recusa_upstream_desconhecido(self):
        source = Path(self.temp.name) / 'updater-diferente'
        source.write_text('# mudou completamente\n')
        with self.assertRaisesRegex(RuntimeError, 'mudou'):
            imagem.limited_kernel_updater(source, Path(self.temp.name) / 'nao-criar')
        self.assertFalse((Path(self.temp.name) / 'nao-criar').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
