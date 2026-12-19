#!/bin/sh
# Remove do DTB (so para o emulador) os perifericos que o QEMU nao implementa
cd /build && cp bcm2710-rpi-3-b.dtb emu.dtb
off(){ fdtput -t s emu.dtb "$1" status disabled; }
off /soc/serial@7e201000/bluetooth
for n in $(fdtget -l emu.dtb /soc); do case $n in mailbox@7e00b840|mmcnr@*|thermal@*|audio|smi@*|vec@*|axiperf|sound) off "/soc/$n"; echo "off $n";; esac; done
[ "$(fdtget -l emu.dtb / | grep -c '^leds$')" = 1 ] && off /leds
fdtput -t s emu.dtb /soc/serial@7e201000 status okay
fdtput -t s emu.dtb /aliases serial0 /soc/serial@7e201000
fdtget -l emu.dtb /soc | tr '\n' ' '
