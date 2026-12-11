"""Ventana para configurar el bot y arrancarlo sin tocar archivos.

  python ui.py          (o ui.bat, o MuvLuvAuto.exe sin argumentos)

Lo que se cambia aquí se guarda en config.local.yaml, que el bot lee encima de
config.yaml. La ventana no toca el juego: solo lanza run.py.
"""

from __future__ import annotations

import os
import queue
import subprocess
import webbrowser
import sys
import threading
from pathlib import Path

import tkinter as tk
from tkinter import ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import config as cfg_mod  # noqa: E402
from core import paths  # noqa: E402
from core import update  # noqa: E402

# Orden de compra del tune-up: pestaña -> (nombre en config, texto en pantalla).
ITEMS = [
    (
        "daily",
        "Daily",
        [
            ("skillBook1", "Skill Report I"),
            ("skillBook2", "Skill Report II"),
            ("disk", "Disk"),
            ("unit", "Unit"),
        ],
    ),
    ("type_gear", "Type Gear", [("physics", "Physical"), ("en", "EN"), ("agility", "Agile")]),
    ("artifacts", "Artifacts", [("physics", "Physical"), ("en", "EN"), ("agility", "Agile")]),
]

TAIL = 400  # líneas que se quedan en el registro


class Window:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title(f"MuvLuv Maze v{update.VERSION}")
        root.minsize(560, 620)
        self.cfg = cfg_mod.load()
        self.lines: queue.Queue[str] = queue.Queue()
        self.process: subprocess.Popen | None = None

        self.area = tk.StringVar(value=str(cfg_mod.get(self.cfg, "adb.target_area", 0) or 0))
        self.relic = tk.StringVar(value=str(cfg_mod.get(self.cfg, "adb.relic_pick", 1)))
        self.helper_type = tk.StringVar(value=str(cfg_mod.get(self.cfg, "adb.helper_type", 2)))
        self.helper_slot = tk.StringVar(value=str(cfg_mod.get(self.cfg, "adb.helper_slot", 1)))
        self.buy = tk.BooleanVar(value=bool(cfg_mod.get(self.cfg, "adb.tuneup_buy", True)))
        self.snap = tk.BooleanVar(value=bool(cfg_mod.get(self.cfg, "adb.snap_tuneup", True)))
        self.items: dict[str, dict[str, tk.BooleanVar]] = {}

        frame = ttk.Frame(root, padding=10)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)

        self._maze(frame, 0)
        self._team(frame, 1)
        self._tuneup(frame, 2)
        self._buttons(frame, 3)
        self._log(frame, 4)

        bottom = ttk.Frame(root)
        bottom.pack(fill="x", side="bottom")
        self.status = tk.StringVar(value="Listo.")
        ttk.Label(bottom, textvariable=self.status, relief="sunken", anchor="w").pack(fill="x")
        self.version_bar = ttk.Frame(bottom)
        self.version_bar.pack(fill="x")
        self.version_text = tk.StringVar(value=f"Versión {update.VERSION}")
        ttk.Label(self.version_bar, textvariable=self.version_text, anchor="w").pack(side="left")
        threading.Thread(target=self._check_update, daemon=True).start()

        self.root.after(200, self._drain)

    # -- secciones ---------------------------------------------------------
    def _maze(self, parent, row: int) -> None:
        box = ttk.LabelFrame(parent, text="Maze Dive", padding=8)
        box.grid(row=row, column=0, sticky="ew", pady=4)
        ttk.Label(box, text="Área de inicio").grid(row=0, column=0, sticky="w")
        tk.Spinbox(box, from_=0, to=999, width=6, textvariable=self.area).grid(row=0, column=1, padx=6)
        ttk.Label(box, text="0 = no cambiar el área del juego").grid(row=0, column=2, sticky="w")

    def _team(self, parent, row: int) -> None:
        box = ttk.LabelFrame(parent, text="Reliquia y ayudante", padding=8)
        box.grid(row=row, column=0, sticky="ew", pady=4)
        ttk.Label(box, text="Reliquia (1-3)").grid(row=0, column=0, sticky="w")
        tk.Spinbox(box, from_=1, to=3, width=4, textvariable=self.relic).grid(row=0, column=1, padx=6)
        ttk.Label(box, text="Ayudante: tipo (1-3)").grid(row=0, column=2, sticky="w", padx=(16, 0))
        tk.Spinbox(box, from_=1, to=3, width=4, textvariable=self.helper_type).grid(row=0, column=3, padx=6)
        ttk.Label(box, text="Join (1-6)").grid(row=0, column=4, sticky="w", padx=(16, 0))
        tk.Spinbox(box, from_=1, to=6, width=4, textvariable=self.helper_slot).grid(row=0, column=5, padx=6)

    def _tuneup(self, parent, row: int) -> None:
        box = ttk.LabelFrame(parent, text="Tune-up final", padding=8)
        box.grid(row=row, column=0, sticky="ew", pady=4)
        ttk.Checkbutton(box, text="Comprar en el tune-up (gasta el oro)", variable=self.buy).grid(
            row=0, column=0, columnspan=3, sticky="w"
        )
        ttk.Checkbutton(box, text="Guardar una captura de cada pestaña en logs/", variable=self.snap).grid(
            row=1, column=0, columnspan=3, sticky="w"
        )
        saved = cfg_mod.get(self.cfg, "tuneup.items", {}) or {}
        column = 0
        for key, title, names in ITEMS:
            inner = ttk.LabelFrame(box, text=title, padding=6)
            inner.grid(row=2, column=column, sticky="nsew", padx=(0, 6), pady=(6, 0))
            column += 1
            chosen = saved.get(key)
            self.items[key] = {}
            for row_index, (name, title) in enumerate(names):
                value = tk.BooleanVar(value=True if chosen is None else name in chosen)
                self.items[key][name] = value
                ttk.Checkbutton(inner, text=title, variable=value).grid(row=row_index, column=0, sticky="w")
        ttk.Label(box, text="Mining no tiene items que elegir: se compra lo que salga.").grid(
            row=3, column=0, columnspan=3, sticky="w"
        )

    def _buttons(self, parent, row: int) -> None:
        box = ttk.Frame(parent)
        box.grid(row=row, column=0, sticky="ew", pady=(8, 4))
        ttk.Button(box, text="Guardar", command=self.save).pack(side="left")
        self.start_button = ttk.Button(box, text="Iniciar bot", command=lambda: self.start(False))
        self.start_button.pack(side="left", padx=6)
        ttk.Button(box, text="Ver qué ve", command=lambda: self.start(True)).pack(side="left")
        ttk.Button(box, text="Parar", command=self.stop).pack(side="left", padx=6)

    def _log(self, parent, row: int) -> None:
        box = ttk.LabelFrame(parent, text="Registro", padding=6)
        box.grid(row=row, column=0, sticky="nsew", pady=4)
        parent.rowconfigure(row, weight=1)
        self.text = tk.Text(box, height=14, wrap="none")
        self.text.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(box, orient="vertical", command=self.text.yview)
        bar.grid(row=0, column=1, sticky="ns")
        self.text.configure(yscrollcommand=bar.set)
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)

    # -- ajustes -----------------------------------------------------------
    def values(self) -> dict:
        items = {}
        for key, _title, names in ITEMS:
            items[key] = [name for name, _ in names if self.items[key][name].get()]
        return {
            "run": {"driver": "adb"},
            "adb": {
                "target_area": self.number(self.area),
                "relic_pick": self.number(self.relic),
                "helper_type": self.number(self.helper_type),
                "helper_slot": self.number(self.helper_slot),
                "tuneup_buy": bool(self.buy.get()),
                "snap_tuneup": bool(self.snap.get()),
            },
            "tuneup": {"items": items},
        }

    @staticmethod
    def number(variable: tk.StringVar) -> int:
        try:
            return int(variable.get())
        except ValueError:
            return 0

    def save(self) -> None:
        import yaml

        path = paths.app_dir() / "config.local.yaml"
        current = {}
        if path.exists():
            current = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        merged = cfg_mod.merge(current, self.values())
        path.write_text(yaml.safe_dump(merged, allow_unicode=True, sort_keys=False), encoding="utf-8")
        self.status.set(f"Guardado en {path.name}")

    # -- ejecución ---------------------------------------------------------
    def command(self, dry_run: bool) -> list[str]:
        args = ["--driver", "adb"] + (["--dry-run"] if dry_run else [])
        if getattr(sys, "frozen", False):
            return [sys.executable, *args]
        venv = paths.app_dir() / ".venv" / "Scripts" / "python.exe"
        python = str(venv) if venv.exists() else sys.executable
        return [python, str(paths.app_dir() / "run.py"), *args]

    def start(self, dry_run: bool) -> None:
        if self.process and self.process.poll() is None:
            self.status.set("El bot ya está corriendo.")
            return
        if not dry_run:
            self.save()
        command = self.command(dry_run)
        self.text.delete("1.0", "end")
        self.text.insert("end", " ".join(command) + "\n\n")
        self.process = subprocess.Popen(
            command,
            cwd=str(paths.app_dir()),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
            # Sin esto, el .exe abre otra ventana de cmd para el bot.
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        threading.Thread(target=self._reader, args=(self.process,), daemon=True).start()
        self.status.set("Corriendo...")

    def _reader(self, process: subprocess.Popen) -> None:
        for line in process.stdout or []:
            self.lines.put(line.rstrip("\n"))
        self.lines.put(f"--- fin ({process.wait()}) ---")

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.status.set("Parado.")

    def _check_update(self) -> None:
        found = update.check()
        if found:
            self.root.after(0, self._show_update, *found)

    def _show_update(self, version: str, url: str) -> None:
        self.version_text.set(f"Versión {update.VERSION} — hay {version}")
        ttk.Button(
            self.version_bar,
            text=f"Descargar {version}",
            command=lambda: webbrowser.open(url),
        ).pack(side="right")

    def _drain(self) -> None:
        while True:
            try:
                line = self.lines.get_nowait()
            except queue.Empty:
                break
            self.text.insert("end", line + "\n")
            if int(self.text.index("end-1c").split(".")[0]) > TAIL:
                self.text.delete("1.0", "2.0")
            self.text.see("end")
            if line.startswith("--- fin"):
                self.status.set("Terminado.")
        self.root.after(200, self._drain)


def hide_console() -> None:
    """Cierra la ventana de cmd que abre el .exe al arrancar la ventana."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        window = ctypes.windll.kernel32.GetConsoleWindow()  # type: ignore[attr-defined]
        if window:
            ctypes.windll.user32.ShowWindow(window, 0)  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001 - sin consola no hay nada que ocultar
        pass


def main() -> int:
    hide_console()
    root = tk.Tk()
    Window(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
