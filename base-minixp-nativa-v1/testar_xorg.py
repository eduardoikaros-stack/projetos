#!/usr/bin/env python3
"""Confere a derivação de fonte; não substitui boot/teste de vídeo."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('xorg_2d', Path(__file__).with_name('ci') / 'preparar_xorg_2d.py')
xorg = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(xorg)


class DerivacaoXorg(unittest.TestCase):
    def test_fonte_assinatura_e_controles_preservados(self):
        source = (Path(__file__).parent / 'ferramentas-oficiais/xorg-server.APKBUILD').read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'derivado'
            report = xorg.prepare(dest)
            derived = (dest / 'APKBUILD').read_text()
            self.assertIn('-Dglamor=false', derived)
            self.assertIn('-Dglx=false', derived)
            runtime = derived.split('depends="', 1)[1].split('"', 1)[0]
            self.assertNotIn('mesa-egl', runtime)
            for preserved in ('-Dxcsecurity=true', '-Dlisten_tcp=false', '-Dxdm-auth-1=true', 'sha512sums="'):
                self.assertIn(preserved, derived)
            self.assertEqual(derived.split('sha512sums=', 1)[1], source.decode().split('sha512sums=', 1)[1])
            self.assertEqual(report['fonte_e_checksum_do_Xorg'], 'PRESERVADOS')
            subprocess.run(['sh', '-n', str(dest / 'APKBUILD')], check=True)
            self.assertEqual(source, (Path(__file__).parent / 'ferramentas-oficiais/xorg-server.APKBUILD').read_bytes())

    def test_nao_sobrescreve_derivacao(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'derivado'
            xorg.prepare(dest)
            before = (dest / 'APKBUILD').read_bytes()
            with self.assertRaises(FileExistsError):
                xorg.prepare(dest)
            self.assertEqual(before, (dest / 'APKBUILD').read_bytes())


if __name__ == '__main__':
    unittest.main(verbosity=2)
