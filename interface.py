"""
Janela do TEC803 RGB Studio, em tkinter.

Autor: Eric Yuji Ikeda
Copyright (c) 2026 Eric Yuji Ikeda

Clicar num efeito muda o teclado da tela e já envia ao teclado de verdade. Com
o envio direto desligado, só o botão "Enviar ao teclado" envia. Se os dois
ficarem diferentes, "Ajustar" deixa o usuário procurar o efeito igual.

As medidas são as do desenho original, de 1672 por 941 pontos.
"""

import colorsys
import ctypes
import math
import random
import sys
import time
import tkinter as tk
from tkinter import colorchooser, ttk
from tkinter import font as tkfont

from PIL import Image, ImageDraw, ImageTk

from modelo3d import criar_teclado
from motor import (BRILHO_MAX, PADRAO, TITULO, TOTAL_EFEITOS, VELOCIDADE_MAX,
                   Luz, Perfil)
from teclas import POR_CODIGO, PREVIAS, TECLAS

LARGURA, ALTURA = 1672, 941

COR_FUNDO, LATERAL, PAINEL = "#07090f", "#080a11", "#0c0f17"
CAMPO, LINHA, LINHA_FORTE = "#141822", "#282e3a", "#4b566b"
TEXTO, FRACO = "#f4f6fa", "#a2a9b6"
VERDE, VERDE_CLARO = "#42e874", "#6df295"
VERDE_ESCURO, VERDE_BORDA = "#0f2c1e", "#1f6b42"
ALERTA, ERRO = "#ffcc70", "#ff8d82"

VELOCIDADES = ("Muito lenta", "Lenta", "Média", "Rápida", "Muito rápida")
FATOR_TEMPO = (.35, .65, 1, 1.6, 2.4)
CARTOES = ("onda", "respiracao", "ciclo", "fixo", "reativo", "ripple",
           "meteoro", "estrelas", "chuva")
AMOSTRAS = (0, 32, 57, 130, 186, 228, 281)
ESPERA_ENVIO = 350      # ms parado antes de enviar o que mudou
LARGURA_MAXIMA = 1500  # acima disso o teclado é desenhado menor e ampliado
QUADRO_LENTO = .070    # segundos; acima disso, diminui a resolução


# --------------------------------------------------------------- ícones
# Traços numa grade de 24 por 24: listas de pontos, ou ("o", x, y, raio).

def _curva(funcao, inicio, fim, passos=24):
    return [funcao(inicio + (fim - inicio) * i / passos)
            for i in range(passos + 1)]


def _arco(x, y, raio, de, ate):
    return _curva(lambda g: (x + raio * math.cos(math.radians(g)),
                             y + raio * math.sin(math.radians(g))), de, ate)


def _raios(perto, longe):
    return [[(12 + perto * math.cos(g), 12 + perto * math.sin(g)),
             (12 + longe * math.cos(g), 12 + longe * math.sin(g))]
            for g in (math.radians(45 * i) for i in range(8))]


def _engrenagem():
    pontos = []
    for dente in range(8):
        for desvio, raio in ((-15, 7), (-9, 9.5), (9, 9.5), (15, 7)):
            g = math.radians(dente * 45 + desvio)
            pontos.append((12 + raio * math.cos(g), 12 + raio * math.sin(g)))
    return pontos + pontos[:1]


def _capsula(x1, y1, x2, y2):
    raio = (x2 - x1) / 2
    meio = (x1 + x2) / 2
    pontos = (_arco(meio, y1 + raio, raio, 180, 360)
              + _arco(meio, y2 - raio, raio, 0, 180))
    return pontos + pontos[:1]


ICONES = {
    "marca": [[(5, 3), (19, 3), (21, 8), (21, 21), (3, 21), (3, 8), (5, 3)],
              [(3, 17), (21, 17)], [(8, 7), (16, 7)], [(12, 7), (12, 13)]],
    "luz": [("o", 12, 12, 4), *_raios(7.5, 10)],
    "perfis": [[(12, 3), (21, 8), (12, 13), (3, 8), (12, 3)],
               [(3, 12), (12, 17), (21, 12)], [(3, 16), (12, 21), (21, 16)]],
    "teclas": [[(2, 6), (22, 6), (22, 18), (2, 18), (2, 6)],
               *([(x, y), (x + .4, y)] for y in (10, 13)
                 for x in (5.5, 9, 12.5, 16, 18.5)), [(8, 15.7), (16, 15.7)]],
    "macros": [("o", 12, 12, 9), [(10, 8.5), (15.5, 12), (10, 15.5),
                                  (10, 8.5)]],
    "config": [("o", 12, 12, 3), _engrenagem()],
    "certo_cheio": [("cheio",)],
    "certo": [("o", 12, 12, 8.5), [(8, 12.5), (11, 15.5), (17, 7.5)]],
    "escudo": [[(12, 3), (20, 6), (19, 14), (12, 21), (5, 14), (4, 6),
                (12, 3)], [(8.5, 11.5), (11, 14), (15.5, 9)]],
    "mouse": [_capsula(6.5, 3, 17.5, 21), [(12, 3), (12, 10)],
              [(6.5, 10), (17.5, 10)]],
    "rolar": [_capsula(7, 3, 17, 21), [(12, 7), (12, 11)],
              [(10, 15), (12, 17), (14, 15)]],
    "girar": [_arco(12, 12, 8, -60, 80), _arco(12, 12, 8, 120, 260),
              [(12, 1.5), (16, 5), (12, 8)], [(12, 16), (8, 19), (12, 22.5)]],
    "faisca": [[(12, 3), (14, 10), (21, 12), (14, 14), (12, 21), (10, 14),
                (3, 12), (10, 10), (12, 3)]],
    "medidor": [_arco(12, 14, 9, 160, 380), [(12, 14), (16, 9)]],
    "paleta": [("o", 12, 12, 9), ("o", 8.5, 9, .6), ("o", 13, 7.5, .6),
               ("o", 16.5, 11, .6), ("o", 8, 14, .6)],
    "baixo": [[(6, 9), (12, 15), (18, 9)]],
    "voltar": [[(15, 5), (8, 12), (15, 19)]],
    "avancar": [[(9, 5), (16, 12), (9, 19)]],
    "soma": [[(12, 5), (12, 19)], [(5, 12), (19, 12)]],
    "sobre": [("o", 12, 12, 9), [(12, 11), (12, 16)], [(12, 7.6), (12, 8)]],
    "teclado": [[(2, 7), (22, 7), (22, 17), (2, 17), (2, 7)],
                *([(x, 10), (x + .4, 10)] for x in (5, 8, 11, 14, 17)),
                [(8, 14), (16, 14)], [(5, 14), (5.4, 14)],
                [(19, 14), (19.4, 14)]],
    "enviar": [[(21, 3), (14, 21), (10, 14), (3, 10), (21, 3)],
               [(21, 3), (10, 14)]],
    "olho": [("o", 12, 12, 3), _curva(
        lambda x: (x, 12 - 6.5 * math.sin((x - 2) / 20 * math.pi)), 2, 22),
        _curva(lambda x: (x, 12 + 6.5 * math.sin((x - 2) / 20 * math.pi)),
               2, 22)],
    "mais": [[(x, 12), (x + .4, 12)] for x in (5, 12, 19)],
    "fixo": [("o", 12, 12, 8)],
    "respiracao": [[(2, 12), (7, 12), (9, 6), (13, 19), (16, 10), (17, 12),
                    (22, 12)]],
    "onda": [_curva(lambda x: (x, 12 - 6 * math.sin((x - 2) / 3.2)), 2, 22)],
    "ciclo": [_arco(12, 12, 8, -30, 270), [(12, 1.5), (15, 4), (12, 7)]],
    "rotacao": [_curva(lambda g: (12 + g / 75 * math.cos(math.radians(g)),
                                  12 + g / 75 * math.sin(math.radians(g))),
                       0, 700, 60)],
    "diagonal": [[(4, 20), (20, 4)], [(4, 12), (12, 4)],
                 [(12, 20), (20, 12)]],
    "senoide": [_curva(lambda x: (x, 12 - 8 * math.sin((x - 2) / 1.6)),
                       2, 22, 50)],
    "estrelas": [[(12, 3), (14, 10), (21, 12), (14, 14), (12, 21), (10, 14),
                  (3, 12), (10, 10), (12, 3)]],
    "chuva": [[(7, 4), (7, 9)], [(12, 8), (12, 13)], [(17, 4), (17, 9)],
              [(7, 14), (7, 19)], [(12, 17), (12, 21)], [(17, 14), (17, 19)]],
    "meteoro": [("o", 17, 7, 3), [(14, 10), (4, 20)], [(11, 7), (4, 14)],
                [(17, 13), (10, 20)]],
    "fogo": [[(12, 3), (13, 7), (17, 11), (18, 15), (16, 19), (12, 21),
              (8, 19), (6, 15), (7, 11), (9, 9), (10.5, 12), (12.5, 8),
              (12, 3)]],
    "serpente": [[(3, 7), (15, 7)], _arco(15, 10, 3, -90, 90),
                 [(15, 13), (8, 13)], _arco(8, 16, 3, 270, 90),
                 [(8, 19), (21, 19)]],
    "reativo": [("o", 12, 12, 3), *_raios(5.5, 9)],
    "apaga": [("o", 12, 12, 8), [(6, 6), (18, 18)]],
    "ripple": [("o", 12, 12, 1), ("o", 12, 12, 5), ("o", 12, 12, 9)],
    "desenho": [[(4, 20), (5, 16), (16, 5), (19, 8), (8, 19), (4, 20)],
                [(14, 7), (17, 10)]],
}


