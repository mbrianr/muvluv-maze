"""Camino B: manejar el juego por pantalla, sin token.

Lee la pantalla del emulador, busca plantillas recortadas de tu propio juego
y toca el centro de la mejor coincidencia. Es más lento y más frágil que la
API: úsalo como respaldo o para pantallas que la API no cubra.

Necesita que llenes `adb.actions` en config.yaml después de capturar las
plantillas con `python tools/grab_templates.py --snap route`. Sin acciones
definidas el conductor no toca nada: solo informa qué ve.
"""

from __future__ import annotations

import time
from pathlib import Path

from core.config import ROOT
from core.models import Decision, MazeState
from drivers.base import Driver, DriverError

ACTION_PRIORITY = 50


class AdbDriver(Driver):
    name = "adb"
    can_start = False

    def __init__(self, adb_cfg: dict) -> None:
        from tools.adb import Adb

        self.cfg = adb_cfg or {}
        self.adb = Adb(
            adb_path=self.cfg.get("adb_path"),
            serial=self.cfg.get("serial"),
            package=self.cfg.get("package") or "com.erolabs.kms.muvluvgg",
        )
        self.templates_dir = Path(self.cfg.get("templates_dir") or ROOT / "assets/templates")
        if not self.templates_dir.is_absolute():
            self.templates_dir = ROOT / self.templates_dir
        self.threshold = float(self.cfg.get("threshold") or 0.86)
        self.poll = float(self.cfg.get("poll") or 2.0)
        self.actions = list(self.cfg.get("actions") or [])
        self._cache: dict[str, object] = {}

    def describe(self) -> str:
        return f"adb {self.adb.serial} ({self.adb.package})"

    # -- plantillas ---------------------------------------------------------
    def _template(self, name: str):
        from PIL import Image

        if name in self._cache:
            return self._cache[name]
        path = self.templates_dir / name
        if not path.exists():
            return None
        image = Image.open(path).convert("L")
        self._cache[name] = image
        return image

    @staticmethod
    def _region(screen_size: tuple[int, int], region) -> tuple[int, int, int, int]:
        width, height = screen_size
        rx, ry, rw, rh = region if region else (0.0, 0.0, 1.0, 1.0)
        return (
            int(rx * width),
            int(ry * height),
            max(1, int(rw * width)),
            max(1, int(rh * height)),
        )

    def find(self, screen, name: str, region=None):
        """Devuelve (puntaje, (x, y)) del mejor lugar, o None si no hay plantilla."""
        from PIL import ImageChops, ImageStat

        template = self._template(name)
        if template is None:
            return None
        left, top, width, height = self._region(screen.size, region)
        box = (left, top, left + width, top + height)
        patch = screen.convert("L").crop(box)
        if patch.width < template.width or patch.height < template.height:
            return None

        step = max(4, min(16, template.width // 8))
        best = (-1.0, (0, 0))
        for y in range(0, patch.height - template.height + 1, step):
            for x in range(0, patch.width - template.width + 1, step):
                window = patch.crop((x, y, x + template.width, y + template.height))
                diff = ImageStat.Stat(ImageChops.difference(window, template)).mean[0]
                score = 1.0 - diff / 255.0
                if score > best[0]:
                    best = (score, (left + x + template.width // 2, top + y + template.height // 2))
        return best

    def scan(self, screen) -> list[tuple[float, dict, tuple[int, int]]]:
        found = []
        for action in self.actions:
            name = action.get("template")
            if not name:
                continue
            hit = self.find(screen, name, action.get("region"))
            if hit and hit[0] >= self.threshold:
                found.append((hit[0], action, hit[1]))
        found.sort(key=lambda row: (row[1].get("priority", ACTION_PRIORITY), row[0]), reverse=True)
        return found

    # -- Driver -------------------------------------------------------------
    def get_state(self) -> MazeState | None:
        # El camino B no tiene estado estructurado: el motor no lo usa.
        return None

    def act(self, decision: Decision) -> MazeState | None:
        target = decision.target
        if isinstance(target, tuple) and len(target) == 2:
            self.adb.tap(*target)
        elif isinstance(target, str):
            screen = self.adb.screencap()
            hit = self.find(screen, target)
            if not hit:
                raise DriverError(f"no veo la plantilla {target} en pantalla")
            self.adb.tap(*hit[1])
        else:
            raise DriverError(f"la decisión {decision.kind} no trae destino para tocar")
        time.sleep(self.poll)
        return None

    def run_loop(self, log, dry_run: bool = False, max_steps: int = 200, stop_key: str = "stop") -> str:
        """Bucle simple: mira la pantalla, toca lo que reconoce, repite."""
        if not self.actions:
            message = (
                "no hay acciones en adb.actions. Captura plantillas con "
                "'python tools/grab_templates.py --snap route' y llena config.yaml"
            )
            log.error(message)
            return message

        self.adb.connect()
        for step in range(1, max_steps + 1):
            screen = self.adb.screencap()
            found = self.scan(screen)
            if not found:
                log.warn(f"paso {step}: no reconozco nada en pantalla")
                if dry_run:
                    return "sin coincidencias"
                time.sleep(self.poll)
                continue

            score, action, point = found[0]
            log.step(f"paso {step}: {action.get('name')} ({score:.2f}) en {point}")
            if action.get("name") == stop_key:
                return f"fin: vi {action.get('name')}"
            if dry_run:
                return f"dry-run: tocaría {action.get('name')} en {point}"
            self.adb.tap(*point)
            time.sleep(self.poll)
        return "tope de pasos"
