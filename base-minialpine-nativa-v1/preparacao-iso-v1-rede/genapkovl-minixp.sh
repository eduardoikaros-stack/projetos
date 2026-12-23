#!/bin/sh
set -eu
[ "${1:-}" = minixp-nativo ] || { echo 'Hostname inesperado' >&2; exit 1; }
[ -f "${MINIXP_APKOVL_ARCHIVE:?}" ] || exit 1
[ ! -e minixp-nativo.apkovl.tar.gz ] || { echo 'Não sobrescrever apkovl existente' >&2; exit 1; }
cp "$MINIXP_APKOVL_ARCHIVE" minixp-nativo.apkovl.tar.gz
