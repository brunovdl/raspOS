"""A vida do Lume no Quadro: o que ele sente, o que pensa e o que resolve fazer. Sem telas: quem desenha é o raspos-quadro.

Ele tem quatro vontades, de 0 (nenhuma) a 1 (muita): sono, fome, tédio e curiosidade. Elas crescem com o tempo e cada
atividade mata algumas. A cada escolha, ele pesa as vontades, a hora, o tempo lá fora e o que fez há pouco (cada coisa enjoa, e
a graça volta aos poucos), com um pouco de acaso.
"""
import math
import random
import time

VONTADES = ("sono", "fome", "tedio", "curiosidade")
CRESCE = {"sono": 0.055, "fome": 0.22, "tedio": 9, "curiosidade": 6}  # por hora acordado
ENJOO = 14 * 60  # segundos: em quanto tempo volta a maior parte da graça de repetir uma atividade
CHUVA = ("chuva", "tempestade")


def _faixa(h, a, b):
    """A hora h está entre a e b? A faixa pode passar da meia-noite."""
    return a <= h < b if a <= b else h >= a or h < b


# nome: (onde, segundos, o que muda nas vontades, vontade de fazer agora, pensamentos ao decidir, comentários durante)
# A vontade recebe as vontades v e a situação c; zero ou menos: nem pensar.
ATIVIDADES = {
    # Fora de casa
    "balanco": ("fora", (25, 45), {"tedio": -.45},
                lambda v, c: .35 + v["tedio"] * .7 if c["agradavel"] else 0,
                ["Vou me balançar um pouco!", "Aquele balanço está me chamando…"],
                ["Mais alto!", "Daqui dá para ver longe.", "Uhuuu!"]),
    "piscina": ("fora", (35, 60), {"tedio": -.5},
                lambda v, c: .6 + v["tedio"] * .6 if c["quente"] and c["cat"] in ("sol", "nuvem") and _faixa(c["h"], 9, 18) else 0,
                ["{temp}! Vou para a piscina.", "Que calor… hora de um mergulho."],
                ["Que água boa!", "Daqui eu não saio.", "Ahhh, refrescou."]),
    "regar": ("fora", (18, 28), {"tedio": -.2},
              lambda v, c: (.75 if c["quente"] else .4) if c["claro"] and not c["nevado"] and not c["regou"] else 0,
              ["Minhas flores estão com sede.", "Vou regar o jardim."],
              ["Cresçam, cresçam!", "Essa aqui já vai abrir.", "Pronto, bebam com calma."]),
    "ler_fora": ("fora", (35, 60), {"curiosidade": -.5, "tedio": -.15},
                 lambda v, c: .15 + v["curiosidade"] * .8 if c["agradavel"] and c["claro"] else 0,
                 ["Vou ler na sombra da árvore.", "Bom dia para um livro lá fora."],
                 ["Só mais um capítulo…", "Hmm, eu não sabia disso.", "Que história boa."]),
    "bola": ("fora", (20, 35), {"tedio": -.5, "fome": .05},
             lambda v, c: .35 + v["tedio"] * .6 if c["agradavel"] and c["claro"] and not c["nevado"] else 0,
             ["Bora jogar bola?", "Preciso me mexer um pouco."],
             ["Goool!", "Vinte embaixadinhas… quase!", "Essa foi por pouco."]),
    "borboleta": ("fora", (18, 30), {"curiosidade": -.35, "tedio": -.2},
                  lambda v, c: .2 + v["curiosidade"] * .6 if c["claro"] and c["agradavel"] and c["est"] in ("primavera", "verao") else 0,
                  ["Olha, uma borboleta!", "Quem é você, bichinho?"],
                  ["Fica quietinha…", "Que asas bonitas.", "Ela gostou de mim!"]),
    "folhas": ("fora", (22, 35), {"tedio": -.15},
               lambda v, c: .7 if c["est"] == "outono" and c["claro"] and c["seco"] else 0,
               ["Quanta folha no quintal! Vou varrer.", "O outono não dá folga."],
               ["Varre daqui, varre dali…", "Caiu mais uma. Sempre cai.", "Agora sim."]),
    "boneco": ("fora", (30, 45), {"tedio": -.5},
               lambda v, c: .9 if c["nevado"] and c["claro"] and c["seco"] else 0,
               ["Vou visitar meu boneco de neve!", "Será que o boneco está com frio?"],
               ["Ele precisa de um nome.", "Que nariz elegante.", "Brrr, mas vale a pena."]),
    "estrelas": ("fora", (30, 50), {"curiosidade": -.4, "tedio": -.2},
                 lambda v, c: .9 if not c["claro"] and c["cat"] == "sol" and not c["frio"] else 0,
                 ["O céu está limpo. Vou ver as estrelas.", "Noite boa para contar estrelas."],
                 ["Uma, duas, três… perdi a conta.", "Será que tem um Lume lá em cima?", "Aquela ali piscou para mim."]),
    "passear": ("fora", (6, 12), {"tedio": -.12},
                lambda v, c: .45 if c["claro"] and c["seco"] else 0,
                ["Vou dar uma volta.", "Vou esticar as pernas."],
                ["Que ar gostoso.", "Está tudo em ordem por aqui.", "E agora, o que eu faço?"]),
    # Dentro de casa
    "janela": ("dentro", (20, 35), {"tedio": -.12},
               lambda v, c: .75 if not c["seco"] else .12,
               ["Vou ver a chuva pela janela."],
               ["Gosto do barulho da chuva.", "As flores agradecem.", "Aqui dentro está quentinho."]),
    "cozinhar": ("dentro", (30, 45), {"fome": -.85, "tedio": -.1},
                 lambda v, c: v["fome"] * (2.2 if c["refeicao"] else 1.2) - .25,
                 ["Bateu uma fome… vou cozinhar.", "Hora de preparar alguma coisa gostosa."],
                 ["O cheiro está ótimo!", "Falta só uma pitada de sal.", "Hoje tem sopa."]),
    "chocolate": ("dentro", (25, 40), {"tedio": -.2},
                  lambda v, c: (.8 if c["frio"] else .5 if not c["seco"] else .3 if not c["claro"] and not c["quente"] else 0),
                  ["Um chocolate quente cai bem agora.", "{temp}… pede um chocolate quente."],
                  ["Cuidado, está quente.", "Com espuminha, do jeito que eu gosto."]),
    "ler": ("dentro", (35, 60), {"curiosidade": -.55, "tedio": -.15},
            lambda v, c: .1 + v["curiosidade"] * (.9 if not c["agradavel"] or not c["claro"] else .4),
            ["Vou entrar e ler um pouco.", "Meu livro parou na melhor parte."],
            ["Só mais um capítulo…", "Hmm, interessante.", "Eu sabia que era ele!"]),
    "musica": ("dentro", (20, 35), {"tedio": -.45},
               lambda v, c: (.5 if not c["agradavel"] else .3) + v["tedio"] * .5 if _faixa(c["h"], 8, 21.5) else 0,
               ["Vou pôr uma música!", "Hora de dançar na sala."],
               ["Essa é a minha favorita!", "Um pra lá, dois pra cá."]),
    "desenhar": ("dentro", (30, 45), {"curiosidade": -.2, "tedio": -.35},
                 lambda v, c: (.55 if not c["agradavel"] else .15) + v["tedio"] * .3 if _faixa(c["h"], 7, 21) else 0,
                 ["Tive uma ideia para um desenho!", "Vou pintar um pouco."],
                 ["Um solzinho aqui no canto…", "Ficou parecido comigo?", "Vai para a porta da geladeira."]),
    "arrumar": ("dentro", (20, 30), {"tedio": -.1},
                lambda v, c: .5 if not c["seco"] else .2,
                ["Essa casa está uma bagunça. Vou arrumar."],
                ["De onde vem tanta poeira?", "Agora sim, cheirosa."]),
    "soneca": ("dentro", (40, 70), {"sono": -.35},
               lambda v, c: v["sono"] * 2.2 - .2 if _faixa(c["h"], 13, 16) else 0,
               ["Uma soneca depois do almoço…", "Vou fechar os olhos só um minutinho."], []),
    "dormir": ("dentro", (600, 900), {"sono": -1},
               lambda v, c: 9 if c["dormir"] else 0,
               ["Que sono… vou para a cama. Boa noite!", "Hora de dormir. Até amanhã!"], []),
    "agua": ("dentro", (8, 12), {}, lambda v, c: 0,  # só no meio da noite, por acaso
             ["Só vim beber uma água…"], ["Zzz… já volto a dormir."]),
}


