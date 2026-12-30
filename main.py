"""
Painel de iluminação do teclado Keedi TEC803 (USB 1A2C:95FF), para Windows.

Autor: Eric Yuji Ikeda
Copyright (c) 2026 Eric Yuji Ikeda

    python3.12 -m pip install hidapi
    python3.12 app_tec803.py
    python3.12 app_tec803.py --minimizado

Cada perfil guarda efeito, brilho, velocidade e cor. Com a troca automática
ligada, o perfil muda conforme o programa em primeiro plano. Os perfis ficam
em perfis_tec803.json, na mesma pasta deste arquivo.

Com o rodízio ligado, o efeito muda sozinho a cada 5 minutos (ou mais) e vale
para todos os perfis, que continuam definindo brilho, velocidade e cor.

Use "Identificar efeitos" para dar nome a cada efeito e esconder os que não
acendem.

Comando usado (feature report 7, canal FF01):
    07 FF FF <efeito> <brilho> <cor * 16 + velocidade> 00 00
O campo de cor é experimental, ainda não confirmado no TEC803.

SEGURANÇA
  * Só o comando de iluminação (FF FF) é enviado. Outros prefixos desse canal
    podem resetar o teclado ou pedir atualização de firmware.
  * O teclado pode gravar cada troca em memória permanente. Por isso o
    programa só envia quando algo muda, no máximo uma vez por segundo.
"""

import ctypes
import json
import os
import sys
import time
import tkinter as tk
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from tkinter import messagebox

VID, PID = 0x1A2C, 0x95FF
PAGINA, USO = 0xFF01, 0x0001

# Só estes três foram conferidos no TEC803. Os outros recebem nome no painel.
EFEITOS = [f"Efeito {n}" for n in range(1, 21)]
EFEITOS[0], EFEITOS[2], EFEITOS[4] = "Fixo", "Respiração", "Colorido"
SUGESTOES = [
    "Fixo", "Respiração", "Onda", "Ciclo de cores", "Acende ao digitar",
    "Apaga ao digitar", "Ondas ao digitar", "Rotação", "Estrelas", "Chuva",
    "Fogo", "Serpente",
]
NOME_MAX = 18
BRILHO_MAX, VELOCIDADE_MAX, COR_MAX = 5, 4, 7

INTERVALO_ENVIO = 1.0   # mínimo entre dois comandos, em segundos
ESPERA_ERRO = 5.0       # antes de tentar de novo sem teclado
ESPERA_AJUSTE = 0.4     # espera você terminar de mexer nos controles
TEMPO_EM_FOCO = 2.0     # tempo em um programa antes de trocar o perfil

MINUTOS = (5, 10, 15, 30, 60)  # opções do rodízio de efeitos
PERSONALIZADO = 1       # segundo efeito, pode ficar todo escuro

PADRAO = "padrao"
ARQUIVO = Path(__file__).resolve().with_name("perfis_tec803.json")


# ---------------------------------------------------------------- dados

@dataclass(frozen=True)
class Luz:
    efeito: int = 4
    brilho: int = BRILHO_MAX
    velocidade: int = 2
    cor: int = 0

    def __post_init__(self):
        limites = {"efeito": len(EFEITOS) - 1, "brilho": BRILHO_MAX,
                   "velocidade": VELOCIDADE_MAX, "cor": COR_MAX}
        for campo, maximo in limites.items():
            valor = getattr(self, campo)
            if type(valor) is not int or not 0 <= valor <= maximo:
                raise ValueError(f"{campo} deve ser de 0 a {maximo}")

    def comando(self):
        return [0x07, 0xFF, 0xFF, self.efeito, self.brilho,
                (self.cor << 4) | self.velocidade, 0x00, 0x00]