class Kit:
    """Medidas, fontes e imagens com bordas suaves, guardadas para reuso."""

    def __init__(self, raiz):
        self.raiz = raiz
        zoom = raiz.winfo_fpixels("1i") / 96
        self.escala = min(zoom, (raiz.winfo_screenwidth() - 16) / LARGURA,
                          (raiz.winfo_screenheight() - 84) / ALTURA)
        familias = set(tkfont.families(raiz))
        self.familia = "Segoe UI" if "Segoe UI" in familias else "DejaVu Sans"
        self._imagens = {}

    def px(self, medida):
        return max(1, round(medida * self.escala))

    def fonte(self, tamanho, forte=False):
        return (self.familia, -max(10, self.px(tamanho)),
                "bold" if forte else "normal")

    def guardar(self, chave, criar):
        if chave not in self._imagens:
            if len(self._imagens) > 500:
                self._imagens.clear()
            self._imagens[chave] = ImageTk.PhotoImage(criar(), master=self.raiz)
        return self._imagens[chave]

    def caixa(self, largura, altura, fundo, borda, fora, raio=9, traco=1):
        """Retângulo de cantos redondos. fundo pode ser (topo, base)."""
        def criar():
            grande = (largura * 3, altura * 3)
            forma = Image.new("L", grande)
            ImageDraw.Draw(forma).rounded_rectangle(
                (0, 0, grande[0] - 1, grande[1] - 1), self.px(raio) * 3,
                fill=255)
            if isinstance(fundo, tuple):
                degrade = Image.linear_gradient("L").resize(grande)
                dentro = Image.composite(Image.new("RGB", grande, fundo[1]),
                                         Image.new("RGB", grande, fundo[0]),
                                         degrade)
            else:
                dentro = Image.new("RGB", grande, fundo)
            imagem = Image.new("RGB", grande, fora)
            imagem.paste(dentro, mask=forma)
            ImageDraw.Draw(imagem).rounded_rectangle(
                (1, 1, grande[0] - 2, grande[1] - 2), self.px(raio) * 3,
                outline=borda, width=3 * traco)
            return imagem.reduce(3)
        return self.guardar((largura, altura, fundo, borda, fora, raio,
                             traco), criar)

    def icone(self, nome, tamanho, cor):
        lado = self.px(tamanho)

        def criar():
            f = lado * 4 / 24
            mascara = Image.new("L", (lado * 4, lado * 4))
            d = ImageDraw.Draw(mascara)
            grossura = max(1, round(1.7 * f))
            for traco in ICONES[nome]:
                if traco[0] == "cheio":
                    d.ellipse([2 * f, 2 * f, 22 * f, 22 * f], fill=255)
                    d.line([(7 * f, 12.5 * f), (10.7 * f, 16 * f),
                            (17 * f, 8 * f)], fill=0, width=round(2.4 * f),
                           joint="curve")
                    continue
                if traco[0] == "o":
                    _, x, y, r = traco
                    r += .85
                    d.ellipse([(x - r) * f, (y - r) * f, (x + r) * f,
                               (y + r) * f], outline=255, width=grossura)
                    continue
                pontos = [(x * f, y * f) for x, y in traco]
                d.line(pontos, fill=255, width=grossura, joint="curve")
                for x, y in (pontos[0], pontos[-1]):
                    g = grossura / 2
                    d.ellipse([x - g, y - g, x + g, y + g], fill=255)
            imagem = Image.new("RGBA", (lado, lado), cor)
            imagem.putalpha(mascara.reduce(4))
            return imagem
        return self.guardar((nome, lado, cor), criar)


# ------------------------------------------------------------- controles

class Botao(tk.Canvas):
    """Botão arredondado, com ícone opcional."""

    ESTILOS = {  # normal, borda, com o mouse, texto
        "menu": (LATERAL, LATERAL, CAMPO, TEXTO),
        "campo": (("#151924", "#11151e"), LINHA, "#1b212d", TEXTO),
        "forte": (("#262b35", "#1c2029"), "#4a5160", "#2f3541", TEXTO),
        "principal": (("#50f283", "#38dc69"), VERDE, VERDE_CLARO, "#041c0c"),
        "elo": (PAINEL, PAINEL, PAINEL, VERDE),
    }

    def __init__(self, pai, kit, texto, comando, estilo="campo", icone=None,
                 cor_icone=None, altura=45, largura=60, tamanho=16,
                 empilhado=False, alinhado=False, seta=False):
        super().__init__(pai, height=kit.px(altura), width=kit.px(largura),
                         bg=pai["bg"], highlightthickness=0, takefocus=1,
                         cursor="hand2")
        self.kit, self.comando, self.estilo = kit, comando, estilo
        self.texto, self.icone, self.cor_icone = texto, icone, cor_icone
        self.tamanho, self.empilhado = tamanho, empilhado
        self.alinhado, self.seta = alinhado, seta
        self.ativo, self.habilitado, self._dentro = False, True, False
        self.bind("<Configure>", lambda _: self.desenhar())
        self.bind("<Enter>", lambda _: self._mouse(True))
        self.bind("<Leave>", lambda _: self._mouse(False))
        self.bind("<ButtonRelease-1>", self._soltou)
        self.bind("<FocusIn>", lambda _: self.desenhar())
        self.bind("<FocusOut>", lambda _: self.desenhar())
        for tecla in ("<Return>", "<space>"):
            self.bind(tecla, lambda _: self.acionar())

    def _mouse(self, dentro):
        self._dentro = dentro
        self.desenhar()

    def _soltou(self, evento):
        if (0 <= evento.x < self.winfo_width()
                and 0 <= evento.y < self.winfo_height()):
            self.acionar()

    def acionar(self):
        if self.habilitado and self.comando:
            self.comando()

    def ajustar(self, **campos):
        """Muda texto, ativo ou habilitado, redesenhando só se preciso."""
        if any(getattr(self, c) != v for c, v in campos.items()):
            for campo, valor in campos.items():
                setattr(self, campo, valor)
            self["cursor"] = "hand2" if self.habilitado else "arrow"
            self.desenhar()

    def _letra(self, largura):
        """Fonte do botão, menor quando o texto não couber."""
        forte = self.estilo == "principal"
        livre = largura - self.kit.px(
            16 if self.empilhado else 72 if self.icone else 14)
        partes = self.texto.split("\n") if self.empilhado else [self.texto]
        for tamanho in range(self.tamanho, 9, -1):
            letra = self.kit.fonte(tamanho, forte)
            medidor = tkfont.Font(self, letra)
            if max(medidor.measure(p) for p in partes) <= livre:
                break
        return letra

    def desenhar(self):
        largura, altura = self.winfo_width(), self.winfo_height()
        if largura < 4 or altura < 4:
            return
        kit = self.kit
        fundo, borda, sobre, texto = self.ESTILOS[self.estilo]
        traco = 1
        if self.ativo:
            fundo = (("#0b1f16", "#114029") if self.empilhado
                     else ("#0c2419", "#10301f"))
            borda = VERDE_BORDA if self.estilo == "menu" else VERDE
            traco = 2 if self.empilhado else 1
        elif self._dentro and self.habilitado:
            fundo = sobre
            borda = borda if self.estilo in ("menu", "elo") else LINHA_FORTE
        if not self.habilitado:
            texto = "#667083"
            if self.estilo == "principal":
                fundo, borda, texto = "#1d4a2f", "#1d4a2f", "#7fa98f"
        if self.focus_get() is self:
            borda = TEXTO if self.estilo != "elo" else borda
        self.delete("all")
        if self.estilo != "elo":
            self.create_image(0, 0, anchor="nw", image=kit.caixa(
                largura, altura, fundo, borda, self["bg"], 9, traco))
        if self.ativo and self.estilo == "menu":
            self.create_line(kit.px(2), kit.px(9), kit.px(2),
                             altura - kit.px(9), fill=VERDE, width=kit.px(4))
        letra = self._letra(largura)
        cor = self.cor_icone or (
            VERDE if self.ativo and self.estilo == "menu" else texto)
        opcoes = {"text": self.texto, "fill": texto, "font": letra}
        if self.empilhado:
            self.create_image(largura / 2, altura * .31,
                              image=kit.icone(self.icone, 33, cor))
            self.create_text(largura / 2, altura * .72, justify="center",
                             width=largura - kit.px(8), **opcoes)
            return
        lado = kit.px(26) if self.icone else 0
        espaco = kit.px(14) if self.icone and self.texto else 0
        medida = tkfont.Font(self, letra).measure(self.texto)
        x = (kit.px(16) if self.alinhado
             else max(kit.px(5), (largura - lado - espaco - medida) / 2))
        if self.estilo == "menu":
            x = kit.px(23)
        if self.icone:
            self.create_image(x, altura / 2, anchor="w",
                              image=kit.icone(self.icone, 26, cor))
        self.create_text(x + lado + espaco, altura / 2, anchor="w", **opcoes)
        if self.seta:
            self.create_image(largura - kit.px(14), altura / 2, anchor="e",
                              image=kit.icone("baixo", 20, TEXTO))


