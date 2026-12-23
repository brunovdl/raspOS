"""TV Samsung (Tizen, 2016 em diante) pela rede local, só com a biblioteca padrão do Python.

A TV atende em duas portas: 8001 (informações e apps) e 8002 (controle remoto, por WebSocket com TLS).
Na primeira conexão ela mostra um pedido de permissão e devolve um código, guardado em tv.json."""
import base64
import json
import os
import queue
import re
import socket
import ssl
import struct
import subprocess
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

INFO, CONTROLE, UPNP = 8001, 8002, 9197
A_CADA = 10  # segundos entre as consultas de ligada ou desligada
DUVIDA = 300  # segundos: ligada há menos que isso e muda de repente, a TV pode ter só perdido a rede
APPS = {"netflix": ("3201907018807", "11101200001"), "youtube": ("111299001912",),
        "prime": ("3201910019365", "3201512006785")}


class Recusada(OSError):
    pass


def info(ip, limite=2):
    """O que a TV conta sobre ela, ou None se não respondeu (desligada ou fora da rede)."""
    try:
        with urllib.request.urlopen(f"http://{ip}:{INFO}/api/v2/", timeout=limite) as r:
            d = json.load(r).get("device")
            return d if isinstance(d, dict) else None
    except (OSError, ValueError, AttributeError):
        return None


def redes():
    saida = set()
    for linha in subprocess.run(["ip", "-4", "-o", "addr"], capture_output=True, text=True).stdout.splitlines():
        p = linha.split()
        if "inet" in p and not p[p.index("inet") + 1].startswith("127."):
            saida.add(p[p.index("inet") + 1].split("/")[0].rsplit(".", 1)[0])
    return saida


def varrer(porta=None):
    """Bate em cada endereço da rede. Devolve os que atendem na porta; de quebra, enche a tabela de MACs."""
    def tocar(ip):
        try:
            socket.create_connection((ip, porta or INFO), 1.2).close()
            return ip
        except OSError:
            return None
    with ThreadPoolExecutor(48) as ex:
        return [ip for ip in ex.map(tocar, [f"{r}.{n}" for r in redes() for n in range(1, 255)]) if ip]


def vizinhos():
    try:
        with open("/proc/net/arp") as f:
            return {p[0]: p[3].lower() for p in map(str.split, f.read().splitlines()[1:]) if len(p) > 3}
    except OSError:
        return {}


def procurar():
    achadas = []
    for ip in varrer():
        d = info(ip, 4)
        if d and ("samsung" in str(d.get("type", "")).lower() or "tizen" in str(d.get("OS", "")).lower()):
            macs = {m.lower() for m in (d.get("wifiMac"), vizinhos().get(ip))
                    if m and re.fullmatch(r"(?i)([0-9a-f]{2}:){5}[0-9a-f]{2}", m) and m != "00:00:00:00:00:00"}
            achadas.append({"ip": ip, "nome": d.get("name") or "TV Samsung", "modelo": d.get("modelName") or "",
                            "macs": sorted(macs), "codigo": str(d.get("TokenAuthSupport", "")).lower() == "true"})
    return achadas


def acordar(macs, ip=None):
    """Sinal que liga o aparelho pela rede (Wake-on-LAN)."""
    destinos = {"255.255.255.255"} | ({ip, ip.rsplit(".", 1)[0] + ".255"} if ip else set())
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for m in macs:
            pacote = b"\xff" * 6 + bytes.fromhex(m.replace(":", "")) * 16
            for d in destinos:
                try:
                    s.sendto(pacote, (d, 9))
                except OSError:
                    pass


