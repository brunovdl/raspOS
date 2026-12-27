#!/usr/bin/python3
"""Email do raspOS sem as telas: contas, IMAP, SMTP e a cópia local das mensagens recentes.

Uso: correio.py verificar   procura mensagens novas em todas as contas e grava o aviso que a barra mostra
     correio.py lume        atende um pedido do Lume (JSON na entrada, JSON na saída)
"""
import base64
import contextlib
import email
import email.header
import email.message
import email.policy
import email.utils
import hashlib
import html
import html.parser
import imaplib
import json
import mimetypes
import os
import re
import smtplib
import socket
import sqlite3
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

PASTA = os.path.expanduser("~/.local/share/raspos-email")
CONTAS = f"{PASTA}/contas.json"  # tem as senhas: só o dono lê
AVISOS = f"{PASTA}/avisos.json"
ESCRITAS = f"{PASTA}/escritas.json"  # mensagens que estavam sendo escritas quando o app fechou
BANCO = f"{PASTA}/correio.db"
DESFAZER = f"{PASTA}/lume-desfazer.json"  # para onde foram as mensagens que o Lume levou, para poder devolver
MENSAGENS = os.path.expanduser("~/.cache/raspos-email")
LIMITE_CACHE = 150 << 20
LIMITE_TEXTO = 30000
LIMITE_ANEXOS = 20 << 20  # os provedores recusam por volta de 25 MB, já codificados
ESPERA = 20
imaplib._MAXLINE = 10_000_000  # caixas enormes devolvem buscas em uma linha só

# Papéis das pastas, na ordem do menu
PAPEIS = {"entrada": "Entrada", "estrela": "Com estrela", "enviados": "Enviados", "rascunhos": "Rascunhos",
          "arquivo": "Arquivo", "lixeira": "Lixeira", "spam": "Spam"}
MARCAS = {"\\sent": "enviados", "\\drafts": "rascunhos", "\\trash": "lixeira", "\\junk": "spam",
          "\\archive": "arquivo", "\\all": "arquivo"}
NOMES = {"enviados": ("sent", "sent items", "sent messages", "sent mail", "enviados", "enviadas", "itens enviados",
                      "mensagens enviadas"),
         "rascunhos": ("drafts", "draft", "rascunhos", "rascunho"),
         "lixeira": ("trash", "deleted", "deleted items", "deleted messages", "lixeira", "lixo", "itens excluídos"),
         "spam": ("spam", "junk", "junk e-mail", "junk email", "bulk mail", "lixo eletrônico", "quarentena"),
         "arquivo": ("archive", "archives", "arquivo", "arquivados", "arquivo morto")}

PROVEDORES = {
    "gmail": {"nome": "Gmail", "imap": ("imap.gmail.com", 993), "smtp": ("smtp.gmail.com", 465),
              "senha": "https://myaccount.google.com/apppasswords", "guarda_enviados": True,
              "ajuda": "O Gmail pede uma senha de app: 16 letras, só para este aparelho. Aponte a câmera do celular "
                       "para criar a sua. Se o Google disser que não está disponível, ative antes a verificação em duas etapas."},
    "yahoo": {"nome": "Yahoo", "imap": ("imap.mail.yahoo.com", 993), "smtp": ("smtp.mail.yahoo.com", 465),
              "senha": "https://login.yahoo.com/account/security",
              "ajuda": "O Yahoo pede uma senha de app, só para este aparelho. Aponte a câmera do celular e procure "
                       "“Senha de app” na segurança da conta."},
    "icloud": {"nome": "iCloud", "imap": ("imap.mail.me.com", 993), "smtp": ("smtp.mail.me.com", 587),
               "senha": "https://account.apple.com/account/manage",
               "ajuda": "O iCloud pede uma senha de app, só para este aparelho. Aponte a câmera do celular e procure "
                        "“Senhas de app” na conta Apple."},
}
DOMINIOS = {"gmail.com": "gmail", "googlemail.com": "gmail", "icloud.com": "icloud", "me.com": "icloud", "mac.com": "icloud",
            "yahoo.com": "yahoo", "yahoo.com.br": "yahoo", "ymail.com": "yahoo", "rocketmail.com": "yahoo"}
MICROSOFT = ("outlook.", "hotmail.", "live.", "msn.")
SERVIDORES = {"uol.com.br": (("imap.uol.com.br", 993), ("smtps.uol.com.br", 465)),
              "bol.com.br": (("imap.bol.com.br", 993), ("smtps.bol.com.br", 465)),
              "terra.com.br": (("imap.terra.com.br", 993), ("smtp.terra.com.br", 587))}


class Erro(Exception):
    """Falha já explicada em português, pronta para a tela."""


class SemRede(Erro):
    pass


class SenhaRecusada(Erro):
    pass


def explicar(e):
    if isinstance(e, Erro):
        return e
    if isinstance(e, ssl.SSLCertVerificationError):
        return Erro("O servidor não provou quem é (certificado inválido). Por segurança, a conexão foi recusada.")
    if isinstance(e, socket.gaierror):
        return SemRede("Não achei o servidor. Confira a internet e o endereço.")
    if isinstance(e, (TimeoutError, socket.timeout)):
        return SemRede("O servidor demorou demais para responder.")
    if isinstance(e, smtplib.SMTPAuthenticationError):
        return SenhaRecusada("O servidor de envio recusou o email ou a senha.")
    if isinstance(e, smtplib.SMTPRecipientsRefused):
        return Erro("O servidor recusou o destinatário: " + ", ".join(e.recipients))
    if isinstance(e, smtplib.SMTPResponseException):
        t = e.smtp_error.decode("utf-8", "replace") if isinstance(e.smtp_error, bytes) else str(e.smtp_error)
        return Erro(f"O servidor recusou o envio: {t[:160]}")
    if isinstance(e, (OSError, imaplib.IMAP4.abort, smtplib.SMTPServerDisconnected)):
        return SemRede("Sem conexão com o servidor de email.")
    if isinstance(e, imaplib.IMAP4.error):
        t = e.args[0] if e.args else ""
        return Erro("O servidor de email recusou: " + (t.decode("utf-8", "replace") if isinstance(t, bytes) else str(t))[:160])
    return Erro(f"Algo deu errado: {e}")


# Arquivos locais
def preparar():
    for p in (PASTA, MENSAGENS):
        os.makedirs(p, mode=0o700, exist_ok=True)
        os.chmod(p, 0o700)


