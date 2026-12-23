#!/usr/bin/env python3
"""Deriva APKBUILD oficial de Xorg 2D sem EGL/GLX/Glamor para o alvo de 512 MiB.

Mantém fonte/checksum oficial, autenticação X11, xcsecurity e TCP desabilitado.
Não edita binários nem falsifica dependências de pacote existente: recompila.
"""
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import imagem


def prepare(destination):
    upstream = Path(__file__).resolve().parents[1] / 'ferramentas-oficiais'
    imagem.verify_upstream(upstream)
    source = (upstream / 'xorg-server.APKBUILD').read_text()
    replacements = [
        ('pkgrel=0\n', 'pkgrel=1\n'),
        ('\tmesa-egl\n', ''),
        ('-Dglamor=true', '-Dglamor=false'),
        ('-Dglx=true', '-Dglx=false'),
        ('-Ddri2=true', '-Ddri2=false'),
        ('-Ddri3=true', '-Ddri3=false'),
    ]
    derived = source
    for old, new in replacements:
        if derived.count(old) != 1:
            raise RuntimeError('APKBUILD mudou: revisar alteração ' + old.strip())
        derived = derived.replace(old, new)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    (destination / 'APKBUILD').write_text(derived)
    report = {'origem': 'aports/' + imagem.APORTS_COMMIT + '/community/xorg-server/APKBUILD',
              'original_sha256': hashlib.sha256(source.encode()).hexdigest(),
              'derivado_sha256': hashlib.sha256(derived.encode()).hexdigest(),
              'alteracoes': [{'antes': a.strip(), 'depois': b.strip()} for a, b in replacements],
              'fonte_e_checksum_do_Xorg': 'PRESERVADOS',
              'assinatura_pacote': 'APK recompilado assinado pela chave local efêmera do construtor.',
              'limite': 'Servidor 2D; não oferece aceleração OpenGL/DRI. Não é pacote oficial Alpine sem modificações.'}
    (destination / 'XORG-2D.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return report


if __name__ == '__main__':
    print(json.dumps(prepare(sys.argv[1]), ensure_ascii=False, indent=2))
