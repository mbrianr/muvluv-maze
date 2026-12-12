"""Versión del programa y aviso de versión nueva en GitHub.

El número de VERSION lo cambia el workflow (.github/workflows/release.yml) con
el tag antes de compilar, así que el .exe publicado siempre dice su versión.

Cada tag v* compila el .exe y crea una release. Al abrir la ventana, el programa
pregunta cuál es la última release y avisa si hay una más nueva.
"""

from __future__ import annotations

import json
import urllib.request
from urllib.error import URLError

VERSION = "0.2.7"
REPO = "mbrianr/muvluv-maze"
RELEASES = f"https://github.com/{REPO}/releases"
LATEST_API = f"https://api.github.com/repos/{REPO}/releases/latest"


def _parts(text: str) -> tuple[int, ...]:
    """'v0.10.1' -> (0, 10, 1). Lo que no sea número cuenta como 0."""
    numbers = []
    for piece in text.strip().lstrip("vV").split("."):
        digits = "".join(char for char in piece if char.isdigit())
        numbers.append(int(digits) if digits else 0)
    return tuple(numbers)


def is_newer(tag: str, current: str = VERSION) -> bool:
    """True si el tag es una versión más nueva que la actual."""
    return _parts(tag) > _parts(current)


def latest(timeout: float = 6.0) -> str | None:
    """Tag de la última release, o None si no se puede preguntar."""
    request = urllib.request.Request(LATEST_API, headers={"User-Agent": f"MuvLuvAuto/{VERSION}"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8", "replace"))
    except (URLError, OSError, ValueError):
        return None
    tag = data.get("tag_name") if isinstance(data, dict) else None
    return tag if isinstance(tag, str) and tag else None


def check(timeout: float = 6.0) -> tuple[str, str] | None:
    """(versión nueva, enlace de descarga) si hay una release más nueva."""
    tag = latest(timeout)
    if tag and is_newer(tag):
        return tag.lstrip("vV"), RELEASES
    return None
