"""Desenho da arquitetura do raspOS: o SVG do README (docs/arquitetura.svg) e o conteúdo da página arquitetura.html.
Usado por pagina.py. As linhas citadas valem para a versão em CODIGO: ao mudá-la, confira os números."""
from html import escape as t
CODIGO = "v1.17.0"
B = "overlay/usr/local/"
# id: (tipo, x, y, largura, altura, nome, linhas de baixo, explicação, [(texto do link, arquivo, primeira linha, última)])
PARTES = {
    "interface": ("tela", 40, 60, 1280, 70, "Interface do raspOS", ["barra, tela inicial, Ajustes, Tempo e RaspOStore"],
        "O centro de tudo: desenha a barra e as telas, abre os apps e conversa com os serviços. Se falhar, a sessão a abre de novo.",
        [("Abrir os apps", B + "bin/raspos-interface", 265, 269), ("Reabrir se falhar", B + "bin/raspos-sessao", 12, 13)]),
    "apps": ("tela", 40, 220, 190, 100, "Apps próprios", ["Email, Arquivos,", "Fotos e Quadro"],
        "Cada app é um programa separado. O Email fala direto com o provedor, e o Quadro busca as fotos escolhidas no Google Fotos.",
        [("Email", B + "lib/raspos/correio.py", 443, 446), ("Google Fotos", B + "lib/raspos/quadro.py", 247, 250)]),
    "internet": ("tela", 250, 220, 190, 100, "Internet", ["Chromium com", "barra fina"],
        "Uma extensão conta à barra do raspOS o endereço e as abas. A conversa passa por um programa pequeno, a ponte, e por um socket só do usuário.",
        [("Ponte", B + "bin/raspos-navegador-ponte", 36, 49), ("Extensão", B + "share/raspos/navegador/fundo.js", 67, 68)]),
    "lume": ("servico", 500, 220, 310, 100, "Lume", ["assistente, porta 8140"],
        "Responde, usa ferramentas e mostra os avisos. Roda como root: comandos perigosos esperam um toque na tela, a menos que a pessoa desligue a confirmação.",
        [("Serviço", B + "sbin/raspos-lume", 2170, 2171), ("Confirmação", B + "sbin/raspos-lume", 1130, 1133)]),
    "casa": ("servico", 905, 220, 190, 100, "Casa", ["luzes, TV e rotinas,", "porta 8130"],
        "Manda nos aparelhos pela rede local. A nuvem da Tuya só entra ao conectar a conta, para baixar a lista de aparelhos e as chaves.",
        [("Serviço", B + "sbin/raspos-casa", 777, 778), ("Conexão com a Tuya", B + "sbin/raspos-casa", 156, 164)]),
    "ferramentas": ("servico", 1115, 220, 205, 100, "Ferramentas", ["ajustes, loja e", "atualização"],
        "Três programas que a interface chama com sudo para mudar o sistema: raspos-ctl, raspos-loja e raspos-atualizar.",
        [("Ajustes", B + "bin/raspos-interface", 194, 198), ("Loja", B + "sbin/raspos-loja", 45, 55), ("Atualização", B + "sbin/raspos-atualizar", 79, 105)]),
    "guarda": ("guarda", 95, 430, 305, 90, "Guarda", ["vigia a falta de memória"],
        "Quando o Pi trava por falta de memória, pausa o app mais pesado, seja qual for, e pede ao Lume que pergunte se pode fechar. Sem resposta em 1 minuto, fecha. Com “Corrigir problemas sozinho” desligado, só avisa.",
        [("Decisão", B + "sbin/raspos-guarda", 228, 261), ("Pausa", B + "sbin/raspos-guarda", 200, 209)]),
    "memoria": ("dados", 500, 430, 145, 90, "Memória", ["diário e índice"],
        "O que o Lume aprendeu, o diário do que ele fez e o índice para achar os artigos guardados.",
        [("Diário", B + "sbin/raspos-lume", 134, 137), ("Índice", B + "sbin/raspos-lume", 282, 282)]),
    "ia": ("servico", 665, 430, 145, 90, "IA local", ["llama-server"],
        "Um modelo pequeno que roda no próprio Pi, na porta 8141. O Lume o liga quando precisa.",
        [("Como o Lume a liga", B + "sbin/raspos-lume", 386, 393)]),
    "instalador": ("servico", 1160, 430, 160, 90, "DietPi", ["instala os apps"],
        "O instalador do DietPi, que a RaspOStore usa para instalar e remover apps.",
        [("Instalar e remover", B + "sbin/raspos-loja", 65, 72)]),
    "contas": ("fora", 40, 660, 285, 90, "Email e Google Fotos", ["contas ligadas pela pessoa"], None, None),
    "groq": ("fora", 555, 660, 200, 90, "Groq", ["IA externa, opcional"],
        "Só é usado se a pessoa escolher o Groq e guardar uma chave. Sem isso, o Lume usa a IA local.",
        [("Escolha da IA", B + "sbin/raspos-lume", 441, 446)]),
    "aparelhos": ("fora", 870, 660, 220, 90, "Aparelhos", ["Tuya e TV Samsung"],
        "Interruptores, ventiladores e a TV. Os comandos vão direto, sem passar pela internet.",
        [("Tuya", B + "sbin/raspos-casa", 236, 243), ("TV Samsung", B + "lib/raspos/tv.py", 95, 110)]),
    "github": ("fora", 1110, 660, 210, 90, "GitHub", ["versões novas"],
        "De onde vêm as atualizações. O pacote só é instalado se a soma SHA-256 bater com a informada pelo GitHub.",
        [("Baixar e conferir", B + "sbin/raspos-atualizar", 83, 88)]),
}
# de, para, caminho, (x, y, linhas do rótulo)
SETAS = [
    ("interface", "apps", "M135 130V212", (135, 170, ["abre"])),
    ("interface", "internet", "M345 130V212", (345, 170, ["endereço e abas"])),
    ("interface", "lume", "M655 130V212", (655, 170, ["conversa e confirma"])),
    ("interface", "casa", "M1000 130V212", (1000, 170, ["comandos"])),
    ("interface", "ferramentas", "M1217 130V212", (1217, 170, ["pede com sudo"])),
    ("casa", "lume", "M905 250H818", (858, 232, ["rotinas"])),
    ("lume", "casa", "M810 290H897", (858, 309, ["comandos"])),
    ("guarda", "apps", "M150 430V328", None),
    ("guarda", "internet", "M345 430V328", (247, 375, ["pausa o mais pesado"])),
    ("guarda", "lume", "M400 475H458Q470 475 470 463V282Q470 270 482 270H492", (470, 375, ["pergunta", "se fecha"])),
    ("lume", "memoria", "M572 320V422", (572, 375, ["guarda"])),
    ("lume", "ia", "M737 320V422", (737, 375, ["se for local"])),
    ("lume", "groq", "M655 320V652", (655, 605, ["se escolhido"])),
    ("casa", "aparelhos", "M1000 320V652", (1000, 605, ["pela rede local"])),
    ("ferramentas", "instalador", "M1240 320V422", (1240, 375, ["loja"])),
    ("ferramentas", "github", "M1137 320V652", (1145, 605, ["baixa e confere"])),
    ("apps", "contas", "M65 320V652", (90, 605, ["IMAP e HTTPS"])),
]
TIPOS = [("tela", "Na tela"), ("servico", "Serviços e ferramentas"), ("dados", "Dados guardados"), ("guarda", "Proteção"), ("fora", "Fora do Pi")]
RESUMO = ("Arquitetura do raspOS. Dentro do Raspberry Pi, a interface abre os apps e a Internet, conversa com o Lume e a Casa e usa as "
          "ferramentas com sudo. A Guarda pausa apps quando falta memória. Fora do Pi ficam as contas de email e fotos, o Groq, os aparelhos da casa e o GitHub.")
