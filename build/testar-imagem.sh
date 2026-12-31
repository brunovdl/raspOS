#!/bin/bash
# Liga a imagem pronta no Raspberry emulado e confere o primeiro boot. Roda no container, depois do build.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
bash build/teste-boot.sh ligar
S=(sshpass -p senha-de-teste ssh -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=20 root@127.0.0.1)
foto(){ echo 'screendump /build/teste.png -f png' | socat - unix:/build/mon > /dev/null || :; }
conferir='
[ "$(cat /boot/dietpi/.install_stage)" = 2 ] || { echo "esperando o primeiro boot"; exit 1; }
systemctl -q is-active raspos-gui || { echo "esperando a interface"; exit 1; }
[ -e /run/raspos/pronto ] || { echo "esperando a tela inicial"; exit 1; }
pgrep -f /usr/local/bin/raspos-interface > /dev/null || { echo "sem interface"; exit 1; }'
# Prazo interno menor que o timeout de 70m do imagem.sh: se o emulador nao
# responder, o teste falha a tempo de mostrar o log serial no resumo.
inicio=$SECONDS; ok=0; r=''
for ((i = 0; i < 150 && SECONDS - inicio < 3300; i++)); do
	sleep 20
	if r=$(timeout 45 "${S[@]}" "$conferir" 2>&1); then ok=1; break; fi
	(( i % 6 )) || echo "$(((SECONDS - inicio) / 60)) min: ${r:-sem resposta}"
done
sleep 30; foto
(( ok )) || { echo "A interface nao abriu em 55 minutos: $r"; tail -c 3000 /build/serial0.log | tr -d '\r'; exit 1; }
echo "Interface aberta em cerca de $(((SECONDS - inicio) / 60)) min (emulador)"
# shellcheck disable=SC2016
"${S[@]}" 'set -e
dpkg -V raspos
n=$(dpkg-query -W -f "\${Version}" raspos); echo "raspOS $n"
t=$(runuser -u dietpi -- /boot/dietpi/dietpi-software list --machine-readable | wc -l); echo "catalogo: $t apps"; [ "$t" -gt 150 ]
runuser -u dietpi -- sudo -n /usr/local/sbin/raspos-ctl tela | grep -qx "gpio 90"
locale | grep -q LANG=pt_BR.UTF-8
[ ! -e /etc/raspos-ssh-aguarda ] && [ "$(/usr/local/sbin/raspos-ctl senha-inicial)" = nao ]
[ "$(hostname)" = raspOS ]; df -h / | tail -1; systemctl --failed --no-legend || :'
echo quit | socat - unix:/build/mon > /dev/null || :
