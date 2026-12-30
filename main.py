"""
TEC803 RGB Studio: painel de iluminação do teclado Keedi TEC803, para Windows.

Autor: Eric Yuji Ikeda
Copyright (c) 2026 Eric Yuji Ikeda

    python3.12 -m pip install hidapi pillow
    python3.12 main.py
    python3.12 main.py --minimizado

main.py       conversa com o teclado (USB 1A2C:95FF) e guarda os perfis
interface.py  janela do programa, em tkinter
teclado3d.py  teclado em 3D e prévia dos efeitos

Os perfis ficam em perfis_tec803.json, na mesma pasta. Fechar a janela encerra
as trocas automáticas.

Comando usado (feature report 7, canal FF01):
    07 FF FF <efeito> <brilho> <velocidade> 00 00

SEGURANÇA
  * Só o comando de iluminação (FF FF) é enviado. Outros prefixos desse canal
    podem resetar o teclado ou pedir atualização de firmware.
  * O teclado pode gravar cada troca em memória permanente. Por isso o
    programa só envia quando algo muda, no máximo uma vez por segundo.
"""

import ctypes
import json
import os
import re
import sys
import threading
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

TITULO = "TEC803 RGB Studio"
VERSAO = "2.1.0"

VID, PID = 0x1A2C, 0x95FF
PAGINA, USO = 0xFF01, 0x0001

# (nome, prévia na tela, já conferido num TEC803 real)
# Os não conferidos são palpites. "Identificar efeitos" acerta cada um.
EFEITOS = (
    ("Estático", "fixo", True), ("Desenho gravado", "desenho", False),
    ("Respiração", "respiracao", True), ("Rotação", "rotacao", False),
    ("Onda (Rainbow)", "onda", True), ("Diagonal", "diagonal", False),
    ("Brilho", "estrelas", False), ("Chuva", "chuva", False),
    ("Reativo", "reativo", False), ("Reativo 2", "reativo", False),
    ("Meteoro", "meteoro", False), ("Ripple", "ripple", False),
    ("Ripple 2", "ripple", False), ("Fogo", "fogo", False),
    ("Rotação 2", "rotacao", False), ("Serpente", "serpente", False),
    ("Estrelas", "estrelas", False), ("Onda 2", "onda", False),
    ("Diagonal 2", "diagonal", False), ("Senoide", "senoide", False),
)
PREVIAS = ("fixo", "respiracao", "onda", "ciclo", "rotacao", "diagonal",
           "senoide", "estrelas", "chuva", "meteoro", "fogo", "serpente",
           "reativo", "apaga", "ripple", "desenho")
DESENHO = 1             # segundo efeito, pode ficar todo escuro
NOME_MAX = 18
BRILHO_MAX, VELOCIDADE_MAX = 5, 4

INTERVALO_ENVIO = 1.0   # mínimo entre dois comandos, em segundos
ESPERA_ERRO = 5.0       # antes de tentar de novo sem teclado
TEMPO_EM_FOCO = 2.0     # tempo em um programa antes de trocar o perfil
CONFERIR_CABO = 5.0     # de quanto em quanto tempo ver se está conectado

MINUTOS = (5, 10, 15, 30, 60)  # opções do rodízio de efeitos

PADRAO = "padrao"
ARQUIVO = Path(__file__).resolve().with_name("perfis_tec803.json")


# ---------------------------------------------------------------- dados

@dataclass(frozen=True)
class Luz:
    efeito: int = 4
    brilho: int = BRILHO_MAX
    velocidade: int = 2

    def __post_init__(self):
        limites = {"efeito": len(EFEITOS) - 1, "brilho": BRILHO_MAX,
                   "velocidade": VELOCIDADE_MAX}
        for campo, maximo in limites.items():
            valor = getattr(self, campo)
            if type(valor) is not int or not 0 <= valor <= maximo:
                raise ValueError(f"{campo} deve ser de 0 a {maximo}")

    def comando(self):
        return [0x07, 0xFF, 0xFF, self.efeito, self.brilho,
                self.velocidade, 0x00, 0x00]


@dataclass(frozen=True)
class Efeito:
    nome: str
    previa: str
    conferido: bool = False
    oculto: bool = False

    def __post_init__(self):
        if not isinstance(self.nome, str) or not (
                0 < len(self.nome.strip()) <= NOME_MAX):
            raise ValueError(f"o nome deve ter de 1 a {NOME_MAX} letras")
        if self.previa not in PREVIAS:
            raise ValueError("prévia desconhecida")
        if type(self.conferido) is not bool or type(self.oculto) is not bool:
            raise ValueError("efeito inválido")


