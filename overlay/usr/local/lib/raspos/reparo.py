"""Correção de problemas do raspOS, usada pelo Lume.

O que roda sem perguntar é uma lista fechada (livre, abaixo): leituras do sistema e poucos consertos sem perda.
Comandos livres rodam sem shell, então não há como esconder outro comando dentro deles. Todo o resto pede um
toque na tela. A resposta da IA nunca decide isso: quem decide é este arquivo.
"""
import glob
import os
import re
import shlex
import shutil
import signal
import subprocess
import tempfile
import time

# ---------------------------------------------------------------- O que pode rodar sem perguntar
PASTAS = ("/var/log", "/etc/systemd", "/usr/lib/systemd", "/lib/systemd", "/run/systemd/system", "/sys/class", "/sys/devices",
          "/sys/block")
ARQUIVOS = {"/etc/os-release", "/usr/lib/os-release", "/etc/debian_version", "/etc/fstab", "/proc/meminfo", "/proc/loadavg",
            "/proc/swaps", "/proc/vmstat", "/proc/stat", "/proc/uptime", "/proc/mounts"}
NUMERO = r"\d{1,6}"
# Comando → opções aceitas. Uma opção fora da lista faz o comando pedir confirmação.
LEITURAS = {
    "ps": r"-?[A-Za-z]+|--sort=-?[%\w,]+|--no-headers|--forest", "free": r"-[bkmght]+", "uptime": r"-[ps]", "nproc": r"--all",
    "df": r"-[hTikm]+|--output=[\w,]+", "du": r"-[shxckm]+|-d\d?|--max-depth=\d", "ls": r"-[lahtrS1dR]+", "stat": r"-L",
    "cat": r"-n", "head": r"-n?\d*|-c\d*", "tail": r"-n?\d*|-c\d*", "wc": r"-[lwc]+",
    "grep": r"-[iEFvncowHhrqlx]+|-[ABCm]\d*", "sort": r"-[rnhuk\d,]+", "uniq": r"-[cdu]+", "cut": r"-[dfc].*",
    "journalctl": r"-[abekqrxn]+\d*|-[abekqrx]*u|-[unpogtS]|-n\d+|-p\w+|-b-?\d+|--no-pager|--no-hostname|--dmesg|--reverse|--list-boots|--disk-usage|"
                  r"--(since|until|unit|lines|priority|output|grep|boot|identifier)(=.*)?",
    "dmesg": r"-[THtkxe]+|--level=[\w,]+|--color=never", "lsblk": r"-[fnrlopb]+|--output=[\w,]+", "lsusb": r"-t", "lsmod": r"",
    "ss": r"-[tulnpase46]+", "dpkg": r"-[lsLV]", "top": r"-b|-bn\d|-n|-bn1", "vcgencmd": r"", "id": r"", "uname": r"-[arms]+",
    "date": r"", "ip": r"-br|-4|-6|-brief", "systemctl": r"-[lan]|-p|--no-pager|--plain|--no-legend|--all|--full|--failed|"
                                                  r"--lines=\d+|--(state|type|property)=[\w,-]+",
    "systemd-analyze": r"--no-pager",
}
LER_SYSTEMCTL = {"status", "show", "is-active", "is-failed", "is-enabled", "list-units", "list-timers", "list-unit-files", "cat"}
SEM_ARQUIVO = {"cat", "head", "tail", "wc", "grep", "sort", "uniq", "cut"}
# Nunca, nem com confirmação: segredos, os aparelhos da casa e o email da pessoa
PROIBIDO = (r"lume-chaves|/etc/g?shadow|\.ssh\b|/raspos/casa\b|aparelhos\.json|tv\.json|raspos-email|raspos-quadro/google|contas\.json|GLOBAL_PW|"
            r"dietpi-wifi|wpa_supplicant|/environ\b|:?8130\b|:?8140\b|/confirmar\b|lume\.json|raspos-casa\s+(?!restart|status)\w|id_(rsa|ed25519)")


def unidade_boa(u):
    return bool(re.fullmatch(r"[\w@:.\\-]+(\.service)?", u)) and not u.startswith("-") and not u.endswith(
        (".target", ".socket", ".mount", ".slice"))


def caminho_livre(p):
    r = os.path.realpath(p)
    return r in ARQUIVOS or os.path.normpath(p) in ARQUIVOS or any(r == b or r.startswith(b + "/") for b in PASTAS)


def separar(cmd):
    """Divide "a | b" em listas de argumentos. None se houver qualquer outro recurso do shell."""
    cmd = re.sub(r"\s2>\s*/dev/null|\s2>&1", " ", cmd.strip())
    if "\n" in cmd or "`" in cmd or "$" in cmd or len(cmd) > 500:
        return None
    try:
        l = shlex.shlex(cmd, posix=True, punctuation_chars=True)
        l.whitespace_split = True
        l.commenters = ""
        partes = list(l)
    except ValueError:
        return None
    lista = [[]]
    for p in partes:
        if p == "|":
            lista.append([])
        elif re.fullmatch(r"[();<>|&]+", p):
            return None
        else:
            lista[-1].append(p)
    return lista if all(lista) and len(lista) <= 5 else None


