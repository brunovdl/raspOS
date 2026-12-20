#!/bin/bash
# Gera a imagem raspOS a partir da imagem DietPi. Roda dentro do container (veja imagem.sh).
set -euo pipefail
trap 'echo "Falha na linha $LINENO: $BASH_COMMAND" >&2' ERR
ORIGEM=/w/DietPi_RPi234.img
TRAB=/build/raspos.img
SAIDA=/w/raspOS.img.xz # nome fixo: o link da ultima versao no GitHub depende dele
R=/build/root
TAMANHO=3900M
PACOTES=(
	xserver-xorg-core xserver-xorg-legacy xserver-xorg-video-fbdev xserver-xorg-input-libinput
	xinit x11-xserver-utils x11-utils xinput xauth openbox unclutter-xfixes dbus dbus-x11 dbus-daemon
	python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-wnck-3.0 libgl1-mesa-dri
	onboard dconf-gsettings-backend gsettings-desktop-schemas
	adwaita-icon-theme hicolor-icon-theme librsvg2-common fonts-cantarell fonts-dejavu-core fonts-liberation
	chromium chromium-sandbox chromium-l10n pcmanfm gvfs udisks2 polkitd lxterminal mousepad galculator lxtask gpicview mpv
	alsa-utils rfkill iw wpasupplicant
)

desmontar(){
	for m in tmp sys proc dev/pts dev boot/firmware ''; do umount -l "$R/$m" 2> /dev/null || :; done
	[[ ${LB:-} ]] && losetup -d "$LB" 2> /dev/null || :
	[[ ${LR:-} ]] && losetup -d "$LR" 2> /dev/null || :
}
trap desmontar EXIT
passo(){ echo "== $*"; }

passo 'Copiando e ampliando a imagem'
mkdir -p "$R"
cp --sparse=always "$ORIGEM" "$TRAB"
truncate -s "$TAMANHO" "$TRAB"
sfdisk -q -N2 "$TRAB" <<< ',+'
# Inicio e tamanho das particoes 1 (boot) e 2 (sistema), em setores
read -r B_INI B_TAM R_INI _ < <(sfdisk -d "$TRAB" | sed -n 's/.*start= *\([0-9]*\), size= *\([0-9]*\).*/\1 \2/p' | tr '\n' ' '; echo)
[[ $B_INI && $B_TAM && $R_INI ]]
LB=$(losetup -f --show -o $((B_INI * 512)) --sizelimit $((B_TAM * 512)) "$TRAB")
LR=$(losetup -f --show -o $((R_INI * 512)) "$TRAB")
e2fsck -fp "$LR" || (( $? <= 1 ))
resize2fs "$LR"
mount "$LR" "$R"
mount "$LB" "$R/boot/firmware"
mount --bind /dev "$R/dev"
mount -t devpts devpts "$R/dev/pts"
mount -t proc proc "$R/proc"
mount -t sysfs sys "$R/sys"
mount -t tmpfs tmpfs "$R/tmp"

passo 'Instalando pacotes'
A="sh /w/build/apt-arm64.sh $R"
mkdir -p /tmp/apt "$R/tmp/apt"
$A update
$A install -y --no-install-recommends "${PACOTES[@]}"
dpkg --root="$R" --audit

passo 'Instalando o pacote raspOS'
bash /w/build/pacote.sh "$R/tmp"
$A install -y --no-install-recommends "$R"/tmp/raspos_*_all.deb

passo 'Overlay para telas IPS (cores invertidas)'
# Igual ao piscreen do kernel, com o comando 0x21 (display inversion on) antes de ligar a tela
dtc -q -I dtb -O dts -o /build/ips.dts "$R/boot/firmware/overlays/piscreen.dtbo"
sed -i 's/0x1000011 0x1000029>/0x1000021 0x1000011 0x1000029>/' /build/ips.dts
grep -q 0x1000021 /build/ips.dts
dtc -q -I dts -O dtb -o "$R/boot/firmware/overlays/raspos35-ips.dtbo" /build/ips.dts

