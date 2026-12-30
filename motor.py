"""
Motor do TEC803 RGB Studio: teclado, perfis, rodízio e programa em foco.

Autor: Eric Yuji Ikeda
Copyright (c) 2026 Eric Yuji Ikeda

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
import threading
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

TITULO = "TEC803 RGB Studio"
VERSAO = "3.2.0"

VID, PID = 0x1A2C, 0x95FF
PAGINA, USO = 0xFF01, 0x0001

TOTAL_EFEITOS = 20      # quantos efeitos o teclado tem gravados

# Qual número de efeito do teclado faz cada prévia da tela. Começa com um
# palpite. "Ajustar" corrige com o usuário comparando a tela e o teclado.
PALPITES = {
    "onda": 4, "respiracao": 2, "ciclo": 6, "fixo": 0, "reativo": 8,
    "ripple": 11, "meteoro": 10, "estrelas": 16, "chuva": 7, "fogo": 13,
    "serpente": 15, "rotacao": 14, "diagonal": 18, "senoide": 19,
    "apaga": 9, "desenho": 1,
}
BRILHO_MAX, VELOCIDADE_MAX = 5, 4

INTERVALO_ENVIO = 1.0   # mínimo entre dois comandos, em segundos
ESPERA_ERRO = 5.0       # antes de tentar de novo sem teclado
TEMPO_EM_FOCO = 2.0     # tempo em um programa antes de trocar o perfil
CONFERIR_CABO = 5.0     # de quanto em quanto tempo ver se está conectado

MINUTOS = (5, 10, 15, 30, 60)  # opções do rodízio de efeitos

PADRAO = "padrao"
ARQUIVO = Path(__file__).resolve().with_name("perfis_tec803.json")


# ---------------------------------------------------------------- dados

def _conferir(nome, valor, maximo):
    if type(valor) is not int or not 0 <= valor <= maximo:
        raise ValueError(f"{nome} deve ser de 0 a {maximo}")


@dataclass(frozen=True)
class Luz:
    """O que é enviado: número do efeito no teclado, brilho e velocidade."""
    efeito: int
    brilho: int = BRILHO_MAX
    velocidade: int = 2

    def __post_init__(self):
        _conferir("efeito", self.efeito, TOTAL_EFEITOS - 1)
        _conferir("brilho", self.brilho, BRILHO_MAX)
        _conferir("velocidade", self.velocidade, VELOCIDADE_MAX)

    def comando(self):
        return [0x07, 0xFF, 0xFF, self.efeito, self.brilho,
                self.velocidade, 0x00, 0x00]


@dataclass(frozen=True)
class Perfil:
    """O que o usuário escolhe na tela."""
    previa: str = "onda"
    brilho: int = BRILHO_MAX
    velocidade: int = 2

    def __post_init__(self):
        if self.previa not in PALPITES:
            raise ValueError("efeito desconhecido")
        Luz(0, self.brilho, self.velocidade)  # valida os números


@dataclass(frozen=True)
class Ligacao:
    """Liga uma prévia da tela ao efeito do teclado que faz o mesmo."""
    efeito: int
    conferida: bool = False
    existe: bool = True      # falso quando nenhum efeito do teclado é igual

    def __post_init__(self):
        Luz(self.efeito)
        if type(self.conferida) is not bool or type(self.existe) is not bool:
            raise ValueError("ligação inválida")


class Config:
    def __init__(self, arquivo=ARQUIVO):
        self.arquivo = Path(arquivo)
        self.aviso = None
        self.auto = self.rodizio = True
        self.direto = True    # envia ao clicar, sem o botão "Enviar"
        self.minutos = MINUTOS[0]
        self.perfis = {PADRAO: Perfil()}
        self.ligacoes = {p: Ligacao(n) for p, n in PALPITES.items()}
        if self.arquivo.exists():
            self._carregar()

    @staticmethod
    def _ler_perfil(valores):
        if "previa" in valores:
            return Perfil(**valores)
        # versões antigas guardavam o número do efeito, e às vezes uma cor
        numero = valores["efeito"]
        previa = next((p for p, n in PALPITES.items() if n == numero), "onda")
        return Perfil(previa, valores["brilho"], valores["velocidade"])

    def _carregar(self):
        try:
            dados = json.loads(self.arquivo.read_text(encoding="utf-8"))
            perfis = {nome.lower(): self._ler_perfil(valores)
                      for nome, valores in dados["perfis"].items()}
            auto = bool(dados["auto"])
            rodizio = bool(dados.get("rodizio", True))
            direto = bool(dados.get("direto", True))
            minutos = dados.get("minutos", MINUTOS[0])
            if minutos not in MINUTOS:
                raise ValueError("intervalo do rodízio inválido")
            ligacoes = {p: Ligacao(**v) for p, v in
                        dados.get("ligacoes", {}).items() if p in PALPITES}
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
        self.direto = direto
        self.ligacoes.update(ligacoes)
        self.perfis = {PADRAO: Perfil(), **perfis}

    def salvar(self):
        dados = {"auto": self.auto, "rodizio": self.rodizio,
                 "direto": self.direto,
                 "minutos": self.minutos,
                 "perfis": {n: asdict(p) for n, p in self.perfis.items()},
                 "ligacoes": {p: asdict(v) for p, v in self.ligacoes.items()}}
        temporario = self.arquivo.with_suffix(".json.tmp")
        temporario.write_text(
            json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        temporario.replace(self.arquivo)

    def luz(self, perfil):
        return Luz(self.ligacoes[perfil.previa].efeito, perfil.brilho,
                   perfil.velocidade)

    def efeitos_do_rodizio(self):
        """Só os conferidos. Com menos de dois, usa todos os palpites."""
        existem = [p for p, v in self.ligacoes.items()
                   if v.existe and p != "desenho"]
        certos = [p for p in existem if self.ligacoes[p].conferida]
        return certos if len(certos) > 1 else existem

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
        self.previa, self._desde = None, 0.0

    def mostrar(self, previa):
        self.previa, self._desde = previa, self._relogio()

    def falta(self, minutos):
        return max(0, self._desde + minutos * 60 - self._relogio())

    def atual(self, previas, minutos):
        if previas and self.falta(minutos) == 0:
            posicao = (previas.index(self.previa) + 1
                       if self.previa in previas else 0)
            self.mostrar(previas[posicao % len(previas)])
        return self.previa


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
        self.rodizio.mostrar(config.perfis[PADRAO].previa)
        self.ativo = PADRAO
        self.testando = None  # Luz mostrada enquanto o usuário ajusta
        self.conectado, self._proxima_conferida = False, 0.0

    def passo(self):
        programa = self.foco.confirmar(self.sistema.em_foco())
        self._conferir_cabo()
        with self._trava:
            if self.testando is None and self.config.auto and programa:
                self.ativo = self.config.perfil_de(programa)
            self.motor.pedir(self.testando
                             or self.config.luz(self._perfil_atual()))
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

    def _perfil_atual(self):
        perfil = self.config.perfis[self.ativo]
        if self.config.rodizio:
            perfil = replace(perfil, previa=self.rodizio.atual(
                self.config.efeitos_do_rodizio(), self.config.minutos))
        return perfil

    def estado(self):
        with self._trava:
            c = self.config
            return {
                "versao": VERSAO, "conectado": self.conectado,
                "erro": self.motor.erro if self.conectado else None,
                "aviso": c.aviso, "ativo": self.ativo,
                "atual": asdict(self._perfil_atual()),
                "enviado": self.motor.atual is not None,
                "auto": c.auto, "rodizio": c.rodizio, "minutos": c.minutos,
                "direto": c.direto,
                "opcoes_minutos": MINUTOS,
                "testando": self.testando is not None,
                "perfis": {n: asdict(p) for n, p in c.perfis.items()},
                "ligacoes": {p: asdict(v) for p, v in c.ligacoes.items()},
            }

    def falta(self):
        with self._trava:
            return round(self.rodizio.falta(self.config.minutos))

    # ações pedidas pela janela

    def _salvar(self):
        try:
            self.config.salvar()
            self.config.aviso = None
        except OSError as erro:
            self.config.aviso = f"Não consegui salvar os perfis: {erro}"

    def enviar(self, nome, perfil, de_novo=False):
        """Salva e aplica o perfil. de_novo repete mesmo sem mudança."""
        with self._trava:
            if nome not in self.config.perfis:
                raise ValueError("esse perfil não existe mais")
            if not self.config.ligacoes[perfil.previa].existe:
                raise ValueError("o seu teclado não tem esse efeito")
            self.config.perfis[nome] = perfil
            self.ativo, self.testando = nome, None
            self.rodizio.mostrar(perfil.previa)
            if de_novo:
                self.motor.atual = None
            self._salvar()

    def testar(self, luz):
        """Mostra um efeito no teclado sem salvar. None volta ao perfil."""
        with self._trava:
            self.testando = luz

    def ligar(self, previa, efeito, existe=True):
        """Registra que a prévia e o efeito do teclado são iguais."""
        with self._trava:
            antiga = self.config.ligacoes[previa]
            nova = Ligacao(efeito if existe else antiga.efeito, True, existe)
            for outra, ligacao in self.config.ligacoes.items():
                # um palpite que usava este número fica com o antigo
                if (existe and outra != previa and not ligacao.conferida
                        and ligacao.efeito == efeito):
                    self.config.ligacoes[outra] = Ligacao(antiga.efeito)
            self.config.ligacoes[previa] = nova
            self._salvar()

    def refazer_ligacoes(self):
        with self._trava:
            self.config.ligacoes = {p: Ligacao(n)
                                    for p, n in PALPITES.items()}
            self._salvar()

    def adicionar(self, programa):
        if not isinstance(programa, str) or not re.fullmatch(
                r"[^\\/:*?\"<>|]{1,120}", programa):
            raise ValueError("programa inválido")
        with self._trava:
            self.config.perfis.setdefault(programa.lower(),
                                          self.config.perfis[PADRAO])
            self._salvar()

    def remover(self, nome):
        with self._trava:
            if nome == PADRAO:
                raise ValueError("o perfil Padrão não pode ser removido")
            self.config.perfis.pop(nome, None)
            if self.ativo == nome:
                self.ativo = PADRAO
            self._salvar()

    def opcoes(self, **campos):
        with self._trava:
            if campos.get("minutos", MINUTOS[0]) not in MINUTOS:
                raise ValueError("intervalo inválido")
            if campos.get("rodizio") and not self.config.rodizio:
                self.rodizio.mostrar(self.config.perfis[self.ativo].previa)
            for campo in ("auto", "rodizio", "minutos", "direto"):
                if campo in campos:
                    setattr(self.config, campo, campos[campo])
            self._salvar()

    def programas(self):
        return [(p, t) for p, t in sorted(self.sistema.abertos().items())
                if p not in self.config.perfis]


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