class Canal:
    """WebSocket do controle remoto."""

    def __init__(self, ip, token=None, codigo=True, espera=5):
        nome = base64.b64encode(b"raspOS").decode()
        s = socket.create_connection((ip, CONTROLE if codigo else INFO), 4)
        try:
            if codigo:
                # A TV usa um certificado próprio, sem autoridade para conferir
                c = ssl._create_unverified_context()  # noqa: S323
                c.set_ciphers("DEFAULT@SECLEVEL=0")
                s = c.wrap_socket(s)
            self.s, self.resto = s, b""
            s.sendall((f"GET /api/v2/channels/samsung.remote.control?name={nome}" +
                       (f"&token={token}" if token else "") + " HTTP/1.1\r\n"
                       f"Host: {ip}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\n"
                       f"Sec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\n\r\n").encode())
            cabeca = b""
            while not cabeca.endswith(b"\r\n\r\n"):
                b = s.recv(1)
                if not b or len(cabeca) > 8192:
                    raise OSError("a TV fechou a conexão")
                cabeca += b
            if b" 101" not in cabeca.split(b"\r\n")[0]:
                raise OSError("a TV não aceitou o controle pela rede")
            fim = time.time() + espera
            while True:
                m = self.receber(max(fim - time.time(), 0.1))
                evento = (m or {}).get("event")
                if evento == "ms.channel.connect":
                    self.token = (m.get("data") or {}).get("token") or token
                    return
                if evento == "ms.channel.unauthorized":
                    raise Recusada("a TV recusou a permissão")
                if evento == "ms.channel.timeOut" or time.time() >= fim:
                    raise Recusada("a permissão não foi aceita na TV a tempo")
        except BaseException:
            s.close()
            raise

    def ler(self, n):
        # self.resto guarda o que já chegou: uma espera vencida no meio não perde a mensagem
        while len(self.resto) < n:
            b = self.s.recv(4096)
            if not b:
                raise ConnectionError("a TV fechou a conexão")
            self.resto += b

    def receber(self, limite):
        """Próxima mensagem em JSON, ou None se nada chegou no tempo dado."""
        self.s.settimeout(limite)
        try:
            while True:
                self.ler(2)
                op, n, i = self.resto[0] & 15, self.resto[1] & 127, 2
                if n > 125:
                    i = 4 if n == 126 else 10
                    self.ler(i)
                    n = int.from_bytes(self.resto[2:i], "big")
                if n > 1 << 20:
                    raise ConnectionError("mensagem grande demais")
                self.ler(i + n)
                dados, self.resto = self.resto[i:i + n], self.resto[i + n:]
                if op == 8:
                    raise ConnectionError("a TV fechou a conexão")
                if op == 9:
                    self.quadro(10, dados)
                    self.s.settimeout(limite)  # enviar usa uma espera maior
                elif op == 1:
                    try:
                        m = json.loads(dados)
                        return m if isinstance(m, dict) else {}
                    except ValueError:
                        return {}
        except (TimeoutError, ssl.SSLWantReadError):
            return None

    def quadro(self, op, dados):
        mascara = os.urandom(4)
        n = len(dados)
        cabeca = bytes([128 | op]) + (bytes([128 | n]) if n < 126 else bytes([254]) + struct.pack(">H", n))
        self.s.settimeout(4)
        self.s.sendall(cabeca + mascara + bytes(b ^ mascara[i % 4] for i, b in enumerate(dados)))

    def tecla(self, nome):
        self.quadro(1, json.dumps({"method": "ms.remote.control", "params": {
            "Cmd": "Click", "DataOfCmd": nome, "Option": "false", "TypeOfRemote": "SendRemoteKey"}}).encode())

    def fechar(self):
        try:
            self.s.close()
        except OSError:
            pass


