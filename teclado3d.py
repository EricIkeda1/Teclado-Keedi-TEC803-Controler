"""
Teclado em 3D do TEC803 RGB Studio: layout ABNT2, prévias e desenho.

Autor: Eric Yuji Ikeda
Copyright (c) 2026 Eric Yuji Ikeda

As partes que não mudam (corpo, teclas e legendas) são desenhadas uma vez a
cada mudança de vista. A cada quadro só a luz é recalculada e somada a elas.
"""

import colorsys
import math
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

LARGURA, ALTURA = 22.5, 6.25      # tamanho do teclado, em teclas
FUNDO = (7, 9, 15)
REDUCAO = 4                       # a luz é calculada numa imagem menor


# --------------------------------------------------------------- teclas

@dataclass(frozen=True)
class Tecla:
    numero: int
    codigo: str
    legenda: str
    x: float
    y: float
    largura: float
    altura: float

    @property
    def cx(self):
        return self.x + self.largura / 2

    @property
    def cy(self):
        return self.y + self.altura / 2

    @property
    def sorte(self):
        """Número fixo de 0 a 1, para os efeitos que parecem aleatórios."""
        return abs(math.sin(self.numero * 91.7) * 4375.5) % 1


def montar_teclas():
    teclas = []

    def linha(x, y, *itens):
        for item in itens:
            if isinstance(item, str):
                item = (item, item)
            codigo, legenda, largura, altura = (*item, 1, 1)[:4]
            teclas.append(Tecla(len(teclas), codigo, legenda, x, y,
                                largura, altura))
            x += largura

    linha(0, 0, "Esc")
    linha(2, 0, "F1", "F2", "F3", "F4")
    linha(6.5, 0, "F5", "F6", "F7", "F8")
    linha(11, 0, "F9", "F10", "F11", "F12")
    linha(15.25, 0, "PrtSc", "ScrLk", "Pause")
    linha(0, 1.25, ("'", "\"\n'"),
          *((n, f"{s}\n{n}") for s, n in zip("!@#$%¨&*()", "1234567890")),
          ("-", "_\n-"), ("=", "+\n="), ("Backspace", "<-", 2))
    linha(0, 2.25, ("Tab", "Tab", 1.5), *"QWERTYUIOP", ("´", "`\n´"),
          ("[", "{\n["))
    linha(13.75, 2.25, ("Enter", "Enter", 1.25, 2))
    linha(0, 3.25, ("Caps", "Caps", 1.75), *"ASDFGHJKLÇ", ("~", "^\n~"),
          ("]", "}\n]"))
    linha(0, 4.25, ("ShiftE", "Shift", 1.25), ("\\", "|\n\\"), *"ZXCVBNM",
          (",", "<\n,"), (".", ">\n."), (";", ":\n;"), ("/", "?\n/"),
          ("ShiftD", "Shift", 1.75))
    linha(0, 5.25, ("CtrlE", "Ctrl", 1.25), ("Win", "Win", 1.25),
          ("Alt", "Alt", 1.25), ("Espaço", "", 6.25),
          ("AltGr", "AltGr", 1.25), ("Fn", "Fn", 1.25),
          ("Menu", "Menu", 1.25), ("CtrlD", "Ctrl", 1.25))
    linha(15.25, 1.25, "Ins", "Home", "PgUp")
    linha(15.25, 2.25, "Del", "End", "PgDn")
    linha(16.25, 4.25, ("Cima", "^"))
    linha(15.25, 5.25, ("Esquerda", "<"), ("Baixo", "v"), ("Direita", ">"))
    linha(18.5, 1.25, "Num", ("N/", "/"), ("N*", "*"), ("N-", "-"))
    linha(18.5, 2.25, ("N7", "7"), ("N8", "8"), ("N9", "9"),
          ("N+", "+", 1, 2))
    linha(18.5, 3.25, ("N4", "4"), ("N5", "5"), ("N6", "6"))
    linha(18.5, 4.25, ("N1", "1"), ("N2", "2"), ("N3", "3"),
          ("NEnter", "Enter", 1, 2))
    linha(18.5, 5.25, ("N0", "0", 2), ("N,", ","))
    return tuple(teclas)


