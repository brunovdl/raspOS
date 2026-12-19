#!/bin/bash
# Abre a interface ARM64 num Xvfb 480x320 (dentro do container, com a imagem montada em /t/m)
C(){ chroot --userspec=1000:1000 --groups=44,29 /t/m /usr/bin/env -i HOME=/home/dietpi USER=dietpi PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin DISPLAY=:5 LANG=pt_BR.UTF-8 TZ=America/Sao_Paulo GTK_USE_PORTAL=0 NO_AT_BRIDGE=1 "$@"; }
export DISPLAY=:5
case $1 in
	iniciar)
		Xvfb :5 -screen 0 480x320x16 -ac > /tmp/xvfb.log 2>&1 &
		sleep 2
		C dbus-run-session -- raspos-sessao > /tmp/sessao.log 2>&1 &
		;;
	foto) convert -version > /dev/null; import -window root "/w/build/telas/$2.png";;
	toque) xdotool mousemove "$2" "$3" click 1;;
esac