def leitura(a, entrada):
    """O comando a (lista) só lê, e só lê o que pode? entrada: recebe a saída de outro."""
    c, resto = a[0], a[1:]
    if c == "sudo" and resto:
        return leitura(resto, entrada)
    if c not in LEITURAS or any(x in ("--help",) for x in resto):
        return False
    soltos = [x for x in resto if not x.startswith("-")]
    for x in resto:
        if x.startswith("-") and not (LEITURAS[c] and re.fullmatch(LEITURAS[c], x)):
            return False
        # No journalctl e no systemctl um "/" pode ser só parte de um texto procurado: eles não abrem arquivos por ali
        # df e du só contam espaço, então podem olhar qualquer pasta
        if "/" in x and c not in ("df", "du") and not caminho_livre(x[x.index("/"):]):
            return False
        if c not in ("journalctl", "systemctl") and ".." in x:
            return False
    if c == "systemctl":
        return bool(soltos) and soltos[0] in LER_SYSTEMCTL or not soltos and "--failed" in resto
    if c == "vcgencmd":
        return bool(soltos) and soltos[0] in ("measure_temp", "get_throttled", "measure_clock", "measure_volts", "get_mem")
    if c == "ip":
        return all(x in ("a", "addr", "address", "r", "route", "link", "show", "dev", "wlan0", "eth0", "lo") for x in soltos)
    if c == "systemd-analyze":
        return soltos in ([], ["blame"], ["critical-chain"])
    if c == "ps":  # "ps auxe" mostraria as variáveis de cada programa, onde pode haver senha
        return not any(re.fullmatch(r"[A-Za-z]*e[A-Za-z]*", x) for x in soltos)
    if c == "uniq":  # o segundo nome seria um arquivo de saída
        return entrada and not soltos
    if c == "top":
        return any("b" in x for x in resto if x.startswith("-")) and any("n" in x for x in resto if x.startswith("-"))
    if c in ("date", "id", "uptime", "nproc", "uname", "lsmod", "free"):
        return not [x for x in soltos if not x.isdigit()] if c == "free" else not soltos
    if c in SEM_ARQUIVO and not entrada:  # sem arquivo e sem entrada ficaria esperando para sempre
        return any(x.startswith("/") for x in soltos)
    return True


def so_le(cmd):
    partes = None if re.search(PROIBIDO, cmd) else separar(cmd)
    return bool(partes) and all(leitura(a, n > 0) for n, a in enumerate(partes))


def livre(cmd, unidades=(), solto=lambda pid: False):
    """Comando que pode rodar sem perguntar, como lista de listas; None se precisa de um toque na tela.
    unidades: serviços que estão com erro agora. solto(pid): processo pesado que a pessoa não abriu."""
    if re.search(PROIBIDO, cmd):
        return None
    partes = separar(cmd)
    if not partes:
        return None
    if all(leitura(a, n > 0) for n, a in enumerate(partes)):
        return partes
    if len(partes) != 1:
        return None
    a = partes[0][1:] if partes[0][0] == "sudo" else partes[0]
    if a[:1] == ["systemctl"] and len(a) == 3 and a[1] in ("restart", "start", "reset-failed") and unidade_boa(a[2]) and \
            a[2].removesuffix(".service") in {u.removesuffix(".service") for u in unidades}:
        return [a]
    if a[:1] == ["journalctl"] and len(a) == 2 and re.fullmatch(r"--vacuum-(size=\d+M|time=\d+d)", a[1]) or a in (["apt-get", "clean"], ["apt", "clean"]):
        return [a]
    if a[:1] == ["renice"] and re.fullmatch(rf"renice (-n )?\+?(\d|1\d) (-p )?{NUMERO}", " ".join(a)):
        return [a]
    if a[:1] == ["kill"] and re.fullmatch(rf"kill (-(15|TERM|9|KILL) )?{NUMERO}", " ".join(a)) and solto(int(a[-1])):
        return [a]
    return None


def proibido(cmd):
    return bool(re.search(PROIBIDO, cmd))


