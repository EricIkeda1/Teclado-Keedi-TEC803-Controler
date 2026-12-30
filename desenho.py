"""
Desenho do teclado do TEC803 RGB Studio: posição das teclas, prévias e luz.

Autor: Eric Yuji Ikeda
Copyright (c) 2026 Eric Yuji Ikeda

imagens/teclado.png é o teclado apagado e imagens/luz.png diz quanto cada
ponto do desenho recebe de luz. A cada quadro, a cor de cada tecla é
multiplicada pelo mapa de luz e somada ao teclado apagado.
"""

import colorsys
import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

PASTA = Path(__file__).resolve().parent / "imagens"
LARGURA = 22.5                    # largura do teclado, em teclas
REDUCAO = 6                       # as cores são calculadas numa imagem menor
MARGEM = 45                       # borda da imagem até o começo do teclado


# --------------------------------------------------------------- teclas

@dataclass(frozen=True)
class Tecla:
    numero: int
    codigo: str
    fila: int
    caixa: tuple      # esquerda, topo, direita e base, em pontos do desenho
    cx: float         # centro, em teclas, usado pelas prévias
    cy: float

    @property
    def sorte(self):
        """Número fixo de 0 a 1, para os efeitos que parecem aleatórios."""
        return abs(math.sin(self.numero * 91.7) * 4375.5) % 1


# Base de cada fila no desenho: altura na esquerda e quanto sobe por ponto.
_BASES = ((167, .0495), (212, .043), (250, .041), (292, .037), (337, .034),
          (388, .031))
_ALTURAS = (56, 47, 47, 47, 48, 54)

# (código, onde começa). Cada tecla vai até a seguinte; None deixa um espaço.
_FILAS = (
    ("Esc", 58, None, 117, "F1", 150, "F2", 192, "F3", 232, "F4", 275,
     None, 325, "F5", 342, "F6", 384, "F7", 427, "F8", 470, None, 520,
     "F9", 543, "F10", 585, "F11", 628, "F12", 672, None, 719,
     "PrtSc", 728, "ScrLk", 771, "Pause", 816, None, 864),
    ("'", 53, "1", 97, "2", 142, "3", 184, "4", 228, "5", 271, "6", 315,
     "7", 359, "8", 403, "9", 448, "0", 493, "-", 539, "=", 584,
     "Backspace", 630, None, 718, "Ins", 731, "Home", 775, "PgUp", 820,
     None, 868, "Num", 880, "N/", 926, "N*", 971, "N-", 1018, None, 1068),
    ("Tab", 48, "Q", 113, "W", 157, "E", 202, "R", 246, "T", 290, "Y", 336,
     "U", 380, "I", 425, "O", 470, "P", 516, "´", 562, "[", 608,
     "Enter", 655, None, 724, "Del", 732, "End", 777, "PgDn", 823, None, 871,
     "N7", 881, "N8", 929, "N9", 975, "N+", 1022, None, 1080),
    ("Caps", 40, "A", 118, "S", 163, "D", 207, "F", 254, "G", 299, "H", 344,
     "J", 389, "K", 435, "L", 482, "Ç", 528, "]", 575, "~", 621, None, 668,
     "N4", 884, "N5", 932, "N6", 980, None, 1029),
    ("ShiftE", 28, "Z", 128, "X", 176, "C", 222, "V", 269, "B", 315,
     "N", 361, "M", 408, ",", 455, ".", 502, "/", 549, "ShiftD", 599,
     None, 724, "Cima", 783, None, 832, "N1", 887, "N2", 937, "N3", 985,
     "NEnter", 1036, None, 1094),
    ("CtrlE", 14, "Win", 76, "Alt", 136, "Espaço", 198, "AltGr", 484,
     "Fn", 547, "Menu", 607, "CtrlD", 664, None, 729, "Esquerda", 738,
     "Baixo", 786, "Direita", 833, None, 885, "N0", 890, "N,", 992,
     None, 1040),
)
_DUAS_FILAS = {"Enter", "N+", "NEnter"}


def _montar_teclas():
    teclas = []
    for fila, itens in enumerate(_FILAS):
        pares = list(zip(itens[::2], itens[1::2]))
        for (codigo, x1), (_, x2) in zip(pares, pares[1:]):
            if codigo is None:
                continue
            meio = (x1 + x2) / 2
            base, subida = _BASES[fila]
            topo = base - subida * meio - _ALTURAS[fila]
            if codigo in _DUAS_FILAS:
                base, subida = _BASES[fila + 1]
            baixo = base - subida * meio
            linha = 0 if fila == 0 else fila + .25
            altura = 2 if codigo in _DUAS_FILAS else 1
            teclas.append(Tecla(
                len(teclas), codigo, fila, (x1, topo, x2, baixo),
                (meio - 18) / 1074 * LARGURA, linha + altura / 2))
    return tuple(teclas)


