#!/bin/sh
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
for arquivo in /usr/share/xsessions/minixp.desktop /usr/local/bin/minixp-sessao /usr/local/bin/minixp-terminal /etc/icewm/menu /etc/icewm/toolbar /etc/icewm/preferences /etc/X11/xorg.conf.d/40-minixp-teclado.conf /etc/X11/xorg.conf.d/41-minixp-mouse.conf /etc/lightdm/lightdm.conf.d/50-minixp.conf /etc/init.d/minixp-pastas /usr/local/lib/minixp/servicos.py /usr/local/bin/minixp-rede /etc/init.d/minixp-rede; do
    [ ! -e "$arquivo" ] && [ ! -L "$arquivo" ] || { echo "Recusado: arquivo já existe: $arquivo" >&2; exit 1; }
done
# Não reutilizar um usuário anterior com permissões ou dados desconhecidos.
if id minixp >/dev/null 2>&1; then echo 'Recusado: usuário minixp já existe; revisar antes de instalar.' >&2; exit 1; fi
apk add xorg-server xinit xf86-input-libinput xf86-video-vesa mesa-dri-gallium icewm xterm font-dejavu setxkbmap xkeyboard-config dbus lightdm lightdm-gtk-greeter python3 eudev alpine-conf py3-pyftpdlib openssl
# Configuração oficial Alpine para descoberta de dispositivos de entrada.
setup-devd udev
adduser -D -s /bin/ash minixp
if ! grep -q '^autologin:' /etc/group; then addgroup -S autologin; fi
addgroup minixp autologin
# Apenas os arquivos novos listados acima; nenhuma configuração histórica é copiada.
cp -R "$BASE/rootfs/." /
rc-update add dbus default
rc-update add minixp-pastas default
rc-update add minixp-rede default
rc-update add lightdm default
rc-service minixp-pastas start
ln -s /var/lib/minixp/LAN /home/minixp/LAN
ln -s /var/lib/minixp/FTP /home/minixp/FTP
chown -h minixp:minixp /home/minixp/LAN /home/minixp/FTP
printf '%s\n' 'Preparação concluída. Reinicie e execute o roteiro de homologação.'
printf '%s\n' 'LAN HTTPS e FTPS configurados para o próximo boot; validar de outra máquina. Consulte minixp-rede no perfil local.'
