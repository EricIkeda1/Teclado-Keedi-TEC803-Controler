"""
Teclas do Keedi TEC803 (layout ABNT2) e prévia de cada efeito.

Autor: Eric Yuji Ikeda
Copyright (c) 2026 Eric Yuji Ikeda

As posições são em teclas de 19,05 mm: x para a direita, y na direção de quem
digita. As cores seguem as fotos do produto, com uma cor por fileira.
"""

import math
from dataclasses import dataclass

LARGURA, ALTURA = 22.5, 6.25                 # área ocupada pelas teclas
CORES_DAS_FILEIRAS = (356, 14, 40, 138, 202, 274)       # matiz, em graus


@dataclass(frozen=True)
class Tecla:
    numero: int
    codigo: str
    legenda: str
    fila: int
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


def _montar():
    teclas = []

    def linha(fila, x, *itens):
        y = 0 if fila == 0 else fila + .25
        for item in itens:
            if isinstance(item, str):
                item = (item, item)
            codigo, legenda, largura, altura = (*item, 1, 1)[:4]
            teclas.append(Tecla(len(teclas), codigo, legenda, fila, x, y,
                                largura, altura))
            x += largura

    linha(0, 0, "Esc")
    linha(0, 2, "F1", "F2", "F3", "F4")
    linha(0, 6.5, "F5", "F6", "F7", "F8")
    linha(0, 11, "F9", "F10", "F11", "F12")
    linha(0, 15.25, "PrtSc", "ScrLk", "Pause")
    linha(1, 0, ("'", "' \""),
          *((n, f"{n} {s}") for n, s in zip("1234567890", "!@#$%¨&*()")),
          ("-", "- _"), ("=", "= +"), ("Backspace", "seta <", 2))
    linha(1, 15.25, "Ins", "Home", "PgUp")
    linha(1, 18.5, "Num", ("N/", "/"), ("N*", "*"), ("N-", "-"))
    linha(2, 0, ("Tab", "Tab", 1.5), *"QWERTYUIOP", ("´", "´ `"),
          ("[", "[ {"))
    linha(2, 13.75, ("Enter", "seta enter", 1.25, 2))
    linha(2, 15.25, "Del", "End", "PgDn")
    linha(2, 18.5, ("N7", "7"), ("N8", "8"), ("N9", "9"), ("N+", "+"))
    linha(3, 0, ("Caps", "CapsLk", 1.75), *"ASDFGHJKLÇ", ("~", "~ ^"),
          ("]", "] }"))
    linha(3, 18.5, ("N4", "4"), ("N5", "5"), ("N6", "6"), ("N.", "."))
    linha(4, 0, ("ShiftE", "Shift", 1.25), ("\\", "\\ |"), *"ZXCVBNM",
          (",", ", <"), (".", ". >"), (";", "; :"), ("/", "/ ?"),
          ("ShiftD", "Shift", 1.75))
    linha(4, 16.25, ("Cima", "seta ^"))
    linha(4, 18.5, ("N1", "1"), ("N2", "2"), ("N3", "3"),
          ("NEnter", "seta enter", 1, 2))
    linha(5, 0, ("CtrlE", "Ctrl", 1.25), ("Win", "janela", 1.25),
          ("Alt", "Alt", 1.25), ("Espaço", "traço", 6.25),
          ("AltGr", "AltGr", 1.25), ("Fn", "Fn", 1.25),
          ("Menu", "menu", 1.25), ("CtrlD", "Ctrl", 1.25))
    linha(5, 15.25, ("Esquerda", "seta <"), ("Baixo", "seta v"),
          ("Direita", "seta >"))
    linha(5, 18.5, ("N0", "0", 2), ("N,", ","))
    return tuple(teclas)


TECLAS = _montar()
POR_CODIGO = {t.codigo: t for t in TECLAS}


# -------------------------------------------------------------- prévias
# Cada função recebe (tecla, tempo, toques) e devolve (matiz, intensidade).
# Matiz None usa a cor da fileira, como no TEC803. Um toque é um par
# (tecla, instante).

def perto(distancia, raio):
    return max(0.0, 1 - abs(distancia) / raio)


