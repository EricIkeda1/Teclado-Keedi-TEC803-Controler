"""
Janela do TEC803 RGB Studio, em tkinter.

Autor: Eric Yuji Ikeda
Copyright (c) 2026 Eric Yuji Ikeda

Clicar num efeito muda só o teclado da tela. Ele vai para o teclado de verdade
pelo botão "Enviar ao teclado".
"""

import colorsys
import ctypes
import math
import random
import sys
import time
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

from teclado3d import FUNDO, POR_CODIGO, PREVIAS, TECLAS, Teclado3D

TITULO = "TEC803 RGB Studio"
PADRAO = "padrao"

COR_FUNDO = "#%02x%02x%02x" % FUNDO
LATERAL, PAINEL = "#0a0d15", "#0e121c"
CAMPO, LINHA, LINHA_FORTE = "#161b27", "#262d3b", "#46526a"
TEXTO, FRACO = "#f1f4f8", "#a3adbc"
VERDE, VERDE_CLARO, VERDE_ESCURO = "#3ddc74", "#63e890", "#0f2f1f"
VERDE_BORDA, ALERTA, ERRO = "#1f6b42", "#ffcc70", "#ff8d82"

VELOCIDADES = ("Muito lenta", "Lenta", "Média", "Rápida", "Muito rápida")
FATOR_TEMPO = (.35, .65, 1, 1.6, 2.4)
DESTAQUES = (4, 2, 0, 8, 11, 10, 16, 13, 15)
LARGURA_MAXIMA = 1000  # acima disso o teclado é desenhado menor e ampliado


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