class Config:
    def __init__(self, arquivo=ARQUIVO):
        self.arquivo = Path(arquivo)
        self.aviso = None
        self.auto = self.rodizio = True
        self.minutos = MINUTOS[0]
        self.perfis = {PADRAO: Luz()}
        self.efeitos = [Efeito(*dados) for dados in EFEITOS]
        if self.arquivo.exists():
            self._carregar()

    def _carregar(self):
        try:
            dados = json.loads(self.arquivo.read_text(encoding="utf-8"))
            perfis = {}
            for nome, valores in dados["perfis"].items():
                valores.pop("cor", None)  # campo de versões antigas
                perfis[nome.lower()] = Luz(**valores)
            auto = bool(dados["auto"])
            rodizio = bool(dados.get("rodizio", True))
            minutos = dados.get("minutos", MINUTOS[0])
            if minutos not in MINUTOS:
                raise ValueError("intervalo do rodízio inválido")
            efeitos = self.efeitos
            if "efeitos" in dados:
                efeitos = [Efeito(**e) for e in dados["efeitos"]]
                if len(efeitos) != len(EFEITOS):
                    raise ValueError("lista de efeitos inválida")
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            copia = self.arquivo.with_suffix(".json.bak")
            try:
                self.arquivo.replace(copia)
                self.aviso = (f"O arquivo de perfis estava inválido. "
                              f"Guardei uma cópia em {copia.name}.")
            except OSError:
                self.aviso = "Não consegui ler o arquivo de perfis."
            return
        self.auto, self.rodizio, self.minutos = auto, rodizio, int(minutos)
        self.efeitos = efeitos
        self.perfis = {PADRAO: Luz(), **perfis}

    def salvar(self):
        dados = {"auto": self.auto, "rodizio": self.rodizio,
                 "minutos": self.minutos,
                 "perfis": {n: asdict(luz) for n, luz in self.perfis.items()},
                 "efeitos": [asdict(e) for e in self.efeitos]}
        temporario = self.arquivo.with_suffix(".json.tmp")
        temporario.write_text(
            json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        temporario.replace(self.arquivo)

    def efeitos_do_rodizio(self):
        """Efeitos visíveis. O desenho gravado só entra depois de conferido."""
        return [i for i, e in enumerate(self.efeitos)
                if not e.oculto and (i != DESENHO or e.conferido)]

    def perfil_de(self, programa):
        return programa if programa in self.perfis else PADRAO


# -------------------------------------------------------------- teclado

def canais_do_teclado():
    import hid
    return {d["path"] for d in hid.enumerate(VID, PID)
            if (d["usage_page"], d["usage"]) == (PAGINA, USO)}


def abrir_teclado():
    import hid
    canais = canais_do_teclado()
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

    def pedir(self, luz):
        self.desejado = luz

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

    def desconectar(self):
        """Esquece o estado enviado, para reenviar quando o cabo voltar."""
        self.fechar()
        self.atual = None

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

    def _titulo(self, janela):
        texto = ctypes.create_unicode_buffer(256)
        self._u.GetWindowTextW(janela, texto, 256)
        return texto.value

    def _programa(self, janela):
        """Nome do executável da janela, ou None se for o próprio painel."""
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
                titulo = self._titulo(janela)
                programa = self._programa(janela) if titulo else None
                if programa:
                    achados.setdefault(programa, titulo)
            return True

        self._u.EnumWindows(self._retorno(visitar), 0)
        return achados


# -------------------------------------------------------------- estúdio

class Estudio:
    """Junta perfis, rodízio e teclado. A janela só fala com esta classe."""

    def __init__(self, config, motor, sistema, presente=canais_do_teclado):
        self.config, self.motor, self.sistema = config, motor, sistema
        self._presente = presente
        self._trava = threading.RLock()
        self.foco, self.rodizio = Foco(), Rodizio()
        self.rodizio.mostrar(config.perfis[PADRAO].efeito)
        self.ativo = PADRAO
        self.testando = None  # efeito mostrado em "Identificar efeitos"
        self.conectado, self._proxima_conferida = False, 0.0

    def passo(self):
        programa = self.foco.confirmar(self.sistema.em_foco())
        self._conferir_cabo()
        with self._trava:
            if self.testando is not None:
                luz = Luz(efeito=self.testando)
            else:
                if self.config.auto and programa:
                    self.ativo = self.config.perfil_de(programa)
                luz = self._luz_do_perfil()
            self.motor.pedir(luz)
            if self.conectado:
                self.motor.passo()

    def _conferir_cabo(self):
        agora = time.monotonic()
        if agora < self._proxima_conferida:
            return
        self._proxima_conferida = agora + CONFERIR_CABO
        presente = bool(self._presente())  # pode demorar, fora da trava
        with self._trava:
            self.conectado = presente
            if not presente:
                self.motor.desconectar()

    def _luz_do_perfil(self):
        luz = self.config.perfis[self.ativo]
        if self.config.rodizio:
            efeito = self.rodizio.atual(self.config.efeitos_do_rodizio(),
                                        self.config.minutos)
            luz = replace(luz, efeito=efeito)
        return luz

    def estado(self):
        with self._trava:
            c, atual = self.config, self.motor.atual
            return {
                "versao": VERSAO, "conectado": self.conectado,
                "erro": self.motor.erro if self.conectado else None,
                "aviso": c.aviso, "ativo": self.ativo,
                "no_teclado": asdict(atual) if atual else None,
                "auto": c.auto, "rodizio": c.rodizio, "minutos": c.minutos,
                "opcoes_minutos": MINUTOS, "testando": self.testando,
                "perfis": {n: asdict(luz) for n, luz in c.perfis.items()},
                "efeitos": [asdict(e) for e in c.efeitos],
            }

    def falta(self):
        with self._trava:
            return round(self.rodizio.falta(self.config.minutos))

    # ações pedidas pela interface

    def executar(self, pedido):
        acoes = {"enviar": self._enviar, "testar": self._testar,
                 "parar_teste": self._parar_teste, "efeito": self._efeito,
                 "adicionar": self._adicionar, "remover": self._remover,
                 "opcoes": self._opcoes, "programas": self._programas}
        if not isinstance(pedido, dict) or pedido.get("acao") not in acoes:
            raise ValueError("pedido desconhecido")
        dados = {k: v for k, v in pedido.items() if k != "acao"}
        with self._trava:
            return acoes[pedido["acao"]](**dados) or {}

    def _salvar(self):
        try:
            self.config.salvar()
            self.config.aviso = None
        except OSError as erro:
            self.config.aviso = f"Não consegui salvar os perfis: {erro}"

    def _enviar(self, perfil, efeito, brilho, velocidade):
        if perfil not in self.config.perfis:
            raise ValueError("esse perfil não existe mais")
        self.config.perfis[perfil] = Luz(efeito, brilho, velocidade)
        self.ativo, self.testando = perfil, None
        self.rodizio.mostrar(efeito)
        self._salvar()

    def _testar(self, efeito):
        self.testando = Luz(efeito=efeito).efeito

    def _parar_teste(self):
        self.testando = None
        if self.config.efeitos[self.rodizio.efeito].oculto:
            visiveis = self.config.efeitos_do_rodizio()
            if visiveis:
                self.rodizio.mostrar(visiveis[0])

    def _efeito(self, numero, nome, previa, oculto):
        Luz(efeito=numero)  # valida o número
        self.config.efeitos[numero] = Efeito(
            " ".join(str(nome).split()), previa, True, oculto)
        self._salvar()

    def _adicionar(self, programa):
        if not isinstance(programa, str) or not re.fullmatch(
                r"[^\\/:*?\"<>|]{1,120}", programa):
            raise ValueError("programa inválido")
        self.config.perfis.setdefault(programa.lower(),
                                      self.config.perfis[PADRAO])
        self._salvar()

    def _remover(self, perfil):
        if perfil == PADRAO:
            raise ValueError("o perfil Padrão não pode ser removido")
        self.config.perfis.pop(perfil, None)
        if self.ativo == perfil:
            self.ativo = PADRAO
        self._salvar()

    def _opcoes(self, auto, rodizio, minutos):
        if (type(auto) is not bool or type(rodizio) is not bool
                or minutos not in MINUTOS):
            raise ValueError("opção inválida")
        if rodizio and not self.config.rodizio:
            self.rodizio.mostrar(self.config.perfis[self.ativo].efeito)
        self.config.auto, self.config.rodizio = auto, rodizio
        self.config.minutos = minutos
        self._salvar()

    def _programas(self):
        return {"programas": [
            {"programa": p, "titulo": t}
            for p, t in sorted(self.sistema.abertos().items())
            if p not in self.config.perfis]}


# ------------------------------------------------------------- programa

class Trabalho(threading.Thread):
    """Mantém o teclado atualizado sem travar a janela."""

    def __init__(self, estudio):
        super().__init__(daemon=True)
        self.estudio = estudio
        self._fim = threading.Event()

    def run(self):
        while not self._fim.wait(0.25):
            self.estudio.passo()
        self.estudio.motor.fechar()

    def encerrar(self):
        self._fim.set()
        self.join(timeout=3)


def avisar(texto):
    print(texto)
    ctypes.windll.user32.MessageBoxW(None, texto, TITULO, 0x30)


def main():
    if sys.platform != "win32":
        sys.exit("Este painel funciona só no Windows.")
    try:
        import hid  # noqa: F401
        from PIL import ImageTk  # noqa: F401
    except ImportError:
        avisar("Falta uma biblioteca. No terminal, rode:\n\n"
               "python3.12 -m pip install hidapi pillow")
        return
    from interface import Janela
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    sistema = Windows()
    if sistema.ja_aberto():
        avisar("O painel já está aberto. Procure na barra de tarefas.")
        return
    estudio = Estudio(Config(), Motor(), sistema)
    trabalho = Trabalho(estudio)
    trabalho.start()
    janela = Janela(estudio)
    if "--minimizado" in sys.argv[1:]:
        janela.iconify()
    try:
        janela.mainloop()
    finally:
        trabalho.encerrar()


if __name__ == "__main__":
    main()
