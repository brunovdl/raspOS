<img src="marca/icone.svg" alt="Logo do raspOS" width="96">

# raspOS

DietPi (Debian 13) com interface de toque em português para telas de 3,5" (480x320) no Raspberry Pi 3B+.

![Tela inicial](docs/telas/01-inicio.png)

Veja todas as telas em **[brunovdl.github.io/raspOS](https://brunovdl.github.io/raspOS/)**.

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

O GitHub monta o pacote e publica o Release. Os aparelhos passam a ver a versão nova.

## RaspOStore
O catálogo vem do DietPi instalado no aparelho. Descrições, avisos e ícones ficam em `loja/apps.txt`; depois de mudar, rode:

```
dietpi-software list --machine-readable > lista.txt   # no Pi
node loja/gerar.mjs lista.txt
```

Ícones: [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons) e [Simple Icons](https://simpleicons.org). As marcas pertencem aos seus donos.

## Gerar a imagem completa
Coloque a imagem `DietPi_RPi234.img` nesta pasta, abra o Docker Desktop e rode `.\gerar-imagem.ps1`.
Perfis de tela e solução de problemas: [LEIA-ME.txt](build/LEIA-ME.txt).

O raspOS não é afiliado ao [DietPi](https://dietpi.com) nem à Raspberry Pi.
