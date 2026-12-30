"""
Modelo 3D do Keedi TEC803, desenhado pela placa de vídeo.

Autor: Eric Yuji Ikeda
Copyright (c) 2026 Eric Yuji Ikeda

O modelo é construído aqui, a partir das medidas do produto (43 x 13 x 2,6 cm)
e das fotos: placa metálica fina, teclas altas flutuando sobre ela, switches
claros e uma cor por fileira. Cada tecla é uma peça de verdade, então dá para
girar, aproximar e ver as teclas descendo.

Unidade: 1 tecla = 19,05 mm. x vai para a direita, y vem na direção de quem
digita e z sobe. O topo da placa fica em z = 0.
"""

import colorsys
import math
import struct
from array import array

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from teclas import (ALTURA, CORES_DAS_FILEIRAS, LARGURA, PREVIAS, TECLAS)

# tipos de peça, usados pelo programa da placa de vídeo
TAMPA, PLACA, SWITCH, PLASTICO, EMBLEMA, CABO, MESA = range(7)

X1, X2, Y1, Y2 = -.12, LARGURA + .12, -.29, ALTURA + .29   # placa metálica
MESA_Z = -.78
DISTANCIA = 42.0                  # da câmera ao centro do teclado
MEIO = .53                        # altura do teclado na imagem
CENTRO = (LARGURA / 2, ALTURA / 2 + .1, .1)
ATLAS = 128                       # pontos por tecla na imagem das legendas
BORDA_LUZ = 1.5                   # a luz é calculada um pouco além da placa


# ---------------------------------------------------------------- peças

class Malha:
    """Junta vértices de todas as peças: posição, normal, tecla e tipo."""

    def __init__(self):
        self.dados, self.indices = array("f"), array("I")
        self.total = 0

    def juntar(self, pontos, triangulos, tecla, tipo, topo=()):
        normais = [[0.0, 0.0, 0.0] for _ in pontos]
        for a, b, c in triangulos:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = (
                pontos[a], pontos[b], pontos[c])
            ux, uy, uz, vx, vy, vz = (bx - ax, by - ay, bz - az, cx - ax,
                                      cy - ay, cz - az)
            n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
            for i in (a, b, c):
                for eixo in range(3):
                    normais[i][eixo] += n[eixo]
            self.indices.extend((a + self.total, b + self.total,
                                 c + self.total))
        topo = set(topo)
        for i, (p, n) in enumerate(zip(pontos, normais)):
            tamanho = math.hypot(*n) or 1
            self.dados.extend((*p, *(v / tamanho for v in n), tecla,
                               tipo + (.5 if i in topo else 0)))
        self.total += len(pontos)

    def aneis(self, aneis, tecla, tipo, topo_de=None, fechar=True):
        """Liga anéis de mesmo tamanho, de baixo para cima."""
        n = len(aneis[0])
        pontos = [p for anel in aneis for p in anel]
        triangulos = []
        for i in range(len(aneis) - 1):
            for j in range(n):
                a, b = i * n + j, i * n + (j + 1) % n
                triangulos += [(a, b, b + n), (a, b + n, a + n)]
        if fechar:
            ultimo = aneis[-1]
            pontos.append(tuple(sum(p[e] for p in ultimo) / n
                                for e in range(3)))
            base = (len(aneis) - 1) * n
            triangulos += [(base + j, base + (j + 1) % n, len(pontos) - 1)
                           for j in range(n)]
        topo = range(topo_de * n, len(pontos)) if topo_de is not None else ()
        self.juntar(pontos, triangulos, tecla, tipo, topo)


def contorno(x1, y1, x2, y2, raio, passos=5):
    """Retângulo de cantos redondos, no sentido que deixa a normal para fora."""
    pontos = []
    for cx, cy, inicio in ((x2 - raio, y1 + raio, -90),
                           (x2 - raio, y2 - raio, 0),
                           (x1 + raio, y2 - raio, 90),
                           (x1 + raio, y1 + raio, 180)):
        for i in range(passos):
            g = math.radians(inicio + 90 * i / (passos - 1))
            pontos.append((cx + raio * math.cos(g), cy + raio * math.sin(g)))
    return pontos


