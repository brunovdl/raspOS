#!/bin/sh
# apt nativo (amd64) operando no rootfs ARM64: o apt sob QEMU trava no calculo de dependencias.
# uso: apt-arm64.sh <rootfs> <argumentos do apt-get...>
R=$1; shift
export DEBIAN_FRONTEND=noninteractive DEBCONF_NONINTERACTIVE_SEEN=true LC_ALL=C
exec apt-get -o Dir="$R" -o Dir::State::status="$R/var/lib/dpkg/status" \
  -o APT::Architecture=arm64 -o APT::Architectures::=arm64 \
  -o APT::Sandbox::User=root -o DPkg::Options::="--root=$R" \
  -o DPkg::Options::="--path-include=/usr/share/locale/pt_BR/*" -o DPkg::Options::="--path-include=/usr/share/man/*" \
  -o DPkg::Options::=--force-confdef -o DPkg::Options::=--force-confold "$@"
