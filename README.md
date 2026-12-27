<img src="marca/icone.svg" alt="Logo do raspOS" width="96">

# raspOS

DietPi (Debian 13) com interface de toque em português para telas de 3,5" (480x320) no Raspberry Pi 3B+.

<p align="center"><img src="docs/telas/01-inicio.png" alt="Tela inicial do raspOS" width="480"></p>

**[Site](https://brunovdl.github.io/raspOS/)** · **[Baixar a imagem](https://github.com/brunovdl/raspOS/releases/latest/download/raspOS.img.xz)** · **[Novidades](NOVIDADES.md)**

## O que ele faz

- **Lume:** assistente em português que mora na barra e abre como qualquer outro app. Responde, roda comandos, baixa arquivos, avisa num balão quando algo acontece e corrige sozinho problemas do sistema. A IA roda no próprio Pi ou, se você quiser, no Groq.
- **Casa:** luzes e ventiladores Smart Life (Tuya) e TV Samsung pela rede local, sem depender da internet, com rotinas por horário.
- **Email:** Gmail, Yahoo, iCloud e outros provedores com IMAP em uma Entrada só, com anexos, busca e aviso na barra.
- **Arquivos e Fotos:** explorador e visualizador próprios, feitos para o dedo. Segurar um arquivo abre o menu dele.
- **Quadro:** porta-retratos que começa sozinho quando ninguém usa o Pi, com fotos do celular, do Google Fotos ou do aparelho.
- **Tempo:** previsão por hora e por dia, com a temperatura de agora na barra. Quando há email novo, o envelope toma o lugar dela.
- **RaspOStore:** o catálogo do DietPi com descrições em português, instalação com um toque e barra de progresso.
- **Atualização pela tela:** as versões novas chegam pela internet, sem regravar o cartão.

| ![Lume](docs/telas/35-lume.png)<br>Lume | ![Casa](docs/telas/29-casa.png)<br>Casa | ![Tempo](docs/telas/39-tempo.png)<br>Tempo |
| :---: | :---: | :---: |
| ![Email](docs/telas/54-email.png)<br>Email | ![Arquivos](docs/telas/42-arquivos-menu.png)<br>Arquivos | ![RaspOStore](docs/telas/20-loja.png)<br>RaspOStore |
| ![Quadro](docs/telas/65-quadro.png)<br>Quadro | ![Menu do logo](docs/telas/31-menu.png)<br>Menu do logo | ![Apps abertos](docs/telas/16-abertos.png)<br>Apps abertos |

Todas as telas estão no [site](https://brunovdl.github.io/raspOS/#todas), que também tem uma simulação para tocar. As capturas são de um Raspberry Pi 3B+ real, com nomes, redes e fotos de exemplo.

### Barra e tela inicial

| ![Volume](docs/telas/05-som.png)<br>Volume | ![Personalizar a tela inicial](docs/telas/27-personalizar.png)<br>Personalizar a tela inicial | ![Teclado](docs/telas/19-teclado.png)<br>Teclado |
| :---: | :---: | :---: |

- O **logo** abre o menu com Tela inicial, Wi-Fi, Tarefas, Ajustes e Desligar. O **rostinho** abre o Lume, e o ícone de janelas mostra os apps abertos.
- O ícone de som abre um balão com − e +, que some sozinho. Segurar o botão muda o volume sem parar.
- Segure um ícone da tela inicial para mover, retirar ou adicionar outros.

### Apps

| App | Origem |
| --- | --- |
| Tela inicial, Ajustes, Casa, Tempo, Lume, RaspOStore, Email, Arquivos, Fotos, Quadro | Próprios do raspOS (Python e GTK 3) |
| Internet, Terminal, Texto, Calculadora, Tarefas | Chromium, LXTerminal, Mousepad, Galculator e LXTask |
| Teclado na tela | Onboard, com um ajuste para os acentos e símbolos |

## Instalar
1. Baixe a [última versão da imagem](https://github.com/brunovdl/raspOS/releases/latest/download/raspOS.img.xz) (`raspOS.img.xz`). Não precisa descompactar.
2. Abra o [Raspberry Pi Imager](https://www.raspberrypi.com/software/), escolha o seu Raspberry Pi e, em sistema operacional, a última opção: **Usar imagem personalizada** ("Use custom").
3. Selecione o arquivo e o cartão (8 GB ou mais) e grave, sem personalizar. Tudo o que estiver no cartão é apagado.
4. Coloque o cartão no Pi, ligue e toque nos alvos para calibrar.

Usuário e senha iniciais: `dietpi` / `dietpi`. A tela pede uma senha nova na primeira vez, e o SSH só abre depois da troca. Sem usar a tela: antes do primeiro boot, coloque a sua senha em `AUTO_SETUP_GLOBAL_PASSWORD=`, no `dietpi.txt` do cartão.
Tela em branco ou com cores erradas: veja o [LEIA-ME.txt](build/LEIA-ME.txt), que também fica no cartão.

## Atualizar um aparelho
**Ajustes > Atualizar o raspOS**, ou por SSH: `sudo raspos-atualizar instalar`.

| ![Procurar a versão nova](docs/telas/08-atualizar.png)<br>Procurar a versão nova | ![Atualizando](docs/telas/32-atualizando.png)<br>Atualizando |
| :---: | :---: |

Para voltar a uma versão: `sudo raspos-atualizar instalar 1.1.0`.

A atualização não remove programas. Quem instalou antes da 1.11.0 ainda tem o PCManFM e o GPicView, que o raspOS não usa mais. Para apagar: `sudo apt purge pcmanfm gpicview`.

Quem gravou a imagem 1.0.0 precisa instalar o primeiro pacote uma única vez, no Terminal do Pi:

```
sudo systemctl restart systemd-timesyncd
curl -LO https://github.com/brunovdl/raspOS/releases/download/v1.1.1/raspos_1.1.1_all.deb
sudo apt install ./raspos_1.1.1_all.deb
sudo reboot
```

## Email
Lê, responde, encaminha, busca, arquiva e exclui, com anexos e rascunhos. Segurar uma mensagem abre as opções dela.

| ![Mensagem](docs/telas/55-email-mensagem.png)<br>Mensagem | ![Escrever](docs/telas/57-email-escrever.png)<br>Escrever | ![Conectar](docs/telas/58-email-conectar.png)<br>Conectar |
| :---: | :---: | :---: |

- Gmail, Yahoo e iCloud pedem uma **senha de app**: o QR code na tela abre a página que cria a senha. Nos outros provedores, o raspOS procura os servidores sozinho ou você digita os endereços.
- Outlook e Hotmail ainda não funcionam: a Microsoft exige o login pelo site dela. Chega em uma próxima versão.
- As contas e senhas ficam em `~/.local/share/raspos-email/contas.json`, sem criptografia, num arquivo que só o usuário `dietpi` e o root leem.
- As mensagens recentes ficam guardadas em `~/.cache/raspos-email` (até 150 MB) e abrem sem internet.
- O aviso na barra procura mensagens novas a cada 5 minutos.

## Arquivos e Fotos
Segure um arquivo ou pasta para copiar, recortar, colar, renomear, excluir, marcar vários ou ver os detalhes. Segurar num espaço vazio, ou tocar nos três pontos, abre o menu da pasta.

| ![Pasta](docs/telas/41-arquivos-pasta.png)<br>Pasta | ![Colar em outra pasta](docs/telas/43-arquivos-colar.png)<br>Colar em outra pasta | ![Marcar vários](docs/telas/44-arquivos-marcar.png)<br>Marcar vários |
| :---: | :---: | :---: |
| ![Desfazer](docs/telas/45-arquivos-desfazer.png)<br>Desfazer | ![Locais](docs/telas/48-arquivos-locais.png)<br>Locais | ![Galeria](docs/telas/49-fotos-galeria.png)<br>Galeria |

- Colar nunca substitui: um nome repetido vira “nome (2)”. Mover entre discos só apaga o original depois da cópia completa.
- Excluir manda para a Lixeira do próprio disco. Num pendrive, o espaço só volta depois de esvaziar a Lixeira.
- Pelo terminal: `raspos-arquivos [pasta]` e `raspos-fotos [arquivo]`.

## Quadro
Passa as suas fotos em tela cheia, com transição suave, zoom lento ou deslizar. Começa sozinho depois de 5 minutos sem uso (configurável) e escurece à noite. Não começa durante um vídeo nem com um pedido do Lume na tela.

| ![Apresentação](docs/telas/65-quadro.png)<br>Apresentação | ![Fotos do quadro](docs/telas/66-quadro-galeria.png)<br>Fotos do quadro | ![Ajustes](docs/telas/68-quadro-ajustes.png)<br>Ajustes |
| :---: | :---: | :---: |

- As fotos entram pelo celular (QR code, no mesmo Wi-Fi), por uma pasta, um pendrive ou o SSD, ou pelo Google Fotos. O Quadro guarda uma cópia reduzida em `~/Imagens/Quadro`; as originais não mudam.
- **Google Fotos:** o Google não deixa outros apps lerem a biblioteca nem os álbuns. Você escolhe as fotos no celular, até 2.000 por vez, e o Pi baixa as escolhidas. Fotos novas não entram sozinhas.
- Na primeira vez, o Google Fotos pede um cliente OAuth do tipo **App para computador**, com a **Google Photos Picker API** ativa. A página aberta pelo QR code mostra os passos. O login é feito no navegador do Pi.
- Com o projeto do Google em modo de teste, o acesso vence em 7 dias. As fotos já baixadas continuam no quadro.
- O acesso fica em `~/.local/share/raspos-quadro/google.json`, sem criptografia, num arquivo que só o usuário `dietpi` e o root leem.

## Casa
Controla interruptores Smart Life (Tuya) pela rede local. O serviço `raspos-casa` guarda as chaves dos aparelhos em `/var/lib/raspos/casa/` (só o usuário `dietpi` lê) e atende a tela em `127.0.0.1:8130`.

| ![Um cartão por cômodo](docs/telas/29-casa.png)<br>Um cartão por cômodo | ![Luz e velocidade do ventilador](docs/telas/30-casa-comodo.png)<br>Luz e velocidade do ventilador | ![Controle da TV](docs/telas/59-casa-tv.png)<br>Controle da TV |
| :---: | :---: | :---: |
| ![Rotinas](docs/telas/60-casa-rotinas.png)<br>Rotinas | ![Editar uma rotina](docs/telas/61-casa-rotina.png)<br>Editar uma rotina | |

- Ligar a conta: abra a Casa, ou rode `sudo raspos-casa conectar` com o Access ID e o Access Secret de um projeto Cloud em [iot.tuya.com](https://iot.tuya.com) vinculado ao app Smart Life.
- TV Samsung (2016 em diante): com a TV ligada, toque em **Conectar a TV > Procurar a TV** e escolha **Permitir** na tela dela. Ligar pela rede depende do modelo e pode pedir um ajuste na TV.
- Rotinas: rodam mesmo com a tela da Casa fechada. Toque numa rotina para editar, em **Ativa** para pausar ou na lixeira para apagar. Se um aparelho estiver sem conexão, o Pi tenta de novo por 2 minutos. O Lume conta o que cada uma fez.
- Pelo terminal: `raspos-casa estado`, `raspos-casa luz sala sim`, `raspos-casa ventilador sala 2`, `raspos-casa desligar-tudo`, `raspos-casa desligar-luzes`, `raspos-casa desligar-ventiladores`, `raspos-casa tv sim`, `raspos-casa rotinas`.
- Nomes e cômodos ficam em `/var/lib/raspos/casa/casa.json` e podem ser editados à mão.
- Com o app Smart Life aberto, o celular pode ocupar a conexão local de um interruptor. O Pi tenta de novo sozinho.

Usa a biblioteca [tinytuya](https://github.com/jasonacox/tinytuya) (MIT), em `overlay/usr/local/lib/raspos/tinytuya`.

## Lume

O Lume é o assistente do raspOS. Ele mora na barra (o rostinho ao lado do logo) e roda num modelo de IA pequeno (Qwen3 0.6B) dentro do próprio Pi, sem nuvem. Com outro app na frente, a resposta aparece num balão; tocar nele, ou no rostinho, traz a conversa de volta.

| ![Comando sem volta pede confirmação](docs/telas/36-lume-confirmar.png)<br>Comando sem volta pede confirmação | ![Baixa fotos e arquivos](docs/telas/53-lume-foto.png)<br>Baixa fotos e arquivos | ![Avisa sozinho](docs/telas/37-lume-aviso.png)<br>Avisa sozinho |
| :---: | :---: | :---: |
| ![Central de avisos](docs/telas/62-lume-avisos.png)<br>Central de avisos | ![Sabe o que aconteceu](docs/telas/63-lume-aconteceu.png)<br>Sabe o que aconteceu | ![Ajustes](docs/telas/38-lume-ajustes.png)<br>Ajustes |

Ligar o motor de IA, uma vez só, pelo terminal (leva algumas horas no Pi 3B+):

```
sudo raspos-lume instalar
sudo systemctl restart raspos-lume
```

Ou use uma IA de fora, mais rápida e esperta: em **Ajustes do Lume > Inteligência > Groq**, aponte o celular para o QR code, cole a [chave da API](https://console.groq.com/keys) e escolha o modelo. As mensagens, os nomes dos cômodos e o resultado dos comandos vão para a empresa escolhida. A chave fica em `/var/lib/raspos/lume-chaves.json`, que só o root lê. Sem internet, o Lume volta para a IA local.

| ![Escolher a inteligência](docs/telas/50-lume-inteligencia.png)<br>Escolher a inteligência | ![Chave pelo celular](docs/telas/52-lume-chave.png)<br>Chave pelo celular | ![Modelos do Groq](docs/telas/51-lume-modelos.png)<br>Modelos do Groq |
| :---: | :---: | :---: |

### Avisos e correção automática
<p align="center"><img src="docs/telas/64-lume-emergencia.png" alt="O Lume pede para fechar a Internet porque falta memória" width="480"></p>

O Lume olha o sistema o tempo todo e avisa num balão sobre rotinas, instalações, versão nova, internet, pendrive, SSD, calor, energia fraca, falta de memória, sobrecarga, serviços com erro e aparelhos da casa sem conexão. Tudo fica no botão **Avisos**, no alto da conversa.

| Faz sozinho | Pergunta antes, na tela |
| --- | --- |
| Reiniciar um serviço que parou ou travou o processador | Fechar um app aberto por você |
| Encerrar um processo pesado sem dono | Encerrar um trabalho longo, como uma conversão de vídeo |
| Limpar cache e registros antigos | Apagar arquivos, instalar ou remover programas |
| Reconectar o Wi-Fi | Reiniciar o aparelho ou mudar configurações |
| Baixar a prioridade do que está pesando | Qualquer outro comando |

- Depois de agir, ele mede de novo. Se a solução conhecida não bastar e houver uma IA de fora ligada, ela investiga, e trechos dos registros do sistema vão para a empresa escolhida.
- O que roda sem perguntar é uma lista fechada em `overlay/usr/local/lib/raspos/reparo.py`, não uma decisão da IA. A correção nunca mexe na Casa, nas senhas nem no email.
- **Emergência:** se o Pi estiver travando por falta de memória, o serviço `raspos-guarda` pausa o app mais pesado e o Lume pergunta se pode fechá-lo. Sem resposta em 1 minuto, ele fecha e avisa; o que não foi salvo nesse app se perde. A Guarda roda separada, com a própria memória reservada, para não travar junto.
- Para só receber os avisos: **Ajustes do Lume > Corrigir problemas sozinho**.
- Pergunte “o que aconteceu hoje?” ou “por que ficou lento?”: ele consulta os avisos, o diário e os registros do sistema.
- O Pi procura uma versão nova uma vez por dia, no GitHub, e testa a internet a cada 30 segundos com uma conexão curta a 1.1.1.1 (Cloudflare) ou 8.8.8.8 (Google).

### Bastidores
- Acompanhar o que ele faz: `sudo raspos-lume ver`
- Memória, diário e artigos: `/mnt/armazenamento/lume` (se houver um SSD montado ali) ou `/var/lib/raspos/lume`
- O Lume roda como root. Comandos sem volta pedem confirmação na tela (dá para desligar nos ajustes dele), e todo comando fica no diário.

## Ver a tela pelo computador
No Windows, na pasta deste repositório:

```
.\tela
```

A tela do Pi abre no navegador, com mouse e teclado. Na primeira vez ele pergunta o IP; para trocar, `.\tela 192.168.0.10`. A imagem passa por um túnel SSH (usa a chave `~/.ssh/raspos`, se existir, ou pede a senha do root) e nenhuma porta nova fica aberta na rede.

## Internet

| ![Página](docs/telas/22-internet.png)<br>Página | ![Endereço](docs/telas/70-internet-endereco.png)<br>Endereço |
| :---: | :---: |
| ![Abas](docs/telas/71-internet-abas.png)<br>Abas | ![Menu](docs/telas/72-internet-menu.png)<br>Menu |

A Internet é o Chromium com uma barra feita para o toque: voltar, endereço, abas e menu tomam o lugar dos ícones da barra do raspOS, e a página fica com 282 dos 320 pontos de altura (eram 212).

- O campo de endereço também pesquisa e sugere os favoritos e o histórico.
- Para senhas salvas, configurações e o resto do Chromium: menu > **Mostrar a barra completa do Chromium**. A setinha na barra do raspOS volta para a fina.
- Janelas que um site abre à parte (como as de login) e as anônimas mostram a barra do próprio Chromium.
- Por dentro: uma extensão (`/usr/local/share/raspos/navegador`) conversa com a interface por um socket só do usuário, em `~/.cache`. Nenhuma porta de rede é aberta.

### Bloqueio de anúncios
A Internet (Chromium) bloqueia anúncios e rastreadores, que são o que mais pesa nos sites. No Pi 3B+, a página inicial de um portal de notícias passou de não terminar em 45 segundos para abrir em 11 a 19, e a rolagem foi de 5 para mais de 30 quadros por segundo.

- Se um site não funcionar ou pedir para liberar os anúncios, desligue em **Ajustes > Bloquear anúncios na Internet**, feche a Internet e abra de novo.
- A lista é curta, com os endereços mais comuns, e não cobre tudo: os anúncios dentro dos vídeos do YouTube, por exemplo, continuam. Ela fica em `/usr/local/share/raspos/anuncios/regras.json` e muda junto com as versões do raspOS.

## Memória extra
**Ajustes > Memória extra** cria um arquivo de troca de 512 MB ou 1 GB em `/var/swap-raspos`, usado só depois da memória comprimida (zram). Por SSH: `sudo raspos-ctl memoria 512` (ou `0` para desligar).

## RaspOStore
| ![Categoria](docs/telas/25-loja-categoria.png)<br>Categoria | ![Página do app](docs/telas/26-loja-app.png)<br>Página do app | ![Instalando](docs/telas/34-loja-instalando.png)<br>Instalando |
| :---: | :---: | :---: |

O catálogo vem do DietPi instalado no aparelho. Descrições, avisos e ícones ficam em `loja/apps.txt`; depois de mudar, rode:

```
dietpi-software list --machine-readable > lista.txt   # no Pi
node loja/gerar.mjs lista.txt
```

Ícones: [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons) e [Simple Icons](https://simpleicons.org). As marcas pertencem aos seus donos.

## Arquitetura

[![Arquitetura do raspOS: dentro do Raspberry Pi, a interface abre os apps e a Internet, conversa com o Lume e a Casa e usa as ferramentas com sudo; a Guarda pausa apps quando falta memória](docs/arquitetura.svg)](https://brunovdl.github.io/raspOS/arquitetura.html)

No [site](https://brunovdl.github.io/raspOS/arquitetura.html), cada bloco tem uma explicação e links para o código.

| Parte | Onde fica | Roda como |
| --- | --- | --- |
| Interface e apps próprios | `overlay/usr/local/bin` | `dietpi`, dentro do serviço `raspos-gui` |
| Lume | `overlay/usr/local/sbin/raspos-lume` | `root`, em `127.0.0.1:8140` |
| IA local (`llama-server`) | instalada em `/opt/lume` | iniciada pelo Lume, em `127.0.0.1:8141` |
| Casa | `overlay/usr/local/sbin/raspos-casa` | `dietpi`, em `127.0.0.1:8130` |
| Guarda | `overlay/usr/local/sbin/raspos-guarda` | `root` |
| Ajustes, loja e atualização | `raspos-ctl`, `raspos-loja` e `raspos-atualizar`, em `overlay/usr/local/sbin` | `root`, chamados com `sudo` |

- As portas 8130, 8140 e 8141 só atendem o próprio aparelho. A 8143, do Lume na rede de casa, só abre quando há um aparelho autorizado ou um QR code na tela.
- A Casa controla os aparelhos direto pela rede local. A nuvem da Tuya só é usada ao conectar a conta.
- Quando falta memória, a Guarda pausa o app mais pesado, e o Lume pergunta na tela se pode fechá-lo.

## Lançar uma versão
A logo e as imagens da abertura saem de `marca/gerar.py` e `marca/abertura.py`.
A página do projeto sai de `marca/pagina.modelo.html` com `python marca/pagina.py`; as capturas ficam em `docs/telas`.
O mesmo comando gera a página e o desenho da arquitetura, a partir de `marca/arquitetura.modelo.html` e `marca/arquitetura.py`.

1. Mude os arquivos em `overlay/` (a pasta espelha o sistema do Pi).
2. Programas novos necessários vão em `build/dependencias.txt`.
3. Aumente o número em `VERSAO` e descreva as mudanças em `NOVIDADES.md`.
4. Refaça a página com `python marca/pagina.py`: versão, novidades e número de apps entram sozinhos.
5. Envie o commit para a `main`. Sem mudar `VERSAO`, nada é publicado.

O GitHub baixa o DietPi oficial, monta o pacote e a imagem, testa a imagem no emulador e só então publica o Release. Os aparelhos passam a ver a versão nova.
Para testar a montagem sem publicar, envie o commit para o ramo `imagem`.

## Gerar a imagem no seu PC
Só para desenvolvimento. Coloque a imagem `DietPi_RPi234.img` nesta pasta, abra o Docker Desktop e rode `.\gerar-imagem.ps1`.

O raspOS não é afiliado ao [DietPi](https://dietpi.com) nem à Raspberry Pi.
