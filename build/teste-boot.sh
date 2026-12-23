#!/bin/bash
# Liga uma copia da imagem num Raspberry Pi 3B emulado (QEMU). A tela SPI nao existe no emulador:
# a imagem sai pelo framebuffer do firmware, na resolucao 480x320.
set -e
case $1 in
	ligar)
		cp --sparse=always /build/raspos.img /build/teste.img
		truncate -s 4G /build/teste.img
		mkdir -p /build/fat
		read -r B_INI B_TAM < <(sfdisk -d /build/raspos.img | sed -n 's/.*start= *\([0-9]*\), size= *\([0-9]*\).*/\1 \2/p')
		mount -o ro,loop,offset=$((B_INI * 512)),sizelimit=$((B_TAM * 512)) /build/raspos.img /build/fat
		cp /build/fat/kernel8.img /build/fat/bcm2710-rpi-3-b.dtb /build/
		umount /build/fat
		# O SSH so abre com outra senha: poe uma de teste no dietpi.txt, como faria quem prefere nao usar a tela
		mount -o loop,offset=$((B_INI * 512)),sizelimit=$((B_TAM * 512)) /build/teste.img /build/fat
		sed -i 's/^AUTO_SETUP_GLOBAL_PASSWORD=.*/AUTO_SETUP_GLOBAL_PASSWORD=senha-de-teste/' /build/fat/dietpi.txt
		umount /build/fat
		sh /w/build/dtb-emulador.sh;&
	religar)
		ID=$(sfdisk --disk-id /build/teste.img)
		qemu-system-aarch64 -M raspi3b -accel tcg,thread=multi,tb-size=1024 -m 1G -smp 4 -kernel /build/kernel8.img -dtb /build/emu.dtb \
			-drive file=/build/teste.img,format=raw,if=sd,cache=unsafe \
			-append "root=PARTUUID=${ID#0x}-02 rootfstype=ext4 rootwait net.ifnames=0 console=ttyAMA0,115200 console=ttyAMA1,115200 console=tty1 bcm2708_fb.fbwidth=480 bcm2708_fb.fbheight=320 bcm2708_fb.fbdepth=16 systemd.show_status=1 systemd.default_timeout_start_sec=1800 systemd.default_device_timeout_sec=1800 systemd.journald.forward_to_console=0" \
			-device usb-kbd -device usb-tablet -device usb-net,netdev=n -netdev user,id=n,hostfwd=tcp::2222-:22 \
			-chardev socket,id=s0,path=/build/ser,server=on,wait=off,logfile=/build/serial0.log -serial chardev:s0 -serial file:/build/serial1.log -display none \
			-monitor unix:/build/mon,server,nowait -daemonize;;
	foto) echo "screendump /build/s.ppm" | socat - unix:/build/mon > /dev/null; sleep 2; convert /build/s.ppm "/w/build/telas/$2.png";;
	mon) echo "$2" | socat - unix:/build/mon;;
esac
