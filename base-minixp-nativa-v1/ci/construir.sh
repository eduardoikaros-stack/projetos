#!/bin/sh
# Somente no container Alpine descartável do CI. Não executar no computador alvo.
set -eu
[ -f /etc/alpine-release ] || { echo 'Requer Alpine descartável.' >&2; exit 1; }
[ "$(apk --print-arch)" = x86 ] || { echo 'Requer ambiente x86 de 32 bits.' >&2; exit 1; }
[ ! -e /build/construcao ] || { echo 'Não substituir construção anterior.' >&2; exit 1; }
apk add --no-cache python3 abuild apk-tools alpine-conf fakeroot syslinux xorriso \
    squashfs-tools mtools coreutils openssl kmod mkinitfs
# Resolver todos os nomes antes de iniciar o trabalho pesado. Não instala o desktop no construtor.
apk add --simulate --no-cache $(python3 -c 'import sys; sys.path.insert(0,"/src"); import imagem; print(" ".join(imagem.LIVE_PACKAGES + imagem.FIRMWARE_PACKAGES))')
# Chave efêmera do construtor. Não sai do container nem entra nos artefatos.
umask 077
openssl genrsa -out /tmp/minixp-ci.rsa 3072
openssl rsa -in /tmp/minixp-ci.rsa -pubout -out /tmp/minixp-ci.rsa.pub
export PACKAGER_PRIVKEY=/tmp/minixp-ci.rsa
export PACKAGER_PUBKEY=/tmp/minixp-ci.rsa.pub
# Só a chave é privada; imagens e logs devem ser legíveis pelo runner hospedeiro.
umask 022
# mkimage/apk 3 usam --no-chown/usermode: devem rodar sem root.
adduser -D builder
chown builder:builder /build /tmp/minixp-ci.rsa /tmp/minixp-ci.rsa.pub
su builder -c 'python3 /src/imagem.py preparar /build/preparacao'
if su builder -c 'python3 /src/imagem.py construir /build/preparacao /src/ferramentas-oficiais /build/construcao'; then
    cat /build/construcao/TAMANHO-REAL.json
else
    [ ! -f /build/construcao/construcao.log ] || tail -200 /build/construcao/construcao.log
    exit 1
fi
