"""Ventana para configurar el bot y arrancarlo sin tocar archivos.

  python ui.py          (o ui.bat, o MuvLuvAuto.exe sin argumentos)

Textos en inglés. Lo que se cambia aquí se guarda en config.local.yaml, que el
bot lee encima de config.yaml. La ventana no toca el juego: solo lanza run.py.
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

import tkinter as tk
from tkinter import ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import config as cfg_mod  # noqa: E402
from core import paths  # noqa: E402
from core import update  # noqa: E402
from core.console import hide_own_console  # noqa: E402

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

# Colores.
BG = "#0f1019"
HEADER_BG = "#0b0c13"
CARD = "#181a26"
CARD_HOVER = "#1d2030"
LINE = "#272b3c"
FIELD = "#101120"
TEXT = "#e9eaf4"
MUTED = "#8b90a7"
ACCENT = "#7ff0c8"
ON_ACCENT = "#0b1714"
CODE_BG = "#0b0c14"


class Window:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title(f"MuvLuv Maze {update.VERSION}")
        # Tamaño según la pantalla: si la ventana es más alta que el escritorio,
        # el registro queda cortado abajo.
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        width = min(740, screen_w - 60)
        height = min(900, screen_h - 90)
        root.geometry(f"{width}x{height}+{max(0, (screen_w - width) // 2)}+{max(0, (screen_h - height) // 2)}")
        root.minsize(min(660, width), min(620, height))
        root.configure(bg=BG)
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

        self._icon_image = self._load_icon()
        self._style()
        self._header()
        # La barra de estado se empaqueta antes que el cuerpo para que no la
        # empuje fuera de la ventana cuando hay poco alto.
        self._status_bar()

        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=18, pady=12)

        self._maze(body)
        self._team(body)
        self._tuneup(body)
        self._actions(body)
        self._log(body)

        threading.Thread(target=self._check_update, daemon=True).start()
        self.root.after(200, self._drain)

    # -- aspecto -----------------------------------------------------------
    def _style(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            ".",
            background=BG,
            foreground=TEXT,
            fieldbackground=FIELD,
            bordercolor=LINE,
            focuscolor=ACCENT,
            font=("Segoe UI", 9),
        )
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=CARD)
        style.configure("Row.TFrame", background=CARD)
        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("Card.TLabel", background=CARD, foreground=TEXT)
        style.configure("Title.TLabel", background=CARD, foreground=TEXT, font=("Segoe UI Semibold", 10))
        style.configure("Hint.TLabel", background=CARD, foreground=MUTED, font=("Segoe UI", 8))
        style.configure("Field.TLabel", background=CARD, foreground=MUTED, font=("Segoe UI", 8))
        style.configure("Pipe.TLabel", background=CARD, foreground=LINE, font=("Segoe UI", 12))

        style.configure(
            "TButton",
            background="#232739",
            foreground=TEXT,
            bordercolor=LINE,
            focuscolor="#232739",
            padding=(14, 8),
            font=("Segoe UI", 9),
        )
        style.map(
            "TButton",
            background=[("active", "#2d3250"), ("disabled", "#1a1c27")],
            foreground=[("disabled", MUTED)],
            bordercolor=[("active", "#3a4060")],
        )
        style.configure(
            "Accent.TButton",
            background=ACCENT,
            foreground=ON_ACCENT,
            bordercolor=ACCENT,
            focuscolor=ACCENT,
            padding=(18, 8),
            font=("Segoe UI Semibold", 9),
        )
        style.map(
            "Accent.TButton",
            background=[("active", "#a5f8de"), ("disabled", "#31423d")],
            foreground=[("disabled", "#6e807b")],
            bordercolor=[("disabled", "#31423d")],
        )
        style.configure(
            "Ghost.TButton",
            background=CARD,
            foreground=MUTED,
            bordercolor=CARD,
            focuscolor=CARD,
            padding=(10, 4),
            font=("Segoe UI", 8),
        )
        style.map("Ghost.TButton", background=[("active", "#252a3c")], foreground=[("active", TEXT)])

        style.configure(
            "Card.TCheckbutton",
            background=CARD,
            foreground=TEXT,
            focuscolor=CARD,
            padding=(0, 3),
        )
        style.map(
            "Card.TCheckbutton",
            background=[("active", CARD)],
            indicatorcolor=[("selected", ACCENT), ("!selected", FIELD)],
            foreground=[("disabled", MUTED)],
        )
        style.configure(
            "Card.TSpinbox",
            fieldbackground=FIELD,
            foreground=TEXT,
            background="#232739",
            arrowcolor=TEXT,
            bordercolor=LINE,
            lightcolor=CARD,
            darkcolor=CARD,
            insertcolor=TEXT,
            padding=(8, 5),
        )
        style.map(
            "Card.TSpinbox",
            bordercolor=[("focus", ACCENT)],
            background=[("active", "#2d3250")],
        )

    def _load_icon(self) -> tk.PhotoImage | None:
        path = paths.asset("assets", "maze.ico")
        if not path.exists():
            return None
        try:
            from PIL import Image, ImageTk

            image = Image.open(path).convert("RGBA")
            if image.size != (44, 44):
                image = image.resize((44, 44), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(image)
        except Exception:  # noqa: BLE001 - sin Pillow la ventana sigue sin icono
            return None
        try:
            self.root.iconbitmap(default=str(path))
        except tk.TclError:
            pass
        return photo

    def _header(self) -> None:
        bar = tk.Frame(self.root, bg=HEADER_BG)
        bar.pack(fill="x")
        inner = tk.Frame(bar, bg=HEADER_BG)
        inner.pack(fill="x", padx=18, pady=14)

        if self._icon_image is not None:
            tk.Label(inner, image=self._icon_image, bg=HEADER_BG, bd=0).pack(side="left", padx=(0, 12))

        titles = tk.Frame(inner, bg=HEADER_BG)
        titles.pack(side="left")
        tk.Label(
            titles,
            text="MuvLuv Maze",
            bg=HEADER_BG,
            fg=TEXT,
            font=("Segoe UI Semibold", 15),
        ).pack(anchor="w")
        tk.Label(
            titles,
            text="Maze Dive bot  ·  plays through the screen with ADB",
            bg=HEADER_BG,
            fg=MUTED,
            font=("Segoe UI", 8),
        ).pack(anchor="w")

        self.version_badge = tk.Label(
            inner,
            text=f"v{update.VERSION}",
            bg=HEADER_BG,
            fg=ACCENT,
            font=("Consolas", 9),
            padx=8,
            pady=3,
        )
        self.version_badge.pack(side="right")

    def _card(self, parent: tk.Widget, title: str, hint: str = "") -> tk.Frame:
        """Una tarjeta con borde, título y una línea de ayuda."""
        outer = tk.Frame(parent, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        outer.pack(fill="x", pady=(0, 8))
        inner = tk.Frame(outer, bg=CARD)
        inner.pack(fill="both", expand=True, padx=16, pady=(12, 14))
        tk.Label(inner, text=title, bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10)).pack(anchor="w")
        if hint:
            tk.Label(
                inner,
                text=hint,
                bg=CARD,
                fg=MUTED,
                font=("Segoe UI", 8),
                justify="left",
                wraplength=600,
            ).pack(anchor="w", pady=(3, 0))
        body = tk.Frame(inner, bg=CARD)
        body.pack(fill="x", pady=(10, 0))
        return body

    # -- secciones ---------------------------------------------------------
    def _field(self, parent: tk.Widget, column: int, label: str, var: tk.StringVar, low: int, high: int) -> None:
        cell = tk.Frame(parent, bg=CARD)
        cell.grid(row=0, column=column, sticky="w", padx=(0, 26))
        tk.Label(cell, text=label, bg=CARD, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w")
        ttk.Spinbox(cell, from_=low, to=high, width=6, textvariable=var, style="Card.TSpinbox").pack(
            anchor="w", pady=(3, 0)
        )

    def _maze(self, parent: tk.Widget) -> None:
        body = self._card(parent, "Maze Dive", "The area the bot enters. 0 keeps the area the game shows.")
        self._field(body, 0, "Start area", self.area, 0, 999)
        tk.Label(
            body,
            text="If the game shows another area, the arrows go down to yours.",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 8),
        ).grid(row=0, column=1, sticky="sw", padx=(0, 0), pady=(0, 4))

    def _team(self, parent: tk.Widget) -> None:
        body = self._card(parent, "Relic and helper", "Picked by position on the card row.")
        self._field(body, 0, "Relic (1-3)", self.relic, 1, 3)
        self._field(body, 1, "Helper type (1-3)", self.helper_type, 1, 3)
        self._field(body, 2, "Join button (1-6)", self.helper_slot, 1, 6)

    def _tuneup(self, parent: tk.Widget) -> None:
        body = self._card(
            parent,
            "Final tune-up",
            "Spends the gold at MAX multiplier. Mining has no items to pick: it buys what the screen shows.",
        )
        ttk.Checkbutton(
            body,
            text="Buy in the tune-up",
            variable=self.buy,
            style="Card.TCheckbutton",
        ).pack(anchor="w")
        ttk.Checkbutton(
            body,
            text="Save one screenshot of each tab in logs/",
            variable=self.snap,
            style="Card.TCheckbutton",
        ).pack(anchor="w")

        grid = tk.Frame(body, bg=CARD)
        grid.pack(fill="x", pady=(8, 0))

        saved = cfg_mod.get(self.cfg, "tuneup.items", {}) or {}
        for column, (key, title, names) in enumerate(ITEMS):
            grid.columnconfigure(column, weight=1)
            column_frame = tk.Frame(grid, bg=BG)
            column_frame.grid(row=0, column=column, sticky="nsew", padx=(0, 6))
            tk.Label(
                column_frame,
                text=title.upper(),
                bg=BG,
                fg=MUTED,
                font=("Segoe UI Semibold", 8),
                padx=10,
                pady=6,
            ).pack(anchor="w")
            chosen = saved.get(key)
            self.items[key] = {}
            for name, text in names:
                value = tk.BooleanVar(value=True if chosen is None else name in chosen)
                self.items[key][name] = value
                ttk.Checkbutton(
                    column_frame,
                    text=text,
                    variable=value,
                    style="Card.TCheckbutton",
                ).pack(anchor="w", padx=10)

    def _actions(self, parent: tk.Widget) -> None:
        row = tk.Frame(parent, bg=BG)
        row.pack(fill="x", pady=(2, 12))
        ttk.Button(row, text="Save", command=self.save).pack(side="left")
        self.start_button = ttk.Button(
            row, text="Start bot", command=lambda: self.start(False), style="Accent.TButton"
        )
        self.start_button.pack(side="left", padx=8)
        ttk.Button(row, text="See what it sees", command=lambda: self.start(True)).pack(side="left")
        ttk.Button(row, text="Stop", command=self.stop).pack(side="left", padx=8)

    def _log(self, parent: tk.Widget) -> None:
        outer = tk.Frame(parent, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        outer.pack(fill="both", expand=True, pady=(0, 4))
        inner = tk.Frame(outer, bg=CARD)
        inner.pack(fill="both", expand=True, padx=14, pady=12)

        head = tk.Frame(inner, bg=CARD)
        head.pack(fill="x", pady=(0, 8))
        tk.Label(head, text="Log", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10)).pack(side="left")
        ttk.Button(head, text="Clear", command=self._clear_log, style="Ghost.TButton").pack(side="right")

        holder = tk.Frame(inner, bg=CODE_BG)
        holder.pack(fill="both", expand=True)
        self.text = tk.Text(
            holder,
            height=8,
            wrap="none",
            bg=CODE_BG,
            fg="#c9cee0",
            insertbackground=ACCENT,
            selectbackground="#2b3550",
            relief="flat",
            bd=0,
            padx=10,
            pady=8,
            font=("Consolas", 9),
        )
        self.text.grid(row=0, column=0, sticky="nsew")
        bar = tk.Scrollbar(
            holder,
            orient="vertical",
            command=self.text.yview,
            bg="#232739",
            troughcolor=CODE_BG,
            activebackground="#3a4060",
            highlightthickness=0,
            bd=0,
            width=10,
        )
        bar.grid(row=0, column=1, sticky="ns")
        self.text.configure(yscrollcommand=bar.set)
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)

    def _status_bar(self) -> None:
        bar = tk.Frame(self.root, bg=HEADER_BG)
        bar.pack(fill="x", side="bottom")
        self.status = tk.StringVar(value="Ready.")
        tk.Label(
            bar,
            textvariable=self.status,
            bg=HEADER_BG,
            fg=MUTED,
            font=("Segoe UI", 8),
            anchor="w",
            padx=18,
            pady=7,
        ).pack(side="left")
        self.update_button: ttk.Button | None = None
        self.update_holder = tk.Frame(bar, bg=HEADER_BG)
        self.update_holder.pack(side="right", padx=10)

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
        self.status.set(f"Saved to {path.name}")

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
            self.status.set("The bot is already running.")
            return
        if not dry_run:
            self.save()
        command = self.command(dry_run)
        self._clear_log()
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
        self.status.set("Running..." if not dry_run else "Checking the screen...")

    def _reader(self, process: subprocess.Popen) -> None:
        for line in process.stdout or []:
            self.lines.put(line.rstrip("\n"))
        self.lines.put(f"--- end ({process.wait()}) ---")

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.status.set("Stopped.")

    def _clear_log(self) -> None:
        self.text.delete("1.0", "end")

    def _check_update(self) -> None:
        found = update.check()
        if found:
            self.root.after(0, self._show_update, *found)

    def _show_update(self, version: str, url: str) -> None:
        self.version_badge.configure(text=f"v{update.VERSION}  →  {version}")
        if self.update_button is None:
            self.update_button = ttk.Button(
                self.update_holder,
                text=f"Download {version}",
                command=lambda: webbrowser.open(url),
                style="Accent.TButton",
            )
            self.update_button.pack()
        self.status.set(f"Version {version} is out.")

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
            if line.startswith("--- end"):
                self.status.set("Finished. See the log above.")
        self.root.after(200, self._drain)


def main() -> int:
    hide_own_console()
    root = tk.Tk()
    Window(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
