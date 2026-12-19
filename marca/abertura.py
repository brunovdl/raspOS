"""Gera as imagens da abertura gráfica (480x320, RGB565) em overlay/usr/local/share/raspos/abertura.

Precisa de rsvg-convert, ImageMagick e da fonte Cantarell. Rode depois de mudar a logo.
"""
import gzip, json, os, re, shutil, subprocess
from gerar import *
FUNDO, APAGADO = "#14181c", "#2a2327"
X, Y, E = 176, 40, 1.28
DESTINO = os.path.join(AQUI, "..", "overlay", "usr", "local", "share", "raspos")
TEXTOS = {"inicio": "", "primeiro": "Preparando o primeiro uso…", "fim": "Encerrando…"}

def quadro(aceso, texto=""):
    b = blocos() if aceso else re.sub(r'fill="[^"]*"', f'fill="{APAGADO}"', blocos())
    t = f'<text x="240" y="300" font-family="Cantarell" font-size="16" fill="#a9b4bc" text-anchor="middle">{texto}</text>'
    s = svg("0 0 480 320", f'<rect width="480" height="320" fill="{FUNDO}"/><g transform="translate({X} {Y}) scale({E})">'
            f'{folhas()}{b}</g><g transform="translate(158 252) scale(.5)">{nome("#f4f1f2", "#f25a82")}</g>{t}')
    png = subprocess.run(["rsvg-convert", "-w", "480", "-h", "320"], input=s.encode(), capture_output=True, check=True).stdout
    rgb = subprocess.run(["convert", "png:-", "-alpha", "off", "-depth", "8", "rgb:-"], input=png, capture_output=True, check=True).stdout
    out = bytearray()
    for i in range(0, len(rgb), 3):
        r, g, b_ = rgb[i:i + 3]
        out += ((r >> 3) << 11 | (g >> 2) << 5 | b_ >> 3).to_bytes(2, "little")
    assert len(out) == 480 * 320 * 2
    return bytes(out)

def gomos():
    """Retângulos x, y, largura, altura na ordem em que acendem: de baixo para cima."""
    r = []
    for x, y in re.findall(r'<rect x="([\d.]+)" y="([\d.]+)"', blocos()):
        x0, y0 = X + float(x) * E, Y + float(y) * E
        a, b = int(x0), int(y0)
        r.append((a, b, int(x0 + LADO * E) + 1 - a, int(y0 + LADO * E) + 1 - b))
    return sorted(r, key=lambda g: (-g[1], g[0]))

if __name__ == "__main__":
    pasta = os.path.join(DESTINO, "abertura")
    os.makedirs(pasta, exist_ok=True)
    def gravar(n, d):
        with open(os.path.join(pasta, n + ".gz"), "wb") as f:
            f.write(gzip.compress(d, 9, mtime=0))
    gravar("aceso", quadro(True))
    for n, t in TEXTOS.items():
        gravar(n, quadro(False, t))
    with open(os.path.join(pasta, "gomos.json"), "w", newline="\n") as f:
        f.write(json.dumps(gomos()) + "\n")
    shutil.copy(os.path.join(AQUI, "logo-fundo-escuro.svg"), os.path.join(DESTINO, "logo.svg"))