ICONES = {
    "marca": [[(5, 3), (19, 3), (21, 8), (21, 21), (3, 21), (3, 8), (5, 3)],
              [(3, 17), (21, 17)], [(8, 7), (16, 7)], [(12, 7), (12, 13)]],
    "luz": [("o", 12, 12, 4), *_raios(7.5, 10)],
    "perfis": [[(12, 3), (21, 8), (12, 13), (3, 8), (12, 3)],
               [(3, 12), (12, 17), (21, 12)], [(3, 16), (12, 21), (21, 16)]],
    "identificar": [("o", 10, 10, 6), [(14.5, 14.5), (21, 21)]],
    "config": [[(4, 7), (14, 7)], [(18, 7), (20, 7)], ("o", 16, 7, 2),
               [(4, 17), (6, 17)], [(10, 17), (20, 17)], ("o", 8, 17, 2)],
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
        tela_l, tela_a = raiz.winfo_screenwidth(), raiz.winfo_screenheight()
        # acompanha o zoom do Windows, mas sempre cabe na tela
        self.escala = max(.75, min(raiz.winfo_fpixels("1i") / 96,
                                   tela_l / 1240, (tela_a - 80) / 740))
        familias = set(tkfont.families(raiz))
        self.familia = "Segoe UI" if "Segoe UI" in familias else "DejaVu Sans"
        self._imagens = {}

    def px(self, medida):
        return round(medida * self.escala)

    def fonte(self, tamanho, forte=False):
        return (self.familia, -self.px(tamanho), "bold" if forte else "normal")

    def guardar(self, chave, criar):
        if chave not in self._imagens:
            if len(self._imagens) > 400:
                self._imagens.clear()
            self._imagens[chave] = ImageTk.PhotoImage(criar(), master=self.raiz)
        return self._imagens[chave]

    def caixa(self, largura, altura, fundo, borda, fora, raio=8):
        """Retângulo de cantos redondos."""
        def criar():
            imagem = Image.new("RGB", (largura * 3, altura * 3), fora)
            ImageDraw.Draw(imagem).rounded_rectangle(
                (1, 1, largura * 3 - 2, altura * 3 - 2), self.px(raio) * 3,
                fill=fundo, outline=borda, width=3)
            return imagem.reduce(3)
        return self.guardar((largura, altura, fundo, borda, fora, raio),
                             criar)

    def icone(self, nome, tamanho, cor):
        lado = self.px(tamanho)

        def criar():
            f = lado * 4 / 24
            mascara = Image.new("L", (lado * 4, lado * 4))
            d = ImageDraw.Draw(mascara)
            grossura = max(1, round(1.8 * f))
            for traco in ICONES[nome]:
                if traco[0] == "o":
                    _, x, y, r = traco
                    r += .9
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
        "campo": (CAMPO, LINHA, "#1c2331", TEXTO),
        "principal": (VERDE, VERDE, VERDE_CLARO, "#04210f"),
        "elo": (PAINEL, PAINEL, PAINEL, ALERTA),
    }

    def __init__(self, pai, kit, texto, comando, estilo="campo", icone=None,
                 cor_icone=None, altura=40, largura=60, tamanho=13,
                 empilhado=False, alinhado=False, duvida=False):
        super().__init__(pai, height=kit.px(altura), width=kit.px(largura),
                         bg=pai["bg"], highlightthickness=0, takefocus=1,
                         cursor="hand2")
        self.kit, self.comando, self.estilo = kit, comando, estilo
        self.texto, self.icone, self.cor_icone = texto, icone, cor_icone
        self.tamanho, self.empilhado = tamanho, empilhado
        self.alinhado, self.duvida = alinhado, duvida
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

    def desenhar(self):
        largura, altura = self.winfo_width(), self.winfo_height()
        if largura < 4 or altura < 4:
            return
        kit = self.kit
        fundo, borda, sobre, texto = self.ESTILOS[self.estilo]
        if self.ativo:
            fundo, borda = VERDE_ESCURO, (
                VERDE_BORDA if self.estilo == "menu" else VERDE)
        elif self._dentro and self.habilitado:
            fundo = sobre
            borda = LINHA_FORTE if self.estilo == "campo" else sobre
        if not self.habilitado:
            texto = "#5f697a" if self.estilo != "principal" else "#0a3a1d"
            if self.estilo == "principal":
                fundo = borda = "#24623d"
        if self.focus_get() is self:
            borda = TEXTO
        self.delete("all")
        self.create_image(0, 0, anchor="nw", image=kit.caixa(
            largura, altura, fundo, borda, self["bg"]))
        letra = kit.fonte(self.tamanho, self.estilo == "principal")
        cor = self.cor_icone or (
            VERDE if self.ativo and self.estilo == "menu" else texto)
        opcoes = {"text": self.texto, "fill": texto, "font": letra}
        if self.empilhado:
            self.create_image(largura / 2, altura * .34,
                              image=kit.icone(self.icone, 26, cor))
            self.create_text(largura / 2, altura * .73, justify="center",
                             width=largura - kit.px(4), **opcoes)
            if self.duvida:
                self.create_text(largura - kit.px(9), kit.px(11), text="?",
                                 fill=ALERTA, font=kit.fonte(12, True))
            return
        margem = kit.px(12)
        lado = kit.px(22) if self.icone else 0
        espaco = kit.px(10) if self.icone and self.texto else 0
        medida = tkfont.Font(self, letra).measure(self.texto)
        x = (margem if self.alinhado
             else max(margem // 2, (largura - lado - espaco - medida) / 2))
        if self.icone:
            self.create_image(x, altura / 2, anchor="w",
                              image=kit.icone(self.icone, 22, cor))
        self.create_text(x + lado + espaco, altura / 2, anchor="w", **opcoes)
        if self.estilo == "elo":
            self.create_line(x, altura - kit.px(5), x + medida,
                             altura - kit.px(5), fill=texto)


class Deslizador(tk.Canvas):
    def __init__(self, pai, kit, maximo, comando, colorido=False):
        super().__init__(pai, height=kit.px(34 if colorido else 24),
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
        margem = self.kit.px(11)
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
        kit, margem = self.kit, self.kit.px(11)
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
            m = kit.px(6)
            self.create_rectangle(x - m, 1, x + m, altura - 2, width=kit.px(2),
                                  outline="#ffffff" if not foco else VERDE)
            return
        meio, grossura = altura / 2, kit.px(6)
        for fim, cor in ((largura - margem, LINHA), (x, VERDE)):
            self.create_line(margem, meio, fim, meio, fill=cor,
                             width=grossura, capstyle="round")
        lado = kit.px(20)
        self.create_image(x, meio, image=self._bola(lado, foco))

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
        super().__init__(pai, height=kit.px(28), width=kit.px(80),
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
        kit, lado = self.kit, self.kit.px(20)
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
                         fill=TEXTO, font=kit.fonte(14, True))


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
    PAGINAS = (("luz", "Iluminação"), ("perfis", "Perfis"),
               ("identificar", "Identificar"), ("config", "Configurações"),
               ("sobre", "Sobre"))

    def __init__(self, estudio):
        super().__init__(className="Tec803")
        self.withdraw()
        self.estudio = estudio
        self.kit = Kit(self)
        self.estado = estudio.estado()
        self.pagina, self.alterado, self.cheia = "luz", False, False
        self.previa_teste = None      # prévia escolhida em Identificar
        self.matiz, self.cor_propria = 140, False
        self.numero_teste = 0
        self._carregar_perfil(self.estado["ativo"])

        px = self.kit.px
        self.title(TITULO)
        self.configure(bg=COR_FUNDO)
        self.iconphoto(True, self.kit.icone("marca", 48, VERDE))
        largura = min(px(1420), self.winfo_screenwidth() - 20)
        altura = min(px(860), self.winfo_screenheight() - 80)
        x = (self.winfo_screenwidth() - largura) // 2
        y = max(0, (self.winfo_screenheight() - 60 - altura) // 2)
        self.geometry(f"{largura}x{altura}+{x}+{y}")
        self.minsize(min(px(1080), largura), min(px(680), altura))
        self._estilo_das_listas()

        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._montar_menu()
        self._montar_centro()
        self._montar_direita()
        self.palco = Palco(self)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _: self._tela_cheia(False))
        self.bind_all("<KeyPress>", self.palco.tecla_real, add=True)

        self.mostrar_pagina("luz")
        self.deiconify()
        self._barra_escura()
        self.after(300, self._acompanhar)

    # aparência

    def _estilo_das_listas(self):
        estilo = ttk.Style(self)
        estilo.theme_use("clam")
        estilo.configure(
            "TCombobox", fieldbackground=CAMPO, background=CAMPO,
            foreground=TEXTO, arrowcolor=TEXTO, bordercolor=LINHA,
            lightcolor=CAMPO, darkcolor=CAMPO, padding=self.kit.px(7),
            arrowsize=self.kit.px(14), selectbackground=CAMPO,
            selectforeground=TEXTO)
        estilo.map("TCombobox", fieldbackground=[("readonly", CAMPO)],
                   foreground=[("disabled", FRACO)],
                   bordercolor=[("focus", VERDE)])
        for opcao, valor in (("background", CAMPO), ("foreground", TEXTO),
                             ("selectBackground", VERDE_ESCURO),
                             ("selectForeground", TEXTO),
                             ("font", self.kit.fonte(13))):
            self.option_add(f"*TCombobox*Listbox.{opcao}", valor)

    def _barra_escura(self):
        if sys.platform != "win32":
            return
        try:
            self.update_idletasks()
            ligado = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(int(self.wm_frame(), 16)), 20,
                ctypes.byref(ligado), 4)
        except (AttributeError, OSError, ValueError):
            pass

    def texto(self, pai, texto="", tamanho=13, cor=TEXTO, forte=False, **mais):
        return tk.Label(pai, text=texto, bg=pai["bg"], fg=cor, bd=0,
                        font=self.kit.fonte(tamanho, forte), anchor="w",
                        justify="left", **mais)

    def nota(self, pai, texto, cor=FRACO):
        rotulo = self.texto(pai, texto, 12, cor)
        rotulo.bind("<Configure>", lambda e: rotulo.configure(
            wraplength=max(50, e.width - 2)))
        return rotulo

    # montagem

    def _montar_menu(self):
        px = self.kit.px
        self.menu = tk.Frame(self, bg=LATERAL, width=px(190))
        self.menu.grid(row=0, column=0, sticky="ns")
        self.menu.pack_propagate(False)
        marca = tk.Frame(self.menu, bg=LATERAL)
        marca.pack(fill="x", padx=px(18), pady=(px(20), px(20)))
        tk.Label(marca, image=self.kit.icone("marca", 32, VERDE),
                 bg=LATERAL).pack(side="left")
        self.texto(marca, "TEC803", 18, forte=True).pack(side="left",
                                                          padx=px(10))
        self.itens = {}
        for pagina, nome in self.PAGINAS:
            item = Botao(self.menu, self.kit, nome,
                         lambda p=pagina: self.mostrar_pagina(p), "menu",
                         pagina, altura=46, tamanho=14, alinhado=True)
            item.pack(fill="x", padx=px(8), pady=px(3))
            self.itens[pagina] = item
        self.texto(self.menu, f"{TITULO}\nv{self.estado['versao']}", 12,
                   FRACO).pack(side="bottom", fill="x", padx=px(18),
                               pady=px(18))

    def _montar_centro(self):
        px = self.kit.px
        self.centro = tk.Frame(self, bg=COR_FUNDO)
        self.centro.grid(row=0, column=1, sticky="nsew", padx=px(18),
                         pady=px(16))
        self.centro.columnconfigure(0, weight=1)
        self.centro.rowconfigure(2, weight=1)

        titulo = tk.Frame(self.centro, bg=COR_FUNDO)
        titulo.grid(row=0, sticky="ew")
        self.texto(titulo, "TEC803 RGB STUDIO", 27, forte=True).pack(
            fill="x")
        self.texto(titulo, "Escolha um efeito, veja na tela e envie ao seu "
                   "teclado.", 14, FRACO).pack(fill="x")

        self.aparelho = Painel(self.centro, self.kit, 16, 10)
        self.aparelho.grid(row=1, sticky="ew", pady=(px(10), 0))
        dentro = self.aparelho.dentro
        tk.Label(dentro, image=self.kit.icone("teclado", 40, FRACO),
                 bg=PAINEL).pack(side="left", padx=(0, px(14)))
        nomes = tk.Frame(dentro, bg=PAINEL)
        nomes.pack(side="left")
        self.ligado = self.texto(nomes, "Procurando o teclado...", 15,
                                 forte=True)
        self.ligado.pack(fill="x")
        self.detalhe = self.texto(nomes, "", 13, FRACO)
        self.detalhe.pack(fill="x")
        self.selo = tk.Label(dentro, bd=0, bg=PAINEL, compound="center",
                             font=self.kit.fonte(13, True))
        self.selo.pack(side="right")
        modelo = tk.Frame(dentro, bg=PAINEL)
        modelo.pack(side="right", padx=px(24))
        self.texto(modelo, "Modelo compatível", 14, forte=True).pack(fill="x")
        self.texto(modelo, "VID 1A2C · PID 95FF", 13, FRACO).pack(fill="x")

        self.tela = tk.Canvas(self.centro, bg=COR_FUNDO, highlightthickness=0,
                              cursor="fleur", width=px(400), height=px(150))
        self.tela.grid(row=2, sticky="nsew", pady=px(6))

        self.rodape = tk.Frame(self.centro, bg=COR_FUNDO)
        self.rodape.grid(row=3, sticky="ew", pady=(0, px(8)))
        self.texto(self.rodape, "Arraste para girar     Role para aproximar"
                   "     Duplo clique para voltar", 12, FRACO).pack(
                       side="left")
        self.agora = self.texto(self.rodape, "", 12)
        self.agora.pack(side="right")

        self.efeitos = Painel(self.centro, self.kit, 14, 12)
        self.efeitos.grid(row=4, sticky="ew")
        cabeca = tk.Frame(self.efeitos.dentro, bg=PAINEL)
        cabeca.pack(fill="x", pady=(0, px(10)))
        tk.Label(cabeca, image=self.kit.icone("perfis", 22, VERDE),
                 bg=PAINEL).pack(side="left", padx=(0, px(8)))
        self.texto(cabeca, "Efeitos de iluminação", 17, forte=True).pack(
            side="left")
        self.conferir = Botao(cabeca, self.kit, "",
                              lambda: self.mostrar_pagina("identificar"),
                              "elo", altura=26, largura=190, tamanho=12)
        self.cartoes = tk.Frame(self.efeitos.dentro, bg=PAINEL)
        self.cartoes.pack(fill="x")

    def _montar_direita(self):
        px = self.kit.px
        self.direita = tk.Frame(self, bg=COR_FUNDO, width=px(320))
        self.direita.grid(row=0, column=2, sticky="ns", padx=(0, px(16)),
                          pady=px(16))
        self.direita.pack_propagate(False)
        self.acoes = Painel(self.direita, self.kit)
        self.enviar = Botao(self.acoes.dentro, self.kit, "Enviar ao teclado",
                            self._enviar, "principal", "enviar", altura=48,
                            tamanho=15)
        self.enviar.pack(fill="x")
        Botao(self.acoes.dentro, self.kit, "Pré-visualização",
              lambda: self._tela_cheia(True), icone="olho", altura=44,
              tamanho=14).pack(fill="x", pady=(px(10), px(6)))
        self.recado = self.nota(self.acoes.dentro, "")
        self.recado.pack(fill="x")
        self.conteudo = Painel(self.direita, self.kit)

    # dados

    def _carregar_perfil(self, nome):
        real = self.estado["no_teclado"]
        self.perfil, self.alterado = nome, False
        self.rascunho = dict(real if nome == self.estado["ativo"] and real
                             else self.estado["perfis"][nome])

    def mudar(self, **campos):
        self.rascunho.update(campos)
        self.alterado = (self.perfil != self.estado["ativo"]
                         or self.rascunho != self.estado["no_teclado"])
        self.atualizar()

    def pedir(self, acao, **dados):
        try:
            return self.estudio.executar({"acao": acao, **dados})
        except (ValueError, TypeError) as erro:
            self.dizer(str(erro), ERRO)
            return None

    def dizer(self, texto, cor=VERDE):
        self.recado.configure(text=texto, fg=cor)
        if getattr(self, "_apagar", None):
            self.after_cancel(self._apagar)
        self._apagar = self.after(
            6000, lambda: self.recado.configure(text=""))

    def _enviar(self):
        if self.pedir("enviar", perfil=self.perfil, **self.rascunho) is None:
            return
        self.alterado = False
        self._enviado = time.monotonic()
        self.dizer(f"Enviado e salvo em {self.nome_do_perfil(self.perfil)}.")
        self.estado = self.estudio.estado()
        self.atualizar()

    @staticmethod
    def nome_do_perfil(nome):
        return "Padrão (todo o resto)" if nome == PADRAO else nome

    def _acompanhar(self):
        """Traz o que mudou no programa: cabo, rodízio e troca de perfil."""
        novo = self.estudio.estado()
        if novo != self.estado:
            self.estado = novo
            real = novo["no_teclado"]
            if self.perfil not in novo["perfis"]:
                self._carregar_perfil(PADRAO)
            elif (not self.alterado and real and self.pagina != "identificar"
                    and time.monotonic() - getattr(self, "_enviado", 0) > 2):
                self.perfil = novo["ativo"]
                self.rascunho = dict(real)
            self.atualizar()
        self._contar()
        self.after(300, self._acompanhar)

    def _contar(self):
        real = self.estado["no_teclado"]
        texto = ""
        if real:
            nome = self.estado["efeitos"][real["efeito"]]["nome"]
            texto = f"No teclado: {nome}"
            if self.estado["rodizio"] and self.estado["testando"] is None:
                minutos, segundos = divmod(self.estudio.falta(), 60)
                texto += f" · próximo em {minutos}:{segundos:02}"
        if self.agora["text"] != texto:
            self.agora["text"] = texto

    # telas

    def visiveis(self):
        lista = [dict(e, numero=i) for i, e in
                 enumerate(self.estado["efeitos"]) if not e["oculto"]]
        return sorted(lista, key=lambda e: DESTAQUES.index(e["numero"])
                      if e["numero"] in DESTAQUES else 50 + e["numero"])

    def atualizar(self):
        estado, px = self.estado, self.kit.px
        conectado = estado["conectado"]
        self.ligado["text"] = ("TEC803 conectado" if conectado
                               else "TEC803 desconectado")
        self.detalhe["text"] = (
            f"Erro: {estado['erro']}" if estado["erro"] else estado["aviso"]
            or ("Keedi TEC803, teclado gamer RGB" if conectado
                else "Confira o cabo USB"))
        fundo, borda, cor = ((VERDE_ESCURO, VERDE_BORDA, VERDE) if conectado
                             else ("#2d1513", "#6b2f2a", ERRO))
        self.selo.configure(
            text="Online" if conectado else "Offline", fg=cor,
            image=self.kit.caixa(px(84), px(32), fundo, borda, PAINEL))
        self.enviar.ajustar(habilitado=conectado)
        for pagina, item in self.itens.items():
            item.ajustar(ativo=pagina == self.pagina)

        lista = self.visiveis()
        primeiros = lista[:9]
        escolhido = [e for e in lista
                     if e["numero"] == self.rascunho["efeito"]]
        if escolhido and escolhido[0] not in primeiros:
            primeiros[8] = escolhido[0]
        self._por_cartoes(self.cartoes, primeiros, 10, len(lista) > 9)
        faltam = sum(not e["conferido"] for e in lista)
        if faltam:
            plural = "s" if faltam > 1 else ""
            self.conferir.ajustar(
                texto=f"{faltam} efeito{plural} por conferir (?)")
            self.conferir.pack(side="right")
        else:
            self.conferir.pack_forget()
        if self.pagina != "identificar":
            self._desenhar_pagina()

    def _por_cartoes(self, quadro, efeitos, colunas, mais=False):
        """Refaz os cartões só quando a lista muda, para não piscar."""
        lista = [(e["numero"], e["nome"], e["previa"], e["conferido"])
                 for e in efeitos]
        if getattr(quadro, "lista", None) != (lista, mais):
            quadro.lista, quadro.botoes = (lista, mais), {}
            for antigo in quadro.winfo_children():
                antigo.destroy()
            opcoes = {"altura": 80, "tamanho": 12, "empilhado": True}
            novos = []
            for numero, nome, previa, conferido in lista:
                botao = Botao(quadro, self.kit, nome,
                              lambda n=numero: self._escolher(n),
                              icone=previa, cor_icone=PREVIAS[previa][1],
                              duvida=not conferido, **opcoes)
                quadro.botoes[numero] = botao
                novos.append(botao)
            if mais:
                novos.append(Botao(quadro, self.kit, "Mais",
                                   self._todos_os_efeitos, icone="mais",
                                   cor_icone=FRACO, **opcoes))
            for i, botao in enumerate(novos):
                botao.grid(row=i // colunas, column=i % colunas, sticky="ew",
                           padx=self.kit.px(4), pady=self.kit.px(4))
            for coluna in range(colunas):
                quadro.columnconfigure(coluna, weight=1, uniform="cartao")
        for numero, botao in quadro.botoes.items():
            botao.ajustar(ativo=numero == self.rascunho["efeito"])

    def _escolher(self, numero):
        if self.pagina == "identificar":
            self.mostrar_pagina("luz")
        self.mudar(efeito=numero)

    def _todos_os_efeitos(self):
        px = self.kit.px
        dialogo = tk.Toplevel(self, bg=PAINEL)
        dialogo.title("Todos os efeitos")
        dialogo.transient(self)
        dialogo.resizable(False, False)
        quadro = tk.Frame(dialogo, bg=PAINEL, width=px(700))
        quadro.pack(padx=px(16), pady=px(16))
        self._por_cartoes(quadro, self.visiveis(), 5)
        for numero, botao in quadro.botoes.items():
            botao.configure(width=px(128))
            botao.comando = lambda n=numero: (dialogo.destroy(),
                                              self._escolher(n))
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
        if self.pagina == "identificar" and pagina != "identificar":
            self.previa_teste = None
            self.pedir("parar_teste")
            self._carregar_perfil(self.perfil)
        self.pagina, self._desenhada = pagina, None
        px = self.kit.px
        self.acoes.pack_forget()
        self.conteudo.pack_forget()
        if pagina in ("luz", "perfis"):
            self.acoes.pack(side="bottom", fill="x", pady=(px(12), 0))
        self.conteudo.pack(fill="both", expand=True)
        if pagina == "identificar":
            self._identificar(0)
        else:
            self.atualizar()

    def _limpar_pagina(self):
        px, dentro = self.kit.px, self.conteudo.dentro
        for antigo in dentro.winfo_children():
            antigo.destroy()
        cabeca = tk.Frame(dentro, bg=PAINEL)
        cabeca.pack(fill="x")
        tk.Label(cabeca, image=self.kit.icone(self.pagina, 24, VERDE),
                 bg=PAINEL).pack(side="left", padx=(0, px(10)))
        self.texto(cabeca, dict(self.PAGINAS)[self.pagina], 18,
                   forte=True).pack(side="left")
        tk.Frame(dentro, bg=LINHA, height=1).pack(fill="x",
                                                  pady=(px(12), px(12)))
        return dentro

    def _desenhar_pagina(self):
        """Recria a página quando os dados dela mudam."""
        e = self.estado
        dados = {"luz": [(x["nome"], x["conferido"], x["oculto"])
                         for x in e["efeitos"]],
                 "perfis": [list(e["perfis"]), self.perfil, e["auto"]],
                 "config": [e["auto"], e["rodizio"], e["minutos"]],
                 "sobre": []}[self.pagina]
        if self._desenhada != (self.pagina, dados):
            self._desenhada = (self.pagina, dados)
            {"luz": self._pagina_luz, "perfis": self._pagina_perfis,
             "config": self._pagina_config,
             "sobre": self._pagina_sobre}[self.pagina](self._limpar_pagina())
        if self.pagina == "luz":
            self._ajustar_luz()

    def _pagina_luz(self, quadro):
        px = self.kit.px
        self.texto(quadro, "Efeito", 14, forte=True).pack(fill="x")
        self._opcoes = self.visiveis()
        self.lista = ttk.Combobox(
            quadro, state="readonly", font=self.kit.fonte(14), height=20,
            values=[e["nome"] + ("" if e["conferido"] else " (?)")
                    for e in self._opcoes])
        self.lista.pack(fill="x", pady=(px(6), px(14)))
        self.lista.bind("<<ComboboxSelected>>", lambda _: (
            self.lista.selection_clear(),
            self.mudar(efeito=self._opcoes[self.lista.current()]["numero"])))

        self.barras = {}
        for campo, nome, maximo in (("brilho", "Brilho", 5),
                                    ("velocidade", "Velocidade", 4)):
            linha = tk.Frame(quadro, bg=PAINEL)
            linha.pack(fill="x")
            self.texto(linha, nome, 14, forte=True).pack(side="left")
            valor = self.texto(linha, "", 14, FRACO)
            valor.pack(side="right")
            barra = Deslizador(quadro, self.kit, maximo,
                               lambda v, c=campo: self.mudar(**{c: v}))
            barra.pack(fill="x", pady=(px(6), px(14)))
            self.barras[campo] = (barra, valor)

        self.texto(quadro, "Cor (só na prévia)", 14, forte=True).pack(
            fill="x")
        modos = tk.Frame(quadro, bg=PAINEL)
        modos.pack(fill="x", pady=(px(6), px(8)))
        self.modos = []
        for coluna, (nome, propria) in enumerate((("Automática", False),
                                                  ("Personalizada", True))):
            botao = Botao(modos, self.kit, nome,
                          lambda p=propria: self._cor(p, self.matiz),
                          altura=36)
            botao.grid(row=0, column=coluna, sticky="ew",
                       padx=(px(4) if coluna else 0, 0 if coluna else px(4)))
            modos.columnconfigure(coluna, weight=1, uniform="modo")
            self.modos.append(botao)
        self.barra_cor = Deslizador(quadro, self.kit, 359,
                                    lambda v: self._cor(True, v), True)
        self.barra_cor.pack(fill="x")
        amostras = tk.Frame(quadro, bg=PAINEL)
        amostras.pack(fill="x", pady=(px(8), px(10)))
        for matiz in (0, 30, 55, 130, 185, 228, 285):
            tom = "#%02x%02x%02x" % tuple(
                round(c * 255) for c in colorsys.hls_to_rgb(matiz / 360,
                                                            .55, .95))
            amostra = tk.Label(amostras, bd=0, bg=PAINEL, cursor="hand2",
                               image=self.kit.caixa(px(30), px(30), tom, tom,
                                                    PAINEL, 6))
            amostra.pack(side="left", expand=True)
            amostra.bind("<Button-1>", lambda _, m=matiz: self._cor(True, m))
        self.nota(quadro, "A cor escolhida aparece só na tela. O teclado usa "
                  "as cores dele, porque ainda não encontramos um comando de "
                  "cor para o TEC803.").pack(fill="x")

    def _cor(self, propria, matiz):
        self.cor_propria, self.matiz = propria, matiz
        self._ajustar_luz()

    def _ajustar_luz(self):
        r = self.rascunho
        for i, e in enumerate(self._opcoes):
            if e["numero"] == r["efeito"]:
                self.lista.current(i)
        for campo, texto in (("brilho", f"{r['brilho'] * 20}%"),
                             ("velocidade", VELOCIDADES[r["velocidade"]])):
            barra, valor = self.barras[campo]
            barra.colocar(r[campo])
            valor["text"] = texto
        self.barra_cor.colocar(self.matiz)
        for botao, propria in zip(self.modos, (False, True)):
            botao.ajustar(ativo=propria == self.cor_propria)

    def _pagina_perfis(self, quadro):
        px = self.kit.px
        self.nota(quadro, "Escolha um perfil, um efeito abaixo e clique em "
                  "Enviar. Ele vale quando aquele programa estiver na "
                  "frente.").pack(fill="x", pady=(0, px(10)))
        for nome in self.estado["perfis"]:
            botao = Botao(quadro, self.kit, self.nome_do_perfil(nome),
                          lambda n=nome: self._abrir_perfil(n), altura=36,
                          alinhado=True)
            botao.ativo = nome == self.perfil
            botao.pack(fill="x", pady=px(3))
        remover = Botao(quadro, self.kit, "Remover perfil",
                        lambda: self.pedir("remover", perfil=self.perfil),
                        altura=38)
        remover.habilitado = self.perfil != PADRAO
        remover.pack(fill="x", pady=(px(8), px(18)))

        self.texto(quadro, "Novo perfil", 14, forte=True).pack(fill="x")
        programas = (self.pedir("programas") or {"programas": []})[
            "programas"]
        escolha = ttk.Combobox(
            quadro, state="readonly" if programas else "disabled",
            font=self.kit.fonte(13), values=[
                f"{p['programa']} ({p['titulo'][:40]})" for p in programas])
        if programas:
            escolha.current(0)
        else:
            escolha.set("Abra o programa primeiro")
        escolha.pack(fill="x", pady=px(8))

        def adicionar():
            nome = programas[escolha.current()]["programa"]
            if self.pedir("adicionar", programa=nome) is not None:
                self.estado = self.estudio.estado()
                self._abrir_perfil(nome.lower())
                self.dizer("Perfil criado. Escolha o efeito e envie.")

        botao = Botao(quadro, self.kit, "Adicionar este programa", adicionar,
                      altura=38)
        botao.habilitado = bool(programas)
        botao.pack(fill="x")
        if not self.estado["auto"]:
            self.nota(quadro, "A troca por programa está desligada em "
                      "Configurações.", ALERTA).pack(fill="x", pady=px(10))

    def _abrir_perfil(self, nome):
        self._carregar_perfil(nome)
        self.alterado = nome != self.estado["ativo"]
        self.atualizar()

    def _pagina_config(self, quadro):
        px = self.kit.px

        def salvar(**campos):
            atual = {c: self.estado[c] for c in ("auto", "rodizio",
                                                 "minutos")}
            self.pedir("opcoes", **{**atual, **campos})

        Marcador(quadro, self.kit, "Trocar de efeito sozinho",
                 self.estado["rodizio"],
                 lambda v: salvar(rodizio=v)).pack(fill="x")
        self.nota(quadro, "Passa por todos os efeitos visíveis. Os escondidos "
                  "ficam de fora.").pack(fill="x", pady=(px(2), px(12)))
        self.texto(quadro, "Trocar a cada", 14, forte=True).pack(fill="x")
        opcoes = self.estado["opcoes_minutos"]
        minutos = ttk.Combobox(quadro, state="readonly",
                               font=self.kit.fonte(13),
                               values=[f"{m} minutos" for m in opcoes])
        minutos.current(opcoes.index(self.estado["minutos"]))
        minutos.bind("<<ComboboxSelected>>", lambda _: salvar(
            minutos=opcoes[minutos.current()]))
        minutos.pack(fill="x", pady=(px(6), px(20)))
        Marcador(quadro, self.kit, "Trocar conforme o programa",
                 self.estado["auto"],
                 lambda v: salvar(auto=v)).pack(fill="x")
        self.nota(quadro, "Usa o perfil do programa que estiver na frente."
                  ).pack(fill="x", pady=(px(2), px(20)))
        self.nota(quadro, "Pode minimizar a janela. Fechar encerra as trocas "
                  "automáticas, e o teclado fica no último efeito.").pack(
                      fill="x")

    def _pagina_sobre(self, quadro):
        px = self.kit.px
        self.texto(quadro, TITULO, 15, forte=True).pack(fill="x")
        self.texto(quadro, f"Versão {self.estado['versao']}", 13,
                   FRACO).pack(fill="x", pady=(0, px(12)))
        self.texto(quadro, "Criado por Eric Yuji Ikeda", 14).pack(
            fill="x", pady=(0, px(12)))
        self.nota(quadro, "Projeto independente, sem vínculo com a Keedi. O "
                  "nome da marca só indica o teclado compatível.").pack(
                      fill="x", pady=(0, px(12)))
        self.nota(quadro, "A prévia é uma simulação. As cores e o desenho "
                  "exato de cada efeito podem mudar no teclado.").pack(
                      fill="x")

    def _identificar(self, numero):
        """Mostra os efeitos um a um, no teclado e na tela."""
        efeitos = self.estudio.estado()["efeitos"]
        if numero >= len(efeitos):
            self.mostrar_pagina("luz")
            self.dizer("Pronto, efeitos conferidos.")
            return
        px, efeito = self.kit.px, efeitos[numero]
        self.estado = self.estudio.estado()
        self.numero_teste = numero
        self.previa_teste = efeito["previa"]
        self.rascunho = {"efeito": numero, "brilho": 5, "velocidade": 2}
        quadro = self._limpar_pagina()
        self.texto(quadro, f"Efeito {numero + 1} de {len(efeitos)}", 15,
                   forte=True).pack(fill="x")
        self.nota(quadro, "Olhe o teclado de verdade e digite algumas letras. "
                  "Depois escolha a prévia mais parecida.").pack(
                      fill="x", pady=(px(2), px(8)))
        nome = tk.StringVar(self, efeito["nome"])
        grade = tk.Frame(quadro, bg=PAINEL)
        grade.pack(fill="x")
        botoes = {}

        def escolher(previa):
            self.previa_teste = previa
            nome.set(PREVIAS[previa][0][:18])
            for codigo, botao in botoes.items():
                botao.ajustar(ativo=codigo == previa)

        for i, (codigo, dados) in enumerate(PREVIAS.items()):
            botao = Botao(grade, self.kit, dados[0],
                          lambda c=codigo: escolher(c), altura=32, tamanho=12)
            botao.ativo = codigo == efeito["previa"]
            botao.grid(row=i // 2, column=i % 2, sticky="ew", padx=px(2),
                       pady=px(2))
            botoes[codigo] = botao
        grade.columnconfigure((0, 1), weight=1, uniform="previa")

        linha = tk.Frame(quadro, bg=PAINEL)
        linha.pack(fill="x", pady=px(8))
        self.texto(linha, "Nome", 14, forte=True).pack(side="left",
                                                        padx=(0, px(10)))
        campo = tk.Entry(linha, textvariable=nome, bg=CAMPO, fg=TEXTO,
                         insertbackground=TEXTO, relief="flat",
                         font=self.kit.fonte(14), highlightthickness=1,
                         highlightbackground=LINHA, highlightcolor=VERDE)
        campo.pack(side="left", fill="x", expand=True, ipady=px(5))
        aviso = self.nota(quadro, "", ERRO)

        def salvar(oculto):
            try:
                self.estudio.executar({
                    "acao": "efeito", "numero": numero, "nome": nome.get(),
                    "previa": self.previa_teste, "oculto": oculto})
            except (ValueError, TypeError) as erro:
                aviso["text"] = str(erro)
                aviso.pack(fill="x")
                return
            self._identificar(numero + 1)

        Botao(quadro, self.kit, "Salvar e ver o próximo",
              lambda: salvar(False), "principal", altura=40,
              tamanho=14).pack(fill="x")
        Botao(quadro, self.kit, "Não acende nada, esconder",
              lambda: salvar(True), altura=36).pack(fill="x", pady=px(6))
        linha = tk.Frame(quadro, bg=PAINEL)
        linha.pack(fill="x")
        voltar = Botao(linha, self.kit, "Voltar",
                       lambda: self._identificar(numero - 1), altura=34)
        voltar.habilitado = numero > 0
        voltar.pack(side="left", fill="x", expand=True, padx=(0, px(4)))
        Botao(linha, self.kit, "Pular", lambda: self._identificar(numero + 1),
              altura=34).pack(side="left", fill="x", expand=True)
        self.pedir("testar", efeito=numero)
        self.atualizar()


# ---------------------------------------------------------------- palco

class Palco:
    """Anima o teclado em 3D dentro da janela."""

    NOMES = {"Escape": "Esc", "Print": "PrtSc", "Scroll_Lock": "ScrLk",
             "Pause": "Pause", "BackSpace": "Backspace", "Tab": "Tab",
             "Return": "Enter", "Caps_Lock": "Caps", "Shift_L": "ShiftE",
             "Shift_R": "ShiftD", "Control_L": "CtrlE", "Control_R": "CtrlD",
             "Alt_L": "Alt", "Alt_R": "AltGr", "space": "Espaço",
             "Insert": "Ins", "Home": "Home", "Prior": "PgUp",
             "Delete": "Del", "End": "End", "Next": "PgDn", "Up": "Cima",
             "Down": "Baixo", "Left": "Esquerda", "Right": "Direita",
             "Num_Lock": "Num", "ccedilla": "Ç", "Ccedilla": "Ç",
             "Win_L": "Win", "App": "Menu", "minus": "-", "equal": "=",
             "comma": ",", "period": ".", "semicolon": ";", "slash": "/",
             "backslash": "\\", "bracketleft": "[", "bracketright": "]"}

    def __init__(self, janela):
        self.janela, self.tela, self.kit = janela, janela.tela, janela.kit
        self.teclado = Teclado3D()
        self.tempo, self._antes, self._proximo = 0.0, time.monotonic(), 0.0
        self.toques, self._arraste, self._foto = [], None, None
        self._montar, self._rapido, self._escala = True, False, 1.0
        self.quadros = 0
        self._imagem = self.tela.create_image(0, 0, anchor="nw")
        self._faixa = [self.tela.create_image(0, 0, state="hidden"),
                       self.tela.create_text(
                           0, 0, state="hidden", fill=ALERTA,
                           font=self.kit.fonte(12),
                           text="Prévia na tela. Ainda não foi para o "
                                "teclado.")]
        self._sair = Botao(self.tela, self.kit, "Fechar pré-visualização",
                           lambda: janela._tela_cheia(False), largura=190,
                           altura=36)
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
        self._quadro()

    def _pedir_vista(self, rapido=False):
        self._montar, self._rapido = True, rapido

    def _apertou(self, evento):
        self.tela.focus_set()
        t = self.teclado
        self._arraste = [evento.x, evento.y, t.giro, t.queda, False]

    def _arrastou(self, evento):
        if not self._arraste:
            return
        x, y, giro, queda, moveu = self._arraste
        dx, dy = evento.x - x, evento.y - y
        if moveu or math.hypot(dx, dy) > 4:
            self._arraste[4] = True
            self.teclado.girar(giro - dx * .15, queda - dy * .2)
            self._pedir_vista(rapido=True)

    def _soltou(self, evento):
        if self._arraste and self._arraste[4]:
            self._pedir_vista()
        elif self._arraste and self._foto:
            tecla = self.teclado.tecla_em(evento.x * self._escala,
                                          evento.y * self._escala)
            if tecla:
                self.toques.append((tecla, self.tempo))
        self._arraste = None

    def _voltar(self, _evento):
        self.teclado.restaurar()
        self._arraste = None
        self._pedir_vista()

    def _aproximar(self, sentido):
        self.teclado.aproximar(1.08 if sentido > 0 else .93)
        self._pedir_vista()

    def tecla_real(self, evento):
        """Teclas digitadas com a janela aberta acendem na prévia."""
        nome = evento.keysym
        tecla = POR_CODIGO.get(self.NOMES.get(nome, nome.upper()))
        if tecla and (not self.toques or self.toques[-1][0] is not tecla
                      or self.tempo - self.toques[-1][1] > .15):
            self.toques.append((tecla, self.tempo))

    def _quadro(self):
        comeco = time.monotonic()
        passo, self._antes = min(.1, comeco - self._antes), comeco
        largura, altura = self.tela.winfo_width(), self.tela.winfo_height()
        if self.janela.state() in ("normal", "zoomed") and min(
                largura, altura) > 40:
            self._desenhar(passo, largura, altura)
        gasto = (time.monotonic() - comeco) * 1000
        self.tela.after(max(5, round(33 - gasto)), self._quadro)

    def _desenhar(self, passo, largura, altura):
        janela = self.janela
        r = janela.rascunho
        previa = (janela.previa_teste
                  or janela.estado["efeitos"][r["efeito"]]["previa"])
        self.tempo += passo * FATOR_TEMPO[r["velocidade"]]
        self.toques = [q for q in self.toques if self.tempo - q[1] < 1.6]
        if PREVIAS[previa][2] and self.tempo > self._proximo:
            self.toques.append((random.choice(TECLAS), self.tempo))
            self._proximo = self.tempo + .45
        self._escala = min(1.0, LARGURA_MAXIMA / largura)
        menor = (round(largura * self._escala), round(altura * self._escala))
        if self._montar:
            self.teclado.montar(*menor, self._rapido)
            self._montar = False
        imagem = self.teclado.quadro(
            previa, self.tempo, self.toques, r["brilho"] / 5,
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
        self._avisos(largura)
        self.quadros += 1

    def _avisos(self, largura):
        px, janela = self.kit.px, self.janela
        ver = janela.alterado and janela.pagina != "identificar"
        estado = "normal" if ver else "hidden"
        for item in self._faixa:
            self.tela.coords(item, largura / 2, px(18))
            self.tela.itemconfigure(item, state=estado)
        self.tela.itemconfigure(self._faixa[0], image=self.kit.caixa(
            px(330), px(30), "#2b230f", "#5d4a1b", COR_FUNDO, 15))
        self.tela.coords(self._item_sair, largura, 0)
        self.tela.itemconfigure(
            self._item_sair, state="normal" if janela.cheia else "hidden")