def ler_json(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def gravar_json(caminho, dados):
    preparar()
    novo = f"{caminho}.{os.getpid()}"
    with os.fdopen(os.open(novo, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(novo, caminho)


def contas():
    return ler_json(CONTAS, [])


def gravar_avisos(novas, ultima=None):
    d = {"novas": novas, "ultima": ultima or ""}
    if ler_json(AVISOS, None) != d:
        gravar_json(AVISOS, d)


@contextlib.contextmanager
def banco():
    preparar()
    c = sqlite3.connect(BANCO, timeout=15)
    c.row_factory = sqlite3.Row
    try:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS pastas (conta TEXT, nome TEXT, papel TEXT, validade INTEGER, PRIMARY KEY (conta, nome));
            CREATE TABLE IF NOT EXISTS msgs (conta TEXT, pasta TEXT, uid INTEGER, de TEXT, endereco TEXT, para TEXT, assunto TEXT,
                data INTEGER, lida INTEGER, estrela INTEGER, anexo INTEGER, tamanho INTEGER, PRIMARY KEY (conta, pasta, uid));
            CREATE TABLE IF NOT EXISTS vistos (conta TEXT PRIMARY KEY, uid INTEGER);""")
        with c:
            yield c
    finally:
        c.close()


# Descobrir os servidores
def provedor(endereco):
    return DOMINIOS.get(endereco.rpartition("@")[2].lower())


def da_microsoft(endereco):
    return endereco.rpartition("@")[2].lower().startswith(MICROSOFT)


def descobrir(endereco):
    """(imap, smtp) do domínio: os conhecidos, a lista pública do Thunderbird (só recebe o domínio) ou o palpite comum."""
    dominio = endereco.rpartition("@")[2].lower()
    p = PROVEDORES.get(DOMINIOS.get(dominio))
    if p:
        return p["imap"], p["smtp"]
    if dominio in SERVIDORES:
        return SERVIDORES[dominio]
    if re.fullmatch(r"[a-z0-9.-]+", dominio):
        try:
            with urllib.request.urlopen(f"https://autoconfig.thunderbird.net/v1.1/{dominio}", timeout=10) as r:
                x = ET.fromstring(r.read(200000))
            pares = []
            for tag, tipo in (("incomingServer", "imap"), ("outgoingServer", "smtp")):
                s = next(s for s in x.iter(tag) if s.get("type") == tipo and s.findtext("socketType") in ("SSL", "STARTTLS"))
                pares.append((s.findtext("hostname").replace("%EMAILDOMAIN%", dominio), int(s.findtext("port"))))
            return tuple(pares)
        except (OSError, ET.ParseError, StopIteration, ValueError, AttributeError):
            pass
    return (f"imap.{dominio}", 993), (f"smtp.{dominio}", 465)


# Texto das mensagens
def decodificar(valor):
    """Cabeçalho em texto, mesmo quando vem malformado."""
    try:
        partes = email.header.decode_header(str(valor or ""))
        t = "".join(p if isinstance(p, str) else em_texto(p, c) for p, c in partes)
    except (email.errors.HeaderParseError, ValueError):
        t = str(valor)
    return re.sub(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+", " ", t).strip()


def em_texto(dados, codificacao=None):
    for c in (codificacao, "utf-8", "cp1252"):
        try:
            if c:
                return dados.decode(c)
        except (LookupError, UnicodeDecodeError):
            pass
    return dados.decode("latin-1")


def enderecos(valores):
    """[(nome, email)] de cabeçalhos ainda codificados: o nome só é traduzido depois de separar os endereços."""
    return [(decodificar(n), e) for n, e in email.utils.getaddresses([str(v) for v in valores if v]) if e]


ABRE, MEIO, FECHA = "\x02", "\x03", "\x04"  # link dentro do texto: ABRE url MEIO texto FECHA
INVISIVEIS = re.compile(r"[\u00ad\u034f\u200b-\u200f\u2060\ufeff\u202a-\u202e\u2066-\u2069]|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class SoTexto(html.parser.HTMLParser):
    """HTML do email em texto corrido, com os links marcados e sem o que o remetente escondeu."""
    BLOCOS = {"p", "div", "br", "tr", "table", "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "hr", "section",
              "article", "header", "footer", "pre", "center"}
    FORA = {"script", "style", "head", "title", "noscript", "template", "svg", "object"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.saida, self.pular, self.fundo, self.link = [], None, 0, None

    def handle_starttag(self, tag, attrs):
        if self.pular:
            self.fundo += tag == self.pular
            return
        a = dict(attrs)
        estilo = re.sub(r"\s", "", a.get("style") or "").lower()
        vazia = tag in ("br", "img", "hr", "meta", "link", "input", "col", "area", "base", "wbr")
        if not vazia and (tag in self.FORA or "display:none" in estilo or "max-height:0" in estilo.replace("max-height:0.", "")):
            self.pular, self.fundo = tag, 1
        elif tag == "a" and (a.get("href") or "").strip().lower().startswith(("http://", "https://", "mailto:")):
            self.fim_link()
            self.link = (a["href"].strip(), len(self.saida))
        elif tag == "img" and (a.get("alt") or "").strip():
            self.saida.append(a["alt"])
        elif tag == "li":
            self.saida.append("\n• ")
        elif tag in ("td", "th"):
            self.saida.append(" ")
        elif tag in self.BLOCOS:
            self.saida.append("\n\n" if tag in ("p", "table", "h1", "h2", "h3") else "\n")

    def handle_endtag(self, tag):
        if self.pular:
            self.fundo -= tag == self.pular
            if self.fundo <= 0:
                self.pular = None
        elif tag == "a":
            self.fim_link()
        elif tag in self.BLOCOS and tag != "br":
            self.saida.append("\n\n" if tag in ("p", "h1", "h2", "h3") else "\n")

    def fim_link(self):
        if self.link:
            url, i = self.link
            texto = " ".join("".join(self.saida[i:]).split())
            del self.saida[i:]
            if texto:
                url = INVISIVEIS.sub("", url).replace("\n", "").replace("\r", "")
                self.saida.append(f"{ABRE}{url}{MEIO}{texto}{FECHA}")
            self.link = None

    def handle_data(self, dados):
        if not self.pular:
            self.saida.append(re.sub(r"\s+", " ", INVISIVEIS.sub("", dados)))

    def texto(self):
        self.fim_link()
        return "".join(self.saida)


def limpar(texto):
    linhas = [re.sub(r"[ \t\xa0]+", " ", l).strip() for l in texto.replace("\r\n", "\n").split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(linhas)).strip()


def de_html(codigo):
    p = SoTexto()
    p.feed(codigo)
    p.close()
    return limpar(p.texto())


def de_simples(texto):
    """Texto puro: os endereços da web viram links curtos."""
    def curto(m):
        url = m.group(0).rstrip(").,;:!?>]”’'\"")
        resto = m.group(0)[len(url):]
        return f"{ABRE}{url}{MEIO}{url if len(url) < 45 else url[:42] + '…'}{FECHA}{resto}"
    return re.sub(r"https?://[^\s<>\x02-\x04]+", curto, limpar(INVISIVEIS.sub("", texto)))


def sem_links(texto):
    return re.sub(f"{ABRE}[^{MEIO}]*{MEIO}([^{FECHA}]*){FECHA}", r"\1", texto)


def pedacos(parte):
    """[(tipo, texto)] do corpo. Entre versões da mesma mensagem, fica a HTML, que costuma ser a completa."""
    if parte.get_content_maintype() == "multipart" and not parte.is_multipart():  # malformada: sem as partes
        return [("plain", em_texto(parte.get_payload(decode=True) or b""))]
    if parte.get_content_type() == "multipart/alternative":
        opcoes = [pedacos(p) for p in parte.get_payload()]
        com = [o for o in opcoes if any(t == "html" and v.strip() for t, v in o)]
        return com[-1] if com else next((o for o in opcoes if o), [])
    if parte.get_content_maintype() == "multipart":
        return [x for p in parte.get_payload() for x in pedacos(p)]
    if parte.get_content_type() in ("text/plain", "text/html") and not parte.get_filename() \
            and parte.get_content_disposition() != "attachment":
        return [(parte.get_content_subtype(), em_texto(parte.get_payload(decode=True) or b"", parte.get_content_charset()))]
    return []


def folhas(parte):
    if parte.get_content_maintype() == "multipart":
        for p in parte.get_payload() if parte.is_multipart() else ():
            yield from folhas(p)
    else:
        yield parte


def conteudo(parte):
    if parte.get_content_maintype() == "message" and parte.is_multipart():
        return parte.get_payload(0).as_bytes()
    return parte.get_payload(decode=True) or b""


def nome_seguro(nome, tipo=""):
    nome = re.sub(r'[\\/:*?"<>|]', "_", decodificar(nome).replace("\\", "/").rsplit("/", 1)[-1]).strip(" .")
    if not nome:
        nome = "anexo" + (mimetypes.guess_extension(tipo) or "")
    raiz, ext = os.path.splitext(nome)
    return raiz[:80] + ext[:12]


class Mensagem:
    """Uma mensagem completa, já separada em texto e anexos."""

    def __init__(self, dados):
        self.m = email.message_from_bytes(dados)
        self.corpo = pedacos(self.m)
        self.html = "".join(v for t, v in self.corpo if t == "html")
        self.texto = "\n\n".join(filter(None, (de_html(v) if t == "html" else de_simples(v) for t, v in self.corpo)))
        self.cortada = len(self.texto) > LIMITE_TEXTO
        if self.cortada:
            corte = self.texto[:LIMITE_TEXTO]
            if corte.rfind(ABRE) > corte.rfind(FECHA):  # não corta no meio de um link
                corte = corte[:corte.rfind(ABRE)]
            self.texto = corte
        self.de = (enderecos([self.m.get("From")]) or [("", "")])[0]
        self.responder = enderecos([self.m.get("Reply-To")]) or ([self.de] if self.de[1] else [])
        self.para = enderecos(self.m.get_all("To", []))
        self.cc = enderecos(self.m.get_all("Cc", []))
        self.assunto = decodificar(self.m.get("Subject"))
        self.id = (self.m.get("Message-ID") or "").strip()
        self.referencias = " ".join((self.m.get("References") or "").split())
        self.imagens = bool(re.search(r"<img[^>]+src\s*=\s*[\"']?https?:", self.html, re.I))
        self.anexos = []
        for p in folhas(self.m):
            if p.get_content_type() in ("text/plain", "text/html") and not p.get_filename() \
                    and p.get_content_disposition() != "attachment":
                continue
            d = conteudo(p)
            cid = (p.get("Content-ID") or "").strip("<> ")
            if cid and f"cid:{cid}" in self.html and len(d) < 30000:
                continue  # logotipos e enfeites da assinatura
            self.anexos.append({"nome": nome_seguro(p.get_filename() or p.get_param("name") or "", p.get_content_type()),
                                "tipo": p.get_content_type(), "tamanho": len(d), "parte": p})

    def original(self):
        """Página para o navegador: sem scripts nem formulários, com as imagens da própria mensagem embutidas."""
        corpo = self.html or f"<pre style='white-space:pre-wrap;font:16px sans-serif'>{html.escape(sem_links(self.texto))}</pre>"
        for p in folhas(self.m):
            cid = (p.get("Content-ID") or "").strip("<> ")
            if cid and f"cid:{cid}" in corpo and p.get_content_maintype() == "image":
                corpo = corpo.replace(f"cid:{cid}", f"data:{p.get_content_type()};base64,{base64.b64encode(conteudo(p)).decode()}")
        corpo = re.sub(r"<(/?)meta", r"<\1x-meta", corpo, flags=re.I)  # um meta refresh levaria o navegador a outro site sozinho
        return ("<!DOCTYPE html><meta charset=utf-8><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; "
                "img-src data: https: http:; style-src 'unsafe-inline' https:; font-src https: data:; form-action 'none'; base-uri 'none'\">"
                "<meta name=referrer content=no-referrer><meta name=viewport content='width=device-width'>"
                f"<title>{html.escape(self.assunto or 'Mensagem')}</title>" + corpo)


# Nomes de pasta em UTF-7 modificado (RFC 3501)
def de_utf7(nome):
    return re.sub(r"&([^-]*)-", lambda m: "&" if not m[1] else base64.b64decode(
        m[1].replace(",", "/") + "=" * (-len(m[1]) % 4)).decode("utf-16-be", "replace"), nome)


def para_utf7(nome):
    return re.sub(r"&|[^\x20-\x7e]+", lambda m: "&-" if m[0] == "&" else
                  "&" + base64.b64encode(m[0].encode("utf-16-be")).decode().rstrip("=").replace("/", ",") + "-", nome)


def aspas(nome):
    return '"' + para_utf7(nome).replace("\\", "\\\\").replace('"', '\\"') + '"'


def respostas(dados):
    """[(atributos, literal)] de um FETCH: junta o que o servidor manda antes e depois do literal."""
    itens = []
    for d in dados or []:
        if isinstance(d, tuple):
            itens.append([d[0], d[1]])
        elif d and re.match(rb"\d+ \(", d):
            itens.append([d, b""])
        elif d and itens:
            itens[-1][0] += b" " + d
    return itens


def numero(padrao, dados):
    m = re.search(padrao, dados)
    return int(m[1]) if m else None


class Conta:
    """Uma conta conectada. A ligação IMAP fica aberta e é refeita quando cai."""

    def __init__(self, dados):
        self.d, self.id, self.email = dados, dados["id"], dados["email"]
        self.trava, self.imap, self.aberta, self.outras = threading.RLock(), None, None, []

    # Ligação
    def ligar(self):
        host, porta = self.d["imap"]
        contexto = ssl.create_default_context()
        if porta == 143:
            i = imaplib.IMAP4(host, porta, timeout=ESPERA)
            i.starttls(contexto)
        else:
            i = imaplib.IMAP4_SSL(host, porta, ssl_context=contexto, timeout=ESPERA)
        usuario, senha = self.d["usuario"], self.d["senha"]
        try:
            if (usuario + senha).isascii():
                i.login(usuario, senha)
            else:
                i.authenticate("PLAIN", lambda _d: f"\0{usuario}\0{senha}".encode())
        except imaplib.IMAP4.abort:
            raise
        except imaplib.IMAP4.error as e:
            with contextlib.suppress(Exception):
                i.logout()
            raise SenhaRecusada("O servidor recusou o email ou a senha.") from e
        i._capacidades = {str(c).upper() for c in i.capabilities}
        with contextlib.suppress(imaplib.IMAP4.error):  # a lista muda depois do login
            i._capacidades |= set(i.capability()[1][0].decode().upper().split())
        return i

    def fechar(self):
        with self.trava:
            if self.imap:
                with contextlib.suppress(Exception):
                    self.imap.logout()
            self.imap = self.aberta = None

    def fazer(self, funcao):
        """Roda funcao(imap). Se a ligação guardada caiu, liga de novo e repete uma vez."""
        with self.trava:
            for vez in (1, 2):
                nova = self.imap is None
                try:
                    if nova:
                        self.imap, self.aberta = self.ligar(), None
                    return funcao(self.imap)
                except (OSError, imaplib.IMAP4.abort) as e:
                    self.imap = self.aberta = None
                    if nova or vez == 2:
                        raise explicar(e) from e
                except imaplib.IMAP4.error as e:
                    raise explicar(e) from e

    @staticmethod
    def certo(r):
        if r[0] != "OK":
            raise imaplib.IMAP4.error(r[1][0] if r[1] else "resposta inesperada")
        return r[1]

    def abrir(self, i, pasta):
        """Seleciona a pasta. Devolve quantas mensagens ela tem."""
        d = self.certo(i.select(aspas(pasta)))
        self.aberta = pasta
        validade = numero(rb"(\d+)", (i.response("UIDVALIDITY")[1] or [b""])[0] or b"") or 0
        with banco() as c:
            l = c.execute("SELECT validade FROM pastas WHERE conta=? AND nome=?", (self.id, pasta)).fetchone()
            if l and l["validade"] not in (None, validade):  # a numeração recomeçou: o que está guardado não vale mais
                c.execute("DELETE FROM msgs WHERE conta=? AND pasta=?", (self.id, pasta))
                c.execute("DELETE FROM vistos WHERE conta=?", (self.id,))
                apagar_cache(self.pasta_cache(pasta))
            if not l or l["validade"] != validade:
                c.execute("UPDATE pastas SET validade=? WHERE conta=? AND nome=?", (validade, self.id, pasta))
        return int(d[0] or 0)

    # Pastas
    def pastas(self, atualizar=False):
        with banco() as c:
            l = {r["papel"]: r["nome"] for r in c.execute("SELECT papel, nome FROM pastas WHERE conta=? AND papel<>''", (self.id,))}
        if l and not atualizar:
            return l

        def ler(i):
            achadas, nomes = {}, []
            for r in self.certo(i.list()):
                if isinstance(r, tuple):  # nome com caracteres especiais vem como literal
                    marcas, nome, separador = r[0], r[1].decode("ascii", "replace"), rb'"([^"]+)" \{'
                    s = re.search(separador, r[0])
                else:
                    m = re.match(rb'\(([^)]*)\) (?:"((?:\\.|[^"])*)"|NIL) (.+)$', r or b"")
                    if not m:
                        continue
                    marcas, s, nome = m[1], m, m[3].decode("ascii", "replace").strip()
                    if nome[:1] == '"':
                        nome = re.sub(r"\\(.)", r"\1", nome[1:-1])
                    s = m if m[2] else None
                nome = de_utf7(nome)
                sep = (s[1] if isinstance(r, tuple) else s[2]).decode()[-1:] if s else "/"
                marcas = marcas.decode("ascii", "replace").lower()
                if "\\noselect" in marcas or "\\nonexistent" in marcas:
                    continue
                if nome.upper() == "INBOX":
                    achadas["entrada"] = nome
                    continue
                papel = next((p for k, p in MARCAS.items() if k in marcas.split() or f"({k}" in marcas), None)
                if papel and (papel not in achadas or "\\archive" in marcas):
                    achadas[papel] = nome
                nomes.append((nome.split(sep)[-1].lower(), nome))
            for papel, opcoes in NOMES.items():
                if papel not in achadas:
                    achada = next((n for o in opcoes for curto, n in nomes if curto == o and n not in achadas.values()), None)
                    if achada:
                        achadas[papel] = achada
            achadas.setdefault("entrada", "INBOX")
            self.outras = sorted(n for _curto, n in nomes if n not in achadas.values())
            return achadas
        novas = self.fazer(ler)
        with banco() as c:
            c.execute("UPDATE pastas SET papel='' WHERE conta=?", (self.id,))
            for papel, nome in novas.items():
                c.execute("INSERT INTO pastas (conta, nome, papel) VALUES (?,?,?) ON CONFLICT (conta, nome) DO UPDATE SET papel=excluded.papel",
                          (self.id, nome, papel))
        return novas

    def pasta(self, papel, criar=None):
        nome = self.pastas().get("entrada" if papel == "estrela" else papel)
        if not nome and criar:  # outro programa pode ter criado a pasta depois da última leitura
            nome = self.pastas(atualizar=True).get(papel)
        if not nome and criar:
            self.fazer(lambda i: self.certo(i.create(aspas(criar))))
            with contextlib.suppress(Erro):
                self.fazer(lambda i: i.subscribe(aspas(criar)))
            nome = self.pastas(atualizar=True).get(papel) or criar
        return nome

    # Lista
    CAMPOS = "(UID FLAGS INTERNALDATE RFC822.SIZE BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT CONTENT-TYPE)])"

    def cabecalhos(self, i, pasta, uids):
        saida = []
        for n in range(0, len(uids), 50):
            d = self.certo(i.uid("FETCH", ",".join(map(str, uids[n:n + 50])), self.CAMPOS))
            for attr, bruto in respostas(d):
                uid = numero(rb"UID (\d+)", attr)
                if uid is None:
                    continue
                m = email.message_from_bytes(bruto)
                de = (enderecos([m.get("From")]) or [("", "")])[0]
                para = enderecos(m.get_all("To", []))
                marcas = (re.search(rb"FLAGS \(([^)]*)\)", attr) or [b"", b""])[1].lower()
                quando = imaplib.Internaldate2tuple(attr)
                saida.append({"conta": self.id, "pasta": pasta, "uid": uid, "de": de[0] or de[1], "endereco": de[1],
                              "para": ", ".join(a or b for a, b in para[:3]), "assunto": decodificar(m.get("Subject")),
                              "data": int(time.mktime(quando)) if quando else 0, "lida": int(b"\\seen" in marcas),
                              "estrela": int(b"\\flagged" in marcas), "anexo": int(m.get_content_type() == "multipart/mixed"),
                              "tamanho": numero(rb"RFC822.SIZE (\d+)", attr) or 0, "excluida": b"\\deleted" in marcas})
        return [m for m in saida if not m.pop("excluida")]

    def guardar(self, c, msgs):
        c.executemany("""INSERT OR REPLACE INTO msgs (conta, pasta, uid, de, endereco, para, assunto, data, lida, estrela, anexo, tamanho)
            VALUES (:conta,:pasta,:uid,:de,:endereco,:para,:assunto,:data,:lida,:estrela,:anexo,:tamanho)""", msgs)

    def sincronizar(self, papel, quantas=40):
        """Atualiza a cópia local das mensagens mais novas da pasta. Devolve se ainda há mais antigas."""
        pasta = self.pasta(papel)
        if not pasta:
            return False

        def ler(i):
            total = self.abrir(i, pasta)
            if papel == "estrela":
                uids = [int(u) for u in self.certo(i.uid("SEARCH", "FLAGGED"))[0].split()][-quantas:]
                marcas = {}
            else:
                marcas = {}
                if total:
                    for attr, _ in respostas(self.certo(i.fetch(f"{max(1, total - quantas + 1)}:*", "(UID FLAGS)"))):
                        uid = numero(rb"UID (\d+)", attr)
                        if uid:
                            marcas[uid] = attr.lower()
                uids = sorted(u for u, a in marcas.items() if b"\\deleted" not in a)
            with banco() as c:
                tenho = {r["uid"] for r in c.execute("SELECT uid FROM msgs WHERE conta=? AND pasta=?", (self.id, pasta))}
            novas = self.cabecalhos(i, pasta, [u for u in uids if u not in tenho])
            with banco() as c:
                self.guardar(c, novas)
                if papel == "estrela":
                    c.execute(f"UPDATE msgs SET estrela=0 WHERE conta=? AND pasta=? AND uid NOT IN ({','.join('?' * len(uids))})",
                              (self.id, pasta, *uids))
                    c.executemany("UPDATE msgs SET estrela=1 WHERE conta=? AND pasta=? AND uid=?", [(self.id, pasta, u) for u in uids])
                    return False
                c.executemany("UPDATE msgs SET lida=?, estrela=? WHERE conta=? AND pasta=? AND uid=?",
                              [(int(b"\\seen" in marcas[u]), int(b"\\flagged" in marcas[u]), self.id, pasta, u) for u in uids if u in tenho])
                desde = min(marcas, default=0) if total > quantas else 0
                c.executemany("DELETE FROM msgs WHERE conta=? AND pasta=? AND uid=?",
                              [(self.id, pasta, u) for u in tenho if u >= desde and u not in uids])
            return total > quantas
        return self.fazer(ler)

    def buscar(self, termo, quantas=40):
        """Procura no servidor, no texto e nos cabeçalhos. No Gmail, em todas as mensagens; nos outros, na Entrada."""
        def ler(i):
            pasta = self.pastas().get("arquivo") if self.d.get("provedor") == "gmail" else None
            pasta = pasta or self.pasta("entrada")
            self.abrir(i, pasta)
            i.literal = termo.encode()
            try:
                d = self.certo(i.uid("SEARCH", "CHARSET", "UTF-8", "TEXT"))
            finally:
                i.literal = None
            return sorted(self.cabecalhos(i, pasta, [int(u) for u in (d[0] or b"").split()][-quantas:]), key=lambda m: -m["data"])
        return self.fazer(ler)

    # Mensagem inteira
    def pasta_cache(self, pasta):
        return f"{MENSAGENS}/{self.id}/{hashlib.sha1(pasta.encode()).hexdigest()[:12]}"

    def baixar(self, pasta, uid):
        """Os bytes da mensagem: do cache ou do servidor."""
        arquivo = f"{self.pasta_cache(pasta)}/{uid}.eml"
        with contextlib.suppress(OSError):
            with open(arquivo, "rb") as f:
                d = f.read()
            os.utime(arquivo)
            return d

        def ler(i):
            if self.aberta != pasta:
                self.abrir(i, pasta)
            d = respostas(self.certo(i.uid("FETCH", str(uid), "(UID BODY.PEEK[])")))
            d = next((b for a, b in d if numero(rb"UID (\d+)", a) == uid and b), None)
            if d is None:
                raise Erro("Esta mensagem não está mais no servidor.")
            return d
        d = self.fazer(ler)
        with contextlib.suppress(OSError):  # sem espaço, só não guarda
            os.makedirs(os.path.dirname(arquivo), mode=0o700, exist_ok=True)
            with os.fdopen(os.open(arquivo + ".novo", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
                f.write(d)
            os.replace(arquivo + ".novo", arquivo)
        return d

    def adiantar(self, quantas=12):
        """Baixa as mensagens mais novas e pequenas da Entrada, para abrirem na hora e sem internet."""
        with banco() as c:
            l = c.execute("SELECT pasta, uid FROM (SELECT * FROM msgs WHERE conta=? AND pasta=? ORDER BY data DESC LIMIT ?) WHERE tamanho<200000",
                          (self.id, self.pasta("entrada"), quantas)).fetchall()
        for m in l:
            self.baixar(m["pasta"], m["uid"])

    # Ações
    def marcar(self, pasta, uids, marca, sim):
        """marca: \\Seen, \\Flagged ou \\Answered."""
        def gravar(i):
            if self.aberta != pasta:
                self.abrir(i, pasta)
            self.certo(i.uid("STORE", ",".join(map(str, uids)), "+FLAGS.SILENT" if sim else "-FLAGS.SILENT", f"({marca})"))
        self.fazer(gravar)
        coluna = {"\\Seen": "lida", "\\Flagged": "estrela"}.get(marca)
        if coluna:
            with banco() as c:
                c.executemany(f"UPDATE msgs SET {coluna}=? WHERE conta=? AND pasta=? AND uid=?", [(int(sim), self.id, pasta, u) for u in uids])

    def esquecer(self, pasta, uids):
        with banco() as c:
            c.executemany("DELETE FROM msgs WHERE conta=? AND pasta=? AND uid=?", [(self.id, pasta, u) for u in uids])
        for u in uids:
            with contextlib.suppress(OSError):
                os.unlink(f"{self.pasta_cache(pasta)}/{u}.eml")

    def remover(self, i, uids):
        """Apaga de vez só estas mensagens. Sem UIDPLUS, ficam marcadas: um EXPUNGE comum levaria outras junto."""
        self.certo(i.uid("STORE", uids, "+FLAGS.SILENT", "(\\Deleted)"))
        if "UIDPLUS" in i._capacidades:
            self.certo(i.uid("EXPUNGE", uids))

    def mover(self, pasta, uids, papel):
        destino = self.pasta(papel, criar={"arquivo": "Archive", "lixeira": "Trash", "spam": "Junk"}.get(papel))
        if destino:
            return self.levar(pasta, uids, destino)

    def levar(self, pasta, uids, destino):
        """Devolve os números novos das mensagens no destino, se o servidor contar."""
        if destino == pasta:
            return None

        def levar(i):
            if self.aberta != pasta:
                self.abrir(i, pasta)
            l = ",".join(map(str, uids))
            i.response("COPYUID")  # descarta o de um pedido anterior
            if "MOVE" in i._capacidades:
                self.certo(i.uid("MOVE", l, aspas(destino)))
            else:
                self.certo(i.uid("COPY", l, aspas(destino)))
                self.remover(i, l)
            m = re.search(rb"\d+ \S+ ([\d:,]+)", (i.response("COPYUID")[1] or [b""])[-1] or b"")
            return m and m[1].decode()
        novos = self.fazer(levar)
        self.esquecer(pasta, uids)
        return novos

    def excluir_de_vez(self, pasta, uids):
        def tirar(i):
            if self.aberta != pasta:
                self.abrir(i, pasta)
            self.remover(i, ",".join(map(str, uids)))
        self.fazer(tirar)
        self.esquecer(pasta, uids)

    # Envio
    def smtp(self):
        host, porta = self.d["smtp"]
        contexto = ssl.create_default_context()
        if porta == 465:
            s = smtplib.SMTP_SSL(host, porta, local_hostname="raspos.local", timeout=ESPERA, context=contexto)
        else:
            s = smtplib.SMTP(host, porta, local_hostname="raspos.local", timeout=ESPERA)
            s.starttls(context=contexto)  # sem cifra, o smtplib levanta erro e a senha não sai
        s.login(self.d["usuario"], self.d["senha"])
        return s

    def montar(self, para, cc, assunto, texto, anexos=(), resposta=None, rascunho=False):
        """para e cc: texto com endereços. anexos: [(nome, tipo, bytes)]. resposta: Mensagem respondida."""
        m = email.message.EmailMessage()
        m["From"] = email.utils.formataddr((self.d.get("nome") or "", self.email))
        for campo, valor in (("To", para), ("Cc", cc)):
            l = conferir(valor, rascunho)
            if l:
                m[campo] = ", ".join(email.utils.formataddr(x) for x in l)
        if not rascunho and not m["To"]:
            raise Erro("Diga para quem é a mensagem.")
        m["Subject"] = " ".join(assunto.split())
        m["Date"] = email.utils.localtime()
        m["Message-ID"] = email.utils.make_msgid(domain=self.email.rpartition("@")[2])
        if resposta and resposta.id:
            m["In-Reply-To"] = resposta.id
            m["References"] = f"{resposta.referencias} {resposta.id}".strip()
        m.set_content(texto)
        for nome, tipo, dados in anexos:
            a, _, b = (tipo or "application/octet-stream").partition("/")
            if a in ("message", "multipart") or not b:
                a, b = "application", "octet-stream"
            m.add_attachment(dados, maintype=a, subtype=b, filename=nome)
        return m

    def enviar(self, m):
        """Envia uma vez só: em caso de dúvida, quem decide repetir é a pessoa. Devolve um aviso, se houver."""
        try:
            s = self.smtp()
        except Exception as e:  # noqa: BLE001
            raise explicar(e) from e
        try:
            recusados = s.send_message(m)
        except Exception as e:  # noqa: BLE001
            raise explicar(e) from e
        finally:
            with contextlib.suppress(Exception):
                s.quit()
        if not self.d.get("guarda_enviados"):  # o Gmail guarda sozinho
            try:
                self.guardar_em("enviados", m, "(\\Seen)")
            except Erro:
                return "Enviada, mas não consegui guardar a cópia em Enviados."
        return "Enviada, menos para: " + ", ".join(recusados) if recusados else ""

    def guardar_em(self, papel, m, marcas):
        pasta = self.pasta(papel, criar={"enviados": "Sent", "rascunhos": "Drafts"}[papel])
        dados = m.as_bytes(policy=email.policy.SMTP)

        def por(i):
            self.certo(i.append(aspas(pasta), marcas, imaplib.Time2Internaldate(time.time()), dados))
        self.fazer(por)

    # Avisos
    def ultimo_uid(self, i):
        self.abrir(i, self.pasta("entrada"))
        return max([int(u) for u in self.certo(i.uid("SEARCH", "UID", "*"))[0].split()], default=0)

    def novas(self):
        """[(uid, quem, assunto)] não lidas que chegaram depois da última visita à Entrada."""
        def ler(i):
            ultimo = self.ultimo_uid(i)
            with banco() as c:
                l = c.execute("SELECT uid FROM vistos WHERE conta=?", (self.id,)).fetchone()
                if not l or l["uid"] > ultimo:
                    c.execute("INSERT OR REPLACE INTO vistos VALUES (?,?)", (self.id, ultimo))
                    return []
            uids = [int(u) for u in self.certo(i.uid("SEARCH", "UNSEEN", "UID", f"{l['uid'] + 1}:*"))[0].split() if int(u) > l["uid"]]
            return [(m["data"], m["de"], m["assunto"]) for m in self.cabecalhos(i, self.pasta("entrada"), uids[-20:])]
        return self.fazer(ler)

    def visto(self):
        """A pessoa olhou a Entrada: o que está na lista deixa de contar como novo."""
        with banco() as c:
            c.execute("""INSERT OR REPLACE INTO vistos SELECT ?, MAX(u) FROM (SELECT MAX(uid) u FROM msgs WHERE conta=? AND pasta=?
                UNION SELECT uid FROM vistos WHERE conta=? UNION SELECT 0)""", (self.id, self.id, self.pastas().get("entrada"), self.id))


def conferir(texto, rascunho=False):
    """[(nome, email)] do que foi digitado. Aceita vírgula ou ponto e vírgula."""
    l = []
    for nome, e in email.utils.getaddresses([texto.replace(";", ",")]):
        if not nome and not e:
            continue
        if not re.fullmatch(r"[^@\s,<>]+@[^@\s,<>]+\.[^@\s,<>]+", e):
            if rascunho:
                continue
            raise Erro(f"O endereço “{e or nome}” está incompleto.")
        l.append((nome, e))
    if not l and texto.strip() and not rascunho:
        raise Erro(f"O endereço “{texto.strip()[:60]}” está incompleto.")
    return l


def conectar(endereco, senha, nome="", imap=None, smtp=None):
    """Testa receber e enviar. Só guarda a conta (com a senha) se os dois funcionarem."""
    endereco = endereco.strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", endereco):
        raise Erro("Confira o endereço de email: ele parece incompleto.")
    if not senha:
        raise Erro("Digite a senha.")
    p = provedor(endereco)
    if p == "gmail":
        senha = "".join(senha.split())  # o Google mostra as 16 letras em grupos
    if not (imap and smtp):
        imap, smtp = descobrir(endereco)
    d = {"id": hashlib.sha1(endereco.lower().encode()).hexdigest()[:12], "email": endereco, "nome": nome.strip(), "senha": senha,
         "usuario": endereco, "imap": list(imap), "smtp": list(smtp), "provedor": p or "outro",
         "guarda_enviados": PROVEDORES.get(p, {}).get("guarda_enviados", False)}
    try:
        try:
            c = Conta(d)
            c.pastas(atualizar=True)
        except SenhaRecusada:
            if p:
                raise
            d["usuario"] = endereco.rpartition("@")[0]  # alguns provedores entram só com o que vem antes do @
            c = Conta(d)
            c.pastas(atualizar=True)
        try:
            c.smtp().quit()
        except Exception as e:  # noqa: BLE001
            raise Erro(f"A leitura funcionou, mas o envio não ({smtp[0]}). {explicar(e)}") from e
    except SenhaRecusada as e:
        dica = f"O {PROVEDORES[p]['nome']} recusou a senha. Use a senha de app, não a senha normal da conta." if p else \
            "O provedor recusou o email ou a senha. Alguns pedem uma senha de app, criada no site deles."
        raise SenhaRecusada(dica) from e
    finally:
        with contextlib.suppress(NameError):
            c.fechar()
    gravar_json(CONTAS, [x for x in contas() if x["id"] != d["id"]] + [d])
    return d


def escritas():
    """Mensagens inacabadas guardadas no aparelho, a mais antiga primeiro."""
    return ler_json(ESCRITAS, [])


def guardar_escrita(d):
    """d: textos e anexos [(nome, tipo, bytes)]. Devolve o id; com o mesmo id, troca a versão anterior."""
    d = {**d, "id": d.get("id") or f"e{time.time_ns()}", "anexos": [[n, t, base64.b64encode(b).decode()] for n, t, b in d["anexos"]]}
    gravar_json(ESCRITAS, [x for x in escritas() if x["id"] != d["id"]] + [d])
    return d["id"]


def abrir_escrita(d):
    return {**d, "anexos": [(n, t, base64.b64decode(b)) for n, t, b in d["anexos"]]}


def apagar_escrita(ident):
    l = [x for x in escritas() if x["id"] != ident]
    if l:
        gravar_json(ESCRITAS, l)
    else:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(ESCRITAS)


def desconectar(ident):
    """Tira a conta e tudo o que ela guardou neste aparelho. No provedor, nada muda."""
    gravar_json(CONTAS, [x for x in contas() if x["id"] != ident])
    for x in escritas():
        if x["conta"] == ident:
            apagar_escrita(x["id"])
    with banco() as c:
        for t in ("pastas", "msgs", "vistos"):
            c.execute(f"DELETE FROM {t} WHERE conta=?", (ident,))
    if re.fullmatch(r"[0-9a-f]{12}", ident):
        apagar_cache(f"{MENSAGENS}/{ident}")


def apagar_cache(pasta):
    for raiz, dirs, arquivos in os.walk(pasta, topdown=False):
        for a in arquivos:
            with contextlib.suppress(OSError):
                os.unlink(f"{raiz}/{a}")
        for d in dirs:
            with contextlib.suppress(OSError):
                os.rmdir(f"{raiz}/{d}")


def podar():
    """Mantém o cache no limite, tirando as mensagens abertas há mais tempo."""
    l = []
    for raiz, _d, arquivos in os.walk(MENSAGENS):
        for a in arquivos:
            with contextlib.suppress(OSError):
                s = os.stat(f"{raiz}/{a}")
                l.append((s.st_mtime, s.st_size, f"{raiz}/{a}"))
    total = sum(t for _m, t, _a in l)
    for _m, t, a in sorted(l):
        if total <= LIMITE_CACHE:
            break
        with contextlib.suppress(OSError):
            os.unlink(a)
        total -= t


def listar(papel, conta=None, quantas=40):
    """Mensagens guardadas, das mais novas para as mais velhas, de uma conta ou de todas."""
    ativas = [x["id"] for x in contas() if conta in (None, x["id"])]
    if not ativas:
        return []
    with banco() as c:
        return [dict(r) for r in c.execute(
            f"""SELECT m.* FROM msgs m JOIN pastas p ON p.conta=m.conta AND p.nome=m.pasta
            WHERE p.papel=? AND m.conta IN ({','.join('?' * len(ativas))}) {'AND m.estrela=1' if papel == 'estrela' else ''}
            ORDER BY m.data DESC, m.uid DESC LIMIT ?""", ("entrada" if papel == "estrela" else papel, *ativas, quantas))]


def contatos(comeco, quantos=4):
    """Endereços já vistos que combinam com o que foi digitado."""
    comeco = comeco.strip().lower()
    if len(comeco) < 2:
        return []
    with banco() as c:
        l = c.execute("SELECT de, endereco, COUNT(*) n FROM msgs WHERE endereco<>'' GROUP BY LOWER(endereco) ORDER BY n DESC").fetchall()
    return [(r["de"], r["endereco"]) for r in l if r["endereco"].lower().startswith(comeco) or
            any(p.startswith(comeco) for p in r["de"].lower().split())][:quantos]


def verificar():
    novas, falhou = [], False
    for d in contas():
        c = Conta(d)
        try:
            novas += c.novas()
        except Exception as e:  # noqa: BLE001 — uma conta com problema não impede as outras
            falhou = True
            print("correio:", type(e).__name__, explicar(e), file=sys.stderr, flush=True)
        finally:
            c.fechar()
    novas.sort()
    if novas or not falhou:  # sem internet, o aviso anterior continua valendo
        gravar_avisos(len(novas), f"{novas[-1][1]}: {novas[-1][2]}" if novas else "")
    podar()


# O Lume: lista, procura, lê e organiza. Não envia nada e nunca vê as senhas.
class Lume:
    PASTAS = tuple(p for p in PAPEIS if p != "estrela")
    MOSTRA, MAXIMO, LETRAS, RESUMO = 15, 5000, 2300, 3000
    FILTROS = {"de", "remetentes", "palavra", "assunto", "texto", "desde", "antes_de", "nao_lidas", "com_estrela"}
    MARCAR = {"marcar lida": ("\\Seen", True), "marcar não lida": ("\\Seen", False),
              "pôr estrela": ("\\Flagged", True), "tirar estrela": ("\\Flagged", False)}
    LEVAR = {"arquivar": "arquivo", "apagar": "lixeira", "spam": "spam", "levar à entrada": "entrada"}

    def __init__(self):
        self.contas = [Conta(d) for d in contas()]
        if not self.contas:
            raise Erro("Nenhuma conta conectada no app Email.")

    def atender(self, p):
        return {"procurar": self.procurar, "ler": self.ler, "mexer": self.mexer, "pastas": self.pastas, "resumo": self.resumo}[p.pop("acao")](**p)

    # Cada mensagem tem um código curto: [conta/pasta/número]. A pasta é o papel dela ou, nas criadas pela pessoa, =nome
    def nome_pasta(self, conta, pasta):
        nome = pasta[1:] if pasta.startswith("=") else conta.pastas().get(pasta)
        if not nome:
            raise Erro(f"Não existe a pasta {pasta} em {conta.email}.")
        return nome

    def achar(self, codigos):
        """{(conta, pasta): [uid]} dos códigos."""
        grupos = {}
        for cod in codigos:
            m = re.fullmatch(r"\[?([0-9a-f]{4})/(.+)/(\d+)\]?", str(cod).strip())
            conta = m and next((c for c in self.contas if c.id.startswith(m[1])), None)
            if not conta:
                raise Erro(f"O código {cod} não existe. Copie inteiro o que a busca devolveu, como {self.contas[0].id[:4]}/entrada/123.")
            grupos.setdefault((conta, m[2]), []).append(int(m[3]))
        return grupos

    @staticmethod
    def data(d):
        try:
            t = time.strptime(str(d), "%Y-%m-%d")
        except ValueError as e:
            raise Erro("As datas são no formato AAAA-MM-DD.") from e
        return f"{t.tm_mday:02}-{'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[t.tm_mon - 1]}-{t.tm_year}"

    def filtrar(self, conta, pasta, f):
        """Números das mensagens da pasta que combinam com o filtro, da mais nova para a mais antiga."""
        f = dict(f)  # o mesmo filtro vale para as outras contas
        estranhos = [k for k, v in f.items() if k not in self.FILTROS and v not in (None, "", False)]
        if estranhos:  # ignorar um filtro pegaria mensagens a mais
            raise Erro(f"Não existe o filtro {', '.join(estranhos)}. Os que existem: {', '.join(sorted(self.FILTROS))}.")
        varios = f.pop("remetentes", None) or []
        grupos = [[{"de": r} for r in ([varios] if isinstance(varios, str) else varios) if str(r).strip()]] if varios else []
        if varios and not grupos[0]:
            raise Erro("Os remetentes vieram vazios.")
        if v := str(f.pop("palavra", None) or "").strip():  # “99 freelas” também acha “99Freelas”
            grupos.append([{campo: x} for campo in ("de", "assunto") for x in dict.fromkeys((v, v.replace(" ", "")))])
        if grupos:  # qualquer um de cada grupo, e tudo o mais que foi pedido
            uids = set(self.filtrar(conta, pasta, f))
            for g in grupos:
                uids &= {u for x in g for u in self.filtrar(conta, pasta, x)}
            return sorted(uids, reverse=True)
        criterios, literal = ["UNDELETED"], None
        for campo, chave in (("de", "FROM"), ("assunto", "SUBJECT"), ("texto", "TEXT")):
            v = " ".join(str(f.get(campo) or "").split())
            if not v:
                continue
            if v.isascii():
                criterios += [chave, '"' + v.replace("\\", "").replace('"', "") + '"']
            elif literal:
                raise Erro("Procure por um termo com acento de cada vez.")
            else:
                literal = (chave, v.encode())
        for campo, chave in (("desde", "SINCE"), ("antes_de", "BEFORE")):
            if f.get(campo):
                criterios += [chave, self.data(f[campo])]
        if f.get("nao_lidas"):
            criterios.append("UNSEEN")
        if f.get("com_estrela"):
            criterios.append("FLAGGED")

        def ler(i):
            conta.abrir(i, pasta)
            i.literal = literal and literal[1]
            try:
                d = conta.certo(i.uid("SEARCH", *(("CHARSET", "UTF-8") if literal else ()), *criterios, *((literal[0],) if literal else ())))
            finally:
                i.literal = None
            return sorted((int(u) for u in (d[0] or b"").split()), reverse=True)
        return conta.fazer(ler)

    @staticmethod
    def cabecalhos(conta, pasta, uids):
        def ler(i):
            if conta.aberta != pasta:
                conta.abrir(i, pasta)
            return conta.cabecalhos(i, pasta, uids)
        return conta.fazer(ler)

    def linha(self, conta, pasta, m):
        marcas = "".join(t for t, sim in ((" [não lida]", not m["lida"]), (" [estrela]", m["estrela"]), (" [anexo]", m["anexo"])) if sim)
        return (f"[{conta.id[:4]}/{pasta}/{m['uid']}] {time.strftime('%d/%m/%Y %H:%M', time.localtime(m['data']))}{marcas} "
                f"{m['de'][:40]}: {(m['assunto'] or '(sem assunto)')[:80]}")

    @staticmethod
    def por_remetente(conta, pasta, uids):
        """{endereço: [quantas, nome, um assunto]} das mensagens."""
        def ler(i):
            if conta.aberta != pasta:
                conta.abrir(i, pasta)
            r = {}
            for n in range(0, len(uids), 500):
                d = conta.certo(i.uid("FETCH", ",".join(map(str, uids[n:n + 500])), "(UID BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])"))
                for _attr, bruto in respostas(d):
                    m = email.message_from_bytes(bruto)
                    nome, e = (enderecos([m.get("From")]) or [("", "?")])[0]
                    r.setdefault(e.lower(), [0, nome or e, decodificar(m.get("Subject"))])[0] += 1
            return r
        return conta.fazer(ler)

    def pastas_parecidas(self, pasta, f):
        """A pessoa pode já ter separado em uma pasta as mensagens que procura."""
        termos = [re.sub(r"\W", "", str(t)).lower() for t in (f.get("palavra"), f.get("de"), f.get("assunto"), *(f.get("remetentes") or ()))
                  if t] if pasta == "entrada" else []
        termos, r = [t for t in termos if len(t) > 3], ""
        for c in self.contas if termos else ():
            if not c.outras:
                c.pastas(atualizar=True)
            for o in c.outras:
                curto = re.sub(r"\W", "", o.rpartition("/")[2]).lower()
                if any(t in curto or len(curto) > 3 and curto in t for t in termos):
                    r += f"\nHá também a pasta ={o}, com {len(self.filtrar(c, o, {}))} mensagens."
        return r

    def resumo(self, pasta="entrada", **f):
        linhas, total, lidas = [], 0, 0
        for c in self.contas:
            nome = self.nome_pasta(c, pasta)
            uids = self.filtrar(c, nome, f)
            total, lidas = total + len(uids), lidas + len(uids[:self.RESUMO])
            linhas += [(n, f"{n} de {quem[:26]} <{e[:45]}> ex.: {assunto[:32]}")
                       for e, (n, quem, assunto) in self.por_remetente(c, nome, uids[:self.RESUMO]).items()]
        linhas.sort(reverse=True)
        return (f"Quem mais escreveu nas {lidas} mensagens mais novas (a pasta tem {total}), {len(linhas)} remetentes:\n" +
                "\n".join(t for _n, t in linhas[:22]) + self.pastas_parecidas(pasta, f))

    def procurar(self, pasta="entrada", **f):
        linhas, total = [], 0
        outras = self.pastas_parecidas(pasta, f)
        for c in self.contas:
            nome = self.nome_pasta(c, pasta)
            uids = self.filtrar(c, nome, f)
            total += len(uids)
            if uids:
                linhas += [(m["data"], self.linha(c, pasta, m)) for m in self.cabecalhos(c, nome, uids[:self.MOSTRA])]
        linhas = [t for _d, t in sorted(linhas, reverse=True)[:self.MOSTRA]]
        return f"{total} mensagens encontradas" + (f", as {len(linhas)} mais novas:" if total > len(linhas) else ":") + "\n" + "\n".join(linhas) + \
            f"\nTotal: {total}" + outras  # repetido no fim: com a lista no meio, a IA errava a conta

    def ler(self, codigo):
        (conta, pasta), uids = next(iter(self.achar([codigo]).items()))
        m = Mensagem(conta.baixar(self.nome_pasta(conta, pasta), uids[0]))
        texto = sem_links(m.texto)
        return (f"De: {m.de[0]} <{m.de[1]}>\nPara: {', '.join(e for _n, e in m.para[:5])}\nAssunto: {m.assunto}\n"
                + (f"Anexos: {', '.join(a['nome'] for a in m.anexos[:8])}\n" if m.anexos else "")
                + "\n" + texto[:self.LETRAS] + ("\n(continua)" if len(texto) > self.LETRAS else ""))

    def pastas(self):
        l = []
        for c in self.contas:
            papeis = c.pastas(atualizar=True)
            l.append(f"{c.email}: {', '.join(p for p in self.PASTAS if p in papeis)}" +
                     "".join(f", ={n}" for n in c.outras[:60]))
        return "\n".join(l)

    def mexer(self, fazer, codigos=None, filtro=None, destino=None, contar=False):
        """Com contar, só diz quantas mensagens seriam mexidas e de quem são, para a pessoa decidir."""
        if fazer == "desfazer":
            return self.desfazer()
        if codigos:
            grupos = self.achar(codigos)
        elif filtro and any(v for k, v in filtro.items() if k != "pasta"):
            f = dict(filtro)
            pasta = f.pop("pasta", None) or "entrada"
            if f.get("texto") and fazer in ("apagar", "apagar de vez", "spam"):
                raise Erro("Uma palavra solta no texto pega mensagens que não têm nada a ver. Para apagar, use remetentes, de ou assunto "
                           "(email_resumo mostra quem são os remetentes).")
            grupos = {(c, pasta): u for c in self.contas if (u := self.filtrar(c, self.nome_pasta(c, pasta), f)[:self.MAXIMO])}
        else:
            raise Erro("Diga quais mensagens: os códigos ou um filtro. Para marcar tudo como lido, use o filtro nao_lidas.")
        total = sum(map(len, grupos.values()))
        if fazer == "apagar de vez" and any(p != "lixeira" for _c, p in grupos):
            raise Erro("Só apago de vez o que já está na lixeira.")
        if contar:
            quem = {}
            for (c, p), uids in grupos.items():
                for n, nome, _a in self.por_remetente(c, self.nome_pasta(c, p), uids).values():
                    quem[nome] = quem.get(nome, 0) + n
            return {"total": total, "quem": sorted(quem.items(), key=lambda x: -x[1])}
        feitas, volta = 0, []
        try:
            for (c, p), uids in grupos.items():
                nome = self.nome_pasta(c, p)
                alvo = self.pasta_destino(c, destino) if fazer == "mover para pasta" else None
                for n in range(0, len(uids), 100):  # listas longas demais são recusadas por alguns servidores
                    parte = uids[n:n + 100]
                    self.insistir(lambda: self.um_lote(c, nome, parte, fazer, alvo, volta))  # noqa: B023
                    feitas += len(parte)
        except Exception as e:  # noqa: BLE001
            raise Erro(f"Parou no meio: {feitas} de {total} mensagens feitas ({fazer}). {explicar(e)}") from e
        finally:
            if volta:
                gravar_json(DESFAZER, (ler_json(DESFAZER, []) + [{"fazer": fazer, "quando": int(time.time()), "partes": volta}])[-20:])
        return f"{total} mensagens: {fazer}" + (f" {destino}" if fazer == "mover para pasta" else "") + ", feito." + \
            (" Estão na lixeira, e dá para desfazer." if fazer == "apagar" and total else "") + \
            (f" Há limite de {self.MAXIMO} por vez: pode haver mais." if not codigos and total >= self.MAXIMO else "")

    @staticmethod
    def insistir(funcao):
        """O Gmail às vezes recusa um lote no meio de muitos: espera e tenta mais uma vez."""
        try:
            return funcao()
        except Erro:
            time.sleep(4)
            return funcao()

    def um_lote(self, c, nome, uids, fazer, alvo, volta):
        if fazer in self.MARCAR:
            return c.marcar(nome, uids, *self.MARCAR[fazer])
        if fazer == "apagar de vez":
            return c.excluir_de_vez(nome, uids)
        if fazer in self.LEVAR:
            novos, alvo = c.mover(nome, uids, self.LEVAR[fazer]), c.pasta(self.LEVAR[fazer])
        elif alvo:
            novos = c.levar(nome, uids, alvo)
        else:
            raise Erro("Ação desconhecida.")
        if novos:
            volta.append({"conta": c.id, "de": nome, "para": alvo, "uids": novos})

    def pasta_destino(self, c, destino):
        """O nome certo da pasta pedida, criada se faltar."""
        alvo = str(destino or "").lstrip("=").strip()
        if not alvo or len(alvo) > 80 or re.search(r"[\x00-\x1f]", alvo):
            raise Erro("Diga o nome da pasta de destino.")
        papeis = c.pastas(atualizar=True)
        conhecidas = {n.lower(): n for n in c.outras} | papeis
        if alvo.lower() not in conhecidas:
            c.fazer(lambda i: c.certo(i.create(aspas(alvo))))
            with contextlib.suppress(Erro):
                c.fazer(lambda i: i.subscribe(aspas(alvo)))
        return conhecidas.get(alvo.lower(), alvo)

    def desfazer(self):
        """Devolve às pastas de origem as mensagens da última ação que levou alguma."""
        feitos = ler_json(DESFAZER, [])
        if not feitos:
            raise Erro("Não há nada do email para desfazer.")
        ultimo, total = feitos[-1], 0
        while ultimo["partes"]:
            p = ultimo["partes"][0]
            c = next((c for c in self.contas if c.id == p["conta"]), None)
            if c:
                uids = [u for x in p["uids"].split(",") for a, _, b in [x.partition(":")] for u in range(int(a), int(b or a) + 1)]
                for n in range(0, len(uids), 100):
                    self.insistir(lambda: c.levar(p["para"], uids[n:n + 100], p["de"]))  # noqa: B023
                total += len(uids)
            ultimo["partes"].pop(0)
            gravar_json(DESFAZER, feitos if ultimo["partes"] else feitos[:-1])
        return f"{total} mensagens voltaram para onde estavam (desfeito: {ultimo['fazer']})."


def lume():
    l = None
    try:
        l = Lume()
        r = {"ok": True, "texto": l.atender(json.load(sys.stdin))}
    except (KeyError, TypeError, ValueError) as e:
        r = {"ok": False, "texto": f"Pedido inválido: {e}"}
    except Exception as e:  # noqa: BLE001 — o Lume conta o motivo
        r = {"ok": False, "texto": str(explicar(e))}
    for c in l.contas if l else ():
        c.fechar()
    print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    if sys.argv[1:] == ["verificar"]:
        verificar()
    elif sys.argv[1:] == ["lume"]:
        lume()
    else:
        sys.exit(__doc__)
