#!/bin/bash
# Testes no Raspberry real. Uso: pi.sh cmd '<comando>' | copiar <arquivo> <destino> | espera
P=${RASPOS_PI:?defina RASPOS_PI com o IP do aparelho}
S="ssh -i $HOME/.ssh/raspos -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=8 root@$P"
case $1 in
	cmd) $S "$2";;
	copiar) $S "cat > '$3'" < "$2";;
	espera) for _ in $(seq 60); do $S true 2> /dev/null && exit 0; sleep 3; done; exit 1;;
esac
