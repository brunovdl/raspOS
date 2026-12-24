"""Quadro de fotos do raspOS, sem telas: ajustes, coleção, envio pelo Wi-Fi e Google Fotos (Picker API)."""
import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib  # noqa: E402

CASA = os.path.expanduser("~")
FOTOS = f"{CASA}/Imagens/Quadro"  # cópias reduzidas: o original continua onde estava
DADOS = f"{CASA}/.local/share/raspos-quadro"
AJUSTES, GOOGLE = f"{DADOS}/ajustes.json", f"{DADOS}/google.json"
TIPOS = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff")
LADO = 1600            # basta para qualquer tela do Pi e ocupa uns 300 KB
PONTOS = 150_000_000   # acima disso a foto não cabe na memória
ENVIO = 60 << 20       # maior arquivo aceito do celular
LIVRE = 1 << 30        # espaço que sempre sobra no cartão
PADRAO = {"fundo": "fotos", "minutos": 5, "segundos": 10, "transicao": "suave", "hora": True, "noite": True,
          "escurece": 23, "clareia": 7, "noticias_ia": True, "noticias_rh": True}
OPCOES = {"fundo": ("fotos", "lume"), "minutos": (0, 1, 2, 3, 5, 10, 15, 30, 60), "segundos": (5, 10, 15, 30, 60, 300),
          "transicao": ("suave", "zoom", "deslizar", "variar"), "hora": (False, True), "noite": (False, True),
          "escurece": tuple(range(24)), "clareia": tuple(range(24)),
          "noticias_ia": (False, True), "noticias_rh": (False, True)}


class Erro(Exception):
    """Mensagem pronta para mostrar na tela."""


