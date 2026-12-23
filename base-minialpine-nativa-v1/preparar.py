#!/usr/bin/env python3
"""Gera uma camada nova para Alpine instalado. Não constrói ISO nem instala no host."""
from pathlib import Path
import argparse
import json
import os
import shlex

PACKAGES = (
    'xorg-server', 'xinit', 'xf86-input-libinput', 'xf86-video-vesa',
    'xf86-video-fbdev', 'icewm', 'xterm', 'font-dejavu', 'setxkbmap',
    'xkeyboard-config', 'dbus', 'lightdm', 'lightdm-gtk-greeter', 'python3',
    'eudev', 'alpine-conf', 'py3-pyftpdlib', 'py3-openssl', 'openssl',
    # O setup-disk com bootloader syslinux precisa desses no repo local
    # da ISO, senão falha com "unable to select packages".
    'syslinux', 'util-linux',
    # linux-lts, xdotool e xprop NÃO vão na ISO: adicionar o kernel à
    # lista de APKs atrapalha o boot do live. O instalador deixa os
    # repos de rede como reserva para o setup-disk pegar esses três.
)
FILES = {
    'usr/share/xsessions/minialpine.desktop': '''[Desktop Entry]
Name=MiniAlpine Nativo
Comment=Sessão Linux nativa, sem desktop HTML
Exec=/usr/local/bin/minialpine-sessao
Type=Application
DesktopNames=IceWM
''',
    'usr/local/bin/minialpine-sessao': '''#!/bin/sh
set -eu
[ "$(id -u)" -ne 0 ] || { echo 'A sessão não pode rodar como root.' >&2; exit 1; }
export LANG=pt_BR.UTF-8
export LC_CTYPE=pt_BR.UTF-8
# Configuração do teclado também existe no Xorg; falha não fica silenciosa.
setxkbmap -model abnt2 -layout br || echo 'Não foi possível aplicar ABNT2.' >&2
exec dbus-run-session -- icewm-session
''',
    'usr/local/bin/minialpine-terminal': '''#!/bin/sh
set -eu
case "${1:-}" in
  '') titulo='Terminal' ;;
  lan) cd /var/lib/minialpine/LAN; titulo='Terminal — LAN' ;;
  ftp) cd /var/lib/minialpine/FTP; titulo='Terminal — FTP' ;;
  *) echo 'Uso: minialpine-terminal [lan|ftp]' >&2; exit 2 ;;
esac
exec xterm -T "$titulo" -e /bin/ash -l
''',
    'etc/icewm/menu': '''prog "Terminal" xterm /usr/local/bin/minialpine-terminal
separator
prog "LAN — arquivos HTTPS, somente leitura" folder /usr/local/bin/minialpine-terminal lan
prog "FTP — arquivos FTPS, com senha e TLS" folder /usr/local/bin/minialpine-terminal ftp
prog "Acesso LAN/FTP" xterm xterm -T "Acesso LAN/FTP" -hold -e /usr/local/bin/minialpine-rede
''',
    'etc/icewm/toolbar': '''prog "Terminal" xterm /usr/local/bin/minialpine-terminal
''',
    'etc/icewm/preferences': '''TaskBarShowStartMenu=1
TaskBarShowClock=1
TimeFormat="%H:%M"
''',
    'etc/X11/xorg.conf.d/40-minialpine-teclado.conf': '''Section "InputClass"
    Identifier "MiniAlpine teclado brasileiro"
    MatchIsKeyboard "on"
    Option "XkbLayout" "br"
    Option "XkbModel" "abnt2"
EndSection
''',
    'etc/X11/xorg.conf.d/41-minialpine-mouse.conf': '''Section "InputClass"
    Identifier "MiniAlpine mouse libinput"
    MatchIsPointer "on"
    MatchDevicePath "/dev/input/event*"
    Driver "libinput"
EndSection
''',
    'etc/X11/xorg.conf.d/42-minialpine-intel-2d.conf': '''Section "OutputClass"
    Identifier "MiniAlpine Intel antigo sem pilha 3D pesada"
    MatchDriver "i915"
    Driver "modesetting"
    Option "AccelMethod" "none"
EndSection
''',
    'etc/lightdm/lightdm.conf.d/50-minialpine.conf': '''[Seat:*]
user-session=minialpine
autologin-user=minialpine
autologin-user-timeout=0
greeter-session=lightdm-gtk-greeter
allow-guest=false
xserver-allow-tcp=false
''',
    'etc/init.d/minialpine-pastas': '''#!/sbin/openrc-run
description="Armazenamento persistente para os serviços LAN/FTPS"
depend() {
    need localmount
    before lightdm minialpine-rede
}
start() {
    ebegin "Preparando pastas LAN e FTP"
    checkpath --directory --mode 0750 --owner minialpine:minialpine /var/lib/minialpine || return 1
    checkpath --directory --mode 0750 --owner minialpine:minialpine /var/lib/minialpine/LAN || return 1
    checkpath --directory --mode 0750 --owner minialpine:minialpine /var/lib/minialpine/FTP || return 1
    for pasta in LAN FTP; do
        atalho="/home/minialpine/$pasta"
        if [ ! -e "$atalho" ] && [ ! -L "$atalho" ]; then
            ln -s "/var/lib/minialpine/$pasta" "$atalho" || return 1
            chown -h minialpine:minialpine "$atalho" || return 1
        fi
    done
    eend 0
}
''',
}
# A implementação fonte também é copiada no overlay; não depende de arquivos de fora da entrega.
FILES['usr/local/bin/minialpine-instalar'] = Path(__file__).with_name('instalar-disco.sh').read_text(encoding='utf-8')
FILES['usr/local/lib/minialpine/servicos.py'] = Path(__file__).with_name('servicos.py').read_text(encoding='utf-8')
FILES['usr/local/bin/minialpine-rede'] = '''#!/bin/sh
set -eu
exec python3 /usr/local/lib/minialpine/servicos.py acesso
'''
FILES['etc/init.d/minialpine-rede'] = '''#!/sbin/openrc-run
description="LAN HTTPS somente leitura e FTPS autenticado; não é MCP"
supervisor=supervise-daemon
command=/usr/bin/python3
command_args="/usr/local/lib/minialpine/servicos.py executar"
command_user="minialpine:minialpine"
directory=/var/lib/minialpine
respawn_delay=5
respawn_max=0
output_log=/var/lib/minialpine/executar.out
error_log=/var/lib/minialpine/executar.err
depend() {
    need localmount minialpine-pastas
    use net
    after firewall
}
start_pre() {
    # Impede gerar identidade descartável numa sessão RAM-only por engano.
    tipo=$(awk '$2 == "/" {print $3}' /proc/mounts)
    case "$tipo" in ext2|ext3|ext4|xfs|btrfs|f2fs) ;; *)
        eerror "Serviços exigem instalação persistente; live RAM-only não é aceito."
        return 1 ;;
    esac
    for alvo in /var/lib/minialpine /var/lib/minialpine/LAN /var/lib/minialpine/FTP /var/lib/minialpine/.servicos; do
        montagem=$(awk -v alvo="$alvo" '
            ($2 == "/" || alvo == $2 || index(alvo, $2 "/") == 1) && length($2) > melhor {
                melhor=length($2); tipo=$3; opcoes=$4
            }
            END { print tipo ":" opcoes }
        ' /proc/mounts)
        case "$montagem" in ext2:*|ext3:*|ext4:*|xfs:*|btrfs:*|f2fs:*) ;; *)
            eerror "Armazenamento não persistente em $alvo."
            return 1 ;;
        esac
        case ",${montagem#*:}," in *,rw,*) ;; *) eerror "Sem escrita em $alvo"; return 1 ;; esac
    done
}
'''
EXECUTABLES = {'usr/local/bin/minialpine-sessao', 'usr/local/bin/minialpine-terminal', 'etc/init.d/minialpine-pastas',
               'usr/local/bin/minialpine-rede', 'etc/init.d/minialpine-rede', 'usr/local/bin/minialpine-instalar'}


