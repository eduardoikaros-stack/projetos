#!/usr/bin/env python3
"""Guardas do instalador; nunca executa particionamento em discos desta bancada."""
from pathlib import Path
import subprocess
import unittest
import preparar


class InstaladorDisco(unittest.TestCase):
    def setUp(self):
        self.script = Path(__file__).with_name('instalar-disco.sh')
        self.text = self.script.read_text()

    def test_sintaxe_ash_compativel(self):
        subprocess.run(['sh', '-n', str(self.script)], check=True)

    def test_sem_parametros_nao_altera_disco(self):
        result = subprocess.run(['sh', str(self.script)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('apaga TODO', result.stderr)

    def test_alvo_nao_bloco_recusado(self):
        result = subprocess.run(['sh', str(self.script), '--apagar-e-instalar', '/dev/null'],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('Instalação concluída', result.stdout)

    def test_confirmacao_senha_e_guardas_antes_de_formatar(self):
        install = self.text.index('setup-disk -m sys')
        for guard in ('apk --print-arch', '/sys/firmware/efi', 'tmpfs|rootfs',
                      'Alvo não é dispositivo de bloco', '/proc/mounts /proc/swaps',
                      '8388608', 'APAGAR $disco', 'Senha administrativa não definida'):
            self.assertLess(self.text.index(guard), install)
        self.assertIn('ERASE_DISKS="$disco"', self.text)
        self.assertNotIn('dd if=', self.text)
        self.assertEqual(preparar.FILES['usr/local/bin/minialpine-instalar'], self.text)
        self.assertIn('usr/local/bin/minialpine-instalar', preparar.EXECUTABLES)


if __name__ == '__main__':
    unittest.main(verbosity=2)
