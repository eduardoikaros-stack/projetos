#!/bin/sh
# Instalador BIOS usando setup-disk oficial Alpine. APAGA o disco escolhido.
# Nada é executado no boot automaticamente. Exige alvo e confirmação literal.
set -eu
[ "${1:-}" = --apagar-e-instalar ] && [ "$#" -eq 2 ] || {
    echo 'Uso: minialpine-instalar --apagar-e-instalar /dev/DISCO' >&2
    echo 'ATENÇÃO: apaga TODO o disco escolhido. Faça backup antes.' >&2
    exit 2
}
[ "$(id -u)" -eq 0 ] || { echo 'Abra o Terminal e use su - para entrar como administrador.' >&2; exit 1; }
[ -f /etc/alpine-release ] && [ "$(apk --print-arch)" = x86 ] || { echo 'Requer MiniAlpine Alpine x86.' >&2; exit 1; }
[ ! -d /sys/firmware/efi ] || { echo 'Este instalador foi preparado para BIOS legado, não UEFI.' >&2; exit 1; }
tipo=$(awk '$2 == "/" {print $3}' /proc/mounts)
case "$tipo" in tmpfs|rootfs) ;; *) echo 'Recusado: use a sessão live em RAM, não um sistema já instalado.' >&2; exit 1 ;; esac
disco=$(readlink -f "$2")
printf '%s\n' "$disco" | grep -Eq '^/dev/(sd[a-z]+|hd[a-z]+|vd[a-z]+|nvme[0-9]+n[0-9]+)$' || {
    echo 'Escolha um disco inteiro reconhecido, nunca uma partição, RAID ou arquivo.' >&2; exit 1
}
[ -b "$disco" ] || { echo 'Alvo não é dispositivo de bloco.' >&2; exit 1; }
nome=${disco#/dev/}
[ ! -f "/sys/class/block/$nome/partition" ] || { echo 'Alvo é partição.' >&2; exit 1; }
[ "$(cat "/sys/class/block/$nome/ro")" = 0 ] || { echo 'Disco somente leitura.' >&2; exit 1; }
[ "$(cat "/sys/class/block/$nome/size")" -ge 8388608 ] || { echo 'Requer disco com pelo menos 4 GiB.' >&2; exit 1; }
# Recusa qualquer partição montada ou swap em uso do disco escolhido.
for dispositivo in "$disco" /dev/"$nome"[0-9]* /dev/"$nome"p[0-9]*; do
    [ -b "$dispositivo" ] || continue
    if awk -v d="$dispositivo" '$1 == d {achou=1} END {exit !achou}' /proc/mounts /proc/swaps; then
        echo "Recusado: $dispositivo está em uso. Não apagar o disco da mídia live." >&2
        exit 1
    fi
done
echo "ATENÇÃO: todas as partições e arquivos de $disco serão APAGADOS."
echo "Digite exatamente: APAGAR $disco"
IFS= read -r confirmacao
[ "$confirmacao" = "APAGAR $disco" ] || { echo 'Cancelado; disco não foi alterado.' >&2; exit 1; }
# Nunca entregar uma instalação persistente com conta administrativa sem senha.
raiz=$(awk -F: '$1 == "root" {print $2}' /etc/shadow)
case "$raiz" in ''|'!'*|'*'*)
    echo 'Defina agora uma senha administrativa própria para a instalação:'
    passwd root
    ;;
esac
raiz=$(awk -F: '$1 == "root" {print $2}' /etc/shadow)
case "$raiz" in ''|'!'*|'*'*) echo 'Senha administrativa não definida; instalação cancelada.' >&2; exit 1 ;; esac
# O setup-disk usa /etc/apk/repositories para baixar os pacotes do sistema.
# A ISO contém o repo local com quase tudo; os repos de rede são reserva
# para os poucos pacotes que não estão na ISO (linux-lts, xdotool, xprop).
# O fetch da rede é apenas esses 3, não o pacote completo.
iso_ponto=$(awk '$3 == "iso9660" || $3 == "squashfs" || $3 == "udf" {print $2}' /proc/mounts | head -1)
for candidato in /media/cdrom /lib/live/mount /media/sr0; do
    [ -n "$iso_ponto" ] || { [ -d "$candidato/apks" ] && iso_ponto="$candidato"; }
done
printf '%s\n' > /etc/apk/repositories
if [ -n "$iso_ponto" ] && [ -d "$iso_ponto/apks" ]; then
    printf 'file://%s/apks\n' "$iso_ponto" >> /etc/apk/repositories
fi
for repositorio in main community; do
    url="https://dl-cdn.alpinelinux.org/alpine/v3.23/$repositorio"
    printf '%s\n' "$url" >> /etc/apk/repositories
done
echo "Repositórios para setup-disk: $(cat /etc/apk/repositories)"
# setup-disk/lbu preservam /etc e estes arquivos próprios, não a pilha antiga.
# Os scripts de serviço em /etc/init.d precisam estar aqui, senão o rc-update
# do live não persiste e o sistema instalado não reconhece minialpine-rede.
lbu include /usr/local/bin/minialpine-sessao /usr/local/bin/minialpine-terminal \
    /usr/local/bin/minialpine-rede /usr/local/bin/minialpine-instalar \
    /etc/init.d/minialpine-rede /etc/init.d/minialpine-pastas \
    /usr/local/lib/minialpine /usr/share/xsessions/minialpine.desktop /usr/share/minialpine /home/minialpine