def ler_json(caminho, padrao=None):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def gravar_json(caminho, dados):
    os.makedirs(os.path.dirname(caminho), mode=0o700, exist_ok=True)
    fd = os.open(caminho + ".novo", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with open(fd, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)
    os.replace(caminho + ".novo", caminho)


def ajustes():
    """Ajustes gravados; um valor estranho no arquivo volta ao padrão."""
    d = ler_json(AJUSTES)
    d = d if isinstance(d, dict) else {}
    return {k: d[k] if k in d and d[k] in OPCOES[k] else v for k, v in PADRAO.items()}


def mudar(chave, passo):
    """Próxima opção (passo 1) ou anterior (-1). As horas dão a volta; o resto para no fim."""
    a, o = ajustes(), OPCOES[chave]
    n = o.index(a[chave]) + passo
    a[chave] = o[n % len(o)] if chave in ("escurece", "clareia") else o[min(max(n, 0), len(o) - 1)]
    gravar_json(AJUSTES, a)
    return a


def de_noite(a, hora):
    de, ate = a["escurece"], a["clareia"]
    return a["noite"] and (de <= hora < ate if de <= ate else hora >= de or hora < ate)


def fotos():
    """Coleção do quadro, da mais nova para a mais antiga."""
    try:
        achadas = [(e.stat().st_mtime, e.path) for e in os.scandir(FOTOS)
                   if e.name.lower().endswith(TIPOS) and not e.name.startswith(".")]
    except OSError:
        return []
    return [c for _, c in sorted(achadas, reverse=True)]


def carregar(caminho, larg, alt):
    """Foto já em pé que cabe em larg x alt, sem aumentar as pequenas."""
    tipo, l, a = GdkPixbuf.Pixbuf.get_file_info(caminho)
    if not tipo:
        raise Erro("não é uma foto que eu saiba abrir")
    if l * a > PONTOS:
        raise Erro("a foto é grande demais")
    if l <= larg and a <= alt:
        return GdkPixbuf.Pixbuf.new_from_file(caminho).apply_embedded_orientation()
    return GdkPixbuf.Pixbuf.new_from_file_at_scale(caminho, larg, alt, True).apply_embedded_orientation()


def adicionar(origem, chave=None):
    """Põe uma cópia reduzida na coleção. Devolve True se é nova; a mesma foto não entra duas vezes."""
    if not chave:
        with open(origem, "rb") as f:
            chave = hashlib.file_digest(f, "sha256").hexdigest()[:24]
    destino = f"{FOTOS}/{chave}.jpg"
    if os.path.exists(destino):
        return False
    os.makedirs(FOTOS, exist_ok=True)
    if shutil.disk_usage(FOTOS).free < LIVRE:
        raise Erro("falta espaço no cartão")
    try:
        p = carregar(origem, LADO, LADO)
        if p.get_has_alpha():  # o JPEG não tem transparência
            p = p.composite_color_simple(p.get_width(), p.get_height(), GdkPixbuf.InterpType.NEAREST, 255, 8, 0x14181c, 0x14181c)
        parte = f"{FOTOS}/.{chave}.parte"
        try:
            p.savev(parte, "jpeg", ["quality"], ["88"])
            os.replace(parte, destino)
        finally:
            if os.path.exists(parte):
                os.unlink(parte)
    except GLib.Error as e:
        print("quadro:", e, flush=True)
        raise Erro("não consegui ler a foto") from e
    return True


def ip_local():
    """Endereço do Pi na rede; nada é enviado."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError as e:
            raise Erro("o Pi está sem rede") from e


# ---------- Página para o celular ----------
ESTILO = """<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Quadro do raspOS</title><style>body{font:17px/1.5 system-ui,sans-serif;background:#14181c;color:#edeff1;margin:0 auto;padding:24px 18px;max-width:520px}
h1{font-size:24px;margin:0 0 8px}p{color:#c3ccd2}label.b,button{display:block;width:100%;box-sizing:border-box;text-align:center;background:#2f6fce;color:#fff;border:0;border-radius:12px;padding:16px;font:600 18px system-ui;margin:18px 0}
ol{padding-left:22px;color:#c3ccd2}li{margin:8px 0}textarea{width:100%;box-sizing:border-box;min-height:130px;background:#0c0f11;color:#edeff1;border:1px solid #4a5661;border-radius:10px;padding:10px;font:14px monospace}
input[type=file]{position:absolute;opacity:0;width:1px;height:1px}input:focus-visible+label{outline:3px solid #fff}progress{width:100%;height:14px}a{color:#8fbaff}</style>"""
PAGINA_FOTOS = ESTILO + """<h1>Fotos para o Quadro</h1><p>Escolha as fotos neste celular. Elas vão direto para o Pi, pelo Wi-Fi.</p>
<input type="file" id="f" accept="image/jpeg,image/png" multiple><label class="b" for="f">Escolher fotos</label>
<progress id="p" value="0" max="1" hidden></progress><p id="t" role="status"></p><script>
const f=document.getElementById('f'),p=document.getElementById('p'),t=document.getElementById('t');
async function menor(a){try{const i=await createImageBitmap(a,{imageOrientation:'from-image'}),e=Math.min(1,1600/Math.max(i.width,i.height));
const c=document.createElement('canvas');c.width=Math.round(i.width*e);c.height=Math.round(i.height*e);c.getContext('2d').drawImage(i,0,0,c.width,c.height);i.close();
return await new Promise(r=>c.toBlob(b=>r(b||a),'image/jpeg',.9))}catch(e){return a}}
f.onchange=async()=>{const l=[...f.files];if(!l.length)return;f.disabled=true;p.hidden=false;let ok=0,ja=0,ruim=0,motivo='';
for(let n=0;n<l.length;n++){t.textContent='Enviando '+(n+1)+' de '+l.length+'…';p.value=n/l.length;
try{const r=await fetch(location.href,{method:'POST',body:await menor(l[n]),headers:{'Content-Type':'application/octet-stream'}});const d=await r.json();
if(d.erro){ruim++;motivo=d.erro}else d.nova?ok++:ja++}catch(e){ruim++;motivo='a tela de envio foi fechada no Pi ou o Wi-Fi caiu'}}
p.value=1;f.disabled=false;f.value='';t.textContent=ok+(ok==1?' foto adicionada.':' fotos adicionadas.')+(ja?' '+ja+' já estavam no quadro.':'')+(ruim?' '+ruim+' não entraram: '+motivo+'.':'')};
</script>"""
PAGINA_GOOGLE = ESTILO + """<h1>Autorização do Google</h1><ol><li>Crie um projeto em <a href="https://console.cloud.google.com/projectcreate" target="_blank" rel="noreferrer">console.cloud.google.com</a>.</li><li>Ative nele a <a href="https://console.cloud.google.com/apis/library/photospicker.googleapis.com" target="_blank" rel="noreferrer">Google Photos Picker API</a>.</li><li>Configure o <a href="https://console.cloud.google.com/auth/overview" target="_blank" rel="noreferrer">login do app</a> como Externo e inclua seu email em Público-alvo, nos usuários de teste.</li><li>Em <a href="https://console.cloud.google.com/auth/clients" target="_blank" rel="noreferrer">Clientes</a>, crie um do tipo App para computador e baixe o arquivo JSON.</li><li>Escolha esse arquivo aqui, ou cole o conteúdo dele.</li></ol>
<input type="file" id="f" accept=".json,application/json"><label class="b" for="f">Escolher o arquivo</label>
<textarea id="c" aria-label="Conteúdo do arquivo" spellcheck="false" autocomplete="off"></textarea><button id="b">Enviar ao Pi</button><p id="t" role="status"></p><script>
const f=document.getElementById('f'),c=document.getElementById('c'),t=document.getElementById('t');f.onchange=async()=>{if(f.files[0])c.value=await f.files[0].text()};
document.getElementById('b').onclick=async()=>{try{const r=await fetch(location.href,{method:'POST',body:c.value,headers:{'Content-Type':'application/octet-stream'}});const d=await r.json();
t.textContent=d.erro?'Não deu: '+d.erro+'.':'Pronto. Continue na tela do Pi.';if(!d.erro)c.value=''}catch(e){t.textContent='O Pi não respondeu. A tela dele ainda mostra o código?'}};
</script>"""


class Celular:
    """Página na rede local, em um endereço secreto, só enquanto a tela mostra o QR code."""

    def __init__(self, pagina, receber, limite):
        segredo = "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(12))  # sem letras parecidas: pode ser digitado
        caminho = f"/{segredo}"
        vez = threading.Lock()  # uma foto por vez: reduzir duas juntas gastaria memória demais

        class Pedido(BaseHTTPRequestHandler):
            timeout = 60

            def certo(self):
                if hmac.compare_digest(self.path.encode(), caminho.encode()):
                    return True
                self.send_error(404)
                return False

            def responder(self, corpo, tipo):
                corpo = corpo.encode()
                self.send_response(200)
                for k, v in (("Content-Type", tipo), ("Content-Length", str(len(corpo))), ("Cache-Control", "no-store"),
                             ("Referrer-Policy", "no-referrer"), ("X-Content-Type-Options", "nosniff")):
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(corpo)

            def do_GET(self):
                if self.certo():
                    self.responder(pagina, "text/html; charset=utf-8")

            def do_POST(self):
                if not self.certo():
                    return
                # Um site aberto no celular não consegue mandar este tipo sem pedir licença antes, e a licença não vem
                if self.headers.get("Content-Type") != "application/octet-stream":
                    return self.send_error(415)
                try:
                    tamanho = int(self.headers.get("Content-Length", ""))
                except ValueError:
                    return self.send_error(411)
                if not 0 < tamanho <= limite:
                    self.close_connection = True
                    return self.responder(json.dumps({"erro": "o arquivo está vazio ou é grande demais"}), "application/json")
                try:
                    with vez, tempfile.NamedTemporaryFile(prefix="raspos-quadro-") as f:
                        falta = tamanho
                        while falta:
                            parte = self.rfile.read(min(falta, 1 << 18))
                            if not parte:
                                return None
                            f.write(parte)
                            falta -= len(parte)
                        f.flush()
                        r = receber(f.name)
                except Erro as e:
                    r = {"erro": str(e)}
                except OSError as e:
                    print("quadro:", e, flush=True)
                    r = {"erro": "o Pi não conseguiu guardar"}
                self.responder(json.dumps(r), "application/json")
                return None

            def log_message(self, *_a):
                pass
        self.servidor = ThreadingHTTPServer((ip_local(), 0), Pedido)
        self.servidor.daemon_threads = True
        self.url = f"http://{self.servidor.server_address[0]}:{self.servidor.server_address[1]}{caminho}"
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def fechar(self):
        def parar():
            self.servidor.shutdown()
            self.servidor.server_close()
        threading.Thread(target=parar, daemon=True).start()


# ---------- Google Fotos ----------
CONTA = "https://accounts.google.com/o/oauth2/v2/auth"
FICHA = "https://oauth2.googleapis.com/token"
PICKER = "https://photospicker.googleapis.com/v1"
ESCOPO = "https://www.googleapis.com/auth/photospicker.mediaitems.readonly"
SITES_DE_FOTO = (".googleusercontent.com",)


class Vencido(Erro):
    """O Google não aceita mais o acesso: é preciso entrar de novo."""


def pedir(url, dados=None, ficha=None, metodo=None, forma=False):
    """Pedido JSON ao Google. Erros viram uma frase; o corpo do erro nunca vai para o registro (pode ter chaves)."""
    cab = {"Authorization": f"Bearer {ficha}"} if ficha else {}
    corpo = None
    if dados is not None:
        corpo = urllib.parse.urlencode(dados).encode() if forma else json.dumps(dados).encode()
        cab["Content-Type"] = "application/x-www-form-urlencoded" if forma else "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, corpo, cab, method=metodo), timeout=30) as r:
            return json.loads(r.read(8 << 20) or b"{}")
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(e.read(1 << 16))
        except ValueError:
            d = {}
        erro = d.get("error") if isinstance(d, dict) else None
        codigo = erro if isinstance(erro, str) else (erro or {}).get("status", "")
        print("google:", e.code, codigo, flush=True)
        if codigo == "invalid_grant" or e.code == 401:
            raise Vencido("o acesso ao Google venceu") from e
        if codigo in ("invalid_client", "unauthorized_client"):
            raise Erro("o Google não reconheceu a autorização") from e
        if codigo == "PERMISSION_DENIED":
            raise Erro("falta ativar a Google Photos Picker API no projeto do Google") from e
        if codigo == "FAILED_PRECONDITION":
            raise Erro("esta conta não tem o Google Fotos ativo") from e
        if e.code == 429 or codigo == "RESOURCE_EXHAUSTED":
            raise Erro("o Google pediu para esperar um pouco") from e
        raise Erro(f"o Google respondeu com o erro {e.code}") from e
    except (OSError, ValueError) as e:
        print("google:", type(e).__name__, flush=True)
        raise Erro("não consegui falar com o Google") from e


def google():
    d = ler_json(GOOGLE)
    return d if isinstance(d, dict) else {}


def guardar_cliente(caminho):
    """Recebe o client_secret….json do tipo "App para computador"."""
    d = ler_json(caminho)
    c = d.get("installed") if isinstance(d, dict) else None
    if not isinstance(c, dict) and isinstance(d, dict) and "web" in d:
        raise Erro("esse arquivo é do tipo Aplicativo da Web; crie um do tipo App para computador")
    if not isinstance(c, dict) or not re.fullmatch(r"[\w.-]+\.apps\.googleusercontent\.com", str(c.get("client_id", ""))) \
            or not isinstance(c.get("client_secret"), str):
        raise Erro("esse não parece ser o arquivo do Google")
    gravar_json(GOOGLE, {"client_id": c["client_id"], "client_secret": c["client_secret"]})
    return {"nova": True}


def esquecer(tudo=False):
    """Sai da conta. Com tudo, apaga também a autorização. As fotos já baixadas ficam."""
    g = google()
    if g.get("refresh_token"):
        try:
            pedir("https://oauth2.googleapis.com/revoke", {"token": g.pop("refresh_token")}, forma=True)
        except Erro:
            pass  # sem internet: o acesso sai daqui, e a pessoa pode retirá-lo na conta Google
    if tudo:
        if os.path.exists(GOOGLE):
            os.unlink(GOOGLE)
    else:
        gravar_json(GOOGLE, g)


class Entrada:
    """Login no navegador do Pi: o Google devolve o código para uma porta que só este aparelho alcança."""

    def __init__(self, pronto):
        g = google()
        segredo, estado = secrets.token_urlsafe(48), secrets.token_urlsafe(24)
        eu = self

        class Volta(BaseHTTPRequestHandler):
            timeout = 20

            def do_GET(self):
                q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query))
                if not hmac.compare_digest(q.get("state", "").encode(), estado.encode()):
                    return self.send_error(404)
                try:
                    if "code" not in q:
                        raise Erro("o acesso não foi permitido no Google")
                    r = pedir(FICHA, {"grant_type": "authorization_code", "code": q["code"], "client_id": g["client_id"],
                                      "client_secret": g["client_secret"], "redirect_uri": eu.volta, "code_verifier": segredo}, forma=True)
                    if ESCOPO not in r.get("scope", ESCOPO).split():
                        raise Erro("faltou marcar a permissão do Google Fotos")
                    if "refresh_token" not in r:
                        raise Erro("o Google não deu um acesso duradouro")
                    gravar_json(GOOGLE, {**g, "refresh_token": r["refresh_token"]})
                    texto, erro = "Conectado. Você já pode fechar esta página e voltar ao Quadro.", None
                except Erro as e:
                    erro = str(e)
                    texto = f"Não deu: {erro}."
                corpo = (ESTILO + f"<h1>Quadro do raspOS</h1><p>{html.escape(texto)}</p>").encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)
                pronto(erro)
                return None

            def log_message(self, *_a):
                pass
        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Volta)
        self.servidor.daemon_threads = True
        self.volta = f"http://127.0.0.1:{self.servidor.server_address[1]}"
        desafio = base64.urlsafe_b64encode(hashlib.sha256(segredo.encode()).digest()).rstrip(b"=").decode()
        self.url = CONTA + "?" + urllib.parse.urlencode({
            "client_id": g["client_id"], "redirect_uri": self.volta, "response_type": "code", "scope": ESCOPO, "state": estado,
            "code_challenge": desafio, "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent"})
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    fechar = Celular.fechar


def segundos(texto, padrao):
    try:
        return float(str(texto).rstrip("s"))
    except ValueError:
        return padrao


class SemDesvio(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_a):
        return None  # a ficha de acesso não pode seguir para outro site


class Escolha:
    """Uma rodada: abre a sessão, espera a pessoa escolher no celular e baixa as fotos."""

    def __init__(self):
        self.ficha, self.vale, self.parar = None, 0, threading.Event()
        self.sessao = pedir(f"{PICKER}/sessions", {}, self.acesso())
        self.url = self.sessao["pickerUri"]
        if urllib.parse.urlsplit(self.url).scheme != "https":
            raise Erro("o Google devolveu um endereço estranho")

    def acesso(self):
        if time.monotonic() > self.vale:
            g = google()
            if not g.get("refresh_token"):
                raise Vencido("falta entrar na conta do Google")
            r = pedir(FICHA, {"grant_type": "refresh_token", "refresh_token": g["refresh_token"],
                              "client_id": g["client_id"], "client_secret": g["client_secret"]}, forma=True)
            self.ficha, self.vale = r["access_token"], time.monotonic() + r.get("expires_in", 3600) - 300
        return self.ficha

    def esperar(self):
        """True quando a pessoa conclui; False se a tela foi fechada."""
        endereco = f"{PICKER}/sessions/{urllib.parse.quote(self.sessao['id'], safe='')}"
        c = self.sessao.get("pollingConfig", {})
        fim, falhas = time.monotonic() + segundos(c.get("timeoutIn"), 1800), 0
        while not self.parar.wait(min(30, max(2, segundos(c.get("pollInterval"), 5)))):
            if time.monotonic() > fim:
                raise Erro("o tempo para escolher acabou")
            try:
                s, falhas = pedir(endereco, ficha=self.acesso()), 0
            except Vencido:
                raise
            except Erro:
                falhas += 1  # o Wi-Fi pode piscar enquanto a pessoa escolhe
                if falhas > 5:
                    raise
                continue
            if s.get("mediaItemsSet"):
                return True
            c = s.get("pollingConfig", c)
        return False

    def itens(self):
        achados, pagina = [], ""
        while True:
            q = {"sessionId": self.sessao["id"], "pageSize": 100, **({"pageToken": pagina} if pagina else {})}
            r = pedir(f"{PICKER}/mediaItems?{urllib.parse.urlencode(q)}", ficha=self.acesso())
            achados += r.get("mediaItems", [])
            pagina = r.get("nextPageToken")
            if not pagina:
                return achados

    def baixar(self, avisar):
        """Baixa as escolhidas. Devolve {novas, repetidas, videos, falhas}."""
        r = {"novas": 0, "repetidas": 0, "videos": 0, "falhas": 0}
        todos = self.itens()
        lista = [i for i in todos if i.get("type") == "PHOTO"]
        r["videos"] = len(todos) - len(lista)
        abridor = urllib.request.build_opener(SemDesvio)
        for n, i in enumerate(lista):
            if self.parar.is_set():
                break
            avisar(n, len(lista))
            chave = "g" + hashlib.sha256(str(i.get("id")).encode()).hexdigest()[:23]
            if os.path.exists(f"{FOTOS}/{chave}.jpg"):
                r["repetidas"] += 1
                continue
            base = i.get("mediaFile", {}).get("baseUrl", "")
            u = urllib.parse.urlsplit(base)
            if u.scheme != "https" or not (u.hostname or "").endswith(SITES_DE_FOTO):
                r["falhas"] += 1
                continue
            for vez in range(3):
                try:
                    with tempfile.NamedTemporaryFile(prefix="raspos-quadro-") as f:
                        p = urllib.request.Request(f"{base}=w{LADO}-h{LADO}", headers={"Authorization": f"Bearer {self.acesso()}"})
                        with abridor.open(p, timeout=30) as resposta:
                            while parte := resposta.read(1 << 18):
                                f.write(parte)
                                if f.tell() > ENVIO:
                                    raise Erro("arquivo grande demais")
                        f.flush()
                        r["novas" if adicionar(f.name, chave) else "repetidas"] += 1
                    break
                except Vencido:
                    raise
                except Erro as e:
                    if "espaço" in str(e):
                        raise
                    r["falhas"] += 1
                    break
                except OSError as e:
                    print("google: foto", type(e).__name__, getattr(e, "code", ""), flush=True)
                    if vez == 2 or self.parar.wait(2):
                        r["falhas"] += 1
                        break
        return r

    def fechar(self):
        """Encerra a sessão no Google, em segundo plano."""
        self.parar.set()

        def apagar():
            try:
                pedir(f"{PICKER}/sessions/{urllib.parse.quote(self.sessao['id'], safe='')}", ficha=self.acesso(), metodo="DELETE")
            except Erro:
                pass  # vence sozinha
        threading.Thread(target=apagar, daemon=True).start()


if __name__ == "__main__":
    sys.exit(__doc__)
