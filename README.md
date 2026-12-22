<img src="marca/icone.svg" alt="Logo do raspOS" width="96">

# raspOS

DietPi (Debian 13) com interface de toque em português para telas de 3,5" (480x320) no Raspberry Pi 3B+.

![Tela inicial](docs/telas/01-inicio.png)

Veja todas as telas em **[brunovdl.github.io/raspOS](https://brunovdl.github.io/raspOS/)**.

## Instalar
1. Baixe a [última versão da imagem](https://github.com/brunovdl/raspOS/releases/latest/download/raspOS.img.xz) (`raspOS.img.xz`). Não precisa descompactar.
2. Abra o [Raspberry Pi Imager](https://www.raspberrypi.com/software/), escolha o seu Raspberry Pi e, em sistema operacional, a última opção: **Usar imagem personalizada** ("Use custom").
3. Selecione o arquivo e o cartão (8 GB ou mais) e grave, sem personalizar. Tudo o que estiver no cartão é apagado.
4. Coloque o cartão no Pi, ligue e toque nos alvos para calibrar.

Usuário e senha iniciais: `dietpi` / `dietpi`. O SSH vem ligado: troque a senha em **Ajustes** antes de usar em rede pública.
Tela em branco ou com cores erradas: veja o [LEIA-ME.txt](build/LEIA-ME.txt), que também fica no cartão.

## Atualizar um aparelho
**Ajustes > Atualizar o raspOS**, ou por SSH: `sudo raspos-atualizar instalar`.
Para voltar a uma versão: `sudo raspos-atualizar instalar 1.1.0`.

Quem gravou a imagem 1.0.0 precisa instalar o primeiro pacote uma única vez, no Terminal do Pi:

```
sudo systemctl restart systemd-timesyncd
curl -LO https://github.com/brunovdl/raspOS/releases/download/v1.1.1/raspos_1.1.1_all.deb
sudo apt install ./raspos_1.1.1_all.deb
sudo reboot
```

## Lançar uma versão
A logo e as imagens da abertura saem de `marca/gerar.py` e `marca/abertura.py`.
A página do projeto sai de `marca/pagina.modelo.html` com `python marca/pagina.py`; as capturas ficam em `docs/telas`.

1. Mude os arquivos em `overlay/` (a pasta espelha o sistema do Pi).
2. Programas novos necessários vão em `build/dependencias.txt`.
3. Aumente o número em `VERSAO` e descreva as mudanças em `NOVIDADES.md`.
4. Refaça a página com `python marca/pagina.py`: versão, novidades e número de apps entram sozinhos.
5. Envie o commit para a `main`. Sem mudar `VERSAO`, nada é publicado.

O GitHub baixa o DietPi oficial, monta o pacote e a imagem, testa a imagem no emulador e só então publica o Release. Os aparelhos passam a ver a versão nova.
Para testar a montagem sem publicar, envie o commit para o ramo `imagem`.

## Casa
Controla interruptores Smart Life (Tuya) pela rede local. O serviço `raspos-casa` guarda as chaves dos aparelhos em `/var/lib/raspos/casa/` (só o usuário `dietpi` lê) e atende a tela em `127.0.0.1:8130`.

- Ligar a conta: abra a Casa, ou rode `sudo raspos-casa conectar` com o Access ID e o Access Secret de um projeto Cloud em [iot.tuya.com](https://iot.tuya.com) vinculado ao app Smart Life.
- Pelo terminal: `raspos-casa estado`, `raspos-casa luz sala sim`, `raspos-casa ventilador sala 2`, `raspos-casa desligar-tudo`.
- Nomes e cômodos ficam em `/var/lib/raspos/casa/casa.json` e podem ser editados à mão.
- Com o app Smart Life aberto, o celular pode ocupar a conexão local de um interruptor. O Pi tenta de novo sozinho.

Usa a biblioteca [tinytuya](https://github.com/jasonacox/tinytuya) (MIT), em `overlay/usr/local/lib/raspos/tinytuya`.

## Lume

O Lume é o assistente do raspOS. Ele mora na barra (o rostinho ao lado do logo) e roda num modelo de IA pequeno (Qwen3 0.6B) dentro do próprio Pi, sem nuvem.

Ligar o motor de IA, uma vez só, pelo terminal (leva algumas horas no Pi 3B+):

```
sudo raspos-lume instalar
sudo systemctl restart raspos-lume
```

Ou use uma IA de fora, mais rápida e esperta: em **Ajustes do Lume > Inteligência > Groq**, aponte o celular para o QR code, cole a [chave da API](https://console.groq.com/keys) e escolha o modelo. As mensagens, os nomes dos cômodos e o resultado dos comandos vão para a empresa escolhida. A chave fica em `/var/lib/raspos/lume-chaves.json`, que só o root lê. Sem internet, o Lume volta para a IA local.

- Acompanhar o que ele faz: `sudo raspos-lume ver`
- Memória, diário e artigos: `/mnt/armazenamento/lume` (se houver um SSD montado ali) ou `/var/lib/raspos/lume`
- O Lume roda como root. Comandos sem volta pedem confirmação na tela (dá para desligar nos ajustes dele), e todo comando fica no diário.

## Ver a tela pelo computador
No Windows, na pasta deste repositório:

```
.\tela
```

A tela do Pi abre no navegador, com mouse e teclado. Na primeira vez ele pergunta o IP; para trocar, `.\tela 192.168.0.10`. A imagem passa por um túnel SSH (usa a chave `~/.ssh/raspos`, se existir, ou pede a senha do root) e nenhuma porta nova fica aberta na rede.

## Memória extra
**Ajustes > Memória extra** cria um arquivo de troca de 512 MB ou 1 GB em `/var/swap-raspos`, usado só depois da memória comprimida (zram). Por SSH: `sudo raspos-ctl memoria 512` (ou `0` para desligar).

## RaspOStore
O catálogo vem do DietPi instalado no aparelho. Descrições, avisos e ícones ficam em `loja/apps.txt`; depois de mudar, rode:

```
dietpi-software list --machine-readable > lista.txt   # no Pi
node loja/gerar.mjs lista.txt
```

Ícones: [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons) e [Simple Icons](https://simpleicons.org). As marcas pertencem aos seus donos.

## Gerar a imagem no seu PC
Só para desenvolvimento. Coloque a imagem `DietPi_RPi234.img` nesta pasta, abra o Docker Desktop e rode `.\gerar-imagem.ps1`.

O raspOS não é afiliado ao [DietPi](https://dietpi.com) nem à Raspberry Pi.