class Deslizador(tk.Canvas):
    def __init__(self, pai, kit, maximo, comando, colorido=False):
        super().__init__(pai, height=kit.px(40 if colorido else 30),
                         width=kit.px(80), bg=pai["bg"], takefocus=1,
                         highlightthickness=0, cursor="hand2")
        self.kit, self.maximo, self.comando = kit, maximo, comando
        self.colorido, self.valor, self._faixa = colorido, 0, None
        self.bind("<Configure>", lambda _: self.desenhar())
        self.bind("<Button-1>", self._mover)
        self.bind("<B1-Motion>", self._mover)
        passo = 10 if colorido else 1
        for tecla, soma in (("<Left>", -passo), ("<Down>", -passo),
                            ("<Right>", passo), ("<Up>", passo)):
            self.bind(tecla, lambda _, s=soma: self._mudar(self.valor + s))
        self.bind("<FocusIn>", lambda _: self.desenhar())
        self.bind("<FocusOut>", lambda _: self.desenhar())

    def _mover(self, evento):
        self.focus_set()
        margem = self.kit.px(12)
        parte = (evento.x - margem) / max(1, self.winfo_width() - 2 * margem)
        self._mudar(round(parte * self.maximo))

    def _mudar(self, valor):
        valor = max(0, min(self.maximo, valor))
        if valor != self.valor:
            self.colocar(valor)
            self.comando(valor)

    def colocar(self, valor):
        self.valor = valor
        self.desenhar()

    def desenhar(self):
        largura, altura = self.winfo_width(), self.winfo_height()
        if largura < 30:
            return
        kit, margem = self.kit, self.kit.px(12)
        x = margem + (largura - 2 * margem) * self.valor / self.maximo
        foco = self.focus_get() is self
        self.delete("all")
        if self.colorido:
            if not self._faixa or self._faixa[0] != largura:
                linha = Image.new("RGB", (360, 1))
                linha.putdata([tuple(round(c * 255) for c in
                                     colorsys.hls_to_rgb(g / 360, .56, 1))
                               for g in range(360)])
                self._faixa = (largura, ImageTk.PhotoImage(linha.resize(
                    (largura - 2 * margem, altura - kit.px(6))), master=self))
            self.create_image(margem, kit.px(3), anchor="nw",
                              image=self._faixa[1])
            lado = kit.px(26)
            self.create_image(x, altura / 2, image=self._anel(lado, foco))
            return
        meio, grossura = altura / 2, kit.px(8)
        for fim, cor in ((largura - margem, LINHA), (x, VERDE)):
            self.create_line(margem, meio, fim, meio, fill=cor,
                             width=grossura, capstyle="round")
        lado = kit.px(23)
        self.create_image(x, meio, image=self._bola(lado, foco))

    def _anel(self, lado, foco):
        def criar():
            imagem = Image.new("RGBA", (lado * 4, lado * 4))
            ImageDraw.Draw(imagem).ellipse(
                (4, 4, lado * 4 - 5, lado * 4 - 5), width=11,
                outline=VERDE if foco else "#ffffff")
            return imagem.reduce(4)
        return self.kit.guardar(("anel", lado, foco), criar)

    def _bola(self, lado, foco):
        def criar():
            imagem = Image.new("RGBA", (lado * 4, lado * 4))
            ImageDraw.Draw(imagem).ellipse(
                (2, 2, lado * 4 - 3, lado * 4 - 3), fill="#b9f5cd",
                outline="#ffffff" if foco else "#b9f5cd", width=8)
            return imagem.reduce(4)
        return self.kit.guardar(("bola", lado, foco), criar)


class Marcador(tk.Canvas):
    """Caixa de marcar com o texto ao lado."""

    def __init__(self, pai, kit, texto, ligado, comando):
        super().__init__(pai, height=kit.px(32), width=kit.px(80),
                         bg=pai["bg"], highlightthickness=0, takefocus=1,
                         cursor="hand2")
        self.kit, self.texto, self.ligado = kit, texto, ligado
        self.comando = comando
        self.bind("<Configure>", lambda _: self.desenhar())
        for evento in ("<Button-1>", "<space>", "<Return>"):
            self.bind(evento, lambda _: self._trocar())
        self.bind("<FocusIn>", lambda _: self.desenhar())
        self.bind("<FocusOut>", lambda _: self.desenhar())

    def _trocar(self):
        self.ligado = not self.ligado
        self.desenhar()
        self.comando(self.ligado)

    def desenhar(self):
        kit, lado = self.kit, self.kit.px(23)
        meio = self.winfo_height() / 2
        borda = TEXTO if self.focus_get() is self else (
            VERDE if self.ligado else LINHA_FORTE)
        self.delete("all")
        self.create_image(0, meio, anchor="w", image=kit.caixa(
            lado, lado, VERDE if self.ligado else CAMPO, borda, self["bg"],
            5))
        if self.ligado:
            u = lado / 20
            self.create_line(5 * u, meio, 8.5 * u, meio + 4 * u, 15 * u,
                             meio - 4 * u, fill="#04210f", width=kit.px(2.4),
                             joinstyle="round", capstyle="round")
        self.create_text(lado + kit.px(10), meio, anchor="w", text=self.texto,
                         fill=TEXTO, font=kit.fonte(17, True))


class Painel(tk.Frame):
    """Área com fundo arredondado. O conteúdo vai em .dentro"""

    def __init__(self, pai, kit, margem=16, folga=14):
        super().__init__(pai, bg=pai["bg"])
        self.kit = kit
        self._fundo = tk.Label(self, bd=0, bg=pai["bg"])
        self._fundo.place(x=0, y=0, relwidth=1, relheight=1)
        self.dentro = tk.Frame(self, bg=PAINEL)
        self.dentro.pack(fill="both", expand=True, padx=kit.px(margem),
                         pady=kit.px(folga))
        self.bind("<Configure>", self._redesenhar)

    def _redesenhar(self, evento):
        if evento.width > 8 and evento.height > 8:
            self._fundo["image"] = self.kit.caixa(
                evento.width, evento.height, PAINEL, LINHA, self["bg"], 12)


# --------------------------------------------------------------- janela

