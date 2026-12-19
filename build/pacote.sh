#!/bin/bash
# Monta o pacote raspos_<versao>_all.deb a partir de overlay/. Uso: build/pacote.sh [pasta de saida]
set -euo pipefail
cd "$(dirname "$0")/.."
SAIDA=$(realpath "${1:-.}")
V=$(tr -d '\r\n ' < VERSAO)
[[ $V =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "VERSAO invalida: $V" >&2; exit 1; }
T=$(mktemp -d)
chmod 755 "$T"
cp -r overlay/. "$T/"
mkdir -p "$T/DEBIAN" "$T/usr/local/share/raspos"
# So nos arquivos de texto: as imagens da abertura sao binarias
grep -rlIZ '' "$T" | xargs -0 sed -i 's/\r$//'
echo "$V" > "$T/usr/local/share/raspos/versao"
DEPS=$(tr -d '\r' < build/dependencias.txt | paste -sd, | sed 's/,/, /g')
cat > "$T/DEBIAN/control" <<_EOF_
Package: raspos
Version: $V
Architecture: all
Maintainer: raspOS <raspos@users.noreply.github.com>
Section: x11
Priority: optional
Depends: $DEPS
Homepage: https://github.com/brunovdl/raspOS
Description: Interface de toque do raspOS para DietPi em telas pequenas
_EOF_
tr -d '\r' < build/pacote/postinst > "$T/DEBIAN/postinst"
find "$T" -type d -exec chmod 755 {} +
find "$T" -type f -exec chmod 644 {} +
chmod 755 "$T/DEBIAN/postinst" "$T"/usr/local/bin/* "$T"/usr/local/sbin/*
dpkg-deb --root-owner-group --build "$T" "$SAIDA/raspos_${V}_all.deb"