def rodar(partes, limite=60):
    """Roda uma sequência ligada por "|", sem shell. Devolve (código, saída)."""
    dados, codigo = "", 0
    fim = time.monotonic() + limite
    with tempfile.TemporaryDirectory() as vazia:  # um caminho relativo não alcança nada
        for a in partes:
            try:
                p = subprocess.run(a, input=dados, capture_output=True, text=True, errors="replace", cwd=vazia,
                                   timeout=max(1, fim - time.monotonic()), env={**os.environ, "LC_ALL": "C.UTF-8", "SYSTEMD_PAGER": "", "PAGER": "cat"})
            except subprocess.TimeoutExpired:
                return -1, "passou do tempo e foi interrompido"
            except OSError as e:
                return 127, str(e)
            dados, codigo = p.stdout, p.returncode
            if p.stderr.strip():
                dados += p.stderr
    return codigo, dados.strip()


# ---------------------------------------------------------------- Processos
# Peças do sistema: o Lume não encerra nem oferece encerrar
PECAS = re.compile(r"systemd.*|\(sd-pam\)|init|dbus.*|Xorg|xinit|openbox|onboard|dropbear|sshd.*|login|agetty|getty|bash|sh|wpa_supplicant|"
                   r"dhc.*|udisksd|polkitd|gvfs.*|at-spi.*|dconf.*|pulseaudio|pipewire.*|wireplumber|llama-server|"
                   r"raspos-(?!(email|fotos|arquivos)$).*|apt|apt-get|dpkg.*|dietpi.*|unclutter.*|chronyd|cron|kthreadd|kworker.*")
# Trabalhos demorados que costumam ser de propósito: pergunta antes de encerrar
TRABALHO = re.compile(r"ffmpeg|rsync|cp|mv|dd|tar|gzip|xz|zstd|7z.*|unzip|gcc|cc1.*|g\+\+|make|ninja|cargo|rustc|go|node|java|git|"
                      r"mkfs.*|fsck.*|e2fsck|btrfs|curl|wget|aria2c|HandBrakeCLI|sha256sum|md5sum|smbd|nfsd|mariadbd|mysqld|postgres")


def nome_programa(comum, partes):
    """Nome do programa. O kernel corta em 15 letras (raspos-interfac), e um programa em Python pode aparecer como python3."""
    exe = os.path.basename(partes[0]) if partes else ""
    if re.fullmatch(r"python[\d.]*", exe):
        return os.path.basename(next((x for x in partes[1:] if x and not x.startswith("-")), comum))
    return exe if len(comum) == 15 and exe.startswith(comum) else comum


def origem(pid):
    """app (aberto na tela), servico:<nome>, solto (sem dono nem terminal) ou sessao (alguém está rodando)."""
    try:
        with open(f"/proc/{pid}/cgroup") as f:
            grupo = f.read()
        with open(f"/proc/{pid}/stat") as f:
            resto = f.read().rsplit(")", 1)[1].split()
        with open(f"/proc/{pid}/cmdline") as f:
            if not f.read():
                return "sistema"  # o próprio kernel
    except (OSError, IndexError):
        return "sumiu"
    if "raspos-gui.service" in grupo:
        return "app"
    unidade = re.search(r"/([^/]+\.service)\s*$", grupo.strip())
    if unidade and not re.match(r"dropbear|ssh|user@|getty|session", unidade.group(1)):
        return "servico:" + unidade.group(1)
    return "solto" if resto[1] == "1" and resto[4] == "0" else "sessao"


def encerrar(pids):
    """Pede para fechar; insiste só com o que continuar depois de 5 s."""
    def vivo(p):
        try:
            with open(f"/proc/{p}/stat") as f:
                return f.read().rsplit(")", 1)[1].split()[0] != "Z"
        except OSError:
            return False
    for sinal in (signal.SIGTERM, signal.SIGKILL):
        for p in pids:
            try:
                os.kill(int(p), sinal)
            except (OSError, ValueError):
                pass
        for _ in range(10):
            if not any(vivo(p) for p in pids):
                return True
            time.sleep(0.5)
    return not any(vivo(p) for p in pids)


# ---------------------------------------------------------------- Limpeza do cartão
def antigos():
    """Cópias que o sistema refaz sozinho e registros já arquivados."""
    l = [p for padrao in ("*.gz", "*.xz", "*.old", "*.[1-9]", "*/*.gz", "*/*.[1-9]") for p in glob.glob("/var/log/" + padrao)]
    return l + glob.glob("/var/cache/raspos/*.deb")


def limpar():
    antes = shutil.disk_usage("/").free
    rodar([["apt-get", "clean"]])
    rodar([["journalctl", "--vacuum-size=20M"]])
    for p in antigos():
        if os.path.isfile(p) and not os.path.islink(p):
            try:
                os.remove(p)
            except OSError:
                pass
    if subprocess.run(["pgrep", "-x", "chromium"], capture_output=True).returncode:  # fechado: o cache pode sair
        for p in glob.glob("/home/dietpi/.cache/chromium/*/*Cache*"):
            shutil.rmtree(p, ignore_errors=True)
    shutil.rmtree("/home/dietpi/.cache/thumbnails", ignore_errors=True)
    return max(0, shutil.disk_usage("/").free - antes)
