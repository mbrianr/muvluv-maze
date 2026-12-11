"""Log a consola y a archivo. Una línea por decisión."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from . import paths


class Log:
    def __init__(self, directory: Path | None = None, verbose: bool = False) -> None:
        self.dir = Path(directory) if directory else paths.app_dir() / "logs"
        self.dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.path = self.dir / f"run-{stamp}.log"
        self.verbose = verbose
        self._fh = self.path.open("a", encoding="utf-8")
        try:
            from rich.console import Console

            self._console = Console()
        except Exception:  # rich es opcional
            self._console = None

    def _write(self, level: str, message: str, color: str = "") -> None:
        line = f"{datetime.now().strftime('%H:%M:%S')} {level:<5} {message}"
        self._fh.write(line + "\n")
        self._fh.flush()
        if self._console is not None:
            style = color or None
            self._console.print(line, style=style, highlight=False)
        else:
            print(line)

    def info(self, message: str) -> None:
        self._write("INFO", message)

    def step(self, message: str) -> None:
        self._write("STEP", message, "cyan")

    def warn(self, message: str) -> None:
        self._write("WARN", message, "yellow")

    def error(self, message: str) -> None:
        self._write("ERROR", message, "red")

    def debug(self, message: str) -> None:
        if self.verbose:
            self._write("DEBUG", message, "bright_black")

    def raw(self, label: str, data) -> Path:
        """Guarda un payload crudo para poder revisarlo después."""
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        path = self.dir / f"raw-{stamp}-{label}.json"
        try:
            path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        except (TypeError, ValueError):
            path.write_text(repr(data), encoding="utf-8")
        return path

    def close(self) -> None:
        self._fh.close()
