#!/usr/bin/env python3
"""Prepara entradas para mkimage oficial e mede uma ISO real, sem inventar tamanho."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tarfile
import preparar

APORTS_COMMIT = 'ba7aae098dd7715de5adfb5ba1ef83d095ed221a'
ALPINE_BRANCH = 'v3.23'
META_BYTES = 230_000_000  # 230 MB decimais; meta, não tamanho confirmado.
REQUIRED_FREE = 6 * 1024 ** 3
FIRMWARE_PACKAGES = ('linux-firmware-brcm', 'linux-firmware-rtl_nic', 'linux-firmware-ath9k_htc')
LIVE_PACKAGES = tuple(dict.fromkeys(('alpine-base', 'openrc', 'dhcpcd', 'ca-certificates', 'e2fsprogs',
                                    'eudev-openrc', 'dbus-openrc', 'lightdm-openrc', 'udev-init-scripts') + preparar.PACKAGES))
LIVE_FILES = {
    'etc/inittab': '''::sysinit:/sbin/openrc sysinit
::sysinit:/sbin/openrc boot
::wait:/sbin/openrc default
tty1::respawn:/sbin/getty 38400 tty1
tty2::respawn:/sbin/getty 38400 tty2
ttyS0::respawn:/sbin/getty -L 115200 ttyS0 vt100
::ctrlaltdel:/sbin/reboot
::shutdown:/sbin/openrc shutdown
''',
    'usr/share/minialpine/menu-instalado': preparar.FILES['etc/icewm/menu'],
    # A live não oferece identidade persistente: não anunciar serviços online aqui.
    'etc/icewm/menu': '''prog "Terminal" xterm /usr/local/bin/minialpine-terminal
separator
prog "LAN — pasta local; live em RAM" folder /usr/local/bin/minialpine-terminal lan
prog "FTP — pasta local; live em RAM" folder /usr/local/bin/minialpine-terminal ftp
''',
    'etc/hostname': 'minialpine-nativo\n',
    'etc/motd': '''MiniAlpine Nativo — candidata de teste, Alpine x86.
SESSÃO LIVE EM RAM: documentos e pacotes podem desaparecer ao desligar.
Para instalar: como root, minialpine-instalar --apagar-e-instalar /dev/DISCO
ATENÇÃO: esse comando exige confirmação e APAGA TODO o disco escolhido.
LAN e FTP são pastas locais nesta live; serviços exigem instalação persistente.
''',
    'etc/network/interfaces': 'auto lo\niface lo inet loopback\nauto eth0\niface eth0 inet dhcp\n',
    'etc/init.d/minialpine-identidade': '''#!/sbin/openrc-run
description="Prepara somente o usuário local da candidata live"
depend() {
    need localmount
    before minialpine-pastas lightdm
}
start() {
    ebegin "Preparando usuário local minialpine"
    if ! id minialpine >/dev/null 2>&1; then
        adduser -D -u 1000 -s /bin/ash minialpine || return 1
    fi
    [ "$(id -u minialpine)" = 1000 ] || return 1
    if ! grep -q '^autologin:' /etc/group; then addgroup -S autologin || return 1; fi
    if ! id -nG minialpine | tr ' ' '\\n' | grep -qx autologin; then addgroup minialpine autologin || return 1; fi
    eend 0
}
''',
    'etc/icewm/startup': '''#!/bin/sh
# O motd distingue a sessão live da instalação persistente.
xterm -T "Terminal" -e /bin/ash -lc 'cat /etc/motd; exec /bin/ash -l' &
''',
}
RUNLEVELS = {
    'sysinit': ('devfs', 'dmesg', 'udev', 'udev-trigger', 'hwdrivers', 'modloop'),
    'boot': ('hwclock', 'modules', 'sysctl', 'hostname', 'bootmisc', 'syslog', 'localmount', 'networking'),
    'default': ('dbus', 'minialpine-identidade', 'minialpine-pastas', 'lightdm'),
    'shutdown': ('mount-ro', 'killprocs'),
}


def add_file(tar, name, data, executable=False):
    data = data.encode('utf-8')
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = 0o755 if executable else 0o644
    info.uid = info.gid = 0
    info.uname = info.gname = 'root'
    info.mtime = 0
    tar.addfile(info, io.BytesIO(data))


def overlay_bytes():
    """Artefato determinístico de configuração; não contém kernel nem pacotes."""
    files = dict(preparar.FILES)
    files.update(LIVE_FILES)
    files['etc/apk/world'] = '\n'.join(LIVE_PACKAGES) + '\n'
    raw = io.BytesIO()
    with gzip.GzipFile(fileobj=raw, mode='wb', mtime=0, filename='') as gz:
        with tarfile.open(fileobj=gz, mode='w', format=tarfile.USTAR_FORMAT) as tar:
            for name in sorted(files):
                add_file(tar, name, files[name], name in preparar.EXECUTABLES or name in ('etc/init.d/minialpine-identidade', 'etc/icewm/startup'))
            for level, services in sorted(RUNLEVELS.items()):
                for service in services:
                    info = tarfile.TarInfo(f'etc/runlevels/{level}/{service}')
                    info.type = tarfile.SYMTYPE
                    info.linkname = f'/etc/init.d/{service}'
                    info.mode = 0o777
                    info.uid = info.gid = 0
                    info.uname = info.gname = 'root'
                    info.mtime = 0
                    tar.addfile(info)
    return raw.getvalue()


def profile():
    packages = ' '.join(LIVE_PACKAGES)
    return '''# Perfil próprio; requer mkimg.base.sh e mkimg.standard.sh oficiais.
profile_minialpine() {
    profile_standard
    title="MiniAlpine Nativo — candidata de teste"
    desc="Alpine x86, IceWM e Terminal nativos. Sessão live em RAM."
    profile_abbrev="minialpine"
    arch="x86"
    image_name="minialpine-nativo"
    kernel_flavors="lts"
    kernel_cmdline="console=tty0 console=ttyS0,115200"
    kernel_addons=""
    boot_addons=""
    # Primeiro alvo: BIOS legado. Não anunciar UEFI/Secure Boot.
    grub_mod=""
    modloop_sign=yes
    apks="''' + packages + '''"
    # Perfil enxuto para Atom antigo/Ethernet. Outros firmwares são opcionais.
    # Função interna não duplica a seção descoberta pelo loader oficial.
    section_kernels() {
        local _f _pkgs _id
        for _f in $kernel_flavors; do
            _pkgs="linux-$_f linux-firmware-brcm linux-firmware-rtl_nic linux-firmware-ath9k_htc wireless-regdb $modloop_addons"
            _id=$( (echo "$initfs_features::$_hostkeys"; apk fetch --root "$APKROOT" --simulate alpine-base $_pkgs | sort) | checksum)
            build_section kernel $ARCH $_f "$_id" $_pkgs
        done
    }
    hostname="minialpine-nativo"
    apkovl="${MINIALPINE_APKOVL_SCRIPT:?defina MINIALPINE_APKOVL_SCRIPT}"
}
'''


def generate(destination):
    destination = Path(destination).absolute()
    destination.mkdir(parents=True, exist_ok=False)
    data = overlay_bytes()
    (destination / 'minialpine-nativo.apkovl.tar.gz').write_bytes(data)
    (destination / 'mkimg.minialpine.sh').write_text(profile(), encoding='utf-8')
    script = destination / 'genapkovl-minialpine.sh'
    script.write_text('''#!/bin/sh
set -eu
[ "${1:-}" = minialpine-nativo ] || { echo 'Hostname inesperado' >&2; exit 1; }
[ -f "${MINIALPINE_APKOVL_ARCHIVE:?}" ] || exit 1
[ ! -e minialpine-nativo.apkovl.tar.gz ] || { echo 'Não sobrescrever apkovl existente' >&2; exit 1; }
cp "$MINIALPINE_APKOVL_ARCHIVE" minialpine-nativo.apkovl.tar.gz
''', encoding='utf-8')
    script.chmod(0o755)
    report = {'estado': 'ENTRADAS_DE_CONSTRUCAO_NAO_ISO', 'alpine_repositorio': ALPINE_BRANCH,
              'aports_commit_consultado': APORTS_COMMIT, 'arquitetura': 'x86', 'firmware_alvo': 'BIOS',
              'meta_ISO_bytes': META_BYTES, 'tamanho_ISO_real': None, 'persistencia_live': False,
              'apkovl_sha256': hashlib.sha256(data).hexdigest(), 'pacotes': list(LIVE_PACKAGES), 'firmware': list(FIRMWARE_PACKAGES)}
    (destination / 'PREPARACAO.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return report


def measure(path):
    path = Path(path)
    if path.suffix.lower() != '.iso' or not path.is_file() or path.stat().st_size < 32774:
        raise ValueError('Informe uma imagem .iso real, não um overlay ou arquivo de texto.')
    h = hashlib.sha256()
    with path.open('rb') as f:
        f.seek(32769)
        if f.read(5) != b'CD001':
            raise ValueError('Descritor ISO9660 ausente; não aprovar como ISO.')
        f.seek(0)
        while data := f.read(1024 * 1024):
            h.update(data)
    size = path.stat().st_size
    return {'arquivo': path.name, 'bytes': size, 'MB_decimal': round(size / 1_000_000, 2),
            'MiB': round(size / 1024**2, 2), 'meta_bytes': META_BYTES,
            'dentro_da_meta': size <= META_BYTES, 'sha256': h.hexdigest(),
            'limite_da_verificacao': 'Mede tamanho e reconhece ISO9660; não comprova boot, arquitetura ou hardware.'}


def verify_upstream(upstream):
    upstream = Path(upstream)
    manifest = json.loads(Path(__file__).with_name('FERRAMENTAS-OFICIAIS.json').read_text())
    if manifest['commit'] != APORTS_COMMIT:
        raise RuntimeError('Manifesto de ferramentas pertence a outro commit.')
    for name, entry in manifest['arquivos'].items():
        if Path(name).name != name:
            raise RuntimeError('Nome inválido no manifesto.')
        data = (upstream / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != entry['sha256']:
            raise RuntimeError('Ferramenta oficial modificada: ' + name)
    return True


def stage_workspace(prepared, upstream, destination):
    """Layout esperado pelo mkimage: apkovl é relativo ao cwd, não caminho absoluto."""
    prepared, upstream, destination = map(Path, (prepared, upstream, destination))
    destination.mkdir()
    scripts = destination / 'scripts'
    scripts.mkdir()
    for name in ('mkimage.sh', 'mkimage-yaml.sh', 'mkimg.base.sh', 'mkimg.standard.sh'):
        shutil.copy2(upstream / name, scripts / name)
    shutil.copy2(prepared / 'mkimg.minialpine.sh', scripts / 'mkimg.minialpine.sh')
    helper = destination / 'genapkovl-minialpine.sh'
    shutil.copy2(prepared / helper.name, helper)
    helper.chmod(0o755)
    return scripts


def limited_kernel_updater(source, destination):
    """Adapta só a seleção de firmware; não modifica assinatura/modloop/mkinitfs."""
    source, destination = Path(source), Path(destination)
    original = source.read_text()
    old = 'PACKAGES="$PACKAGES linux-$FLAVOR linux-firmware"'
    if original.count(old) != 1:
        raise RuntimeError('update-kernel mudou: revisar seleção de firmware antes de construir.')
    new = 'PACKAGES="$PACKAGES linux-$FLAVOR ' + ' '.join(FIRMWARE_PACKAGES) + '"'
    adapted = original.replace(old, new)
    destination.mkdir()
    script = destination / 'update-kernel'
    script.write_text(adapted)
    script.chmod(0o755)
    info = {'fonte_instalada_sha256': hashlib.sha256(original.encode()).hexdigest(),
            'adaptacao_sha256': hashlib.sha256(adapted.encode()).hexdigest(),
            'substituicoes': 1, 'antes': old, 'depois': new,
            'assinatura_modloop': 'Código de assinatura inalterado; modloop_sign=yes no perfil.',
            'firmware_selecionado': list(FIRMWARE_PACKAGES),
            'limite': 'Não anuncia Wi-Fi/GPU de outros fabricantes; instalar firmware específico pelo APK.'}
    (destination / 'ADAPTACAO-FIRMWARE.json').write_text(json.dumps(info, ensure_ascii=False, indent=2) + '\n')
    return script


def build(prepared, upstream, destination):
    """Executar só num construtor Alpine com ferramentas e chave já configuradas."""
    prepared, upstream, destination = (Path(p).absolute() for p in (prepared, upstream, destination))
    if not Path('/etc/alpine-release').is_file() or not shutil.which('apk'):
        raise RuntimeError('Construção requer ambiente Alpine preparado; não instalar ferramentas neste host automaticamente.')
    if shutil.disk_usage(destination.parent).free < REQUIRED_FREE:
        raise RuntimeError('Preparar pelo menos 6 GiB livres para pacotes, módulos, cache e ISO.')
    if destination.exists():
        raise FileExistsError('Destino já existe: não sobrescrever versões anteriores.')
    for name in ('mkimage.sh', 'mkimage-yaml.sh', 'mkimg.base.sh', 'mkimg.standard.sh'):
        if not (upstream / name).is_file():
            raise FileNotFoundError('Falta ferramenta oficial: ' + name)
    verify_upstream(upstream)
    for name in ('minialpine-nativo.apkovl.tar.gz', 'mkimg.minialpine.sh', 'genapkovl-minialpine.sh', 'PREPARACAO.json'):
        if not (prepared / name).is_file():
            raise FileNotFoundError('Falta preparação: ' + name)
    info = json.loads((prepared / 'PREPARACAO.json').read_text())
    if hashlib.sha256((prepared / 'minialpine-nativo.apkovl.tar.gz').read_bytes()).hexdigest() != info['apkovl_sha256']:
        raise RuntimeError('Overlay mudou desde a preparação; recusado.')
    if not os.environ.get('PACKAGER_PRIVKEY') or not Path(os.environ['PACKAGER_PRIVKEY']).is_file():
        raise RuntimeError('Falta chave de assinatura local do construtor. Não desativar verificação de pacotes.')
    for command in ('abuild-sign', 'fakeroot', 'xorrisofs', 'mksquashfs', 'update-kernel'):
        if not shutil.which(command):
            raise RuntimeError('Ferramenta ausente: ' + command)
    public_key = Path(os.environ.get('PACKAGER_PUBKEY', os.environ['PACKAGER_PRIVKEY'] + '.pub'))
    if not public_key.is_file():
        raise RuntimeError('Falta chave pública correspondente para o índice e modloop assinados.')
    scripts = stage_workspace(prepared, upstream, destination)
    updater = limited_kernel_updater(shutil.which('update-kernel'), destination / 'ferramentas-firmware')
    env = dict(os.environ,
               PATH=str(updater.parent) + os.pathsep + os.environ.get('PATH', ''),
               MINIALPINE_APKOVL_SCRIPT='genapkovl-minialpine.sh',
               MINIALPINE_APKOVL_ARCHIVE=str(prepared / 'minialpine-nativo.apkovl.tar.gz'),
               SOURCE_DATE_EPOCH='0')
    command = ['sh', str(scripts / 'mkimage.sh'), '--arch', 'x86', '--profile', 'minialpine',
               '--tag', 'v1-candidata', '--workdir', str(destination / 'trabalho'),
               '--outdir', str(destination / 'imagens'), '--checksum']
    if os.environ.get('MINIALPINE_EXTRA_REPOSITORY'):
        command += ['--repository', os.environ['MINIALPINE_EXTRA_REPOSITORY']]
    command += ['--repository', f'https://dl-cdn.alpinelinux.org/alpine/{ALPINE_BRANCH}/main',
               '--repository', f'https://dl-cdn.alpinelinux.org/alpine/{ALPINE_BRANCH}/community']
    # Nenhum valor secreto entra no log, nem se copia a chave para o artefato.
    (destination / 'COMANDO.txt').write_text(shlex.join(command) + '\n')
    with (destination / 'construcao.log').open('xb') as log:
        subprocess.run(command, env=env, cwd=destination, stdout=log, stderr=subprocess.STDOUT, check=True)
    isos = list((destination / 'imagens').glob('*.iso'))
    if len(isos) != 1:
        raise RuntimeError('Era esperada exatamente uma ISO; conferir construcao.log.')
    result = measure(isos[0])
    result['boot_testado'] = False
    (destination / 'TAMANHO-REAL.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='acao', required=True)
    p = sub.add_parser('preparar'); p.add_argument('destino', type=Path)
    p = sub.add_parser('medir'); p.add_argument('iso', type=Path)
    p = sub.add_parser('construir'); p.add_argument('preparacao', type=Path); p.add_argument('scripts_oficiais', type=Path); p.add_argument('destino', type=Path)
    args = parser.parse_args()
    try:
        if args.acao == 'preparar': result = generate(args.destino)
        elif args.acao == 'medir': result = measure(args.iso)
        else: result = build(args.preparacao, args.scripts_oficiais, args.destino)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as e:
        parser.exit(1, str(e) + '\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
