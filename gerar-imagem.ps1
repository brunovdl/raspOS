# Gera a imagem raspOS neste PC (so para desenvolvimento: o GitHub ja publica a imagem pronta).
# Requer Docker Desktop aberto. Uso: .\gerar-imagem.ps1
$ErrorActionPreference = 'Stop'
if (-not (Test-Path "$PSScriptRoot\DietPi_RPi234.img")) { throw 'Coloque a imagem DietPi_RPi234.img nesta pasta.' }
docker volume create raspos-build | Out-Null
docker run --rm --privileged -v raspos-build:/build -v "${PSScriptRoot}:/w" debian:trixie-slim bash -c @'
set -e
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends device-tree-compiler e2fsprogs dosfstools fdisk qemu-user-static xz-utils ca-certificates mount > /dev/null
mountpoint -q /proc/sys/fs/binfmt_misc || mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc
bash /w/build/build.sh
'@.Replace("`r", '')
if ($LASTEXITCODE -ne 0) { throw 'A geracao falhou; veja as mensagens acima.' }
