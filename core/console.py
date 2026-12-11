"""Consola de Windows: no mostrar ninguna ventana, pero dejar salir el texto.

El .exe se compila como ventana (sin consola). En ese modo Python deja
sys.stdout y sys.stderr en None, y el registro de la ventana se quedaría vacío:
fix_streams() los vuelve a enganchar al tubo que le pasa la ventana.
"""

from __future__ import annotations

import os
import subprocess
import sys


def child_flags() -> dict:
    """Parámetros para que un programa hijo no abra su ventana de cmd.

    Sin esto, cada llamada a adb.exe desde el .exe (que no tiene consola)
    abre una ventana de consola nueva.
    """
    if sys.platform != "win32":
        return {}
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    return {
        "startupinfo": startup,
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
    }


def hide_own_console() -> None:
    """Oculta la ventana de cmd, pero solo si es nuestra (no la del usuario)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        window = kernel32.GetConsoleWindow()
        if not window:
            return
        count = ctypes.c_ulong(0)
        kernel32.GetConsoleProcessList(ctypes.byref(count), 1)
        if count.value <= 1:
            ctypes.windll.user32.ShowWindow(window, 0)
    except Exception:  # noqa: BLE001 - sin consola no hay nada que ocultar
        pass


def fix_streams() -> None:
    """Engancha stdout y stderr al tubo del padre; si no hay, a la nada."""
    for name, fd in (("stdout", 1), ("stderr", 2)):
        if getattr(sys, name) is not None:
            continue
        try:
            os.fstat(fd)
            stream = os.fdopen(fd, "w", encoding="utf-8", errors="replace", buffering=1, closefd=False)
        except OSError:
            stream = open(os.devnull, "w", encoding="utf-8")
        setattr(sys, name, stream)