passo 'Configurando o sistema'
H="$R/home/dietpi/.config"
mkdir -p "$H/pcmanfm/default" "$H/libfm" "$H/lxterminal"
printf '[config]\nsingle_click=1\n[ui]\nbig_icon_size=48\nsmall_icon_size=24\n' > "$H/libfm/libfm.conf"
printf '[ui]\nalways_show_tabs=0\nside_pane_mode=hidden;places\nview_mode=icon\nshow_statusbar=0\ntoolbar=navigation;home;\n' > "$H/pcmanfm/default/pcmanfm.conf"
printf '[general]\nfontname=DejaVu Sans Mono 9\nhidemenubar=true\nhidescrollbar=true\nbgcolor=rgb(20,24,28)\nfgcolor=rgb(237,239,241)\n' > "$H/lxterminal/lxterminal.conf"
chown -R 1000:1000 "$R/home/dietpi"
# Som na saida P2: o DietPi bloqueia o modulo por padrao
sed -i 's/^blacklist snd_bcm2835/options snd_bcm2835 enable_headphones=1 enable_hdmi=0/' "$R/etc/modprobe.d/dietpi-disable_rpi_audio.conf"
# Portugues do Brasil, ja gerado para o primeiro boot ser rapido
sed -i 's/^# *\(pt_BR.UTF-8 UTF-8\)/\1/' "$R/etc/locale.gen"
grep -q '^pt_BR.UTF-8 UTF-8' "$R/etc/locale.gen" || echo 'pt_BR.UTF-8 UTF-8' >> "$R/etc/locale.gen"
chroot "$R" locale-gen
echo 'LANG=pt_BR.UTF-8' > "$R/etc/default/locale"

ajustar(){
	grep -q "^$1=" "$T" || { echo "dietpi.txt sem $1" >&2; exit 1; }
	sed -i "s|^$1=.*|$1=$2|" "$T"
}
for T in "$R/boot/dietpi.txt" "$R/boot/firmware/dietpi.txt"; do
	ajustar AUTO_SETUP_LOCALE pt_BR.UTF-8
	ajustar AUTO_SETUP_KEYBOARD_LAYOUT br
	ajustar AUTO_SETUP_TIMEZONE America/Sao_Paulo
	ajustar AUTO_SETUP_NET_WIFI_COUNTRY_CODE BR
	ajustar AUTO_SETUP_NET_HOSTNAME raspOS
	ajustar AUTO_SETUP_BOOT_WAIT_FOR_NETWORK 0
	ajustar AUTO_SETUP_SWAPFILE_LOCATION zram
	ajustar CONFIG_NTP_MODE 4
	ajustar CONFIG_SERIAL_CONSOLE_ENABLE 0
	ajustar SURVEY_OPTED_IN 0
done
# Estagio 10 = imagem pre-instalada: o DietPi pula o assistente de texto do primeiro login
F="$R/var/lib/dietpi/services/dietpi-firstboot.bash"
sed -i 's|echo 0 > /boot/dietpi/.install_stage|echo 10 > /boot/dietpi/.install_stage|' "$F"
grep -q 'echo 10 > /boot/dietpi/.install_stage' "$F"
test -L "$R/etc/systemd/system/multi-user.target.wants/raspos-gui.service"

C="$R/boot/firmware/config.txt"
sed -i 's/^dtparam=audio=off/dtparam=audio=on/' "$C"
sed -i '1s/$/ quiet loglevel=3/' "$R/boot/firmware/cmdline.txt"
export RASPOS_CMDLINE="$R/boot/firmware/cmdline.txt"
TELAS="$R/boot/firmware/raspos-telas.txt"
: > "$TELAS"
for p in dsi hdmi gpio-ips gpio; do
	RASPOS_CONFIG="$C" bash "$R/usr/local/sbin/raspos-ctl" tela "$p"
	{ echo "===== $p ====="; sed -n '/^#raspos-inicio/,/^#raspos-fim/p' "$C"; echo; } >> "$TELAS"
done
cp /w/build/LEIA-ME.txt "$R/boot/firmware/"
sed -i 's/\r*$/\r/' "$R/boot/firmware/LEIA-ME.txt" "$TELAS"

passo 'Finalizando'
$A clean
rm -rf "$R"/var/lib/apt/lists/*
df -h "$R" "$R/boot/firmware"
sync
fstrim "$R" || :
desmontar
trap - EXIT
LR=$(losetup -f --show -o $((R_INI * 512)) "$TRAB")
e2fsck -fp "$LR" || (( $? <= 1 ))
losetup -d "$LR"
if [[ ${1:-} != --sem-compactar ]]; then
	passo 'Compactando'
	xz -T0 -6 -c "$TRAB" > "$SAIDA"
	( cd /w && sha256sum "${SAIDA##*/}" > "${SAIDA##*/}.sha256" )
	ls -lh "$SAIDA"
fi
passo 'Pronto'