TECLAS = montar_teclas()
POR_CODIGO = {t.codigo: t for t in TECLAS}


# -------------------------------------------------------------- prévias
# Cada função recebe (tecla, tempo, toques) e devolve (matiz em graus,
# intensidade). Um toque é um par (tecla, instante).

def arco(k):
    return 320 + k.cx / LARGURA * 330


def perto(distancia, raio):
    return max(0.0, 1 - abs(distancia) / raio)


def desde(k, t, toques):
    return min((t - quando for tecla, quando in toques if tecla is k),
               default=99.0)


def _chuva(k, t, _):
    coluna = round(k.cx)
    gota = (t * (3.5 + coluna % 3) + coluna * 5.3) % 11 - 1
    return arco(k), perto(k.cy - gota, .7 if k.cy > gota else 2.6)


def _meteoro(k, t, _):
    maior = 0.0
    for m in range(3):
        atras = (t * 11 + m * 13) % 39 - 4 - k.cx
        faixa = perto(k.cy - (1 + m * 2) - math.sin(m), 1.1)
        maior = max(maior, faixa * perto(atras, 7 if atras >= 0 else .8))
    return arco(k), maior


def _fogo(k, t, _):
    onda = (.5 + .25 * math.sin(t * 5 + k.cx * 1.3 + k.sorte * 6)
            + .25 * math.sin(t * 8.3 - k.cx * .7))
    calor = min(1, max(0, onda * .9 + (k.cy - 3) * .22))
    return calor * 46, .12 + calor * .88


_ORDEM = {k.numero: i for i, k in enumerate(sorted(
    TECLAS, key=lambda k: (k.y, -k.x if round(k.y) % 2 else k.x)))}


def _serpente(k, t, _):
    atras = (t * 22 - _ORDEM[k.numero]) % (len(TECLAS) + 12)
    return arco(k), 1 - atras / 16 if atras < 16 else 0


def _ripple(k, t, toques):
    maior = .04
    for tecla, quando in toques:
        idade = t - quando
        raio = math.hypot(k.cx - tecla.cx, k.cy - tecla.cy)
        maior = max(maior, perto(raio - idade * 9, 1.3) * (1 - idade / 1.6))
    return arco(k), maior


# código: (nome, cor do ícone, reage a teclas, função)
PREVIAS = {
    "fixo": ("Estático", "#b478ff", False, lambda k, t, q: (arco(k), 1)),
    "respiracao": ("Respiração", "#62d5ff", False, lambda k, t, q: (
        arco(k), .5 - .5 * math.cos(t * 1.7))),
    "onda": ("Onda", "#3ddc74", False, lambda k, t, q: (
        arco(k) - t * 90, 1)),
    "ciclo": ("Ciclo de cores", "#d97bff", False, lambda k, t, q: (
        t * 45, 1)),
    "rotacao": ("Rotação", "#ff9f5a", False, lambda k, t, q: (
        math.degrees(math.atan2(k.cy - 3.1, (k.cx - 11.2) / 2.2)) + t * 90,
        1)),
    "diagonal": ("Diagonal", "#5aa2ff", False, lambda k, t, q: (
        (k.cx + k.cy * 2) * 18 - t * 90, 1)),
    "senoide": ("Senoide", "#ffd45a", False, lambda k, t, q: (
        arco(k), perto(k.cy - 3.2 - 2.4 * math.sin(k.cx * .55 + t * 2.4),
                       1.5))),
    "estrelas": ("Estrelas", "#6ff0ff", False, lambda k, t, q: (
        k.sorte * 720,
        max(0, math.sin(t * (.8 + k.sorte) + k.sorte * 40)) ** 5)),
    "chuva": ("Chuva", "#5ab4ff", False, _chuva),
    "meteoro": ("Meteoro", "#ff6be0", False, _meteoro),
    "fogo": ("Fogo", "#ff7a45", False, _fogo),
    "serpente": ("Serpente", "#8cf05a", False, _serpente),
    "reativo": ("Acende ao digitar", "#ff7ad1", True, lambda k, t, q: (
        arco(k), max(.05, 1 - desde(k, t, q) / .9))),
    "apaga": ("Apaga ao digitar", "#9aa7ff", True, lambda k, t, q: (
        arco(k), min(1, desde(k, t, q) / .9))),
    "ripple": ("Ripple", "#5a8bff", True, _ripple),
    "desenho": ("Desenho gravado", "#c9d1de", False, lambda k, t, q: (
        arco(k), 1 if k.codigo in "WASD" else 0)),
}

