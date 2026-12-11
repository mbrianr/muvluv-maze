"""Dónde viven los archivos del programa.

En el código, la carpeta del proyecto. En el .exe, la carpeta del ejecutable
(config.yaml, logs y plantillas al lado del .exe). Si algo viene empaquetado
dentro del .exe, se usa la carpeta temporal del paquete como respaldo.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_HOME = Path(os.environ.get("MUVLUV_AUTO_HOME") or Path(__file__).resolve().parents[1])


def app_dir() -> Path:
    """Carpeta donde están config.yaml, logs y assets."""
    return _HOME


def bundle_dir() -> Path:
    """Carpeta del paquete cuando corre como .exe (PyInstaller), o app_dir."""
    return Path(getattr(sys, "_MEIPASS", _HOME))


def asset(*parts: str) -> Path:
    """Primero busca al lado del .exe; si no, dentro del paquete."""
    for base in (app_dir(), bundle_dir()):
        path = base.joinpath(*parts)
        if path.exists():
            return path
    return app_dir().joinpath(*parts)


def set_home(path: str | Path) -> None:
    global _HOME
    _HOME = Path(path)