def contorno_enter(x1, y1, x2, y2, raio, passos=5):
    """Contorno do Enter ABNT2: mais largo em cima, com um degrau."""
    degrau, meio = .25, y1 + (y2 - y1) * .5
    cantos = ((x2 - raio, y1 + raio, -90, 90), (x2 - raio, y2 - raio, 0, 90),
              (x1 + raio, y2 - raio, 90, 90),
              (x1 - raio * .5, meio + raio * .5, 0, -90),
              (x1 - degrau + raio, meio - raio, 90, 90),
              (x1 - degrau + raio, y1 + raio, 180, 90))
    pontos = []
    for cx, cy, inicio, giro in cantos:
        volta = raio if giro > 0 else raio * .5
        for i in range(passos):
            g = math.radians(inicio + giro * i / (passos - 1))
            pontos.append((cx + volta * math.cos(g), cy + volta * math.sin(g)))
    return pontos


# altura e inclinação do topo em cada fileira, como nas teclas de perfil OEM
PERFIS = ((.74, -.13), (.72, -.10), (.63, -.05), (.60, .0), (.62, .07),
          (.64, .10))
ALTURA_BASE = .17                 # vão entre a placa e a tecla


def tampa(malha, tecla):
    """Uma tecla: laterais inclinadas, borda arredondada e topo côncavo."""
    x, y, largura, altura = tecla.x, tecla.y, tecla.largura, tecla.altura
    meio_y = tecla.cy
    linha = contorno_enter if tecla.codigo == "Enter" else contorno
    alto, inclinacao = PERFIS[tecla.fila]
    espaco = tecla.codigo == "Espaço"
    f = .028
    fora = (x + f, y + f, x + largura - f, y + altura - f)
    dentro = (x + .165, y + .105, x + largura - .165, y + altura - .215)
    meio_x, meia = (dentro[0] + dentro[2]) / 2, (dentro[2] - dentro[0]) / 2

    def altura_do_topo(px, py):
        curva = max(0, 1 - ((px - meio_x) / meia) ** 2)
        if espaco:
            curva = -.6 * max(0, 1 - ((py - meio_y) / .36) ** 2)
        return alto + inclinacao * (py - meio_y) - .05 * curva

    aneis = []
    for s, desce in ((0, None), (.45, None), (.86, None), (.965, .045),
                     (.99, .014)):
        caixa = [a + (b - a) * s for a, b in zip(fora, dentro)]
        anel = []
        for px, py in linha(*caixa, .06 + .07 * s):
            topo = altura_do_topo(px, py)
            z = (ALTURA_BASE + (topo - ALTURA_BASE) * s if desce is None
                 else topo - desce)
            anel.append((px, py, z))
        aneis.append(anel)
    centro_y = (dentro[1] + dentro[3]) / 2
    borda = linha(*dentro, .13)
    for s in (.95, .72, .38):
        anel = []
        for px, py in borda:
            qx, qy = meio_x + (px - meio_x) * s, centro_y + (py - centro_y) * s
            anel.append((qx, qy, altura_do_topo(qx, qy)))
        aneis.append(anel)
    malha.aneis(aneis, tecla.numero, TAMPA, topo_de=5)


def caixa(malha, x1, y1, x2, y2, alturas, tecla, tipo, raio=.05):
    """Caixa feita de anéis (altura, recuo)."""
    malha.aneis([[(px, py, z) for px, py in contorno(
        x1 + r, y1 + r, x2 - r, y2 - r, raio)] for z, r in alturas],
        tecla, tipo)


def tubo(malha, caminho, lados=10):
    """Cabo: caminho é uma lista de (x, y, z, raio)."""
    aneis = []
    for i, (x, y, z, raio) in enumerate(caminho):
        ax, ay, az, _ = caminho[max(0, i - 1)]
        bx, by, bz, _ = caminho[min(len(caminho) - 1, i + 1)]
        tamanho = math.hypot(bx - ax, by - ay) or 1
        lx, ly = -(by - ay) / tamanho, (bx - ax) / tamanho
        aneis.append([(x + lx * raio * math.cos(g), y + ly * raio * math.cos(g),
                       z + raio * math.sin(g))
                      for g in (2 * math.pi * j / lados
                                for j in range(lados))])
    malha.aneis(aneis, 0, CABO, fechar=False)