_TONS = [tuple(round(c * 255) for c in colorsys.hls_to_rgb(g / 360, .56, 1))
         for g in range(360)]


# -------------------------------------------------------------- desenho

def fonte(tamanho):
    for nome in ("seguisb.ttf", "segoeuib.ttf", "arialbd.ttf",
                 "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(nome, tamanho)
        except OSError:
            continue
    return ImageFont.load_default(tamanho)


class Teclado3D:
    VISTA = {"giro": -3.5, "queda": 38.0, "zoom": 1.03}

    def __init__(self):
        self.restaurar()
        self.tamanho = (0, 0)
        self._legendas = {k.numero: self._legenda(k) for k in TECLAS}

    # vista

    def restaurar(self):
        self.giro, self.queda, self.zoom = self.VISTA.values()

    def girar(self, giro, queda):
        self.giro = max(-40.0, min(40.0, giro))
        self.queda = max(5.0, min(65.0, queda))

    def aproximar(self, fator):
        self.zoom = max(.6, min(1.8, self.zoom * fator))

    def _projetar(self, x, y, z):
        largura, altura = self.tamanho
        g, q = math.radians(self.giro), math.radians(self.queda)
        x, y = x - LARGURA / 2, y - ALTURA / 2
        lado = x * math.cos(g) - y * math.sin(g)
        fundo = x * math.sin(g) + y * math.cos(g)
        perspectiva = 44 / (44 - fundo * math.sin(q) - z * math.cos(q))
        u = min(largura / 25.5, altura / 7.6) * self.zoom * perspectiva
        return (largura / 2 + lado * u,
                altura * .47 + (fundo * math.cos(q) - z * math.sin(q)) * u)

    def _retangulo(self, x, y, largura, altura, z, raio):
        pontos = []
        for cx, cy, inicio in ((x + largura - raio, y + raio, -90),
                               (x + largura - raio, y + altura - raio, 0),
                               (x + raio, y + altura - raio, 90),
                               (x + raio, y + raio, 180)):
            for passo in range(4):
                g = math.radians(inicio + passo * 30)
                pontos.append(self._projetar(cx + raio * math.cos(g),
                                             cy + raio * math.sin(g), z))
        return pontos

    @staticmethod
    def _laterais(baixo, cima):
        """Só as faces voltadas para quem olha."""
        for i, a in enumerate(cima):
            j = (i + 1) % len(cima)
            b, c = cima[j], baixo[j]
            if ((b[0] - a[0]) * (c[1] - a[1])
                    - (b[1] - a[1]) * (c[0] - a[0])) < 0:
                yield i, (a, b, c, baixo[i])

    def montar(self, largura, altura, rapido=False):
        """Desenha as camadas fixas. No modo rápido, sem suavizar bordas."""
        self.tamanho = (largura, altura)
        s = 1 if rapido else 2
        grande = (largura * s, altura * s)

        def ampliar(pontos):
            return [(x * s, y * s) for x, y in pontos]

        def pronto(imagem):
            return imagem.reduce(s) if s > 1 else imagem

        cima = self._retangulo(-.45, -.45, LARGURA + .9, ALTURA + .9, 0, .45)
        baixo = self._retangulo(-.45, -.45, LARGURA + .9, ALTURA + .9,
                                -.75, .45)
        fundo = Image.new("RGB", grande, FUNDO)
        corpo, silhueta = (Image.new("L", grande) for _ in range(2))
        d, dc = ImageDraw.Draw(fundo), ImageDraw.Draw(corpo)
        ds = ImageDraw.Draw(silhueta)
        for _, face in self._laterais(baixo, cima):
            d.polygon(ampliar(face), fill="#10131b", outline="#10131b")
            ds.polygon(ampliar(face), fill=255)
        d.polygon(ampliar(cima), fill="#0a0c12", outline="#3a4150", width=s)
        ds.polygon(ampliar(cima), fill=255)
        dc.polygon(ampliar(cima), fill=255)

        capas = Image.new("RGB", grande, "#12151d")
        recorte, borda = (Image.new("L", grande) for _ in range(2))
        d, dr = ImageDraw.Draw(capas), ImageDraw.Draw(recorte)
        db = ImageDraw.Draw(borda)
        self._luzes, topos = [], []
        for k in TECLAS:
            x, y, l, a = k.x, k.y, k.largura, k.altura
            luz = self._retangulo(x - .03, y - .03, l + .06, a + .06, .02,
                                  .16)
            db.polygon(ampliar(luz), fill=255)
            area = self._retangulo(x - .1, y - .1, l + .2, a + .2, .02, .16)
            self._luzes.append((k, luz, [(px / REDUCAO, py / REDUCAO)
                                         for px, py in area]))
            topos.append((k, self._retangulo(x + .06, y + .06, l - .12,
                                             a - .12, .04, .12),
                          self._retangulo(x + .14, y + .1, l - .28, a - .28,
                                          .5, .14)))
        self._mascara_legendas = Image.new("L", (largura, altura))
        for k, pe, topo in sorted(topos, key=lambda t: t[1][0][1]):
            for i, face in self._laterais(pe, topo):
                tom = "#0b0d13" if 4 < i < 11 else "#141821"
                d.polygon(ampliar(face), fill=tom, outline=tom)
                dr.polygon(ampliar(face), fill=255)
            d.polygon(ampliar(topo), fill="#20252f", outline="#3b4251")
            dr.polygon(ampliar(topo), fill=255, outline=255)
            self._escrever(k)

        self._fundo, self._corpo = pronto(fundo), pronto(corpo)
        # o reflexo some aos poucos nas laterais, para não parecer cortado
        margem = max(1, largura // 9)
        some = Image.new("L", (largura, 1))
        some.putdata([min(255, 255 * min(x, largura - 1 - x) // margem)
                      for x in range(largura)])
        self._mesa = ImageChops.multiply(ImageChops.invert(pronto(silhueta)),
                                         some.resize((largura, altura)))
        self._capas, self._recorte = pronto(capas), pronto(recorte)
        self._borda = pronto(borda)

    @staticmethod
    def _legenda(k):
        """Texto da tecla numa imagem de 100 pontos por tecla."""
        imagem = Image.new("L", (round(k.largura * 100), 100))
        d = ImageDraw.Draw(imagem)
        setas = {"Cima": 0, "Direita": 90, "Baixo": 180, "Esquerda": 270,
                 "Backspace": 270}
        meio = imagem.width / 2
        if k.codigo in setas:
            g = math.radians(setas[k.codigo])

            def ponto(x, y):
                return (meio + x * math.cos(g) - y * math.sin(g),
                        50 + x * math.sin(g) + y * math.cos(g))
            d.line([ponto(0, 20), ponto(0, -18)], fill=255, width=5)
            d.line([ponto(-12, -6), ponto(0, -19), ponto(12, -6)], fill=255,
                   width=5, joint="curve")
            return imagem
        linhas = k.legenda.split("\n")
        if len(linhas) > 1:
            tamanho = 34
        elif len(k.legenda) == 1:
            tamanho = 46
        else:
            tamanho = 22 if len(k.legenda) > 4 and k.largura == 1 else 28
        for i, texto in enumerate(linhas):
            y = 50 + (i - .5) * 38 if len(linhas) > 1 else 50
            d.text((meio, y), texto, fill=255, font=fonte(tamanho),
                   anchor="mm")
        return imagem

    def _escrever(self, k):
        """Deita a legenda sobre a tecla, na mesma perspectiva."""
        cx, cy = k.cx, k.cy - .04
        ox, oy = self._projetar(cx, cy, .5)
        ax, ay = self._projetar(cx + .5, cy, .5)
        bx, by = self._projetar(cx, cy + .5, .5)
        a, c = (ax - ox) / 50, (ay - oy) / 50
        b, e = (bx - ox) / 50, (by - oy) / 50
        det = a * e - b * c
        if abs(det) < 1e-6:
            return
        origem = self._legendas[k.numero]
        meio = origem.width / 2
        alcance_x = math.ceil(abs(a) * meio + abs(b) * 50) + 1
        alcance_y = math.ceil(abs(c) * meio + abs(e) * 50) + 1
        x0, y0 = math.floor(ox) - alcance_x, math.floor(oy) - alcance_y
        # caminho inverso: de cada ponto da tela para a legenda
        ia, ib, ic, ie = e / det, -b / det, -c / det, a / det
        dx, dy = x0 - ox, y0 - oy
        # reduz antes, para o texto pequeno não ficar serrilhado
        r = 2 if abs(a) < .6 else 1
        menor = origem.reduce(r) if r > 1 else origem
        deitada = menor.transform(
            (alcance_x * 2 + 1, alcance_y * 2 + 1), Image.Transform.AFFINE,
            (ia / r, ib / r, (ia * dx + ib * dy + meio) / r,
             ic / r, ie / r, (ic * dx + ie * dy + 50) / r),
            Image.Resampling.BICUBIC)
        self._mascara_legendas.paste(255, (x0, y0), deitada)

    def quadro(self, previa, tempo, toques, forca, matiz=None):
        """Imagem pronta, com a luz deste instante."""
        largura, altura = self.tamanho
        funcao = PREVIAS[previa][3]
        pequena = (max(1, largura // REDUCAO), max(1, altura // REDUCAO))
        luz = Image.new("RGB", pequena)
        d = ImageDraw.Draw(luz)
        for k, _, area in self._luzes:
            grau, nivel = funcao(k, tempo, toques)
            nivel = max(0, min(1, nivel)) * forca
            if nivel > .01:
                tom = _TONS[int(grau if matiz is None else matiz) % 360]
                d.polygon(area, fill=tuple(int(c * nivel) for c in tom))

        def ampliar(imagem):
            return imagem.resize((largura, altura),
                                 Image.Resampling.BILINEAR)

        halo = ampliar(luz.filter(ImageFilter.GaussianBlur(2.2)))
        reflexo = Image.new("RGB", pequena)
        reflexo.paste(luz, (0, pequena[1] // 5))
        reflexo = ampliar(reflexo.filter(ImageFilter.GaussianBlur(7)).point(
            lambda v: v * 2 // 5))
        cores = ampliar(luz)

        preto = Image.new("RGB", (largura, altura))
        soma = Image.composite(halo, preto, self._corpo)
        soma.paste(reflexo, mask=self._mesa)
        imagem = ImageChops.add(self._fundo, soma)
        imagem.paste(cores, mask=ImageChops.multiply(
            self._borda, cores.convert("L").point(lambda v: min(255, v * 6))))
        imagem.paste(self._capas, mask=self._recorte)
        imagem = ImageChops.add(imagem, halo.point(lambda v: v // 8))
        imagem.paste(cores.point(lambda v: min(255, 125 + v * 3 // 4)),
                     mask=self._mascara_legendas)
        return imagem

    def tecla_em(self, x, y):
        for k, contorno, _ in self._luzes:
            dentro = False
            for (x1, y1), (x2, y2) in zip(contorno,
                                          contorno[1:] + contorno[:1]):
                if (y1 > y) != (y2 > y) and (
                        x < (x2 - x1) * (y - y1) / (y2 - y1) + x1):
                    dentro = not dentro
            if dentro:
                return k
        return None
