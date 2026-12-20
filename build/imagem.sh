#!/bin/bash
# Baixa o DietPi oficial, gera raspOS.img.xz e testa no emulador. Precisa de Docker.
# No GitHub roda em maquina ARM64, sem emular a instalacao dos pacotes. Uso: build/imagem.sh
set -euo pipefail
cd "$(dirname "$0")/.."
N=DietPi_RPi234-ARMv8-Trixie.img
U=https://dietpi.com/downloads/images
if [[ ! -f DietPi_RPi234.img ]]; then
	echo '== Baixando o DietPi'
	curl -fsSL --retry 5 -o "$N.xz" "$U/$N.xz"
	curl -fsSL --retry 5 "$U/$N.xz.sha256" | awk '{print $1 "  '"$N"'.xz"}' | sha256sum -c
	xz -dc "$N.xz" > DietPi_RPi234.img
	rm "$N.xz"
fi
mkdir -p "${TRABALHO:=$PWD/build/trabalho}"
docker run --rm --privileged -v /dev:/dev -v "$TRABALHO:/build" -v "$PWD:/w" debian:trixie-slim bash -ec '
	apt-get update -qq
	DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends device-tree-compiler e2fsprogs dosfstools fdisk \
		xz-utils ca-certificates mount qemu-system-arm socat sshpass openssh-client > /dev/null
	bash /w/build/build.sh
	timeout 70m bash /w/build/testar-imagem.sh
	chmod a+r /build/teste.png'