class Janela(tk.Tk):
    PAGINAS = (("luz", "Iluminação (RGB)"), ("perfis", "Perfis"),
               ("teclas", "Teclas"), ("macros", "Macros"),
               ("config", "Configurações"), ("sobre", "Sobre"))

    def __init__(self, estudio):
        super().__init__(className="Tec803")
        self.withdraw()
        self.estudio = estudio
        self.kit = Kit(self)
        self.estado = estudio.estado()
        self.pagina, self.alterado, self.cheia = "luz", False, False
        self.matiz, self.cor_propria = 281, False
        self.ajuste = None            # número do efeito sendo comparado
        self.fila = []                # prévias que faltam conferir
        self._enviado, self._apagar, self._agendado = 0.0, None, None
        self._carregar_perfil(self.estado["ativo"])

        px = self.kit.px
        self.title(TITULO)
        self.configure(bg=COR_FUNDO)
        self.iconphoto(True, self.kit.icone("marca", 48, VERDE))
        largura, altura = px(LARGURA), px(ALTURA)
        x = (self.winfo_screenwidth() - largura) // 2
        y = max(0, (self.winfo_screenheight() - 76 - altura) // 2)
        self.geometry(f"{largura}x{altura}+{x}+{y}")
        self.minsize(px(1380), px(860))
        self._estilo_das_listas()

        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._montar_menu()
        self._montar_centro()
        self._montar_direita()
        self.palco = Palco(self)
        self.protocol("WM_DELETE_WINDOW", self._fechar)
        self.bind("<Escape>", lambda _: self._tela_cheia(False))
        self.bind_all("<KeyPress>", self.palco.tecla_real, add=True)

        self.mostrar_pagina("luz")
        self.deiconify()
        self._barra_da_janela()
        self.after(300, self._acompanhar)

    # aparência

    def _estilo_das_listas(self):
        estilo = ttk.Style(self)
        estilo.theme_use("clam")
        estilo.configure(
            "TCombobox", fieldbackground=CAMPO, background=CAMPO,
            foreground=TEXTO, arrowcolor=TEXTO, bordercolor=LINHA,
            lightcolor=CAMPO, darkcolor=CAMPO, padding=self.kit.px(9),
            arrowsize=self.kit.px(16), selectbackground=CAMPO,
            selectforeground=TEXTO)
        estilo.map("TCombobox", fieldbackground=[("readonly", CAMPO)],
                   foreground=[("disabled", FRACO)],
                   bordercolor=[("focus", VERDE)])
        for opcao, valor in (("background", CAMPO), ("foreground", TEXTO),
                             ("selectBackground", VERDE_ESCURO),
                             ("selectForeground", TEXTO),
                             ("font", self.kit.fonte(16))):
            self.option_add(f"*TCombobox*Listbox.{opcao}", valor)

    def _barra_da_janela(self):
        """Barra do Windows na cor do programa (cor exata só no 11)."""
        if sys.platform != "win32":
            return
        try:
            self.update_idletasks()
            janela = ctypes.c_void_p(int(self.wm_frame(), 16))
            fundo = 0x0F0907  # COR_FUNDO na ordem azul, verde, vermelho
            for atributo, valor in ((20, 1), (35, fundo), (34, fundo)):
                dado = ctypes.c_int(valor)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    janela, atributo, ctypes.byref(dado), 4)
        except (AttributeError, OSError, ValueError):
            pass

    def texto(self, pai, texto="", tamanho=16, cor=TEXTO, forte=False, **mais):
        return tk.Label(pai, text=texto, bg=pai["bg"], fg=cor, bd=0, pady=0,
                        font=self.kit.fonte(tamanho, forte), anchor="w",
                        justify="left", **mais)

    def nota(self, pai, texto, cor=FRACO):
        rotulo = self.texto(pai, texto, 14, cor)
        rotulo.bind("<Configure>", lambda e: rotulo.configure(
            wraplength=max(50, e.width - 2)))
        return rotulo

    def figura(self, pai, nome, tamanho, cor):
        return tk.Label(pai, bd=0, bg=pai["bg"],
                        image=self.kit.icone(nome, tamanho, cor))

    # montagem

    def _montar_menu(self):
        px = self.kit.px
        self.menu = tk.Frame(self, bg=LATERAL, width=px(201))
        self.menu.grid(row=0, column=0, sticky="ns")
        self.menu.pack_propagate(False)
        tk.Frame(self.menu, bg="#161a23", width=1).pack(side="right",
                                                        fill="y")
        marca = tk.Frame(self.menu, bg=LATERAL)
        marca.pack(fill="x", padx=(px(26), 0), pady=(px(22), px(48)))
        self.figura(marca, "marca", 36, VERDE).pack(side="left")
        self.texto(marca, "TEC803", 26, forte=True).pack(side="left",
                                                          padx=px(11))
        self.itens = {}
        for pagina, nome in self.PAGINAS:
            item = Botao(self.menu, self.kit, nome,
                         lambda p=pagina: self.mostrar_pagina(p), "menu",
                         pagina, altura=51, tamanho=16)
            item.pack(fill="x", padx=px(4), pady=px(5))
            self.itens[pagina] = item
        rodape = tk.Frame(self.menu, bg=LATERAL)
        rodape.pack(side="bottom", fill="x", padx=(px(22), 0), pady=px(38))
        tk.Frame(rodape, bg=VERDE, width=px(4)).pack(side="left", fill="y")
        self.texto(rodape, f"{TITULO}\nv{self.estado['versao']}", 14,
                   FRACO).pack(side="left", padx=(px(12), 0))

    def _montar_centro(self):
        px = self.kit.px
        self.centro = tk.Frame(self, bg=COR_FUNDO)
        self.centro.grid(row=0, column=1, sticky="nsew",
                         padx=(px(22), px(12)), pady=(px(18), px(22)))
        self.centro.columnconfigure(0, weight=1)
        self.centro.rowconfigure(2, weight=1)

        titulo = tk.Frame(self.centro, bg=COR_FUNDO)
        titulo.grid(row=0, sticky="ew", padx=px(24))
        self.texto(titulo, "PARA TECLADO KEEDI", 17, VERDE, True).pack(
            fill="x")
        self.texto(titulo, "TEC803 RGB STUDIO", 37, forte=True).pack(
            fill="x")
        self.texto(titulo, "Controle, personalize e sincronize a iluminação "
                   "do seu teclado.", 18, FRACO).pack(fill="x")

        self.aparelho = Painel(self.centro, self.kit, 26, 15)
        self.aparelho.grid(row=1, sticky="ew", pady=(px(14), 0))
        dentro = self.aparelho.dentro
        caixa = tk.Label(dentro, bd=0, bg=PAINEL, image=self.kit.caixa(
            px(82), px(53), "#1a1e28", "#2c323e", PAINEL, 8))
        caixa.pack(side="left", padx=(0, px(17)))
        tk.Label(caixa, bd=0, bg="#1a1e28", image=self.kit.icone(
            "teclas", 44, "#d5dae3")).place(relx=.5, rely=.5,
                                            anchor="center")
        nomes = tk.Frame(dentro, bg=PAINEL)
        nomes.pack(side="left")
        linha = tk.Frame(nomes, bg=PAINEL)
        linha.pack(fill="x")
        self.ligado = self.texto(linha, "Procurando...", 20, forte=True)
        self.ligado.pack(side="left")
        self.certo = self.figura(linha, "certo_cheio", 25, VERDE)
        self.detalhe = self.texto(nomes, "", 15, FRACO)
        self.detalhe.pack(fill="x")
        self.selo = tk.Label(dentro, bd=0, bg=PAINEL)
        self.selo.pack(side="right")
        self.selo_texto = self.texto(self.selo, "", 16)
        self.selo_texto.place(relx=.62, rely=.5, anchor="center")
        self.selo_icone = self.figura(self.selo, "escudo", 23, VERDE)
        self.selo_icone.place(relx=.24, rely=.5, anchor="center")
        tk.Frame(dentro, bg="#333a47", width=1).pack(
            side="left", fill="y", padx=(px(62), px(36)), pady=px(5))
        self.figura(dentro, "certo", 34, VERDE).pack(side="left",
                                                     padx=(0, px(14)))
        modelo = tk.Frame(dentro, bg=PAINEL)
        modelo.pack(side="left")
        self.texto(modelo, "Modelo reconhecido", 17, forte=True).pack(
            fill="x")
        self.texto(modelo, "TEC803 (VID: 1A2C · PID: 95FF)", 15, FRACO).pack(
            fill="x")

        self.tela = tk.Canvas(self.centro, bg=COR_FUNDO, highlightthickness=0,
                              cursor="fleur", width=px(400), height=px(150))
        self.tela.grid(row=2, sticky="nsew")

        self.rodape = tk.Frame(self.centro, bg=COR_FUNDO)
        self.rodape.grid(row=3, sticky="ew", padx=px(4), pady=(0, px(20)))
        for icone, dica in (("mouse", "Arraste para girar"),
                            ("rolar", "Role para aproximar"),
                            ("girar", "Duplo clique para resetar visão")):
            self.figura(self.rodape, icone, 22, FRACO).pack(side="left")
            self.texto(self.rodape, dica, 15, "#c3c8d2").pack(
                side="left", padx=(px(9), px(30)))
        self.agora = self.texto(self.rodape, "", 15, VERDE)
        self.agora.pack(side="right")

        self.efeitos = Painel(self.centro, self.kit, 14, 14)
        self.efeitos.grid(row=4, sticky="ew")
        cabeca = tk.Frame(self.efeitos.dentro, bg=PAINEL)
        cabeca.pack(fill="x", padx=px(8), pady=(0, px(17)))
        self.figura(cabeca, "perfis", 28, VERDE).pack(side="left",
                                                      padx=(0, px(11)))
        self.texto(cabeca, "Efeitos de Iluminação", 21, forte=True).pack(
            side="left")
        self.cartoes = tk.Frame(self.efeitos.dentro, bg=PAINEL)
        self.cartoes.pack(fill="x")

    def _montar_direita(self):
        px = self.kit.px
        self.direita = tk.Frame(self, bg=COR_FUNDO, width=px(352))
        self.direita.grid(row=0, column=2, sticky="ns", padx=(0, px(10)),
                          pady=(px(22), px(22)))
        self.direita.pack_propagate(False)
        self.acoes = Painel(self.direita, self.kit, 18, 19)
        quadro = self.acoes.dentro
        self.enviar = Botao(quadro, self.kit, "Enviar ao teclado",
                            lambda: self._enviar(True), "principal",
                            "enviar", altura=58,
                            tamanho=20)
        self.enviar.pack(fill="x")
        Botao(quadro, self.kit, "Pré-visualização",
              lambda: self._tela_cheia(True), "forte", "olho", altura=56,
              tamanho=18).pack(fill="x", pady=(px(17), px(6)))
        self.recado = self.nota(quadro, "")
        self.recado.pack(fill="x")
        self.pergunta = tk.Frame(quadro, bg=PAINEL)
        self.texto(self.pergunta, "O teclado ficou igual à tela?", 16,
                   forte=True).pack(fill="x", pady=(0, px(6)))
        for nome, comando in (("Ficou igual", self._ficou_igual),
                              ("Não, ajustar", self._ajustar_atual)):
            Botao(self.pergunta, self.kit, nome, comando, altura=42).pack(
                side="left", fill="x", expand=True,
                padx=(0, px(6)) if comando == self._ficou_igual else 0)
        self.conteudo = Painel(self.direita, self.kit, 20, 16)

    # dados

    def _carregar_perfil(self, nome):
        self.perfil, self.alterado = nome, False
        self.rascunho = Perfil(**(
            self.estado["atual"] if nome == self.estado["ativo"]
            else self.estado["perfis"][nome]))

    def mudar(self, **campos):
        atual = self.rascunho
        self.rascunho = Perfil(**{
            "previa": atual.previa, "brilho": atual.brilho,
            "velocidade": atual.velocidade, **campos})
        self.alterado = (self.perfil != self.estado["ativo"]
                         or self.rascunho != Perfil(**self.estado["atual"]))
        self._cancelar_envio()
        if self.alterado:
            self._perguntar(False)
            if self._pode_enviar_direto():
                self._agendado = self.after(ESPERA_ENVIO, self._despachar)
        self.atualizar()

    def _pode_enviar_direto(self):
        return (self.estado["direto"] and self.ajuste is None
                and self.estado["ligacoes"][self.rascunho.previa]["existe"])

    def _cancelar_envio(self):
        if self._agendado:
            self.after_cancel(self._agendado)
            self._agendado = None

    def _despachar(self):
        """Envia agora o que estava esperando o usuário parar de mexer."""
        if self._agendado:
            self._cancelar_envio()
            self._enviar()

    def _fechar(self):
        self._despachar()
        self.destroy()

    def tentar(self, acao, *dados, **campos):
        """Executa uma ação e mostra o erro, se houver. Diz se deu certo."""
        try:
            acao(*dados, **campos)
        except ValueError as erro:
            self.dizer(str(erro), ERRO)
            return False
        self.estado = self.estudio.estado()
        return True

    def dizer(self, texto, cor=VERDE):
        self.recado.configure(text=texto, fg=cor)
        if self._apagar:
            self.after_cancel(self._apagar)
        self._apagar = self.after(
            6000, lambda: self.recado.configure(text=""))

    @staticmethod
    def nome_do_perfil(nome):
        return "Padrão (todo o resto)" if nome == PADRAO else nome

    def _enviar(self, de_novo=False):
        self._cancelar_envio()
        if not self.tentar(self.estudio.enviar, self.perfil, self.rascunho,
                           de_novo):
            return
        self.alterado, self._enviado = False, time.monotonic()
        nome = PREVIAS[self.rascunho.previa][0]
        self.dizer(f"{nome} enviado ao teclado." if self.estado["conectado"]
                   else f"{nome} salvo. Vai quando o teclado conectar.")
        ligacao = self.estado["ligacoes"][self.rascunho.previa]
        self._perguntar(not ligacao["conferida"])
        self.atualizar()

    def _perguntar(self, mostrar):
        if mostrar:
            self.pergunta.pack(fill="x", pady=(self.kit.px(8), 0))
        else:
            self.pergunta.pack_forget()

    def _ficou_igual(self):
        previa = self.rascunho.previa
        numero = self.estado["ligacoes"][previa]["efeito"]
        if self.tentar(self.estudio.ligar, previa, numero):
            self._perguntar(False)
            self.dizer("Anotado. Esse efeito está certo.")

    def _acompanhar(self):
        """Traz o que mudou no programa: cabo, rodízio e troca de perfil."""
        novo = self.estudio.estado()
        if novo != self.estado:
            self.estado = novo
            if self.perfil not in novo["perfis"]:
                self._carregar_perfil(PADRAO)
            elif not self.alterado and self.ajuste is None:
                if self.rascunho != Perfil(**novo["atual"]):
                    self._perguntar(False)
                self._carregar_perfil(novo["ativo"])
            self.atualizar()
        self._contar()
        self.after(300, self._acompanhar)

    def _contar(self):
        texto = ""
        if self.estado["enviado"] and self.ajuste is None:
            texto = "No teclado: " + PREVIAS[self.estado["atual"]["previa"]][0]
            if self.estado["rodizio"]:
                minutos, segundos = divmod(self.estudio.falta(), 60)
                texto += f"  ·  próximo em {minutos}:{segundos:02}"
        if self.agora["text"] != texto:
            self.agora["text"] = texto

    # telas

    def atualizar(self):
        estado, px = self.estado, self.kit.px
        conectado = estado["conectado"]
        self.ligado["text"] = ("TEC803 conectado" if conectado
                               else "TEC803 desconectado")
        if conectado:
            self.certo.pack(side="left", padx=px(10))
        else:
            self.certo.pack_forget()
        self.detalhe["text"] = (
            f"Erro: {estado['erro']}" if estado["erro"] else estado["aviso"]
            or ("Keedi TEC803 – Teclado Gamer RGB" if conectado
                else "Confira o cabo USB"))
        fundo, borda, cor = ((VERDE_ESCURO, VERDE_BORDA, VERDE) if conectado
                             else ("#2d1513", "#6b2f2a", ERRO))
        self.selo["image"] = self.kit.caixa(px(104), px(41), fundo, borda,
                                            PAINEL)
        self.selo_texto.configure(text="Online" if conectado else "Offline",
                                  fg=cor, bg=fundo)
        self.selo_icone.configure(
            bg=fundo, image=self.kit.icone("escudo", 23, cor))
        existe = estado["ligacoes"][self.rascunho.previa]["existe"]
        self.enviar.ajustar(habilitado=conectado and existe,
                            texto="Só na prévia" if not existe
                            else "Enviar de novo" if estado["direto"]
                            else "Enviar ao teclado")
        for pagina, item in self.itens.items():
            item.ajustar(ativo=pagina == self.pagina)
        primeiros = list(CARTOES)
        if self.rascunho.previa not in primeiros:
            primeiros[-1] = self.rascunho.previa
        self._por_cartoes(self.cartoes, primeiros, 10, True)
        if self.ajuste is None:
            self._desenhar_pagina()

    def _por_cartoes(self, quadro, previas, colunas, mais=False):
        """Refaz os cartões só quando a lista muda, para não piscar."""
        if getattr(quadro, "lista", None) != previas:
            quadro.lista, quadro.botoes = list(previas), {}
            for antigo in quadro.winfo_children():
                antigo.destroy()
            opcoes = {"altura": 91, "tamanho": 14, "empilhado": True}
            novos = []
            for previa in previas:
                nome, cor = PREVIAS[previa][:2]
                quadro.botoes[previa] = Botao(
                    quadro, self.kit, nome.replace(" (", "\n("),
                    lambda p=previa: self._escolher(p), icone=previa,
                    cor_icone=cor, **opcoes)
                novos.append(quadro.botoes[previa])
            if mais:
                novos.append(Botao(quadro, self.kit, "Mais",
                                   self._todos_os_efeitos, icone="mais",
                                   **opcoes))
            for i, botao in enumerate(novos):
                botao.grid(row=i // colunas, column=i % colunas, sticky="ew",
                           padx=self.kit.px(5), pady=self.kit.px(3))
            for coluna in range(colunas):
                quadro.columnconfigure(coluna, weight=1, uniform="cartao")
        for previa, botao in quadro.botoes.items():
            botao.ajustar(ativo=previa == self.rascunho.previa)

    def _escolher(self, previa):
        if self.ajuste is not None:
            self._sair_do_ajuste()
        if self.pagina not in ("luz", "perfis"):
            self.mostrar_pagina("luz")
        self.mudar(previa=previa)

    def _todos_os_efeitos(self):
        px = self.kit.px
        dialogo = tk.Toplevel(self, bg=PAINEL)
        dialogo.title("Todos os efeitos")
        dialogo.transient(self)
        dialogo.resizable(False, False)
        quadro = tk.Frame(dialogo, bg=PAINEL)
        quadro.pack(padx=px(18), pady=px(18))
        self._por_cartoes(quadro, list(PREVIAS), 4)
        for previa, botao in quadro.botoes.items():
            botao.configure(width=px(150))
            botao.comando = lambda p=previa: (dialogo.destroy(),
                                              self._escolher(p))
        dialogo.bind("<Escape>", lambda _: dialogo.destroy())
        dialogo.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width()
                                  - dialogo.winfo_reqwidth()) // 2
        y = self.winfo_rooty() + (self.winfo_height()
                                  - dialogo.winfo_reqheight()) // 2
        dialogo.geometry(f"+{max(0, x)}+{max(0, y)}")
        dialogo.grab_set()
        return dialogo

    def _tela_cheia(self, ligar):
        if ligar == self.cheia:
            return
        self.cheia = ligar
        for parte in (self.menu, self.direita, self.aparelho, self.efeitos):
            parte.grid_remove() if ligar else parte.grid()

    def mostrar_pagina(self, pagina):
        self._despachar()
        if self.ajuste is not None:
            self._sair_do_ajuste()
        self.pagina, self._desenhada = pagina, None
        self._perguntar(False)
        self.palco.testar_teclas(pagina == "teclas")
        self.conteudo.pack_forget()
        self.acoes.pack_forget()
        if pagina in ("luz", "perfis"):
            self.acoes.pack(side="bottom", fill="x",
                            pady=(self.kit.px(24), 0))
        self.conteudo.pack(fill="both", expand=True)
        self.atualizar()

    def _limpar_pagina(self, icone, titulo):
        px, dentro = self.kit.px, self.conteudo.dentro
        for antigo in dentro.winfo_children():
            antigo.destroy()
        cabeca = tk.Frame(dentro, bg=PAINEL)
        cabeca.pack(fill="x")
        self.figura(cabeca, icone, 31, VERDE).pack(side="left",
                                                   padx=(0, px(17)))
        self.texto(cabeca, titulo, 21, forte=True).pack(side="left")
        tk.Frame(dentro, bg="#333a47", height=1).pack(
            fill="x", pady=(px(14), px(17)))
        return dentro

    def _titulo(self, quadro, icone, texto, valor=""):
        """Nome de um controle, com ícone à esquerda e valor à direita."""
        linha = tk.Frame(quadro, bg=PAINEL)
        linha.pack(fill="x")
        self.figura(linha, icone, 24, TEXTO).pack(side="left",
                                                  padx=(0, self.kit.px(9)))
        self.texto(linha, texto, 18, forte=True).pack(side="left")
        rotulo = self.texto(linha, valor, 16, "#c3c8d2")
        rotulo.pack(side="right")
        return rotulo

    def _desenhar_pagina(self):
        """Recria a página quando os dados dela mudam."""
        e = self.estado
        dados = {"perfis": [list(e["perfis"]), self.perfil, e["auto"]],
                 "config": [e["auto"], e["rodizio"], e["minutos"], e["direto"],
                            sum(v["conferida"] for v in
                                e["ligacoes"].values())]}.get(self.pagina)
        if self._desenhada != (self.pagina, dados):
            self._desenhada = (self.pagina, dados)
            titulo = ("Iluminação RGB" if self.pagina == "luz"
                      else dict(self.PAGINAS)[self.pagina])
            {"luz": self._pagina_luz, "perfis": self._pagina_perfis,
             "teclas": self._pagina_teclas, "macros": self._pagina_macros,
             "config": self._pagina_config, "sobre": self._pagina_sobre}[
                 self.pagina](self._limpar_pagina(self.pagina, titulo))
        if self.pagina == "luz":
            self._ajustar_luz()

    def _pagina_luz(self, quadro):
        px = self.kit.px
        self._titulo(quadro, "faisca", "Efeito")
        self.lista = Botao(quadro, self.kit, "", self._abrir_lista, "forte",
                           "onda", altura=50, tamanho=16, alinhado=True,
                           seta=True)
        self.lista.pack(fill="x", pady=(px(6), px(17)))
        self.barras = {}
        for campo, icone, nome, maximo in (
                ("brilho", "luz", "Brilho", BRILHO_MAX),
                ("velocidade", "medidor", "Velocidade", VELOCIDADE_MAX)):
            valor = self._titulo(quadro, icone, nome)
            barra = Deslizador(quadro, self.kit, maximo,
                               lambda v, c=campo: self.mudar(**{c: v}))
            barra.pack(fill="x", pady=(px(8), px(17)))
            self.barras[campo] = (barra, valor)

        self._titulo(quadro, "paleta", "Cor", "só na tela")
        modos = tk.Frame(quadro, bg=PAINEL)
        modos.pack(fill="x", pady=(px(8), px(18)))
        self.modos = []
        for coluna, (nome, propria) in enumerate((("Automática", False),
                                                  ("Personalizada", True))):
            botao = Botao(modos, self.kit, nome,
                          lambda p=propria: self._cor(p, self.matiz),
                          tamanho=15)
            botao.grid(row=0, column=coluna, sticky="ew",
                       padx=(px(4) if coluna else 0, 0 if coluna else px(4)))
            modos.columnconfigure(coluna, weight=1, uniform="modo")
            self.modos.append(botao)
        self.barra_cor = Deslizador(quadro, self.kit, 359,
                                    lambda v: self._cor(True, v), True)
        self.barra_cor.pack(fill="x")
        amostras = tk.Frame(quadro, bg=PAINEL)
        amostras.pack(fill="x", pady=(px(18), px(12)))
        lado = px(32)
        for i, matiz in enumerate(AMOSTRAS):
            tom = "#%02x%02x%02x" % tuple(
                round(c * 255) for c in colorsys.hls_to_rgb(matiz / 360,
                                                            .53, .95))
            amostra = tk.Label(amostras, bd=0, bg=PAINEL, cursor="hand2",
                               image=self.kit.caixa(lado, lado, tom, tom,
                                                    PAINEL, 6))
            amostra.grid(row=0, column=i)
            amostra.bind("<Button-1>", lambda _, m=matiz: self._cor(True, m))
            amostras.columnconfigure(i, weight=1)
        mais = tk.Label(amostras, bd=0, bg=PAINEL, cursor="hand2",
                        image=self.kit.caixa(lado, lado, PAINEL, "#8a93a3",
                                             PAINEL, 6))
        mais.grid(row=0, column=len(AMOSTRAS))
        sinal = self.figura(mais, "soma", 18, TEXTO)
        sinal.place(relx=.5, rely=.5, anchor="center")
        for parte in (mais, sinal):
            parte.bind("<Button-1>", lambda _: self._outra_cor())
        self.nota(quadro, "Automática mostra as cores reais do TEC803: uma "
                  "para cada fileira. Outra cor aparece só na tela.").pack(
                      fill="x")

    def _abrir_lista(self):
        menu = tk.Menu(self, tearoff=0, bg=CAMPO, fg=TEXTO, bd=0,
                       activebackground=VERDE_ESCURO, activeforeground=TEXTO,
                       font=self.kit.fonte(16))
        for previa, (nome, cor, *_) in PREVIAS.items():
            menu.add_command(label=f"  {nome}", compound="left",
                             image=self.kit.icone(previa, 22, cor),
                             command=lambda p=previa: self._escolher(p))
        menu.tk_popup(self.lista.winfo_rootx(),
                      self.lista.winfo_rooty() + self.lista.winfo_height())
        menu.grab_release()

    def _cor(self, propria, matiz):
        self.cor_propria, self.matiz = propria, matiz
        self._ajustar_luz()

    def _outra_cor(self):
        rgb, _ = colorchooser.askcolor(parent=self, title="Cor da prévia")
        if rgb:
            matiz = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[0]
            self._cor(True, round(matiz * 359))

    def _ajustar_luz(self):
        r = self.rascunho
        nome, cor = PREVIAS[r.previa][:2]
        self.lista.ajustar(texto=nome, icone=r.previa, cor_icone=cor)
        for campo, valor, texto in (
                ("brilho", r.brilho, f"{r.brilho * 20}%"),
                ("velocidade", r.velocidade, VELOCIDADES[r.velocidade])):
            barra, rotulo = self.barras[campo]
            barra.colocar(valor)
            rotulo["text"] = texto
        self.barra_cor.colocar(self.matiz)
        for botao, propria in zip(self.modos, (False, True)):
            botao.ajustar(ativo=propria == self.cor_propria)

    # ajuste: a tela mostra um efeito e o usuário procura o igual no teclado

    def _ajustar_atual(self):
        self.fila = []
        self._ajustar(self.rascunho.previa)

    def _ajustar_todos(self):
        self.fila = [p for p in PREVIAS if p != "desenho"
                     and not self.estado["ligacoes"][p]["conferida"]]
        if not self.fila:
            self.fila = [p for p in PREVIAS if p != "desenho"]
        self._ajustar(self.fila.pop(0))

    def _ajustar(self, previa):
        self._despachar()
        px = self.kit.px
        self._perguntar(False)
        self.acoes.pack_forget()
        self.rascunho = Perfil(previa)
        self.ajuste = self.estado["ligacoes"][previa]["efeito"]
        nome = PREVIAS[previa][0]
        quadro = self._limpar_pagina("faisca", "Ajustar efeito")
        self.texto(quadro, nome, 24, PREVIAS[previa][1], True).pack(fill="x")
        self.nota(quadro, "A tela mostra como ele deve ser. Aperte as setas "
                  "até o seu teclado de verdade ficar igual à tela.").pack(
                      fill="x", pady=(px(6), px(18)))
        linha = tk.Frame(quadro, bg=PAINEL)
        linha.pack(fill="x")
        Botao(linha, self.kit, "", lambda: self._procurar(-1), "forte",
              "voltar", altura=66, largura=74).pack(side="left")
        Botao(linha, self.kit, "", lambda: self._procurar(1), "forte",
              "avancar", altura=66, largura=74).pack(side="right")
        self.numero = self.texto(linha, "", 17, forte=True)
        self.numero.configure(anchor="center", justify="center")
        self.numero.pack(fill="both", expand=True)
        self.usado = self.nota(quadro, "", ALERTA)
        self.usado.pack(fill="x", pady=(px(10), px(10)))
        Botao(quadro, self.kit, "Ficou igual, salvar",
              lambda: self._salvar_ajuste(True), "principal", altura=56,
              tamanho=18).pack(fill="x")
        Botao(quadro, self.kit, "Nenhum dos 20 é igual",
              lambda: self._salvar_ajuste(False), altura=48).pack(
                  fill="x", pady=px(10))
        if self.fila:
            Botao(quadro, self.kit, f"Pular (faltam {len(self.fila)})",
                  self._proximo_ajuste, altura=48).pack(fill="x",
                                                        pady=(0, px(10)))
        Botao(quadro, self.kit, "Sair do ajuste",
              lambda: self.mostrar_pagina("luz"), altura=48).pack(fill="x")
        self.nota(quadro, "Efeitos que reagem a teclas ficam apagados até "
                  "você digitar.").pack(fill="x", pady=px(16))
        self._procurar(0)
        self.atualizar()

    def _procurar(self, passo):
        self.ajuste = (self.ajuste + passo) % TOTAL_EFEITOS
        self.estudio.testar(Luz(self.ajuste))
        self.numero["text"] = f"Efeito {self.ajuste + 1}\nde {TOTAL_EFEITOS}"
        outras = [PREVIAS[p][0] for p, v in self.estado["ligacoes"].items()
                  if v["efeito"] == self.ajuste and v["conferida"]
                  and v["existe"] and p != self.rascunho.previa]
        self.usado["text"] = (f"Este já foi salvo como {', '.join(outras)}."
                              if outras else "")

    def _salvar_ajuste(self, existe):
        if self.tentar(self.estudio.ligar, self.rascunho.previa, self.ajuste,
                       existe):
            if existe and not self.fila:
                self.tentar(self.estudio.enviar, self.perfil, self.rascunho)
            self._proximo_ajuste()

    def _proximo_ajuste(self):
        if self.fila:
            self._ajustar(self.fila.pop(0))
        else:
            self.mostrar_pagina("luz")
            self.dizer("Ajuste salvo.")

    def _sair_do_ajuste(self):
        self.ajuste, self.fila = None, []
        self.estudio.testar(None)
        self.estado = self.estudio.estado()
        self._carregar_perfil(self.estado["ativo"])
        self._desenhada = None

    # outras páginas

    def _pagina_perfis(self, quadro):
        px = self.kit.px
        self.nota(quadro, "Escolha um perfil e depois um efeito abaixo. Ele "
                  "vale quando aquele programa estiver na frente.").pack(fill="x", pady=(0, px(12)))
        for nome in self.estado["perfis"]:
            botao = Botao(quadro, self.kit, self.nome_do_perfil(nome),
                          lambda n=nome: self._abrir_perfil(n), altura=43,
                          alinhado=True, tamanho=15)
            botao.ativo = nome == self.perfil
            botao.pack(fill="x", pady=px(3))
        remover = Botao(quadro, self.kit, "Remover perfil", self._remover)
        remover.habilitado = self.perfil != PADRAO
        remover.pack(fill="x", pady=(px(10), px(22)))

        self.texto(quadro, "Novo perfil", 18, forte=True).pack(fill="x")
        programas = self.estudio.programas()
        escolha = ttk.Combobox(
            quadro, state="readonly" if programas else "disabled",
            font=self.kit.fonte(15),
            values=[f"{p} ({t[:40]})" for p, t in programas])
        if programas:
            escolha.current(0)
        else:
            escolha.set("Abra o programa primeiro")
        escolha.pack(fill="x", pady=px(9))

        def adicionar():
            nome = programas[escolha.current()][0]
            if self.tentar(self.estudio.adicionar, nome):
                self._abrir_perfil(nome.lower())
                self.dizer("Perfil criado. Agora escolha o efeito.")

        botao = Botao(quadro, self.kit, "Adicionar este programa", adicionar)
        botao.habilitado = bool(programas)
        botao.pack(fill="x")
        if not self.estado["auto"]:
            self.nota(quadro, "A troca por programa está desligada em "
                      "Configurações.", ALERTA).pack(fill="x", pady=px(12))

    def _remover(self):
        if self.tentar(self.estudio.remover, self.perfil):
            self._abrir_perfil(PADRAO)

    def _abrir_perfil(self, nome):
        self._despachar()
        self._carregar_perfil(nome)
        self.alterado = nome != self.estado["ativo"]
        self.atualizar()

    def _pagina_teclas(self, quadro):
        px = self.kit.px
        self.nota(quadro, "Teste do teclado: aperte cada tecla. Ela acende em "
                  "verde no desenho quando o computador recebe.").pack(
                      fill="x", pady=(0, px(20)))
        self.contagem = self.texto(quadro, "", 24, VERDE, True)
        self.contagem.pack(fill="x")
        self.ultima = self.texto(quadro, "", 16, FRACO)
        self.ultima.pack(fill="x", pady=(px(4), px(20)))
        Botao(quadro, self.kit, "Recomeçar",
              lambda: self.palco.testar_teclas(True)).pack(fill="x")
        self.nota(quadro, "Fn e PrtSc podem não acender: o Windows não avisa "
                  "o programa sobre elas.").pack(fill="x", pady=px(18))
        self.mostrar_contagem()

    def mostrar_contagem(self, ultima=None):
        if self.pagina == "teclas" and hasattr(self, "contagem"):
            self.contagem["text"] = (f"{len(self.palco.apertadas)} de "
                                     f"{len(TECLAS)}")
            self.ultima["text"] = f"Última: {ultima}" if ultima else (
                "Nenhuma tecla ainda")

    def _pagina_macros(self, quadro):
        self.nota(quadro, "Ainda não disponível nesta versão.", ALERTA).pack(
            fill="x", pady=(0, self.kit.px(14)))
        self.nota(quadro, "Gravar macros no teclado usa o mesmo canal que "
                  "atualiza o firmware. Sem conhecer bem esse comando, um "
                  "erro poderia travar o teclado.").pack(fill="x")

    def _pagina_config(self, quadro):
        px, estado = self.kit.px, self.estado

        def salvar(**campos):
            if self.tentar(self.estudio.opcoes, **campos):
                self.atualizar()

        Marcador(quadro, self.kit, "Enviar ao clicar no efeito",
                 estado["direto"], lambda v: salvar(direto=v)).pack(fill="x")
        self.nota(quadro, "Desligado, mostra só na tela até você apertar "
                  "Enviar ao teclado.").pack(fill="x", pady=(px(4), px(24)))
        Marcador(quadro, self.kit, "Trocar de efeito sozinho",
                 estado["rodizio"],
                 lambda v: salvar(rodizio=v)).pack(fill="x")
        opcoes = estado["opcoes_minutos"]
        minutos = ttk.Combobox(quadro, state="readonly",
                               font=self.kit.fonte(15),
                               values=[f"A cada {m} minutos" for m in opcoes])
        minutos.current(opcoes.index(estado["minutos"]))
        minutos.bind("<<ComboboxSelected>>", lambda _: salvar(
            minutos=opcoes[minutos.current()]))
        minutos.pack(fill="x", pady=(px(10), px(24)))
        Marcador(quadro, self.kit, "Trocar conforme o programa",
                 estado["auto"], lambda v: salvar(auto=v)).pack(fill="x")
        self.nota(quadro, "Usa o perfil do programa que estiver na frente."
                  ).pack(fill="x", pady=(px(4), px(24)))

        ligacoes = {p: v for p, v in estado["ligacoes"].items()
                    if p != "desenho"}
        certos = sum(v["conferida"] for v in ligacoes.values())
        self.texto(quadro, "Efeitos iguais ao teclado", 18, forte=True).pack(
            fill="x")
        self.nota(quadro, f"{certos} de {len(ligacoes)} conferidos. Com dois "
                  "ou mais, a troca automática usa só os conferidos.").pack(
                      fill="x", pady=(px(4), px(10)))
        Botao(quadro, self.kit, "Ajustar efeitos", self._ajustar_todos,
              "forte", "faisca", altura=50).pack(fill="x")
        Botao(quadro, self.kit, "Apagar ajustes e recomeçar", lambda: (
            self.tentar(self.estudio.refazer_ligacoes), self.atualizar()),
              altura=44, tamanho=15).pack(fill="x", pady=px(9))
        self.nota(quadro, "Pode minimizar a janela. Fechar encerra as trocas "
                  "automáticas.").pack(fill="x", pady=px(10))

    def _pagina_sobre(self, quadro):
        px = self.kit.px
        self.texto(quadro, TITULO, 20, forte=True).pack(fill="x")
        self.texto(quadro, f"Versão {self.estado['versao']}", 15,
                   FRACO).pack(fill="x", pady=(0, px(16)))
        self.texto(quadro, "Criado por Eric Yuji Ikeda", 17).pack(
            fill="x", pady=(0, px(16)))
        self.nota(quadro, "Projeto independente, sem vínculo com a Keedi. A "
                  "marca só indica o teclado compatível.").pack(
                      fill="x", pady=(0, px(14)))
        self.nota(quadro, "A prévia é uma simulação. As cores e o desenho "
                  "exato de cada efeito podem mudar no teclado.").pack(
                      fill="x")


