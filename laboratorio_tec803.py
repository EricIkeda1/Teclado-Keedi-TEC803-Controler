"""
Laboratório de luzes do teclado Keedi TEC803 (USB 1A2C:95FF), para Windows.

Autor: Eric Yuji Ikeda
Copyright (c) 2026 Eric Yuji Ikeda

    python3.12 laboratorio_tec803.py

Mostra comandos de luz um a um e anota o que acontece no teclado, para
descobrir se dá para criar modos próprios. O resultado fica em
resultado_laboratorio.json, na mesma pasta. Feche o painel antes de abrir.

Só três comandos de iluminação podem ser enviados:
    07 FF FF <efeito> <brilho> <cor * 16 + velocidade> 00 <direção>
    07 12 34 56 78 <tecla> <0 ou 1> 00     (experimental)
    07 23 45 67 89 <estilo> <nível> 00     (experimental)
"""

import ctypes
import json
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

VID, PID = 0x1A2C, 0x95FF
ARQUIVO = Path(__file__).resolve().with_name("resultado_laboratorio.json")

PAUSA_MODO = 1000   # ms depois de trocar de modo
PAUSA_TECLA = 50    # ms entre comandos de tecla
QUADRO = 40         # ms entre quadros de animação
DURACAO = 15        # segundos de cada animação

RESPOSTAS = ["Parada ou igual", "Mudou de cor", "Só algumas teclas acenderam",
             "Piscou ou pulsou", "Começou a se mexer", "Apagou tudo"]


# ------------------------------------------------------------- comandos

def conferir(valor, maximo):
    if type(valor) is not int or not 0 <= valor <= maximo:
        raise ValueError(f"valor {valor!r} fora de 0 a {maximo}")
    return valor


def modo(efeito, brilho=5, velocidade=2, cor=0, direcao=0):
    return [0x07, 0xFF, 0xFF, conferir(efeito, 19), conferir(brilho, 5),
            conferir(cor, 7) << 4 | conferir(velocidade, 4),
            0x00, conferir(direcao, 1)]


def tecla(posicao, acesa):
    return [0x07, 0x12, 0x34, 0x56, 0x78, conferir(posicao, 0xFE),
            conferir(acesa, 1), 0x00]


def nivel(estilo, valor):
    return [0x07, 0x23, 0x45, 0x67, 0x89, conferir(estilo, 3),
            conferir(valor, 255), 0x00]


# --------------------------------------------------------------- etapas
# Cada etapa gera pares (comando, pausa em ms).

def mostrar(**opcoes):
    def etapa():
        yield modo(**opcoes), PAUSA_MODO
    return etapa


def desenhar(posicoes):
    def etapa():
        yield modo(1), PAUSA_MODO
        yield tecla(0, 0), PAUSA_TECLA
        for posicao in posicoes:
            yield tecla(posicao, 1), PAUSA_TECLA
        yield tecla(0xFE, 0), PAUSA_MODO
    return etapa


