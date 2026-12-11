"""Punto de entrada del .exe.

Ejecuta el mismo CLI de run.py, pero toma config.yaml, logs y plantillas de la
carpeta del ejecutable.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
HOME = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

sys.path.insert(0, str(HERE))

from core import paths  # noqa: E402

paths.set_home(HOME)

for name in ("config.yaml", "requirements.txt"):
    target = HOME / name
    bundled = HERE / name
    if not target.exists() and bundled.exists():
        shutil.copy2(bundled, target)

target_templates = HOME / "assets" / "templates"
if not target_templates.exists() and (HERE / "assets" / "templates").exists():
    shutil.copytree(HERE / "assets" / "templates", target_templates)

import run  # noqa: E402


if __name__ == "__main__":
    try:
        if len(sys.argv) < 2 or sys.argv[1] in ("--ui", "-ui"):
            # Sin argumentos se abre la ventana; con argumentos, el CLI de run.py.
            import ui

            raise SystemExit(ui.main())
        raise SystemExit(run.main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - en .exe no hay consola clara
        print(f"error: {exc}")
        raise SystemExit(1)