class Config:
    def __init__(self, arquivo=ARQUIVO):
        self.arquivo = Path(arquivo)
        self.aviso = None
        self.auto = self.rodizio = True
        self.minutos = MINUTOS[0]
        self.perfis = {PADRAO: Luz()}
        self.nomes = list(EFEITOS)  # None = efeito escondido
        if self.arquivo.exists():
            self._carregar()

    def _carregar(self):
        try:
            dados = json.loads(self.arquivo.read_text(encoding="utf-8"))
            perfis = {nome.lower(): Luz(**valores)
                      for nome, valores in dados["perfis"].items()}
            auto = bool(dados["auto"])
            nomes = dados.get("nomes", EFEITOS)
            rodizio = bool(dados.get("rodizio", True))
            minutos = dados.get("minutos", MINUTOS[0])
            if minutos not in MINUTOS:
                raise ValueError("intervalo do rodízio inválido")
            if len(nomes) != len(EFEITOS) or not all(
                    n is None or (isinstance(n, str) and n) for n in nomes):
                raise ValueError("nomes de efeitos inválidos")
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            copia = self.arquivo.with_suffix(".json.bak")
            try:
                self.arquivo.replace(copia)
                self.aviso = (f"O arquivo de perfis estava inválido. "
                              f"Guardei uma cópia em {copia.name}.")
            except OSError:
                self.aviso = "Não consegui ler o arquivo de perfis."
            return
        self.auto = auto
        self.rodizio, self.minutos = rodizio, int(minutos)
        self.nomes = list(nomes)
        self.perfis = {PADRAO: Luz(), **perfis}

    def salvar(self):
        dados = {"auto": self.auto, "rodizio": self.rodizio,
                 "minutos": self.minutos, "nomes": self.nomes,
                 "perfis": {n: asdict(luz) for n, luz in self.perfis.items()}}
        temporario = self.arquivo.with_suffix(".json.tmp")
        temporario.write_text(
            json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        temporario.replace(self.arquivo)

    def nomear(self, efeito, nome):
        """Dá nome a um efeito, ou o esconde com None. Evita repetidos."""
        if nome is not None:
            base = nome = " ".join(nome.split())[:NOME_MAX]
            if not nome:
                raise ValueError("nome vazio")
            outros = {n for i, n in enumerate(self.nomes) if i != efeito}
            numero = 2
            while nome in outros:
                nome = f"{base} {numero}"
                numero += 1
        self.nomes[efeito] = nome

    def efeitos_do_rodizio(self):
        """Efeitos visíveis. O segundo só entra se você der nome a ele."""
        sem_nome = (EFEITOS[PERSONALIZADO], "Personalizado")
        return [i for i, nome in enumerate(self.nomes) if nome
                and not (i == PERSONALIZADO and nome in sem_nome)]

    def perfil_de(self, programa):
        return programa if programa in self.perfis else PADRAO


# -------------------------------------------------------------- teclado

def abrir_teclado():
    import hid
    canais = {d["path"] for d in hid.enumerate(VID, PID)
              if (d["usage_page"], d["usage"]) == (PAGINA, USO)}
    if not canais:
        raise OSError("teclado não encontrado, confira o cabo")
    if len(canais) > 1:
        raise OSError("há dois teclados iguais conectados")
    dispositivo = hid.device()
    dispositivo.open_path(canais.pop())
    return dispositivo


class Motor:
    """Envia sempre o último estado pedido, respeitando os intervalos."""

    def __init__(self, abrir=abrir_teclado, relogio=time.monotonic):
        self._abrir, self._relogio = abrir, relogio
        self._dispositivo = None
        self._proximo = 0.0
        self.desejado = self.atual = None
        self.erro = None

    def pedir(self, luz, atraso=0.0):
        if luz != self.desejado:
            self.desejado = luz
            self._proximo = max(self._proximo, self._relogio() + atraso)

    def passo(self):
        agora = self._relogio()
        if self.desejado == self.atual or agora < self._proximo:
            return
        try:
            if self._dispositivo is None:
                self._dispositivo = self._abrir()
            if self._dispositivo.send_feature_report(
                    self.desejado.comando()) < 0:
                raise OSError("o teclado não respondeu")
        except (OSError, ValueError) as erro:
            self.fechar()
            self.atual, self.erro = None, str(erro)
            self._proximo = agora + ESPERA_ERRO
            return
        self.atual, self.erro = self.desejado, None
        self._proximo = agora + INTERVALO_ENVIO

    def fechar(self):
        if self._dispositivo is not None:
            self._dispositivo.close()
            self._dispositivo = None


class Foco:
    """Só confirma um programa depois de TEMPO_EM_FOCO na frente."""

    def __init__(self, relogio=time.monotonic):
        self._relogio = relogio
        self._candidato, self._desde = None, 0.0

    def confirmar(self, programa):
        agora = self._relogio()
        if programa != self._candidato:
            self._candidato, self._desde = programa, agora
        if programa and agora - self._desde >= TEMPO_EM_FOCO:
            return programa
        return None


class Rodizio:
    """Passa para o próximo efeito da lista quando o tempo acaba."""

    def __init__(self, relogio=time.monotonic):
        self._relogio = relogio
        self.efeito, self._desde = None, 0.0

    def mostrar(self, efeito):
        self.efeito, self._desde = efeito, self._relogio()

    def falta(self, minutos):
        return max(0, self._desde + minutos * 60 - self._relogio())

    def atual(self, efeitos, minutos):
        if efeitos and (self.efeito is None or self.falta(minutos) == 0):
            anterior = -1 if self.efeito is None else self.efeito
            self.mostrar(next((e for e in efeitos if e > anterior),
                              efeitos[0]))
        return self.efeito


# -------------------------------------------------------------- Windows

class Windows:
    def __init__(self):
        from ctypes import wintypes as w
        self._w = w
        u = self._u = ctypes.WinDLL("user32", use_last_error=True)
        k = self._k = ctypes.WinDLL("kernel32", use_last_error=True)
        self._retorno = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        u.GetForegroundWindow.restype = w.HWND
        u.GetWindowThreadProcessId.argtypes = [w.HWND,
                                               ctypes.POINTER(w.DWORD)]
        u.GetWindowThreadProcessId.restype = w.DWORD
        u.EnumWindows.argtypes = [self._retorno, w.LPARAM]
        u.IsWindowVisible.argtypes = [w.HWND]
        u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
        k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        k.OpenProcess.restype = w.HANDLE
        k.QueryFullProcessImageNameW.argtypes = [
            w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
        k.CloseHandle.argtypes = [w.HANDLE]
        k.CreateMutexW.argtypes = [w.LPVOID, w.BOOL, w.LPCWSTR]
        k.CreateMutexW.restype = w.HANDLE

    def ja_aberto(self):
        self._trava = self._k.CreateMutexW(None, False, "PainelTEC803")
        return ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS

    def _programa(self, janela):
        pid = self._w.DWORD()
        self._u.GetWindowThreadProcessId(janela, ctypes.byref(pid))
        if not pid.value or pid.value == os.getpid():
            return None
        processo = self._k.OpenProcess(0x1000, False, pid.value)
        if not processo:
            return None
        try:
            texto = ctypes.create_unicode_buffer(1024)
            tamanho = self._w.DWORD(len(texto))
            if not self._k.QueryFullProcessImageNameW(
                    processo, 0, texto, ctypes.byref(tamanho)):
                return None
            return texto.value.rsplit("\\", 1)[-1].lower()
        finally:
            self._k.CloseHandle(processo)

    def em_foco(self):
        janela = self._u.GetForegroundWindow()
        return self._programa(janela) if janela else None

    def abertos(self):
        achados = {}

        def visitar(janela, _):
            if self._u.IsWindowVisible(janela):
                titulo = ctypes.create_unicode_buffer(256)
                self._u.GetWindowTextW(janela, titulo, 256)
                programa = self._programa(janela) if titulo.value else None
                if programa:
                    achados.setdefault(programa, titulo.value)
            return True

        self._u.EnumWindows(self._retorno(visitar), 0)
        return achados


# --------------------------------------------------------------- janela

FUNDO, PAINEL, BOTAO = "#111412", "#1a1f1c", "#262d29"
TEXTO, FRACO, DESTAQUE = "#e8eeea", "#93a099", "#3ddc84"
FONTE = ("Segoe UI", 10)


class Janela(tk.Tk):
    def __init__(self, config, motor, sistema):
        super().__init__()
        self.config_app, self.motor, self.sistema = config, motor, sistema
        self.foco, self.rodizio = Foco(), Rodizio()
        self.selecionado = self.ativo = PADRAO
        self._preenchendo = self._identificando = False
        self._mensagem = config.aviso

        self.title("Painel TEC803")
        self.configure(bg=FUNDO, padx=16, pady=14)
        self.resizable(False, False)
        self.option_add("*Font", FONTE)
        self._montar()
        self.rodizio.mostrar(config.perfis[PADRAO].efeito)
        self._listar()
        self._mostrar()
        self.protocol("WM_DELETE_WINDOW", self._sair)
        self._aplicar()
        self._ciclo()

    # montagem

    def _rotulo(self, pai, texto, **extras):
        opcoes = {"bg": pai["bg"], "fg": FRACO, "anchor": "w", **extras}
        return tk.Label(pai, text=texto, **opcoes)

    def _botao(self, pai, texto, comando, **extras):
        return tk.Button(pai, text=texto, command=comando, bg=BOTAO, fg=TEXTO,
                         activebackground=DESTAQUE, activeforeground=FUNDO,
                         relief="flat", bd=0, padx=10, pady=7,
                         highlightthickness=0, **extras)

    def _escala(self, pai, linha, texto, maximo):
        self._rotulo(pai, texto).grid(row=linha, column=0, sticky="w",
                                      padx=(0, 12), pady=4)
        valor = tk.IntVar(self)
        escala = tk.Scale(pai, from_=0, to=maximo, orient="horizontal",
                          variable=valor, command=lambda _: self._mudou(),
                          bg=DESTAQUE, activebackground=TEXTO, bd=0,
                          troughcolor=BOTAO, highlightthickness=0,
                          sliderrelief="flat", showvalue=False)
        escala.grid(row=linha, column=1, sticky="ew", pady=6)
        self._rotulo(pai, "", textvariable=valor, fg=TEXTO, width=3,
                     anchor="e").grid(row=linha, column=2, sticky="e")
        return escala

    def _montar(self):
        esquerda = tk.Frame(self, bg=PAINEL, padx=12, pady=12)
        esquerda.grid(row=0, column=0, sticky="ns", padx=(0, 12))
        direita = tk.Frame(self, bg=PAINEL, padx=12, pady=12)
        direita.grid(row=0, column=1, sticky="nsew")

        self._rotulo(esquerda, "Perfis").pack(fill="x")
        self.lista = tk.Listbox(
            esquerda, width=24, height=14, bg=BOTAO, fg=TEXTO, bd=0,
            selectbackground=DESTAQUE, selectforeground=FUNDO,
            highlightthickness=0, activestyle="none", exportselection=False)
        self.lista.pack(fill="both", expand=True, pady=(6, 8))
        self.lista.bind("<<ListboxSelect>>", self._escolheu_perfil)
        self._botao(esquerda, "Identificar efeitos",
                    self._identificar).pack(fill="x", pady=(0, 6))
        self._botao(esquerda, "Adicionar programa",
                    self._adicionar).pack(fill="x", pady=(0, 6))
        self.remover = self._botao(esquerda, "Remover perfil", self._remover)
        self.remover.pack(fill="x")

        self._rotulo(direita, "Efeito").grid(row=0, column=0, columnspan=3,
                                             sticky="w")
        self.grade = tk.Frame(direita, bg=PAINEL)
        self.grade.grid(row=1, column=0, columnspan=3, pady=(6, 12))
        self._montar_grade()

        direita.columnconfigure(1, weight=1)
        self.brilho = self._escala(direita, 2, "Brilho", BRILHO_MAX)
        self.velocidade = self._escala(direita, 3, "Velocidade",
                                       VELOCIDADE_MAX)
        self.cor = self._escala(direita, 4, "Cor (experimental)", COR_MAX)

        self.auto = tk.BooleanVar(value=self.config_app.auto)
        tk.Checkbutton(
            direita, text="Trocar de perfil conforme o programa aberto",
            variable=self.auto, command=self._mudou_auto, bg=PAINEL, fg=TEXTO,
            selectcolor=BOTAO, activebackground=PAINEL, activeforeground=TEXTO,
            highlightthickness=0,
        ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(12, 0))

        linha = tk.Frame(direita, bg=PAINEL)
        linha.grid(row=6, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.trocar = tk.BooleanVar(value=self.config_app.rodizio)
        self.minutos = tk.StringVar(value=str(self.config_app.minutos))
        tk.Checkbutton(
            linha, text="Trocar de efeito sozinho a cada",
            variable=self.trocar, command=self._mudou_rodizio, bg=PAINEL,
            fg=TEXTO, selectcolor=BOTAO, activebackground=PAINEL,
            activeforeground=TEXTO, highlightthickness=0).pack(side="left")
        opcoes = tk.OptionMenu(linha, self.minutos, *map(str, MINUTOS),
                               command=lambda _: self._mudou_rodizio())
        opcoes.configure(bg=BOTAO, fg=TEXTO, activebackground=DESTAQUE,
                         activeforeground=FUNDO, relief="flat", bd=0,
                         highlightthickness=0)
        opcoes["menu"].configure(bg=BOTAO, fg=TEXTO,
                                 activebackground=DESTAQUE,
                                 activeforeground=FUNDO)
        opcoes.pack(side="left", padx=6)
        self._rotulo(linha, "minutos", fg=TEXTO).pack(side="left")

        self.situacao = self._rotulo(self, "")
        self.situacao.grid(row=1, column=0, columnspan=2, sticky="ew",
                           pady=(12, 0))

    def _montar_grade(self):
        for antigo in self.grade.winfo_children():
            antigo.destroy()
        self.botoes = {}
        visiveis = [(i, n) for i, n in enumerate(self.config_app.nomes) if n]
        for lugar, (numero, nome) in enumerate(visiveis):
            botao = self._botao(self.grade, nome,
                                lambda n=numero: self._mudou(efeito=n),
                                width=17)
            botao.grid(row=lugar // 4, column=lugar % 4, padx=3, pady=3)
            self.botoes[numero] = botao

    # perfis

    def _nomes(self):
        return [PADRAO] + sorted(n for n in self.config_app.perfis
                                 if n != PADRAO)

    @staticmethod
    def _titulo(nome):
        return "Padrão (todo o resto)" if nome == PADRAO else nome

    def _listar(self):
        self.lista.delete(0, "end")
        for nome in self._nomes():
            self.lista.insert("end", self._titulo(nome))
        posicao = self._nomes().index(self.selecionado)
        self.lista.selection_set(posicao)
        self.lista.see(posicao)

    def _mostrar(self):
        luz = self.config_app.perfis[self.selecionado]
        self._preenchendo = True
        self.brilho.set(luz.brilho)
        self.velocidade.set(luz.velocidade)
        self.cor.set(luz.cor)
        self.update_idletasks()  # os avisos das escalas chegam aqui
        self._preenchendo = False
        self._pintar(self.rodizio.efeito if self.config_app.rodizio
                     else luz.efeito)
        self.remover["state"] = ("disabled" if self.selecionado == PADRAO
                                 else "normal")

    def _aplicar(self, atraso=0.0):
        """Pede ao teclado o perfil ativo, com o efeito do rodízio."""
        luz = self.config_app.perfis[self.ativo]
        if self.config_app.rodizio:
            efeito = self.rodizio.atual(self.config_app.efeitos_do_rodizio(),
                                        self.config_app.minutos)
            if efeito is None:  # todos escondidos
                self.rodizio.mostrar(luz.efeito)
            else:
                luz = replace(luz, efeito=efeito)
            if luz.efeito != self._pintado:
                self._pintar(luz.efeito)
        self.motor.pedir(luz, atraso)

    def _pintar(self, efeito):
        self._pintado = efeito
        for numero, botao in self.botoes.items():
            escolhido = numero == efeito
            botao.configure(bg=DESTAQUE if escolhido else BOTAO,
                            fg=FUNDO if escolhido else TEXTO)

    def _escolheu_perfil(self, _evento):
        escolha = self.lista.curselection()
        if escolha:
            self._selecionar(self._nomes()[escolha[0]])

    def _selecionar(self, nome):
        self.selecionado = self.ativo = nome
        self._mostrar()
        self._aplicar(ESPERA_AJUSTE)

    def _mudou(self, efeito=None):
        if self._preenchendo:
            return
        antiga = self.config_app.perfis[self.selecionado]
        luz = Luz(antiga.efeito if efeito is None else efeito,
                  int(self.brilho.get()), int(self.velocidade.get()),
                  int(self.cor.get()))
        if efeito is None and luz == antiga:
            return  # aviso atrasado da escala, nada mudou
        if luz != antiga:
            self.config_app.perfis[self.selecionado] = luz
            self._salvar()
        if efeito is not None:
            self.rodizio.mostrar(efeito)  # recomeça a contagem
            self._pintar(efeito)
        self.ativo = self.selecionado
        self._aplicar(ESPERA_AJUSTE)

    def _mudou_auto(self):
        self.config_app.auto = self.auto.get()
        self._salvar()

    def _mudou_rodizio(self):
        self.config_app.rodizio = self.trocar.get()
        self.config_app.minutos = int(self.minutos.get())
        self.rodizio.mostrar(self._pintado)
        self._salvar()
        self._mostrar()
        self._aplicar(ESPERA_AJUSTE)

    def _salvar(self):
        try:
            self.config_app.salvar()
            self._mensagem = None
        except OSError as erro:
            self._mensagem = f"Não consegui salvar os perfis: {erro}"

    def _remover(self):
        if self.selecionado == PADRAO:
            return
        del self.config_app.perfis[self.selecionado]
        self._salvar()
        self._selecionar(PADRAO)
        self._listar()

    def _adicionar(self):
        abertos = {p: t for p, t in sorted(self.sistema.abertos().items())
                   if p not in self.config_app.perfis}
        if not abertos:
            messagebox.showinfo("Adicionar programa",
                                "Abra o programa ou jogo primeiro e tente "
                                "de novo.", parent=self)
            return
        dialogo = tk.Toplevel(self, bg=PAINEL, padx=14, pady=14)
        dialogo.title("Adicionar programa")
        dialogo.transient(self)
        self._rotulo(dialogo, "Escolha um programa aberto").pack(fill="x")
        lista = tk.Listbox(dialogo, width=60, height=12, bg=BOTAO, fg=TEXTO,
                           bd=0, selectbackground=DESTAQUE,
                           selectforeground=FUNDO, highlightthickness=0)
        for programa, titulo in abertos.items():
            lista.insert("end", f"{programa}  |  {titulo[:60]}")
        lista.pack(pady=8)

        def confirmar(_evento=None):
            escolha = lista.curselection()
            if not escolha:
                return
            nome = list(abertos)[escolha[0]]
            self.config_app.perfis[nome] = self.config_app.perfis[PADRAO]
            self._salvar()
            dialogo.destroy()
            self._selecionar(nome)
            self._listar()

        lista.bind("<Double-Button-1>", confirmar)
        self._botao(dialogo, "Adicionar", confirmar).pack(anchor="e")
        dialogo.grab_set()

    def _identificar(self):
        """Mostra os efeitos um a um para dar nome ou esconder."""
        dialogo = tk.Toplevel(self, bg=PAINEL, padx=18, pady=16)
        dialogo.title("Identificar efeitos")
        dialogo.transient(self)
        dialogo.resizable(False, False)
        self._identificando = True
        atual = tk.IntVar(dialogo, value=0)
        titulo = self._rotulo(dialogo, "", fg=TEXTO,
                              font=("Segoe UI", 13, "bold"))
        titulo.pack(fill="x")
        self._rotulo(dialogo, "Olhe o teclado por alguns segundos e digite "
                     "algumas letras aqui.\nAlguns efeitos só acendem quando "
                     "você aperta teclas.", justify="left").pack(
                         fill="x", pady=(4, 6))
        campo = {"bg": BOTAO, "fg": TEXTO, "insertbackground": TEXTO,
                 "relief": "flat", "highlightthickness": 0}
        teste = tk.Entry(dialogo, **campo)
        teste.pack(fill="x", ipady=6)
        self._rotulo(dialogo, "O que apareceu?").pack(fill="x", pady=(14, 4))
        opcoes = tk.Frame(dialogo, bg=PAINEL)
        opcoes.pack()
        outro = tk.Frame(dialogo, bg=PAINEL)
        outro.pack(fill="x", pady=(10, 0))
        nome_livre = tk.Entry(outro, **campo)

        def mostrar():
            numero = atual.get()
            titulo.configure(text=f"Efeito {numero + 1} de {len(EFEITOS)}")
            teste.delete(0, "end")
            nome_livre.delete(0, "end")
            teste.focus_set()
            self.motor.pedir(Luz(efeito=numero))

        def avancar(passo):
            numero = atual.get() + passo
            if numero >= len(EFEITOS):
                fechar()
            elif numero >= 0:
                atual.set(numero)
                mostrar()

        def responder(nome):
            self.config_app.nomear(atual.get(), nome)
            self._salvar()
            avancar(1)

        def responder_livre(_evento=None):
            if nome_livre.get().strip():
                responder(nome_livre.get())

        def fechar():
            self._identificando = False
            dialogo.destroy()
            if self.config_app.nomes[self.rodizio.efeito] is None:
                self.rodizio.efeito = None  # foi escondido, passa adiante
            self._montar_grade()
            self._selecionar(self.selecionado)

        for lugar, nome in enumerate(SUGESTOES):
            self._botao(opcoes, nome, lambda n=nome: responder(n),
                        width=17).grid(row=lugar // 3, column=lugar % 3,
                                       padx=3, pady=3)
        self._rotulo(outro, "Outro nome").pack(side="left", padx=(3, 8))
        nome_livre.pack(side="left", fill="x", expand=True, ipady=6)
        nome_livre.bind("<Return>", responder_livre)
        self._botao(outro, "Usar", responder_livre).pack(side="left",
                                                         padx=(8, 3))
        rodape = tk.Frame(dialogo, bg=PAINEL)
        rodape.pack(fill="x", pady=(14, 0))
        self._botao(rodape, "Não apareceu nada (esconder)",
                    lambda: responder(None)).pack(side="left", padx=3)
        self._botao(rodape, "Pular",
                    lambda: avancar(1)).pack(side="right", padx=3)
        self._botao(rodape, "Voltar",
                    lambda: avancar(-1)).pack(side="right", padx=3)
        dialogo.protocol("WM_DELETE_WINDOW", fechar)
        dialogo.grab_set()
        mostrar()

    # funcionamento

    def _ciclo(self):
        programa = self.foco.confirmar(self.sistema.em_foco())
        if not self._identificando:
            if self.config_app.auto and programa:
                self.ativo = self.config_app.perfil_de(programa)
            self._aplicar()
        self.motor.passo()
        if self.motor.erro:
            texto, cor = f"Erro: {self.motor.erro}", "#ff8a7a"
        elif self._mensagem:
            texto, cor = self._mensagem, "#ffd27a"
        elif self._identificando:
            texto, cor = "Identificando efeitos", FRACO
        else:
            texto, cor = f"Perfil ativo: {self._titulo(self.ativo)}", FRACO
            if self.config_app.rodizio:
                minutos, segundos = divmod(
                    int(self.rodizio.falta(self.config_app.minutos)), 60)
                texto += f"   |   Próximo efeito em {minutos}:{segundos:02}"
        self.situacao.configure(text=texto, fg=cor)
        self.after(250, self._ciclo)

    def _sair(self):
        self.motor.fechar()
        self.destroy()


def main():
    if sys.platform != "win32":
        sys.exit("Este painel funciona só no Windows.")
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    sistema = Windows()
    problema = None
    if sistema.ja_aberto():
        problema = "O painel já está aberto. Procure na barra de tarefas."
    else:
        try:
            import hid  # noqa: F401
        except ImportError:
            problema = ("Falta a biblioteca. No terminal, rode:\n\n"
                        "python3.12 -m pip install hidapi")
    if problema:
        raiz = tk.Tk()
        raiz.withdraw()
        messagebox.showwarning("Painel TEC803", problema)
        raiz.destroy()
        return
    janela = Janela(Config(), Motor(), sistema)
    if "--minimizado" in sys.argv[1:]:
        janela.iconify()
    janela.mainloop()


if __name__ == "__main__":
    main()