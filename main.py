"""
TEC803 RGB Studio: painel de iluminação do teclado Keedi TEC803, para Windows.

Autor: Eric Yuji Ikeda
Copyright (c) 2026 Eric Yuji Ikeda

    python3.12 -m pip install -r requirements.txt
    python3.12 main.py
    python3.12 main.py --minimizado

main.py       abre o programa
motor.py      conversa com o teclado (USB 1A2C:95FF) e guarda os perfis
interface.py  janela, em tkinter
teclas.py     posição das teclas e prévia dos efeitos
modelo3d.py   modelo 3D do teclado

Os perfis ficam em perfis_tec803.json, na mesma pasta. Fechar a janela encerra
as trocas automáticas.
"""

import ctypes
import sys

from motor import TITULO, Config, Estudio, Motor, Trabalho, Windows


def avisar(texto):
    print(texto)
    ctypes.windll.user32.MessageBoxW(None, texto, TITULO, 0x30)


def main():
    if sys.platform != "win32":
        sys.exit("Este painel funciona só no Windows.")
    try:
        import hid  # noqa: F401
        import moderngl  # noqa: F401
        from PIL import ImageTk  # noqa: F401
    except ImportError:
        avisar("Falta uma biblioteca. No terminal, rode:\n\n"
               "python3.12 -m pip install hidapi pillow moderngl")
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