def montar_malha():
    malha = Malha()
    # mesa
    malha.juntar([(-40, -40, MESA_Z), (62, -40, MESA_Z), (62, 46, MESA_Z),
                  (-40, 46, MESA_Z)], [(0, 1, 2), (0, 2, 3)], 0, MESA)
    # base de plástico e placa de metal com o canto chanfrado
    caixa(malha, X1, Y1, X2, Y2, ((MESA_Z + .08, .3), (-.62, .12),
                                  (-.33, .10)), 0, PLASTICO, .12)
    caixa(malha, X1, Y1, X2, Y2, ((-.34, .02), (-.30, 0), (-.055, 0)), 0,
          PLACA, .09)
    caixa(malha, X1, Y1, X2, Y2, ((-.055, 0), (0, .055)), 0, PLACA, .09)
    # emblema preto no alto, à direita
    contorno_emblema = ((18.55, -.21), (21.85, -.21), (21.12, .74),
                        (20.98, .8), (20.5, .8), (20.34, .74))
    malha.aneis([[(x, y, z) for x, y in contorno_emblema]
                 for z in (0, .02)], 0, EMBLEMA)

    for k in TECLAS:
        caixa(malha, k.cx - .37, k.cy - .37, k.cx + .37, k.cy + .37,
              ((0, 0), (.13, 0), (.24, .06)), k.numero, SWITCH)
        tampa(malha, k)

    curva = ((18.35, -.2, -.42), (18.35, -1.9, -.5), (18.0, -3.6, -.68),
             (14.2, -3.4, -.68))
    caminho = []
    for i in range(29):
        t = i / 28
        pesos = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t),
                 t ** 3)
        ponto = [sum(p * c[e] for p, c in zip(pesos, curva))
                 for e in range(3)]
        caminho.append((*ponto, .17 if t < .12 else .1))
    tubo(malha, caminho)
    return malha


# ------------------------------------------------------------- legendas

