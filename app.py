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

from core.console import fix_streams, hide_own_console  # noqa: E402

# El .exe se compila sin consola: no hay ventana de cmd en ningún momento, y
# el texto que antes iba a la consola sale por el tubo de la ventana.
fix_streams()
hide_own_console()

from core import paths  # noqa: E402

paths.set_home(HOME)

for name in ("config.yaml", "requirements.txt"):
    target = HOME / name
    bundled = HERE / name
    if not target.exists() and bundled.exists():
        shutil.copy2(bundled, target)

target_templates = HOME / "assets" / "templates"
bundle_templates = HERE / "assets" / "templates"
if bundle_templates.exists():
    # Copia las plantillas que falten: si la carpeta ya existe de antes, se
    # queda sin las nuevas (por ejemplo digit_0..9.png).
    target_templates.mkdir(parents=True, exist_ok=True)
    for item in bundle_templates.rglob("*"):
        if not item.is_file():
            continue
        target = target_templates / item.relative_to(bundle_templates)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)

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