def som(ip):
    """(volume, sem som) pelo UPnP da TV, ou None nos modelos que não contam."""
    def perguntar(acao, campo):
        ns = "urn:schemas-upnp-org:service:RenderingControl:1"
        corpo = ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
                 's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
                 f'<u:{acao} xmlns:u="{ns}"><InstanceID>0</InstanceID><Channel>Master</Channel></u:{acao}>'
                 '</s:Body></s:Envelope>').encode()
        r = urllib.request.Request(f"http://{ip}:{UPNP}/upnp/control/RenderingControl1", corpo,
                                   {"Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{ns}#{acao}"'})
        with urllib.request.urlopen(r, timeout=2) as f:
            return re.search(rf"<{campo}>\s*(\w+)\s*<", f.read(65536).decode("utf-8", "replace")).group(1)
    try:
        return int(perguntar("GetVolume", "CurrentVolume")), perguntar("GetMute", "CurrentMute") in ("1", "true")
    except (OSError, AttributeError, ValueError):
        return None


class TV:
    """A TV escolhida: acompanha se está ligada e entrega as teclas, em ordem, numa conexão que fica aberta."""

    def __init__(self, dados, guardar, mudou):
        self.dados, self.guardar, self.mudou = dados or {}, guardar, mudou
        self.ligada, self.som, self.aviso = False, None, ""
        self.previsto = (None, 0)  # estado pedido há pouco: a TV demora a contar que mudou
        self.vista = ("standby", 0)  # última resposta dela e quando
        self.procurada = None        # quando foi a última busca na rede; None depois que ela responde
        self.fila, self.canal, self.usado = queue.Queue(), None, 0
        self.trava, self.energia = threading.Lock(), threading.Lock()
        threading.Thread(target=self.acompanhar, daemon=True).start()
        threading.Thread(target=self.entregar, daemon=True).start()

    def estado(self):
        if not self.dados:
            return None
        return {"nome": self.dados["nome"], "ligada": self.ligada, "volume": self.som[0] if self.som else None,
                "mudo": bool(self.som and self.som[1]), "aviso": self.aviso}

    def trocar(self, **k):
        if any(getattr(self, c) != v for c, v in k.items()):
            self.__dict__.update(k)
            self.mudou()

    # Ligada ou desligada
    def ver(self):
        """'on', 'standby' ou None (não responde)."""
        d = info(self.dados["ip"]) if self.dados else None
        if d is None:
            return None
        estado = str(d.get("PowerState") or "on").lower()
        self.procurada = None
        if estado != "on" or self.previsto[0] is not False:  # desligando, ela ainda diz "on" por alguns segundos
            self.vista = (estado, time.monotonic())
        return estado

    def situacao(self):
        """'on', 'standby' ou None (sumiu e não dá para saber). Uma TV desligada costuma parar de responder, mas
        o roteador também pode ter dado outro endereço a ela: procura antes de decidir."""
        if not self.dados:
            return "standby"
        estado = self.ver()
        if estado is None and (self.procurada is None or time.monotonic() - self.procurada > DUVIDA):
            self.procurada = time.monotonic()
            self.reencontrar()
            estado = self.ver()
        if estado is None:
            return None if self.vista[0] == "on" and time.monotonic() - self.vista[1] < DUVIDA else "standby"
        return "on" if estado == "on" else "standby"

    def conferir(self):
        if not self.dados:
            return self.trocar(ligada=False, som=None)
        # Sumiu ligada: procura uma vez na rede. Nas outras vezes só pergunta, para não varrer a rede à toa
        ligada = (self.situacao() if self.vista[0] == "on" and self.procurada is None else self.ver()) == "on"
        valor, ate = self.previsto
        if valor is not None and time.time() < ate and ligada != valor:
            ligada = valor
        elif valor is not None and time.time() >= ate:
            self.previsto = (None, 0)
        self.trocar(ligada=ligada, som=som(self.dados["ip"]) if ligada else None)

    def acompanhar(self):
        while True:
            try:
                self.conferir()
            except Exception as e:  # noqa: BLE001 - a TV pode responder qualquer coisa
                print("TV:", e, flush=True)
            time.sleep(A_CADA)

    def energizar(self, ligar):
        """KEY_POWER alterna: só sai quando o estado de verdade é o contrário do pedido."""
        if not self.dados:
            return False, "nenhuma TV conectada"
        with self.energia:
            valor, ate = self.previsto
            if valor == ligar and time.time() < ate:
                return True, "ok"
            agora = self.ver() if ligar else self.situacao()
            if agora is None and not ligar:
                return False, "a TV não respondeu"
            if ligar == (agora == "on") and not (valor is not None and time.time() < ate):
                self.trocar(ligada=ligar)
                return True, "ok"
            if not ligar:
                self.apertar("KEY_POWER")
                self.previsto = (False, time.time() + 25)
                self.vista = ("standby", time.monotonic())
                self.trocar(ligada=False, som=None)
                return True, "ok"
            saindo = valor is False and time.time() < ate  # ainda desligando: responde "ligada" por alguns segundos
            self.previsto = (None, 0)
            self.fechar()
            for volta in range(8):
                acordar(self.dados.get("macs", []), self.dados["ip"])
                time.sleep(1.5)
                agora = self.ver()
                if agora == "on" and (not saindo or volta >= 2):
                    break
                if agora == "standby" and volta == 1:
                    self.apertar("KEY_POWER")
                if agora is None and volta == 4:
                    self.reencontrar()
            else:
                return False, "a TV não respondeu ao sinal de ligar"
            self.trocar(ligada=True, aviso="")
            return True, "ok"

    def reencontrar(self):
        """O roteador pode ter dado outro endereço: procura pelo MAC."""
        macs = set(self.dados.get("macs", []))
        if macs:
            varrer()
            ip = next((i for i, m in vizinhos().items() if m in macs), None)
        else:
            iguais = [t["ip"] for t in procurar() if (t["nome"], t["modelo"]) == (self.dados["nome"], self.dados.get("modelo"))]
            ip = iguais[0] if len(iguais) == 1 else None
        if ip and ip != self.dados["ip"]:
            self.fechar()
            self.dados = {**self.dados, "ip": ip}
            self.guardar(self.dados)

    # Teclas
    def fechar(self):
        with self.trava:
            if self.canal:
                self.canal.fechar()
                self.canal = None

    def apertar(self, tecla):
        with self.trava:
            for vez in (0, 1):
                try:
                    while self.canal and self.canal.receber(0.01) is not None:
                        pass  # se a TV fechou a conexão, o erro aparece aqui, antes de a tecla se perder
                    if not self.canal:
                        d = self.dados
                        self.canal = Canal(d["ip"], d.get("token"), d.get("codigo", True), 5)
                        if self.canal.token and self.canal.token != d.get("token"):
                            self.dados = {**d, "token": self.canal.token}
                            self.guardar(self.dados)
                    self.canal.tecla(tecla)
                    self.usado = time.time()
                    return
                except OSError as e:
                    if self.canal:
                        self.canal.fechar()
                    self.canal = None
                    if vez or isinstance(e, Recusada):  # a conexão guardada pode ter caído: uma segunda chance
                        raise

    def entregar(self):
        while True:
            try:
                tecla, quando = self.fila.get(timeout=1)
            except queue.Empty:
                self.manter()
                continue
            if time.time() - quando > 5:
                continue  # toque antigo, de quando a TV não respondia
            try:
                self.apertar(tecla)
                self.trocar(aviso="")
                if tecla in ("KEY_VOLUP", "KEY_VOLDOWN", "KEY_MUTE") and self.fila.empty():
                    time.sleep(0.3)
                    self.trocar(som=som(self.dados["ip"]))
            except Exception as e:  # noqa: BLE001
                print("TV:", e, flush=True)
                self.trocar(aviso="A TV recusou a permissão. Conecte de novo." if isinstance(e, Recusada)
                            else "A TV não respondeu.")

    def manter(self):
        """Responde aos sinais da TV e fecha a conexão parada há um minuto."""
        with self.trava:
            if not self.canal:
                return
            try:
                if time.time() - self.usado > 60:
                    raise ConnectionError
                while self.canal.receber(0.05) is not None:
                    pass
            except OSError:
                self.canal.fechar()
                self.canal = None

    def tecla(self, nome):
        if not self.dados:
            return False, "nenhuma TV conectada"
        if not re.fullmatch(r"KEY_[A-Z0-9_]{1,30}", str(nome)) or "POWER" in nome:
            return False, "tecla desconhecida"
        self.fila.put((nome, time.time()))
        return True, "ok"

    def app(self, nome):
        if not self.dados or nome not in APPS:
            return False, "app desconhecido"
        for i in APPS[nome]:
            r = urllib.request.Request(f"http://{self.dados['ip']}:{INFO}/api/v2/applications/{i}", b"", method="POST")
            try:
                with urllib.request.urlopen(r, timeout=5):
                    return True, "ok"
            except OSError as e:
                erro = e
        return False, ("Este app não está instalado na TV" if getattr(erro, "code", 0) == 404
                       else "A TV não respondeu")

    # Primeira vez
    def conectar(self, achada):
        """Pede a permissão na TV e espera a pessoa aceitar com o controle dela."""
        try:
            c = Canal(achada["ip"], None, achada["codigo"], 45)
        except Recusada as e:
            return False, str(e)[0].upper() + str(e)[1:] + "."
        except OSError as e:
            return False, f"Não foi possível conectar: {e}"
        self.fechar()
        self.dados = {**achada, "token": c.token}
        self.guardar(self.dados)
        with self.trava:
            self.canal, self.usado = c, time.time()
        self.previsto = (None, 0)
        self.aviso = ""
        self.conferir()
        self.mudou()
        return True, f"{achada['nome']} conectada."

    def esquecer(self):
        self.fechar()
        self.dados = {}
        self.guardar({})
        self.trocar(ligada=False, som=None, aviso="")
        self.mudou()
        return True, "ok"
