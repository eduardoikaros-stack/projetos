#!/bin/sh
# Somente no container Alpine descartável do CI. Não executar no computador alvo.
set -eu
[ -f /etc/alpine-release ] || { echo 'Requer Alpine descartável.' >&2; exit 1; }
[ "$(apk --print-arch)" = x86 ] || { echo 'Requer ambiente x86 de 32 bits.' >&2; exit 1; }
[ ! -e /build/construcao ] || { echo 'Não substituir construção anterior.' >&2; exit 1; }
apk add --no-cache python3 alpine-sdk abuild apk-tools alpine-conf fakeroot syslinux xorriso \
    squashfs-tools mtools coreutils openssl kmod mkinitfs
# Chave efêmera do construtor. Não sai do container nem entra nos artefatos.
umask 077
openssl genrsa -out /tmp/minialpine-ci.rsa 3072
openssl rsa -in /tmp/minialpine-ci.rsa -pubout -out /tmp/minialpine-ci.rsa.pub
export PACKAGER_PRIVKEY=/tmp/minialpine-ci.rsa
export PACKAGER_PUBKEY=/tmp/minialpine-ci.rsa.pub
# Só a chave é privada; imagens e logs devem ser legíveis pelo runner hospedeiro.
umask 022
# mkimage/apk 3 usam --no-chown/usermode: devem rodar sem root.
adduser -D builder
chown builder:builder /build /tmp/minialpine-ci.rsa /tmp/minialpine-ci.rsa.pub
addgroup builder abuild
chmod 0644 /tmp/minialpine-ci.rsa.pub
cp /tmp/minialpine-ci.rsa.pub /etc/apk/keys/
python3 /src/ci/preparar_xorg_2d.py /build/fontes/xorg-server
cp /build/fontes/xorg-server/XORG-2D.json /build/XORG-2D.json
chown -R builder:builder /build/fontes
# APKBUILD é a cópia oficial verificada, com alteração limitada e registrada.
# Dependências de compilação ficam apenas no construtor descartável.
apk add --no-cache $(cd /build/fontes/xorg-server; . ./APKBUILD; printf '%s\n' $depends $makedepends | grep -v '^xorg-server-common$')
export PACKAGER='MiniAlpine Nativo CI'
export JOBS=2
if su builder -c 'cd /build/fontes/xorg-server && abuild -P /build/repo' > /build/XORG-COMPILACAO.log 2>&1; then
    index=$(find /build/repo -name APKINDEX.tar.gz -print -quit)
    [ -n "$index" ] || { echo 'Índice do Xorg recompilado ausente.' >&2; exit 1; }
    export MINIALPINE_EXTRA_REPOSITORY="${index%/x86/APKINDEX.tar.gz}"
else
    tail -120 /build/XORG-COMPILACAO.log
    exit 1
fi
# Agora o solver deve preferir o Xorg 2D recompilado, sem LLVM em runtime.
apk add --simulate --no-cache --repository "$MINIALPINE_EXTRA_REPOSITORY" $(python3 -c 'import sys; sys.path.insert(0,"/src"); import imagem; print(" ".join(imagem.LIVE_PACKAGES + imagem.FIRMWARE_PACKAGES))')
su builder -c 'python3 /src/imagem.py preparar /build/preparacao'
if su builder -c 'python3 /src/imagem.py construir /build/preparacao /src/ferramentas-oficiais /build/construcao'; then
    cat /build/construcao/TAMANHO-REAL.json
else
    [ ! -f /build/construcao/construcao.log ] || tail -200 /build/construcao/construcao.log
    exit 1
fi