def fonte(tamanho, negrito=True):
    nomes = (("seguisb.ttf", "segoeuib.ttf", "arialbd.ttf",
              "DejaVuSans-Bold.ttf") if negrito
             else ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"))
    for nome in nomes:
        try:
            return ImageFont.truetype(nome, tamanho)
        except OSError:
            continue
    return ImageFont.load_default(tamanho)


def _simbolo(d, nome, x, y, t, cor=255):
    """Setas, janela, menu e os ícones impressos nas teclas de função."""
    g = max(2, round(t * .16))

    def linha(*pontos):
        d.line([(x + a * t, y + b * t) for a, b in pontos], fill=cor,
               width=g, joint="curve")

    def cheio(*pontos):
        d.polygon([(x + a * t, y + b * t) for a, b in pontos], fill=cor)

    def quadro(a, b, c, e, preenchido=False):
        d.rectangle([x + a * t, y + b * t, x + c * t, y + e * t], width=g,
                    outline=cor, fill=cor if preenchido else None)

    if nome in "<>^v":
        dx, dy = {"<": (-1, 0), ">": (1, 0), "^": (0, -1), "v": (0, 1)}[nome]
        linha((-dx, -dy), (dx, dy))
        linha((dx * .35 + dy * .6, dy * .35 + dx * .6), (dx, dy),
              (dx * .35 - dy * .6, dy * .35 - dx * .6))
    elif nome == "enter":
        linha((1, -.7), (1, .2), (-1, .2))
        linha((-.4, -.35), (-1, .2), (-.4, .75))
    elif nome == "janela":
        for a in (-.95, .1):
            for b in (-.9, .1):
                quadro(a, b, a + .85, b + .8, True)
    elif nome == "menu":
        quadro(-.8, -.9, .8, .9)
        for b in (-.35, .05, .45):
            linha((-.4, b), (.4, b))
    elif nome == "F1":
        quadro(-1, -.8, 1, .5)
        linha((-.6, .9), (.6, .9))
    elif nome == "F2":
        d.ellipse([x - .9 * t, y - .9 * t, x + .4 * t, y + .4 * t],
                  outline=cor, width=g)
        linha((.25, .25), (.95, .95))
    elif nome == "F3":
        quadro(-.75, -.95, .75, .95)
        linha((-.4, -.45), (.4, -.45))
        linha((-.4, .3), (.4, .3))
    elif nome == "F4":
        linha((-.5, .7), (-.5, -.8), (.7, -.8), (.7, .5))
        for a, b in ((-.75, .7), (.45, .5)):
            d.ellipse([x + (a - .3) * t, y + (b - .25) * t, x + (a + .3) * t,
                       y + (b + .25) * t], fill=cor)
    elif nome in ("F5", "F6"):
        s = -1 if nome == "F5" else 1
        cheio((-.9 * s, -.65), (0, 0), (-.9 * s, .65))
        cheio((0, -.65), (.9 * s, 0), (0, .65))
        linha((1.05 * s, -.65), (1.05 * s, .65))
    elif nome == "F7":
        cheio((-1, -.65), (0, 0), (-1, .65))
        linha((.35, -.65), (.35, .65))
        linha((.85, -.65), (.85, .65))
    elif nome == "F8":
        quadro(-.65, -.65, .65, .65, True)
    elif nome == "F9":
        cheio((-1, 0), (0, -.95), (1, 0))
        quadro(-.65, 0, .65, .85, True)
    elif nome == "F10":
        quadro(-1, -.7, 1, .7)
        linha((-1, -.7), (0, .15), (1, -.7))


def imagem_das_legendas():
    """Vermelho: legendas que acendem. Verde: impressas. Azul: sombra."""
    tamanho = (round(LARGURA * ATLAS), round(ALTURA * ATLAS))
    acende, impressa, sombra = (Image.new("L", tamanho) for _ in range(3))
    d, di, ds = (ImageDraw.Draw(i) for i in (acende, impressa, sombra))
    for k in TECLAS:
        cx = k.cx * ATLAS
        # as legendas ficam na metade de cima da tecla
        y = (k.y + .36) * ATLAS
        nome = k.legenda
        ds.rounded_rectangle([(k.x + .04) * ATLAS, (k.y + .04) * ATLAS,
                              (k.x + k.largura - .04) * ATLAS,
                              (k.y + k.altura - .04) * ATLAS], 10, fill=255)
        if nome.startswith("seta "):
            _simbolo(d, nome[5:], cx, y + ATLAS * .03, ATLAS * .13)
        elif nome in ("janela", "menu"):
            _simbolo(d, nome, cx, y + ATLAS * .02, ATLAS * .1)
        elif nome == "traço":
            d.rounded_rectangle([cx - ATLAS * .42, y - ATLAS * .035,
                                 cx + ATLAS * .42, y + ATLAS * .035], 4,
                                fill=255)
        elif " " in nome:
            principal, outro = nome.split(" ")
            letra = fonte(round(ATLAS * .27), False)
            d.text((cx - ATLAS * .13, y), principal, fill=255, font=letra,
                   anchor="mm")
            d.text((cx + ATLAS * .15, y), outro, fill=255, font=letra,
                   anchor="mm")
        else:
            letra = ATLAS * (.31 if len(nome) == 1 else
                             .25 if len(nome) < 4 else .2)
            d.text((cx, y), nome, fill=255,
                   font=fonte(round(letra), len(nome) == 1), anchor="mm")
        if nome in ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9",
                    "F10"):
            _simbolo(di, nome, cx, y + ATLAS * .25, ATLAS * .075)
    di.text((16.72 * ATLAS, 3.66 * ATLAS), "Keedi", fill=255, anchor="mm",
            font=fonte(round(ATLAS * .5)))
    sombra = sombra.filter(ImageFilter.GaussianBlur(ATLAS * .1))
    return Image.merge("RGB", (acende, impressa, sombra))


# --------------------------------------------------------------- câmera

class Vista:
    """Posição da câmera, comum aos dois desenhistas."""

    def __init__(self, fundo):
        self.fundo = fundo
        self.tamanho = (0, 0)
        self.restaurar()

    def restaurar(self):
        self.giro, self.queda, self.zoom = -3.5, 40.0, 1.0

    def girar(self, giro, queda):
        self.giro = (giro + 180) % 360 - 180
        self.queda = max(2.0, min(86.0, queda))

    def aproximar(self, fator):
        self.zoom = max(.5, min(3.5, self.zoom * fator))

    def _escala(self):
        largura, altura = self.tamanho
        return min(largura / 24.6, altura / 8.6) * self.zoom

    def projetar(self, x, y, z):
        g, q = math.radians(self.giro), math.radians(self.queda)
        x, y, z = x - CENTRO[0], y - CENTRO[1], z - CENTRO[2]
        lado = x * math.cos(g) - y * math.sin(g)
        fundo = x * math.sin(g) + y * math.cos(g)
        perto = DISTANCIA - fundo * math.sin(q) - z * math.cos(q)
        u = self._escala() * DISTANCIA / perto
        return (self.tamanho[0] / 2 + lado * u,
                self.tamanho[1] * MEIO
                + (fundo * math.cos(q) - z * math.sin(q)) * u, perto)

    def tecla_em(self, x, y):
        achadas = []
        for k in TECLAS:
            z = PERFIS[k.fila][0]
            cantos = [self.projetar(px, py, z) for px, py in (
                (k.x + .08, k.y + .05), (k.x + k.largura - .08, k.y + .05),
                (k.x + k.largura - .05, k.y + k.altura - .05),
                (k.x + .05, k.y + k.altura - .05))]
            dentro = False
            for (x1, y1, _), (x2, y2, _) in zip(cantos,
                                                cantos[1:] + cantos[:1]):
                if (y1 > y) != (y2 > y) and (
                        x < (x2 - x1) * (y - y1) / (y2 - y1) + x1):
                    dentro = not dentro
            if dentro:
                achadas.append((cantos[0][2], k.numero))
        return TECLAS[min(achadas)[1]] if achadas else None