class Vida:
    def __init__(self, dados=None, agora=None, acaso=None):
        self.acaso = acaso or random.Random()
        d = dados if isinstance(dados, dict) else {}
        agora = agora or time.time()
        v = d.get("vontades") if isinstance(d.get("vontades"), dict) else {}
        self.v = {k: self._limite(v.get(k, .4)) for k in VONTADES}
        fez = d.get("fez") if isinstance(d.get("fez"), dict) else {}
        self.fez = {a: q for a, q in fez.items() if a in ATIVIDADES and isinstance(q, (int, float)) and q <= agora}
        self.ultima = d.get("ultima") if d.get("ultima") in ATIVIDADES else None
        self.regou = d.get("regou", "")
        self.quando = agora
        self.molhado = None  # estava chovendo na última olhada?
        passou = (agora - d["quando"]) / 3600 if isinstance(d.get("quando"), (int, float)) else 0
        if passou > 0:  # viveu sem ninguém olhando
            for k in VONTADES:
                self.v[k] = self._limite(self.v[k] + CRESCE[k] * min(passou, 3) * (.5 if k != "sono" else 1))

    @staticmethod
    def _limite(x):
        return max(0.0, min(1.0, float(x))) if isinstance(x, (int, float)) else .4

    def guardar(self):
        return {"vontades": {k: round(x, 3) for k, x in self.v.items()}, "fez": {a: int(q) for a, q in self.fez.items()},
                "ultima": self.ultima, "regou": self.regou, "quando": int(self.quando)}

    def situacao(self, tema, agora=None):
        """tema: {cat, temp, est, quente, frio}. Acrescenta a hora e o que ela significa para o Lume."""
        tm = time.localtime(agora or time.time())
        h, dia = tm.tm_hour + tm.tm_min / 60, tm.tm_yday
        deita, acorda = 21.75 + (dia * 7 % 5) * .15, 6.25 + (dia * 3 % 4) * .15  # um pouco diferente a cada dia
        hoje = f"{tm.tm_year}-{dia}-{h >= 13}"  # o jardim ganha água de manhã e à tarde
        seco = tema["cat"] not in CHUVA
        nevado = tema["cat"] == "neve" or tema["frio"] and tema["est"] == "inverno"
        return {**tema, "h": h, "hoje": hoje, "seco": seco, "nevado": nevado,
                "claro": _faixa(h, 6.25, 18.75), "dormir": _faixa(h, deita, acorda),
                "agradavel": seco and not tema["frio"] and tema["cat"] != "neve" and _faixa(h, 6.25, 19.5),
                "refeicao": any(_faixa(h, a, b) for a, b in ((6.5, 8), (11.5, 13.25), (18.5, 20))),
                "regou": self.regou == hoje}

    def passar(self, agora, dormindo=False):
        """As vontades crescem com o tempo."""
        horas = max(0, min(agora - self.quando, 3600)) / 3600
        self.quando = agora
        for k in VONTADES:
            self.v[k] = self._limite(self.v[k] + CRESCE[k] * horas * (0 if dormindo else 1))

    def entrar_ja(self, c):
        """O motivo para largar tudo e ir para casa, ou None."""
        if c["cat"] == "tempestade":
            return self.acaso.choice(["Trovão! Já para dentro!", "Tempestade… vou para casa!"])
        if not c["seco"]:
            return self.acaso.choice(["Opa, chuva! Vou para casa.", "Começou a chover. Correndo para dentro!"])
        if c["dormir"]:
            return self.acaso.choice(ATIVIDADES["dormir"][4])
        return None

    def ato(self, nome, c, pensamento=None):
        onde, (de, ate), _muda, _quer, decide, _durante = ATIVIDADES[nome]
        temp = f"{round(c['temp'])}°" if c.get("temp") is not None else "Este tempo"
        return {"nome": nome, "onde": onde, "dur": self.acaso.uniform(de, ate),
                "pensa": (pensamento or self.acaso.choice(decide)).replace("{temp}", temp)}

    def escolher(self, c):
        """A próxima atividade. Quem dorme pode acordar para beber água; quem vê a chuva parar fica com vontade de sair."""
        parou, self.molhado = bool(self.molhado) and c["seco"], not c["seco"]
        if c["dormir"]:
            if self.ultima == "dormir" and self.acaso.random() < .07:
                return self.ato("agua", c)
            return self.ato("dormir", c)
        notas = {}
        for nome, (onde, _d, _m, quer, _p, _c) in ATIVIDADES.items():
            if onde == "fora" and not c["seco"]:
                continue
            n = quer(self.v, c)
            if n > 0:
                n *= 1 - .95 * math.exp(-(self.quando - self.fez.get(nome, 0)) / ENJOO)
                perto = self.ultima and ATIVIDADES[self.ultima][0] == onde  # sem entrar e sair a toda hora
                notas[nome] = n + self.acaso.uniform(0, .25) + (.15 if perto else 0) + (.4 if parou and onde == "fora" else 0)
        nome = max(notas, key=notas.get) if notas else "ler"
        if parou and ATIVIDADES[nome][0] == "fora":
            return self.ato(nome, c, "A chuva parou! Vou sair.")
        if self.ultima in ("dormir", "agua") and c["h"] < 10:
            return self.ato(nome, c, self.acaso.choice(["Bom dia! Dormi muito bem.", "Bom dia! O que temos para hoje?"]))
        return self.ato(nome, c)

    def fez_isso(self, nome, c, parte=1.0):
        """Terminou (ou largou no meio) a atividade: as vontades mudam na proporção do que foi feito."""
        for k, x in ATIVIDADES[nome][2].items():
            self.v[k] = self._limite(self.v[k] + x * max(0, min(1, parte)))
        if nome == "regar" and parte > .5:
            self.regou = c["hoje"]
        self.fez[nome], self.ultima = self.quando, nome

    def comentario(self, nome):
        l = ATIVIDADES[nome][5]
        return self.acaso.choice(l) if l else None
