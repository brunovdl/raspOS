"""Gera os SVG da marca raspOS: uma framboesa feita de ícones de app, com um deles tocado."""
import os, re
AQUI = os.path.dirname(os.path.abspath(__file__))
PASSO, LADO, RAIO = 25, 22, 6.5
LINHAS = [3, 4, 3, 2]
TONS = ["#f25a82", "#e23a68", "#c92a58", "#a81f49"]  # luz vem do alto, à esquerda
TOCADO = (1, 1)
FOLHA, FOLHA2, CLARO = "#4fb477", "#2f8f5b", "#fff1f4"

def blocos(mono=None):
    s = ""
    for l, n in enumerate(LINHAS):
        for c in range(n):
            x = 50 - n * PASSO / 2 + c * PASSO + (PASSO - LADO) / 2
            y = 23 + l * PASSO
            tom = min(3, max(0, round((x / 100) * 2.2 + l * 0.65 - 0.3)))
            cor = mono or TONS[tom]
            if (l, c) == TOCADO:
                cor = mono or CLARO
                if mono:
                    s += f'<circle cx="{x+11:g}" cy="{y+11:g}" r="8.5" fill="none" stroke="{mono}" stroke-width="4"/>'
                    continue
            s += f'<rect x="{x:g}" y="{y:g}" width="{LADO}" height="{LADO}" rx="{RAIO}" fill="{cor}"/>'
    return s

def folhas(mono=None):
    a, b = (mono, mono) if mono else (FOLHA, FOLHA2)
    return (f'<path d="M48.5 20C33 21 24 13 22 2c13-1 24 5 26.5 18Z" fill="{a}"/>'
            f'<path d="M51.5 20C67 21 76 13 78 2c-13-1-24 5-26.5 18Z" fill="{b}"/>')

def letras():
    t = open(os.path.join(AQUI, "letras.txt"), encoding="utf8").read().splitlines()
    return t[1], t[3]

def svg(vb, corpo, titulo="raspOS"):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" aria-label="{titulo}">{corpo}</svg>\n'

def simbolo(mono=None): return folhas(mono) + blocos(mono)
def em_claro(s): return s.replace(CLARO, "#14181c")
def nome(cor, cor2):
    r, o = letras()
    return f'<path d="{r}" fill="{cor}"/><path transform="translate(202 0)" d="{o}" fill="{cor2}"/>'
def horizontal(cor, cor2, mono=None):
    return svg("0 0 470 124", simbolo(mono) + f'<g transform="translate(128 86)">{nome(cor, cor2)}</g>')
def vertical(cor, cor2):
    return svg("0 0 340 236", f'<g transform="translate(120 0)">{simbolo()}</g><g transform="translate(2 206)">{nome(cor, cor2)}</g>')

if __name__ == "__main__":
    saidas = {
        "simbolo.svg": svg("-12 0 124 124", simbolo()),
        "simbolo-claro.svg": svg("-12 0 124 124", simbolo("#ffffff")),
        "simbolo-escuro.svg": svg("-12 0 124 124", simbolo("#14181c")),
        "logo-fundo-escuro.svg": horizontal("#f4f1f2", "#f25a82"),
        "logo-fundo-claro.svg": em_claro(horizontal("#14181c", "#c92a58")),
        "logo-vertical.svg": vertical("#f4f1f2", "#f25a82"),
        "icone.svg": svg("0 0 160 160", '<rect width="160" height="160" rx="36" fill="#14181c"/>'
                         f'<g transform="translate(30 18)">{simbolo()}</g>'),
    }
    for n, c in saidas.items():
        open(os.path.join(AQUI, n), "w", encoding="utf8", newline="\n").write(c)