def moldura(largura, altura):
    """Máscara que faz a mesa sumir no fundo da janela pelas bordas."""
    def rampa(tamanho, comeco, fim):
        faixa = Image.new("L", (tamanho, 1))
        faixa.putdata([round(255 * min(1, i / comeco, (tamanho - 1 - i) / fim))
                       for i in range(tamanho)])
        return faixa

    lados = rampa(largura, max(1, largura * .035), max(1, largura * .035))
    alto = rampa(altura, max(1, altura * .16), max(1, altura * .2))
    return ImageChops.multiply(
        lados.resize((largura, altura)),
        alto.transpose(Image.Transpose.ROTATE_270).resize((largura, altura)))


def cores_das_teclas(previa, tempo, toques, forca, matiz):
    """Cor de cada LED neste instante, de 0 a 1 em cada canal."""
    funcao = previa if callable(previa) else PREVIAS[previa][3]
    cores = []
    for k in TECLAS:
        grau, nivel = funcao(k, tempo, toques)
        if matiz is not None:
            grau = matiz
        elif grau is None:
            grau = CORES_DAS_FILEIRAS[k.fila]
        nivel = max(0.0, min(1.0, nivel)) * forca
        cores.append(tuple(c * nivel for c in colorsys.hsv_to_rgb(
            grau % 360 / 360, .97, 1)))
    return cores


# ------------------------------------------------------ placa de vídeo

VERTICE = """
#version 330
in vec3 posicao; in vec3 normal; in float tecla; in float tipo;
uniform vec3 centro; uniform vec4 angulos; uniform float distancia;
uniform vec2 escala; uniform float desloca; uniform sampler2D teclas;
out vec3 ponto; out vec3 n; out vec3 led; flat out int peca; out float topo;
void main() {
    peca = int(tipo);
    topo = fract(tipo) * 2.0;
    vec4 estado = texelFetch(teclas, ivec2(int(tecla), 0), 0);
    led = estado.rgb;
    ponto = posicao;
    vec3 p = posicao;
    if (peca == 0) p.z -= estado.a * 0.16;
    ponto.z = p.z;
    n = normal;
    p -= centro;
    float lado = p.x * angulos.x - p.y * angulos.y;
    float fundo = p.x * angulos.y + p.y * angulos.x;
    float w = distancia - fundo * angulos.w - p.z * angulos.z;
    float perto = 4.0, longe = 140.0;
    gl_Position = vec4(lado * distancia * escala.x,
                       (p.z * angulos.w - fundo * angulos.z) * distancia
                           * escala.y + desloca * w,
                       ((longe + perto) * w - 2.0 * longe * perto)
                           / (longe - perto), w);
}
"""