# claro, escuro
CORES = {"fundo": ("#ffffff", "#171214"), "pi": ("#fbe6ec", "#2a1a21"), "tinta": ("#1c1418", "#f4f1f2"), "fraco": ("#62525a", "#bfb0b6"),
         "linha": ("#8a6472", "#a98693"), "bloco": ("#ffffff", "#171214"), "baga": ("#b8234e", "#f25a82"), "folha": ("#2f8a55", "#4fb477")}
REGRAS = """.dg text{font-family:Cantarell,system-ui,sans-serif;text-anchor:middle;fill:var(--d-tinta)}.dg .n{font-size:23px;font-weight:700}.dg .s{font-size:17px}
.dg .r{font-size:16px;fill:var(--d-fraco);stroke-width:7px;stroke-linejoin:round;paint-order:stroke;stroke:var(--d-pi)}.dg .r.x{stroke:var(--d-fundo)}
.dg .pi{fill:var(--d-pi)}.dg .l{fill:none;stroke:var(--d-linha);stroke-width:2.5}.dg .p{fill:var(--d-linha)}.dg .g .l{stroke:var(--d-baga);stroke-dasharray:7 6}.dg .g .p{fill:var(--d-baga)}
.dg rect.b{stroke-width:2.5}.dg .tela .b{fill:#e23a68;stroke:#e23a68}.dg .tela text{fill:#fff}.dg .tela .s{font-weight:700}
.dg .servico .b{fill:var(--d-bloco);stroke:var(--d-baga)}.dg .dados .b{fill:var(--d-bloco);stroke:var(--d-folha)}
.dg .guarda .b{fill:#4b0f27;stroke:var(--d-baga)}.dg .guarda text{fill:#fff}.dg .fora .b{fill:var(--d-fundo);stroke:var(--d-linha);stroke-dasharray:7 6}
.dg .k{text-anchor:start;font-size:17px;fill:var(--d-fraco)}.dg .t{text-anchor:start;font-size:18px;font-weight:700;fill:var(--d-baga)}"""