def plan():
    return {
        'nome': 'MiniAlpine Nativo — preparação V1',
        'base': 'Alpine Linux instalado em disco gravável e persistente',
        'arquitetura_alvo': 'x86 (32 bits)',
        'desktop': 'IceWM nativo sobre Xorg',
        'terminal': 'Terminal (XTerm executando /bin/ash real)',
        'pacotes': list(PACKAGES),
        'pastas': ['/var/lib/minialpine/LAN', '/var/lib/minialpine/FTP'],
        'compartilhamentos_de_rede': 'Implementação HTTPS/FTPS autenticada; sockets testados no host; boot/integração Alpine PENDENTES',
        'boot_iso': 'NÃO CONSTRUÍDO',
        'hardware_mouse_teclado_video': 'CONFIGURADO EM CÓDIGO, AINDA NÃO VALIDADO NO GUEST',
        'persistencia_apos_reboot': 'NÃO TESTADA; instalador recusa raiz temporária',
    }


def installer():
    paths = ' '.join(shlex.quote('/' + p) for p in FILES)
    packages = ' '.join(shlex.quote(p) for p in PACKAGES)
    return '''#!/bin/sh
# Executar SOMENTE no novo Alpine instalado e descartável para homologação.
# Não formata discos nem migra a V6. Configura LAN HTTPS e FTP com TLS obrigatório.
set -eu
[ "${1:-}" = '--confirmar-instalar' ] || { echo 'Leia LEIA-ME.md. Use --confirmar-instalar somente no Alpine alvo.' >&2; exit 2; }
[ "$(id -u)" -eq 0 ] || { echo 'Precisa de administrador no Alpine alvo.' >&2; exit 1; }
[ -f /etc/alpine-release ] || { echo 'Recusado: este host não é Alpine.' >&2; exit 1; }
[ "$(apk --print-arch)" = x86 ] || { echo 'Esta candidata foi preparada para Alpine x86 de 32 bits.' >&2; exit 1; }
fs=$(awk '$2 == "/" {print $3}' /proc/mounts)
case "$fs" in ext2|ext3|ext4|xfs|btrfs|f2fs) ;; *) echo 'Recusado: raiz temporária ou persistência não reconhecida.' >&2; exit 1 ;; esac
# Também recusar /var separado temporário e montagens somente leitura.
for alvo in /etc /usr /var/lib; do
    montagem=$(awk -v alvo="$alvo" '
        ($2 == "/" || alvo == $2 || index(alvo, $2 "/") == 1) && length($2) > melhor {
            melhor=length($2); tipo=$3; opcoes=$4
        }
        END { print tipo ":" opcoes }
    ' /proc/mounts)
    case "$montagem" in ext2:*|ext3:*|ext4:*|xfs:*|btrfs:*|f2fs:*) ;; *) echo "Persistência não reconhecida em $alvo" >&2; exit 1 ;; esac
    case ",${montagem#*:}," in *,rw,*) ;; *) echo "Montagem não gravável em $alvo" >&2; exit 1 ;; esac
    livre=$(df -Pk "$alvo" | awk 'END {print $4}')
    [ "$livre" -ge 1048576 ] || { echo "É necessário pelo menos 1 GiB livre em $alvo" >&2; exit 1; }
done
BASE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
[ -d "$BASE/rootfs" ] || { echo 'Camada rootfs não encontrada.' >&2; exit 1; }
for arquivo in ''' + paths + '''; do
    [ ! -e "$arquivo" ] && [ ! -L "$arquivo" ] || { echo "Recusado: arquivo já existe: $arquivo" >&2; exit 1; }
done
# Não reutilizar um usuário anterior com permissões ou dados desconhecidos.
if id minialpine >/dev/null 2>&1; then echo 'Recusado: usuário minialpine já existe; revisar antes de instalar.' >&2; exit 1; fi
apk add ''' + packages + '''
# Configuração oficial Alpine para descoberta de dispositivos de entrada.
setup-devd udev
adduser -D -s /bin/ash minialpine
if ! grep -q '^autologin:' /etc/group; then addgroup -S autologin; fi
addgroup minialpine autologin
# Apenas os arquivos novos listados acima; nenhuma configuração histórica é copiada.
cp -R "$BASE/rootfs/." /
rc-update add dbus default
rc-update add minialpine-pastas default
rc-update add minialpine-rede default
rc-update add lightdm default
rc-service minialpine-pastas start
printf '%s\\n' 'Preparação concluída. Reinicie e execute o roteiro de homologação.'
printf '%s\\n' 'LAN HTTPS e FTPS configurados para o próximo boot; validar de outra máquina. Consulte minialpine-rede no perfil local.'
'''


def generate(destination):
    destination = Path(destination)
    instructions = Path(__file__).with_name('LEIA-ME.md').read_text(encoding='utf-8')
    # Diretório novo: não sobrescrever nem mesclar com árvores anteriores.
    destination.mkdir(parents=True, exist_ok=False)
    (destination / 'LEIA-ME.md').write_text(instructions, encoding='utf-8')
    for name, text in FILES.items():
        target = destination / 'rootfs' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')
        target.chmod(0o755 if name in EXECUTABLES else 0o644)
    target = destination / 'instalar-no-alpine.sh'
    target.write_text(installer(), encoding='utf-8')
    target.chmod(0o755)
    (destination / 'PLANO.json').write_text(json.dumps(plan(), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gerar', type=Path, help='Diretório NOVO para arquivos; sem isso só mostra o plano.')
    args = parser.parse_args()
    if args.gerar:
        print('Preparação gerada em: ' + str(generate(args.gerar)))
    else:
        print(json.dumps(plan(), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