# ---------------------------------------------------------------- palco

class Palco:
    """Anima o desenho do teclado dentro da janela."""

    NOMES = {"Escape": "Esc", "Print": "PrtSc", "Scroll_Lock": "ScrLk",
             "BackSpace": "Backspace", "Return": "Enter",
             "Caps_Lock": "Caps", "Shift_L": "ShiftE", "Shift_R": "ShiftD",
             "Control_L": "CtrlE", "Control_R": "CtrlD", "Alt_L": "Alt",
             "Alt_R": "AltGr", "ISO_Level3_Shift": "AltGr",
             "space": "Espaço", "Insert": "Ins", "Prior": "PgUp",
             "Delete": "Del", "Next": "PgDn", "Up": "Cima", "Down": "Baixo",
             "Left": "Esquerda", "Right": "Direita", "Num_Lock": "Num",
             "ccedilla": "Ç", "Win_L": "Win", "App": "Menu"}
    # Códigos do Windows, iguais mesmo com Shift ou acento
    CODIGOS = {8: "Backspace", 9: "Tab", 13: "Enter", 19: "Pause",
               20: "Caps", 27: "Esc", 32: "Espaço", 33: "PgUp", 34: "PgDn",
               35: "End", 36: "Home", 37: "Esquerda", 38: "Cima",
               39: "Direita", 40: "Baixo", 44: "PrtSc", 45: "Ins", 46: "Del",
               91: "Win", 93: "Menu", 106: "N*", 107: "N+", 109: "N-",
               110: "N,", 111: "N/", 144: "Num", 145: "ScrLk", 186: "Ç",
               187: "=", 188: ",", 189: "-", 190: ".", 191: ";", 192: "'",
               193: "/", 194: "N.", 219: "´", 220: "]", 221: "[", 222: "~",
               226: "\\",
               **{96 + n: f"N{n}" for n in range(10)},
               **{48 + n: str(n) for n in range(10)},
               **{65 + n: chr(65 + n) for n in range(26)},
               **{112 + n: f"F{n + 1}" for n in range(12)}}

    def __init__(self, janela):
        self.janela, self.tela, self.kit = janela, janela.tela, janela.kit
        cor = tuple(int(COR_FUNDO[i:i + 2], 16) for i in (1, 3, 5))
        self.desenho = criar_teclado(cor)
        self.tempo, self._antes, self._proximo = 0.0, time.monotonic(), 0.0
        self.toques, self._arraste, self._foto = [], None, None
        self.testando, self.apertadas = False, set()
        self._montar, self._rapido, self._escala = True, False, 1.0
        self._limite, self._media = 1.0, 0.0
        self.quadros = 0
        px = self.kit.px
        self._imagem = self.tela.create_image(0, 0, anchor="nw")
        self._faixa = [
            self.tela.create_image(0, 0, state="hidden",
                                   image=self.kit.caixa(
                                       px(410), px(34), "#231d0d", "#5d4a1b",
                                       COR_FUNDO, 17)),
            self.tela.create_text(0, 0, state="hidden", fill=ALERTA,
                                  font=self.kit.fonte(15),
                                  text="Prévia na tela. Ainda não foi para o "
                                       "teclado.")]
        self._sair = Botao(self.tela, self.kit, "Fechar pré-visualização",
                           lambda: janela._tela_cheia(False), "forte",
                           largura=250)
        self._item_sair = self.tela.create_window(0, 0, anchor="ne",
                                                  window=self._sair,
                                                  state="hidden")
        self.tela.bind("<Configure>", lambda _: self._pedir_vista())
        self.tela.bind("<Button-1>", self._apertou)
        self.tela.bind("<B1-Motion>", self._arrastou)
        self.tela.bind("<ButtonRelease-1>", self._soltou)
        self.tela.bind("<Double-Button-1>", self._voltar)
        self.tela.bind("<MouseWheel>",
                       lambda e: self._aproximar(1 if e.delta > 0 else -1))
        self.tela.bind("<Button-4>", lambda _: self._aproximar(1))
        self.tela.bind("<Button-5>", lambda _: self._aproximar(-1))
        self.tela.after(10, self._quadro)

    def testar_teclas(self, ligar):
        self.testando = ligar
        self.apertadas.clear()
        if ligar:
            self.tela.focus_set()
            self.janela.mostrar_contagem()

    def _pedir_vista(self, rapido=False):
        self._montar, self._rapido = True, rapido

    def _apertou(self, evento):
        self.tela.focus_set()
        d = self.desenho
        self._arraste = [evento.x, evento.y, d.giro, d.queda, False]

    def _arrastou(self, evento):
        if not self._arraste:
            return
        x, y, giro, queda, moveu = self._arraste
        dx, dy = evento.x - x, evento.y - y
        if moveu or math.hypot(dx, dy) > 4:
            self._arraste[4] = True
            self.desenho.girar(giro - dx * .25, queda - dy * .2)
            self._pedir_vista(rapido=True)

    def _soltou(self, evento):
        if self._arraste and self._arraste[4]:
            self._pedir_vista()
        elif self._arraste and self._foto:
            tecla = self.desenho.tecla_em(evento.x * self._escala,
                                          evento.y * self._escala)
            if tecla:
                self.toques.append((tecla, self.tempo))
        self._arraste = None

    def _voltar(self, _evento):
        self.desenho.restaurar()
        self._arraste = None
        self._pedir_vista()

    def _aproximar(self, sentido):
        self.desenho.aproximar(1.08 if sentido > 0 else .93)
        self._pedir_vista()

    def tecla_real(self, evento):
        """Teclas digitadas com a janela aberta acendem no desenho."""
        codigo = self.NOMES.get(evento.keysym)
        if codigo is None:
            codigo = (self.CODIGOS.get(evento.keycode)
                      if sys.platform == "win32" else evento.keysym.upper())
        tecla = POR_CODIGO.get(codigo)
        if not tecla:
            return
        if self.testando:
            self.apertadas.add(tecla)
            self.janela.mostrar_contagem(codigo)
        if (not self.toques or self.toques[-1][0] is not tecla
                or self.tempo - self.toques[-1][1] > .15):
            self.toques.append((tecla, self.tempo))

    def _teste(self, tecla, _tempo, _toques):
        return 135, 1 if tecla in self.apertadas else 0

    def _quadro(self):
        comeco = time.monotonic()
        passo, self._antes = min(.1, comeco - self._antes), comeco
        largura, altura = self.tela.winfo_width(), self.tela.winfo_height()
        if self.janela.state() in ("normal", "zoomed") and min(
                largura, altura) > 40:
            self._desenhar(passo, largura, altura)
        gasto = (time.monotonic() - comeco) * 1000
        self._media += (gasto / 1000 - self._media) * .1
        if self._media > QUADRO_LENTO and self._limite > .8:
            self._limite, self._media = self._limite - .12, 0.0
            self._pedir_vista()
        self.tela.after(max(5, round(33 - gasto)), self._quadro)

    def _desenhar(self, passo, largura, altura):
        janela, r = self.janela, self.janela.rascunho
        self.tempo += passo * FATOR_TEMPO[r.velocidade]
        self.toques = [q for q in self.toques if self.tempo - q[1] < 1.6]
        if (PREVIAS[r.previa][2] and not self.testando
                and self.tempo > self._proximo):
            self.toques.append((random.choice(TECLAS), self.tempo))
            self._proximo = self.tempo + .45
        self._escala = min(self._limite, LARGURA_MAXIMA / largura)
        menor = (round(largura * self._escala), round(altura * self._escala))
        if self._montar:
            self.desenho.montar(*menor, self._rapido)
            self._montar = False
        if self.testando:
            imagem = self.desenho.quadro(self._teste, 0, (), 1)
        else:
            imagem = self.desenho.quadro(
                r.previa, self.tempo, self.toques, r.brilho / BRILHO_MAX,
                janela.matiz if janela.cor_propria else None)
        if menor != (largura, altura):
            imagem = imagem.resize((largura, altura),
                                   Image.Resampling.BILINEAR)
        if self._foto and (self._foto.width(),
                           self._foto.height()) == imagem.size:
            self._foto.paste(imagem)
        else:
            self._foto = ImageTk.PhotoImage(imagem, master=self.tela)
            self.tela.itemconfigure(self._imagem, image=self._foto)
        ver = (janela.alterado and not janela._agendado
               and janela.ajuste is None
               and not self.testando)
        for item in self._faixa:
            self.tela.coords(item, largura / 2, self.kit.px(24))
            self.tela.itemconfigure(item, state="normal" if ver else "hidden")
        self.tela.coords(self._item_sair, largura, self.kit.px(6))
        self.tela.itemconfigure(
            self._item_sair, state="normal" if janela.cheia else "hidden")
        self.quadros += 1