TECLAS = _montar_teclas()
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
    TECLAS, key=lambda k: (k.fila, -k.cx if k.fila % 2 else k.cx)))}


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
    "onda": ("Onda (Rainbow)", "#3ddc74", False, lambda k, t, q: (
        arco(k) - t * 90, 1)),
    "ciclo": ("Ciclo de Cores", "#d97bff", False, lambda k, t, q: (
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
    "reativo": ("Reativo (Tecla)", "#ff6fae", True, lambda k, t, q: (
        arco(k), max(.05, 1 - desde(k, t, q) / .9))),
    "apaga": ("Reativo inverso", "#9aa7ff", True, lambda k, t, q: (
        arco(k), min(1, desde(k, t, q) / .9))),
    "ripple": ("Ripple", "#5a8bff", True, _ripple),
    "desenho": ("Desenho gravado", "#c9d1de", False, lambda k, t, q: (
        arco(k), 1 if k.codigo in ("W", "A", "S", "D") else 0)),
}

_TONS = [tuple(round(c * 255) for c in colorsys.hsv_to_rgb(g / 360, 1, 1))
         for g in range(360)]


# -------------------------------------------------------------- desenho

def _resolver(matriz, termos):
    """Resolve um sistema linear pequeno, por eliminação de Gauss."""
    n = len(termos)
    m = [linha[:] + [t] for linha, t in zip(matriz, termos)]
    for i in range(n):
        maior = max(range(i, n), key=lambda linha: abs(m[linha][i]))
        m[i], m[maior] = m[maior], m[i]
        for j in range(n):
            if j != i:
                f = m[j][i] / m[i][i]
                m[j] = [a - f * b for a, b in zip(m[j], m[i])]
    return [m[i][n] / m[i][i] for i in range(n)]


def _perspectiva(de, para):
    """Coeficientes que levam os 4 pontos "de" aos 4 pontos "para"."""
    matriz, termos = [], []
    for (x, y), (u, v) in zip(de, para):
        matriz.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        matriz.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        termos += [u, v]
    return _resolver(matriz, termos)


class DesenhoTeclado:
    def __init__(self, fundo):
        self.fundo = fundo
        self._apagado = Image.open(PASTA / "teclado.png").convert("RGB")
        self._luz = Image.open(PASTA / "luz.png").convert("L")
        self.restaurar()

    # vista

    def restaurar(self):
        self.giro, self.queda, self.zoom = 0.0, 0.0, 1.0

    def girar(self, giro, queda):
        self.giro = max(-32.0, min(32.0, giro))
        self.queda = max(-28.0, min(35.0, queda))

    def aproximar(self, fator):
        self.zoom = max(.6, min(2.0, self.zoom * fator))

    def montar(self, largura, altura, rapido=False):
        """Prepara o desenho nesta posição e neste tamanho."""
        self.tamanho = (largura, altura)
        la, aa = self._apagado.size
        escala = min(largura / (la - 2 * MARGEM), altura / aa) * self.zoom
        g, q = math.radians(self.giro), math.radians(self.queda)

        def projetar(x, y):
            x, y = x - la / 2, y - aa / 2
            fundo = x * math.sin(g) + y * math.sin(q)
            p = 1800 / (1800 - fundo)
            return (largura / 2 + x * math.cos(g) * p * escala,
                    altura / 2 + y * math.cos(q) * p * escala)

        cantos = [(0, 0), (la, 0), (la, aa), (0, aa)]
        volta = _perspectiva([projetar(*c) for c in cantos], cantos)
        filtro = (Image.Resampling.BILINEAR if rapido
                  else Image.Resampling.BICUBIC)
        self._base = self._apagado.transform(
            self.tamanho, Image.Transform.PERSPECTIVE, volta, filtro,
            fillcolor=self.fundo)
        luz = self._luz.transform(
            self.tamanho, Image.Transform.PERSPECTIVE, volta, filtro)
        self._mapa = Image.merge("RGB", (luz, luz, luz))

        self._contornos = []
        for k in TECLAS:
            x1, y1, x2, y2 = k.caixa
            x1, x2 = x1 + MARGEM, x2 + MARGEM
            toque = [projetar(x, y) for x, y in
                     ((x1, y1), (x2, y1), (x2, y2), (x1, y2))]
            # a luz da última fila também chega na mesa
            fim = aa if k.fila == 5 or k.codigo == "NEnter" else y2 + 5
            comeco = y1 - (28 if k.fila == 0 else 5)
            area = [projetar(x, y) for x, y in
                    ((x1 - 8, comeco), (x2 + 8, comeco), (x2 + 8, fim),
                     (x1 - 8, fim))]
            self._contornos.append((k, toque, [
                (x / REDUCAO, y / REDUCAO) for x, y in area]))

    def quadro(self, previa, tempo, toques, forca, matiz=None):
        """Imagem com a luz deste instante. previa é um nome ou função."""
        largura, altura = self.tamanho
        funcao = previa if callable(previa) else PREVIAS[previa][3]
        cores = Image.new("RGB", (max(1, largura // REDUCAO),
                                  max(1, altura // REDUCAO)))
        d = ImageDraw.Draw(cores)
        for k, _, area in self._contornos:
            grau, nivel = funcao(k, tempo, toques)
            nivel = max(0, min(1, nivel)) * forca
            if nivel > .01:
                tom = _TONS[int(grau if matiz is None else matiz) % 360]
                d.polygon(area, fill=tuple(int(c * nivel) for c in tom))
        cores = cores.filter(ImageFilter.GaussianBlur(1)).resize(
            self.tamanho, Image.Resampling.BILINEAR)
        return ImageChops.add(self._base,
                              ImageChops.multiply(cores, self._mapa))

    def tecla_em(self, x, y):
        for k, contorno, _ in self._contornos:
            dentro = False
            for (x1, y1), (x2, y2) in zip(contorno,
                                          contorno[1:] + contorno[:1]):
                if (y1 > y) != (y2 > y) and (
                        x < (x2 - x1) * (y - y1) / (y2 - y1) + x1):
                    dentro = not dentro
            if dentro:
                return k
        return None
