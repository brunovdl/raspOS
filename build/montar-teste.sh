#!/bin/sh
# Monta em /t/m uma copia descartavel da imagem, para testes com chroot. Uso: montar-teste.sh <nome>
D=/build/$1
mkdir -p /t/lo /t/m "$D/u" "$D/w" /tmp/.X11-unix
mount -o ro,noload,loop,offset=$((264192 * 512)) /build/raspos.img /t/lo
mount -t overlay overlay -o "lowerdir=/t/lo,upperdir=$D/u,workdir=$D/w" /t/m
mount -t proc proc /t/m/proc
mount -t sysfs sys /t/m/sys
mount --bind /dev /t/m/dev
mount -t devpts devpts /t/m/dev/pts
mount -t tmpfs tmpfs /t/m/tmp
mkdir -p /t/m/tmp/.X11-unix
mount --bind /tmp/.X11-unix /t/m/tmp/.X11-unix