def desde(k, t, toques):
    return min((t - quando for tecla, quando in toques if tecla is k),
               default=99.0)


def _chuva(k, t, _):
    coluna = round(k.cx)
    gota = (t * (3.5 + coluna % 3) + coluna * 5.3) % 11 - 1
    return None, perto(k.cy - gota, .7 if k.cy > gota else 2.6)


def _meteoro(k, t, _):
    maior = 0.0
    for m in range(3):
        atras = (t * 11 + m * 13) % 39 - 4 - k.cx
        faixa = perto(k.cy - (1 + m * 2) - math.sin(m), 1.1)
        maior = max(maior, faixa * perto(atras, 7 if atras >= 0 else .8))
    return None, maior


def _fogo(k, t, _):
    onda = (.5 + .25 * math.sin(t * 5 + k.cx * 1.3 + k.sorte * 6)
            + .25 * math.sin(t * 8.3 - k.cx * .7))
    calor = min(1, max(0, onda * .9 + (k.cy - 3) * .22))
    return None, .1 + calor * .9


_ORDEM = {k.numero: i for i, k in enumerate(sorted(
    TECLAS, key=lambda k: (k.fila, -k.cx if k.fila % 2 else k.cx)))}


def _serpente(k, t, _):
    atras = (t * 22 - _ORDEM[k.numero]) % (len(TECLAS) + 12)
    return None, 1 - atras / 16 if atras < 16 else 0


def _ripple(k, t, toques):
    maior = .04
    for tecla, quando in toques:
        idade = t - quando
        raio = math.hypot(k.cx - tecla.cx, k.cy - tecla.cy)
        maior = max(maior, perto(raio - idade * 9, 1.3) * (1 - idade / 1.6))
    return None, maior


# código: (nome, cor do ícone, reage a teclas, função)
PREVIAS = {
    "fixo": ("Estático", "#b478ff", False, lambda k, t, q: (None, 1)),
    "respiracao": ("Respiração", "#62d5ff", False, lambda k, t, q: (
        None, .5 - .5 * math.cos(t * 1.7))),
    "onda": ("Onda", "#3ddc74", False, lambda k, t, q: (
        None, .5 + .5 * math.sin(k.cx * .55 - t * 3.2))),
    "ciclo": ("Ciclo de Cores", "#d97bff", False, lambda k, t, q: (
        t * 45, 1)),
    "rotacao": ("Rotação", "#ff9f5a", False, lambda k, t, q: (
        None, .5 + .5 * math.cos(2 * math.atan2(
            k.cy - 3.1, (k.cx - 11.2) / 2.2) - t * 2.6))),
    "diagonal": ("Diagonal", "#5aa2ff", False, lambda k, t, q: (
        None, .5 + .5 * math.sin((k.cx + k.cy * 1.6) * .6 - t * 3.2))),
    "senoide": ("Senoide", "#ffd45a", False, lambda k, t, q: (
        None, perto(k.cy - 3.2 - 2.4 * math.sin(k.cx * .55 + t * 2.4),
                       1.5))),
    "estrelas": ("Estrelas", "#6ff0ff", False, lambda k, t, q: (
        None,
        max(0, math.sin(t * (.8 + k.sorte) + k.sorte * 40)) ** 5)),
    "chuva": ("Chuva", "#5ab4ff", False, _chuva),
    "meteoro": ("Meteoro", "#ff6be0", False, _meteoro),
    "fogo": ("Fogo", "#ff7a45", False, _fogo),
    "serpente": ("Serpente", "#8cf05a", False, _serpente),
    "reativo": ("Reativo (Tecla)", "#ff6fae", True, lambda k, t, q: (
        None, max(.05, 1 - desde(k, t, q) / .9))),
    "apaga": ("Reativo inverso", "#9aa7ff", True, lambda k, t, q: (
        None, min(1, desde(k, t, q) / .9))),
    "ripple": ("Ripple", "#5a8bff", True, _ripple),
    "desenho": ("Desenho gravado", "#c9d1de", False, lambda k, t, q: (
        None, 1 if k.codigo in ("W", "A", "S", "D") else 0)),
}
