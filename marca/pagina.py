"""Monta a página de apresentação da marca (index.html, publicada no GitHub Pages) com os SVG gerados por gerar.py."""
import html as escapar, json, os, re
import arquitetura
from gerar import *
P = os.path.join(AQUI, "..")
m = lambda n: open(os.path.join(AQUI, n), encoding="utf8").read().strip()
ordem = [(l, c) for l in range(3, -1, -1) for c in range(LINHAS[l])]
def anim():
    rects = re.findall(r"<rect[^>]*/>", blocos())
    i = 0; out = ""
    for l, n in enumerate(LINHAS):
        for c in range(n):
            apagado = re.sub(r'fill="[^"]*"', 'fill="#2a2327"', rects[i])
            out += apagado + rects[i].replace("<rect", f'<rect class="b" style="--i:{ordem.index((l, c))}"')
            i += 1
    return (f'<g transform="translate(176 52) scale(1.28)"><g class="fo">{folhas()}</g>{out}</g>'
            f'<g class="no" transform="translate(158 262) scale(.5)">{nome("#f4f1f2", "#f25a82")}</g>')
raiz = lambda *n: open(os.path.join(P, *n), encoding="utf8").read()
versao = raiz("VERSAO").strip()
notas = raiz("NOVIDADES.md").split(f"## {versao}\n")[1].split("\n## ")[0]
novidades = "".join("<li>" + re.sub(r"`([^`]+)`", r"<code>\1</code>", escapar.escape(l[2:])) + "</li>" for l in notas.splitlines() if l.startswith("- "))
apps = str(len(json.loads(raiz("overlay/usr/local/share/raspos/loja/catalogo.json"))))
html = open(os.path.join(AQUI, "pagina.modelo.html"), encoding="utf8").read()
for k, v in {"ANIM": anim(), "ESCURO": m("logo-fundo-escuro.svg"), "CLARO": m("logo-fundo-claro.svg"), "SIMB": m("simbolo.svg"),
             "VERSAO": versao, "NOVIDADES": novidades, "APPS": apps,
             "MONOC": m("simbolo-claro.svg"), "MONOE": m("simbolo-escuro.svg"), "ICONE": m("icone.svg")}.items():
    html = html.replace("{{" + k + "}}", v)
assert "{{" not in html
open(os.path.join(P, "index.html"), "w", encoding="utf8", newline="\n").write(html)

# A página da arquitetura usa o estilo e o rodapé do modelo principal; o README usa o mesmo desenho
pagina = open(os.path.join(AQUI, "arquitetura.modelo.html"), encoding="utf8").read()
for k, v in {"ESTILO": re.search(r"<style>\n(.*?)\n</style>", html, re.S)[1], "ESTILO_DESENHO": arquitetura.css(), "DESENHO": arquitetura.svg_pagina(),
             "PARTES": arquitetura.partes(), "CODIGO": arquitetura.CODIGO.lstrip("v"), "RODAPE": re.search(r"<footer>.*?</footer>", html, re.S)[0]}.items():
    pagina = pagina.replace("{{" + k + "}}", v)
assert "{{" not in pagina
open(os.path.join(P, "arquitetura.html"), "w", encoding="utf8", newline="\n").write(pagina)
open(os.path.join(P, "docs", "arquitetura.svg"), "w", encoding="utf8", newline="\n").write(arquitetura.svg_readme())