def pulsar(efeito, estilo):
    """Alterna apagado e aceso a cada 12 quadros, cerca de meio segundo."""
    def etapa():
        yield modo(efeito), PAUSA_MODO
        for quadro in range(DURACAO * 1000 // QUADRO):
            yield nivel(estilo, 255 if quadro // 12 % 2 else 0), QUADRO
    return etapa


ETAPAS = [("Ponto de partida: como está a luz agora?", mostrar(efeito=0))]
ETAPAS += [(f"Cor {n}: mudou em relação ao ponto de partida?",
            mostrar(efeito=0, cor=n)) for n in range(1, 8)]
ETAPAS += [
    ("Direção normal: repare para que lado a luz anda", mostrar(efeito=4)),
    ("Direção invertida: a luz anda para o outro lado?",
     mostrar(efeito=4, direcao=1)),
    ("Efeito 2 sozinho: o que aparece?", mostrar(efeito=1)),
    ("Teclas 1 a 20: algumas teclas acenderam?", desenhar(range(1, 21))),
    ("Letras: as letras acenderam?", desenhar(range(0x04, 0x1E))),
    ("Animação A: a luz pisca a cada meio segundo?", pulsar(0, 1)),
    ("Animação B: a luz pisca a cada meio segundo?", pulsar(0, 2)),
    ("Animação C: a luz pisca a cada meio segundo?", pulsar(1, 1)),
    ("Animação D: a luz pisca a cada meio segundo?", pulsar(1, 2)),
]


def abrir_teclado():
    import hid
    canais = {d["path"] for d in hid.enumerate(VID, PID)
              if (d["usage_page"], d["usage"]) == (0xFF01, 0x0001)}
    if len(canais) != 1:
        raise OSError(f"esperava 1 teclado TEC803, encontrei {len(canais)}")
    dispositivo = hid.device()
    dispositivo.open_path(canais.pop())
    return dispositivo


# --------------------------------------------------------------- janela

FUNDO, BOTAO = "#1a1f1c", "#262d29"
TEXTO, FRACO, DESTAQUE = "#e8eeea", "#93a099", "#3ddc84"


class Laboratorio(tk.Tk):
    def __init__(self, dispositivo, arquivo=ARQUIVO):
        super().__init__()
        self.dispositivo, self.arquivo = dispositivo, Path(arquivo)
        self.numero, self.resultado = 0, []
        self._comandos = self._agenda = None
        self.title("Laboratório TEC803")
        self.configure(bg=FUNDO, padx=20, pady=18)
        self.resizable(False, False)
        self.option_add("*Font", ("Segoe UI", 10))
        self._montar()
        self.protocol("WM_DELETE_WINDOW", self._sair)
        self._iniciar()

    def _rotulo(self, texto="", **extras):
        return tk.Label(self, text=texto, bg=FUNDO, anchor="w",
                        justify="left", **{"fg": FRACO, **extras})

    def _botao(self, pai, texto, comando):
        return tk.Button(pai, text=texto, command=comando, bg=BOTAO, fg=TEXTO,
                         activebackground=DESTAQUE, activeforeground=FUNDO,
                         disabledforeground="#5d6862", relief="flat", bd=0,
                         padx=12, pady=8, highlightthickness=0)

    def _montar(self):
        self.contador = self._rotulo()
        self.contador.pack(fill="x")
        self.titulo = self._rotulo(fg=TEXTO, font=("Segoe UI", 13, "bold"),
                                   width=48)
        self.titulo.pack(fill="x", pady=(2, 2))
        self.situacao = self._rotulo()
        self.situacao.pack(fill="x", pady=(0, 12))
        grade = tk.Frame(self, bg=FUNDO)
        grade.pack(fill="x")
        self.botoes = []
        for lugar, texto in enumerate(RESPOSTAS):
            botao = self._botao(grade, texto, lambda t=texto: self._anotar(t))
            botao.grid(row=lugar // 2, column=lugar % 2, sticky="ew",
                       padx=3, pady=3)
            self.botoes.append(botao)
        grade.columnconfigure((0, 1), weight=1, uniform="respostas")
        self._rotulo("Detalhe, se quiser (ex.: ficou tudo azul). "
                     "Escreva antes de clicar na resposta.").pack(
                         fill="x", pady=(12, 4))
        self.detalhe = tk.Entry(self, bg=BOTAO, fg=TEXTO, relief="flat",
                                insertbackground=TEXTO, highlightthickness=0)
        self.detalhe.pack(fill="x", ipady=6)
        rodape = tk.Frame(self, bg=FUNDO)
        rodape.pack(fill="x", pady=(12, 0))
        self.repetir = self._botao(rodape, "Mostrar de novo", self._iniciar)
        self.repetir.pack(side="right")

    def _parar(self):
        if self._agenda is not None:
            self.after_cancel(self._agenda)
            self._agenda = None

    def _iniciar(self):
        self._parar()
        texto, etapa = ETAPAS[self.numero]
        self.contador.configure(text=f"Teste {self.numero + 1} de "
                                     f"{len(ETAPAS)}")
        self.titulo.configure(text=texto)
        self.situacao.configure(text="Enviando... olhe o teclado", fg=FRACO)
        for botao in self.botoes:
            botao["state"] = "disabled"
        self.repetir["state"] = "disabled"
        self._comandos, self._comeco = etapa(), time.monotonic()
        self._erro = None
        self._enviar()

    def _enviar(self):
        self._agenda = None
        try:
            comando, pausa = next(self._comandos)
            if self.dispositivo.send_feature_report(comando) < 0:
                raise OSError("o teclado recusou o comando "
                              + bytes(comando).hex(" "))
        except StopIteration:
            self._liberar()
            self.situacao.configure(text="Pronto. O que você viu?", fg=TEXTO)
            return
        except (OSError, ValueError) as erro:
            self._erro = str(erro)
            self._liberar()
            self.situacao.configure(text=f"Erro: {erro}", fg="#ff8a7a")
            return
        if time.monotonic() - self._comeco > 4:
            self._liberar()  # nas animações dá para responder antes do fim
        self._agenda = self.after(pausa, self._enviar)

    def _liberar(self):
        for botao in (*self.botoes, self.repetir):
            botao["state"] = "normal"

    def _anotar(self, resposta):
        self._parar()
        self.resultado.append({
            "teste": ETAPAS[self.numero][0], "resposta": resposta,
            "detalhe": self.detalhe.get().strip(), "erro": self._erro})
        self.detalhe.delete(0, "end")
        try:
            self.arquivo.write_text(
                json.dumps(self.resultado, ensure_ascii=False, indent=2),
                encoding="utf-8")
        except OSError as erro:
            messagebox.showerror("Laboratório TEC803",
                                 f"Não consegui salvar: {erro}", parent=self)
        self.numero += 1
        if self.numero < len(ETAPAS):
            self._iniciar()
            return
        messagebox.showinfo("Laboratório TEC803",
                            f"Terminou. O resultado está em "
                            f"{self.arquivo.name}.", parent=self)
        self._sair()

    def _sair(self):
        self._parar()
        try:
            self.dispositivo.send_feature_report(modo(4))
        except (OSError, ValueError):
            pass
        self.dispositivo.close()
        self.destroy()


def painel_aberto():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                    ctypes.c_wchar_p]
    kernel.CreateMutexW(None, False, "PainelTEC803")
    return ctypes.get_last_error() == 183  # já existe


def main():
    if sys.platform != "win32":
        sys.exit("Este laboratório funciona só no Windows.")
    try:
        if painel_aberto():
            raise OSError("feche o painel de iluminação e tente de novo")
        dispositivo = abrir_teclado()
    except ImportError:
        problema = "Rode no terminal: python3.12 -m pip install hidapi"
    except OSError as erro:
        problema = f"Não deu para começar: {erro}."
    else:
        Laboratorio(dispositivo).mainloop()
        return
    raiz = tk.Tk()
    raiz.withdraw()
    messagebox.showwarning("Laboratório TEC803", problema)
    raiz.destroy()


if __name__ == "__main__":
    main()