FRAGMENTO = """
#version 330
in vec3 ponto; in vec3 n; in vec3 led; flat in int peca; in float topo;
uniform vec3 camera; uniform vec3 fundo; uniform vec4 placa;
uniform sampler2D legendas; uniform sampler2D luz;
uniform vec4 area_luz; uniform vec2 area_teclas;
out vec4 cor;

vec3 luz_em(vec2 p, float borrado) {
    return textureLod(luz, (p - area_luz.xy) / area_luz.zw, borrado).rgb;
}
float ruido(vec2 p) {
    return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}
void main() {
    vec3 N = normalize(n), V = normalize(camera - ponto);
    if (dot(N, V) < 0.0) N = -N;
    vec3 L = normalize(vec3(-0.45, -0.75, 1.15));
    vec3 L2 = normalize(vec3(0.75, 0.65, 0.5));
    vec3 H = normalize(L + V);
    float difusa = max(dot(N, L), 0.0), apoio = max(dot(N, L2), 0.0);
    float rasante = pow(1.0 - max(dot(N, V), 0.0), 4.0);
    float ceu = 0.5 + 0.5 * N.z;
    vec2 fora = max(max(placa.xy - ponto.xy, ponto.xy - placa.zw), 0.0);
    float longe = length(fora);
    vec2 uv = ponto.xy / area_teclas;
    vec3 c;

    if (peca == 0) {                                     // tecla
        float brilho = pow(max(dot(N, H), 0.0), 34.0);
        float alto = smoothstep(0.10, 0.66, ponto.z);
        c = vec3(0.0052, 0.0054, 0.0064)
            * (0.35 + 1.9 * difusa + 0.8 * apoio) * mix(0.35, 1.0, alto);
        c += vec3(0.0062, 0.0066, 0.0080) * ceu * ceu * alto;
        c += brilho * vec3(0.022) * alto + rasante * vec3(0.035) * alto;
        vec3 perto = luz_em(ponto.xy + N.xy * 0.16, 0.0);
        c += perto * exp(-max(ponto.z - 0.10, 0.0) * 8.0) * 0.75
             * (1.0 - topo);
        if (topo > 0.5) {
            vec2 marca = texture(legendas, uv).rg;
            float forca = max(led.r, max(led.g, led.b));
            c = mix(c, led * 1.05 + vec3(0.060) * (1.0 - 0.75 * forca),
                    marca.r);
            c = mix(c, vec3(0.16), marca.g);
        }
    } else if (peca == 1) {                              // placa de metal
        float dentro = step(longe, 0.0001);
        float escova = ruido(vec2(floor(ponto.y * 90.0), 3.0)) * 0.5
                     + ruido(floor(ponto.xy * vec2(9.0, 90.0))) * 0.5;
        vec3 metal = vec3(0.046, 0.049, 0.057) * (0.92 + 0.16 * escova);
        float brilho = pow(max(dot(N, H), 0.0), 14.0);
        c = metal * (0.22 + 0.85 * difusa + 0.30 * apoio)
            + brilho * vec3(0.040) + rasante * vec3(0.05);
        vec2 marca = texture(legendas, uv).gb;
        bool cima = N.z > 0.9 && uv.x > 0.0 && uv.x < 1.0
                    && uv.y > 0.0 && uv.y < 1.0;
        if (cima) c *= 1.0 - 0.75 * marca.y;
        c += luz_em(ponto.xy, 0.0) * (metal * 7.0 + 0.16) * dentro
             * max(N.z, 0.15);
        if (cima) c = mix(c, vec3(0.42), marca.x * step(3.2, ponto.y));
    } else if (peca == 2) {                              // switch
        c = vec3(0.045) * (0.35 + 0.6 * difusa) + led * 1.05
            + luz_em(ponto.xy, 0.0) * 0.15;
    } else if (peca == 3) {                              // base de plástico
        c = vec3(0.004) * (0.6 + difusa) + rasante * vec3(0.012);
    } else if (peca == 4) {                              // emblema
        c = vec3(0.0020) + pow(max(dot(N, H), 0.0), 60.0) * vec3(0.12)
            + rasante * vec3(0.10) + luz_em(ponto.xy, 2.0) * 0.02;
    } else if (peca == 5) {                              // cabo
        c = vec3(0.0045) * (0.5 + 1.6 * difusa)
            + pow(max(dot(N, H), 0.0), 18.0) * vec3(0.02);
    } else {                                             // mesa
        c = vec3(0.0030, 0.0034, 0.0048) * (0.8 + 0.2 * difusa);
        c *= 1.0 - 0.85 * exp(-longe * 1.7);
        c += luz_em(ponto.xy, 3.2) * exp(-longe * 0.95) * 0.13;
    }
    c = 1.0 - exp(-c * 1.9);
    c = pow(c, vec3(1.0 / 2.2));
    float some = smoothstep(1.0, 5.0, longe);
    cor = vec4(mix(c, fundo, some), 1.0);
}
"""