def desenho(links):
    """O miolo do SVG. Com links, cada bloco leva à explicação dele na página."""
    o = ['<rect class="pi" x="16" y="16" width="1328" height="528" rx="22"/><text class="t" x="40" y="46">Raspberry Pi</text>']
    rotulos = []
    for de, para, d, rot in SETAS:
        o.append(f'<g class="a{" g" if de == "guarda" else ""}" data-l="{de} {para}"><path class="l" d="{d}" marker-end="url(#pt{"g" if de == "guarda" else ""})"/></g>')
        if rot:
            x, y, linhas = rot
            for i, l in enumerate(linhas):
                rotulos.append(f'<text class="r{" x" if y > 544 else ""}" x="{x}" y="{y + 5 + round((i - (len(linhas) - 1) / 2) * 20)}">{t(l)}</text>')
    o += rotulos
    for i, (tipo, x, y, w, h, nome, sub, texto, _) in PARTES.items():
        alto = 24 + 21 * len(sub)
        y0 = y + (h - alto) / 2 + 19
        g = (f'<g class="{tipo}" data-p="{i}"><rect class="b" x="{x}" y="{y}" width="{w}" height="{h}" rx="14"/>'
             f'<text class="n" x="{x + w / 2:g}" y="{y0:g}">{t(nome)}</text>'
             + "".join(f'<text class="s" x="{x + w / 2:g}" y="{y0 + 24 + 21 * n:g}">{t(l)}</text>' for n, l in enumerate(sub)) + "</g>")
        o.append(f'<a href="#{i if texto else "apps"}">{g}</a>' if links else g)
    x = 40
    for tipo, nome in TIPOS:
        o.append(f'<g class="{tipo}"><rect class="b" x="{x}" y="782" width="26" height="18" rx="5"/></g><text class="k" x="{x + 36}" y="797">{nome}</text>')
        x += 36 + len(nome) * 9 + 40
    ponta = lambda i, c: f'<marker id="{i}" viewBox="0 0 10 10" refX="2" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="var(--d-{c})"/></marker>'
    return f'<defs>{ponta("pt", "linha")}{ponta("ptg", "baga")}</defs>' + "".join(o)


def svg_readme():
    v = lambda n: "".join(f"--d-{k}:{c[n]};" for k, c in CORES.items())
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1360 816" class="dg" role="img" aria-label="{t(RESUMO)}"><style>\n'
            f'.dg{{{v(0)}}}@media(prefers-color-scheme:dark){{.dg{{{v(1)}}}}}\n{REGRAS}</style><rect width="1360" height="816" rx="22" fill="var(--d-fundo)"/>{desenho(False)}</svg>\n')


def svg_pagina():
    return f'<svg viewBox="0 0 1360 816" class="dg" role="group" aria-label="{t(RESUMO)}">{desenho(True)}</svg>'


def css():
    return ".dg{" + "".join(f"--d-{k}:light-dark({a},{b});" for k, (a, b) in CORES.items()) + "}\n" + REGRAS


def partes():
    url = lambda f, a, b: f"https://github.com/brunovdl/raspOS/blob/{CODIGO}/{f}#L{a}" + (f"-L{b}" if b != a else "")
    return "".join(f'<article id="{i}"><h3>{t(p[5])}</h3><p>{t(p[7])}</p><p class="cod">No código: '
                   + ", ".join(f'<a href="{url(*l[1:])}">{t(l[0])}</a>' for l in p[8]) + "</p></article>" for i, p in PARTES.items() if p[7])
