#!/bin/bash
# Envia comandos ao console serial do emulador: serial.sh <segundos> "cmd" ...
t=$1; shift
n=$(stat -c %s /build/serial0.log)
{ for c in "$@"; do printf '%s\n' "$c"; sleep 4; done; sleep "$t"; } | socat - unix:/build/ser > /dev/null
tail -c +$((n + 1)) /build/serial0.log