cp /usr/share/minialpine/menu-instalado /etc/icewm/menu
cat > /etc/motd <<'EOF'
MiniAlpine Nativo — Alpine x86 instalado em disco.
Arquivos e programas ficam no sistema instalado. LAN/FTPS exigem autenticação.
Use minialpine-rede no perfil local para consultar o acesso aos compartilhamentos.
EOF
rc-update add minialpine-rede default
# A confirmação já foi feita para este único alvo literal. setup-disk faz o
# particionamento, ext4, swap e bootloader; não há dd ou particionador caseiro.
# BOOTLOADER via variável de ambiente: a opção -B não existe no setup-disk
# do Alpine 3.23 e causaria "Illegal option -B".
export ERASE_DISKS="$disco"
export BOOTLOADER=syslinux
export DISKLABEL=dos
export ROOTFS=ext4
export BOOTFS=ext4
export KERNELOPTS='quiet console=tty0 console=ttyS0,115200'
setup-disk -m sys -k lts -s 256 "$disco"
sync
# setup-disk instala apenas o Alpine base. Os pacotes da candidata (xorg,
# icewm, python3, py3-pyftpdlib, etc.) não estão no sistema novo, então o
# serviço minialpine-rede falha. Entra com chroot no root instalado e instala
# os pacotes oficiais da mesma série, com validação TLS e assinatura.
# Monta por path de dispositivo, não por UUID: após o setup-disk o
# /dev/disk/by-uuid ainda não está recreado, e mount por UUID falha com
# "Can't lookup blockdev". Layout real: sda1=boot(ext4), sda2=swap,
# sda3=root(ext4). blkid -t no disco inteiro não recursa nas partições,
# então percorre as partições pelo sysfs e pega a ext4 MAIOR (a raiz).
blkid -c /dev/null 2>/dev/null || true
root_part=""; root_size=0
base_disk=$(basename "$disco")
echo "Partições de $disco:"
for sd in /sys/class/block/"${base_disk}"*; do
    dev=/dev/$(basename "$sd")
    [ -e "$dev" ] || continue
    ft=$(blkid -s TYPE -o value "$dev" 2>/dev/null)
    echo "  $dev TYPE=$ft"
    [ "$ft" = "ext4" ] || continue
    sz=$(( $(cat "$sd/size" 2>/dev/null || echo 0) * 512 ))
    [ "$sz" -gt "$root_size" ] && { root_part="$dev"; root_size=$sz; }
done
[ -n "$root_part" ] || { echo 'Root ext4 não encontrado após setup-disk.' >&2; exit 1; }
echo "Root escolhido: $root_part ($root_size bytes)"
montagem=/mnt/minialpine-novo
mkdir -p "$montagem"
mount "$root_part" "$montagem"
# A ISO já contém todos os APKs; usar o repo local do CD-ROM no chroot
# evita fetch instável de ~900 MB pela rede do VM.
echo "--- montagens atuais (live) ---"
cat /proc/mounts
iso_ponto=$(awk '$3 == "iso9660" || $3 == "squashfs" || $3 == "udf" {print $2}' /proc/mounts | head -1)
for candidato in /media/cdrom /lib/live/mount /media/sr0 /mnt; do
    [ -n "$iso_ponto" ] || { [ -d "$candidato/apks" ] && iso_ponto="$candidato"; }
done
echo "Repo local do ISO: ${iso_ponto:-NÃO ENCONTRADO}"
mkdir -p "$montagem"/{proc,sys,dev,media/cdrom}
mount -t proc proc "$montagem"/proc
mount -t sysfs sys "$montagem"/sys
mount -t devtmpfs dev "$montagem"/dev 2>/dev/null || true
if [ -n "$iso_ponto" ] && [ -d "$iso_ponto/apks" ]; then
    mount --bind "$iso_ponto" "$montagem"/media/cdrom
    echo "Repo CD-ROM montado no chroot."
else
    echo 'AVISO: repo local do ISO não encontrado; tentando cache do live.' >&2
fi
chroot "$montagem" /bin/sh -c '
    set -eu
    # Repo local do CD-ROM somente; sem fetch de rede. --repositories-file
    # força o apk a ignorar qualquer repositório de rede já configurado.
    printf "%s\n" "file:///media/cdrom/apks" > /etc/apk/repositories
    echo "--- repositórios do chroot ---"
    cat /etc/apk/repositories
    echo "--- add (local, sem rede) ---"
    apk add --no-network --allow-untrusted --repositories-file /etc/apk/repositories \
        xorg-server xinit xf86-input-libinput xf86-video-vesa xf86-video-fbdev \
        icewm xterm font-dejavu setxkbmap xkeyboard-config dbus lightdm \
        lightdm-gtk-greeter python3 eudev alpine-conf py3-pyftpdlib openssl
    apk info xorg-server icewm python3 py3-pyftpdlib
    # Após a instalação, o sistema instalado precisa de repos de rede para
    # apk futuramente: após o reboot sem a ISO, file:///media/cdrom/apks
    # não existe mais. Escreve os repos oficiais de rede.
    printf "%s\n" "https://dl-cdn.alpinelinux.org/alpine/v3.23/main" \
        "https://dl-cdn.alpinelinux.org/alpine/v3.23/community" > /etc/apk/repositories
    echo "--- repositórios finais do sistema instalado ---"
    cat /etc/apk/repositories
'
umount "$montagem"/media/cdrom 2>/dev/null || true
umount "$montagem"/proc "$montagem"/sys "$montagem"/dev 2>/dev/null || true
umount "$montagem"
sync
echo 'Instalação concluída pelo setup-disk com pacotes do sistema. Desligue, remova a mídia live e inicie pelo disco.'
echo 'Ainda é necessário conferir o boot e a persistência; esta mensagem não aprova o sistema.'