class TecladoGL(Vista):
    """Desenha o modelo com OpenGL, fora da tela, e devolve a imagem."""

    def __init__(self, fundo):
        super().__init__(fundo)
        import moderngl
        self.gl = gl = moderngl.create_context(standalone=True, require=330)
        malha = montar_malha()
        self.programa = p = gl.program(VERTICE, FRAGMENTO)
        self.objeto = gl.vertex_array(
            p, [(gl.buffer(malha.dados.tobytes()), "3f 3f 1f 1f", "posicao",
                 "normal", "tecla", "tipo")],
            gl.buffer(malha.indices.tobytes()), index_element_size=4)
        self.triangulos = len(malha.indices) // 3

        self.teclas = gl.texture((len(TECLAS), 1), 4, dtype="f4")
        self.teclas.filter = (gl.NEAREST, gl.NEAREST)
        legendas = imagem_das_legendas()
        self.legendas = gl.texture(legendas.size, 3, legendas.tobytes(),
                                   alignment=1)
        self.legendas.build_mipmaps()
        self.legendas.anisotropy = 8.0
        self.legendas.repeat_x = self.legendas.repeat_y = False
        self.area = (X1 - BORDA_LUZ, Y1 - BORDA_LUZ, X2 - X1 + 2 * BORDA_LUZ,
                     Y2 - Y1 + 2 * BORDA_LUZ)
        self.luz = gl.texture((round(self.area[2] * 10),
                               round(self.area[3] * 10)), 3, alignment=1)
        self.luz.repeat_x = self.luz.repeat_y = False
        self.luz.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)

        p["legendas"], p["luz"], p["teclas"] = 0, 1, 2
        p["centro"], p["distancia"] = CENTRO, DISTANCIA
        p["desloca"] = 1 - 2 * MEIO
        p["fundo"] = tuple(c / 255 for c in fundo)
        p["placa"] = (X1, Y1, X2, Y2)
        p["area_luz"], p["area_teclas"] = self.area, (LARGURA, ALTURA)
        self.pressao = [0.0] * len(TECLAS)
        self._antes = 0.0
        self.suave = self.saida = None

    def montar(self, largura, altura, rapido=False):
        self.gl.__enter__()
        if self.tamanho != (largura, altura):
            for antigo in (self.suave, self.saida):
                if antigo:
                    antigo.release()
            self.tamanho = (largura, altura)
            amostras = min(4, self.gl.max_samples)
            self.suave = self.gl.simple_framebuffer(self.tamanho, 3,
                                                    samples=amostras)
            self.saida = self.gl.simple_framebuffer(self.tamanho, 3)
            self._moldura = moldura(largura, altura)
            self._vazio = Image.new("RGB", self.tamanho, self.fundo)

    def _iluminar(self, cores, toques, tempo):
        """Envia a cor de cada LED e a luz que se espalha pela placa."""
        for i, k in enumerate(TECLAS):
            recente = any(q is k and 0 <= tempo - t < .16 for q, t in toques)
            self.pressao[i] += ((1.0 if recente else 0.0)
                                - self.pressao[i]) * (.7 if recente else .3)
        self.teclas.write(b"".join(
            struct.pack("4f", *cor, p) for cor, p in zip(cores, self.pressao)))
        mapa = Image.new("RGB", self.luz.size)
        d = ImageDraw.Draw(mapa)
        x0, y0 = self.area[:2]
        for k, cor in zip(TECLAS, cores):
            if max(cor) > .01:
                extra = max(0, k.largura - 1) / 2
                d.rectangle([(k.cx - .34 - extra - x0) * 10,
                             (k.cy - .36 - y0) * 10,
                             (k.cx + .34 + extra - x0) * 10,
                             (k.cy + .42 - y0) * 10],
                            fill=tuple(round(c * 255) for c in cor))
        mapa = mapa.filter(ImageFilter.GaussianBlur(2.6))
        self.luz.write(mapa.tobytes(), alignment=1)
        self.luz.build_mipmaps()

    def quadro(self, previa, tempo, toques, forca, matiz=None):
        """Imagem com a luz deste instante. previa é um nome ou função."""
        gl, p = self.gl, self.programa
        gl.__enter__()
        self._iluminar(cores_das_teclas(previa, tempo, toques, forca, matiz),
                       toques, tempo)
        g, q = math.radians(self.giro), math.radians(self.queda)
        u = self._escala()
        p["angulos"] = (math.cos(g), math.sin(g), math.cos(q), math.sin(q))
        p["escala"] = (2 * u / self.tamanho[0], 2 * u / self.tamanho[1])
        p["camera"] = (CENTRO[0] + DISTANCIA * math.sin(g) * math.sin(q),
                       CENTRO[1] + DISTANCIA * math.cos(g) * math.sin(q),
                       CENTRO[2] + DISTANCIA * math.cos(q))
        self.suave.use()
        gl.enable(gl.DEPTH_TEST)
        gl.clear(*(c / 255 for c in self.fundo))
        self.legendas.use(0)
        self.luz.use(1)
        self.teclas.use(2)
        self.objeto.render()
        gl.copy_framebuffer(self.saida, self.suave)
        imagem = Image.frombytes(
            "RGB", self.tamanho, self.saida.read(components=3, alignment=1),
            "raw", "RGB", 0, -1)
        # clarão em volta das partes mais fortes
        menor = imagem.reduce(4).point(lambda v: max(0, v - 130))
        clarao = menor.filter(ImageFilter.GaussianBlur(3)).resize(
            self.tamanho, Image.Resampling.BILINEAR)
        imagem = ImageChops.add(imagem, clarao.point(lambda v: v // 2))
        return Image.composite(imagem, self._vazio, self._moldura)


# --------------------------------------------- reserva, sem placa de vídeo

class TecladoSimples(Vista):
    """Mesmo teclado, com menos detalhes, para quando o OpenGL falhar."""

    def montar(self, largura, altura, rapido=False):
        self.tamanho = (largura, altura)

        def plano(pontos, z):
            return [self.projetar(x, y, z)[:2] for x, y in pontos]

        self._placa = plano(contorno(X1, Y1, X2, Y2, .1), 0)
        self._lado = plano(contorno(X1, Y1, X2, Y2, .1), -.6)
        self._pecas = []
        for k in TECLAS:
            alto = PERFIS[k.fila][0]
            fora = contorno(k.x + .03, k.y + .03, k.x + k.largura - .03,
                            k.y + k.altura - .03, .07, 3)
            dentro = contorno(k.x + .16, k.y + .1, k.x + k.largura - .16,
                              k.y + k.altura - .2, .12, 3)
            self._pecas.append((
                self.projetar(k.cx, k.cy, 0)[2], k,
                plano(contorno(k.x - .04, k.y - .04, k.x + k.largura + .04,
                               k.y + k.altura + .06, .1, 3), 0),
                plano(fora, ALTURA_BASE), plano(dentro, alto),
                self.projetar(k.cx, k.y + .38, alto)))
        self._pecas.sort(key=lambda p: -p[0])
        self._letra = fonte(max(7, round(self._escala() * .24)))

    def quadro(self, previa, tempo, toques, forca, matiz=None):
        cores = cores_das_teclas(previa, tempo, toques, forca, matiz)
        imagem = Image.new("RGB", self.tamanho, self.fundo)
        d = ImageDraw.Draw(imagem)
        d.polygon(self._lado, fill="#0c0d11")
        d.polygon(self._placa, fill="#33363d")
        for _, k, luz, *_resto in self._pecas:
            d.polygon(luz, fill=tuple(round(30 + c * 200)
                                      for c in cores[k.numero]))
        for _, k, _luz, base, topo, (x, y, _) in self._pecas:
            for i in range(len(base)):
                j = (i + 1) % len(base)
                d.polygon([base[i], base[j], topo[j], topo[i]],
                          fill="#121318")
            d.polygon(topo, fill="#1e2027", outline="#2b2e37")
            texto = k.legenda.split(" ")[0]
            if texto in ("seta", "janela", "menu", "traço"):
                texto = {"seta": k.legenda[-1]}.get(texto, "=")
            d.text((x, y), texto, font=self._letra, anchor="mm",
                   fill=tuple(round(70 + c * 185) for c in cores[k.numero]))
        return imagem


def criar_teclado(fundo):
    """O modelo completo, ou o simples se a placa de vídeo não ajudar."""
    try:
        teclado = TecladoGL(fundo)
        teclado.montar(64, 64)
        teclado.quadro("fixo", 0, (), 1)
        teclado.tamanho = (0, 0)
        return teclado
    except Exception as erro:  # sem moderngl, driver antigo, máquina virtual
        print(f"Usando o teclado simples: {type(erro).__name__}: {erro}")
        return TecladoSimples(fundo)
