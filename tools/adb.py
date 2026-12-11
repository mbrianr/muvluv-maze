"""ADB para MuMu Player: conectar, capturar pantalla, tocar, abrir la app."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from core.console import child_flags

# Sin esto, cada llamada a adb.exe abre una ventana de cmd.
NO_WINDOW = child_flags()

DEFAULT_ADB = r"C:\Program Files\Netease\MuMuPlayer\nx_main\adb.exe"
DEFAULT_SERIAL = "127.0.0.1:16384"
DEFAULT_PACKAGE = "com.erolabs.kms.muvluvgg"


class AdbError(RuntimeError):
    pass


class Adb:
    def __init__(
        self,
        adb_path: str | None = None,
        serial: str | None = None,
        package: str = DEFAULT_PACKAGE,
    ) -> None:
        self.last_dump_output = ""
        self.su_needed = False
        self.adb_path = adb_path or self._find_adb()
        self.serial = serial or DEFAULT_SERIAL
        self.package = package

    @staticmethod
    def _find_adb() -> str:
        for candidate in (DEFAULT_ADB, shutil.which("adb") or ""):
            if candidate and Path(candidate).exists():
                return candidate
        raise AdbError("no encuentro adb.exe: pon adb.adb_path en config.yaml")

    # -- básico -------------------------------------------------------------
    def run(self, *args: str, binary: bool = False) -> bytes:
        command = [self.adb_path]
        if self.serial:
            command += ["-s", self.serial]
        command += list(args)
        done = subprocess.run(command, capture_output=True, **NO_WINDOW)
        if done.returncode != 0 and not binary:
            message = done.stderr.decode("utf-8", "replace").strip()
            raise AdbError(message or f"adb falló: {' '.join(args)}")
        return done.stdout if binary else done.stdout

    def shell(self, command: str) -> str:
        return self.run("shell", command).decode("utf-8", "replace").strip()

    def connect(self) -> str:
        out = subprocess.run(
            [self.adb_path, "connect", self.serial], capture_output=True, **NO_WINDOW
        ).stdout.decode("utf-8", "replace").strip()
        return out

    def devices(self) -> str:
        return self.run("devices").decode("utf-8", "replace").strip()

    # -- root ---------------------------------------------------------------
    def try_root(self) -> bool:
        """Primero adb root; si no hay suerte, usa el superusuario del emulador."""
        subprocess.run([self.adb_path, "-s", self.serial, "root"], capture_output=True, **NO_WINDOW)
        for _ in range(6):
            if self.is_root():
                self.su_needed = False
                return True
            time.sleep(1)
        if "uid=0" in self.shell_su("id", timeout=120):
            self.su_needed = True
            return True
        return False

    def root_shell(self, command: str) -> str:
        """Comando como root, por la vía que funcione en este emulador."""
        if self.su_needed:
            return self.shell_su(command)
        return self.shell(command)

    def is_root(self) -> bool:
        return "uid=0" in self.shell("id")

    def shell_su(self, command: str, timeout: float = 90) -> str:
        """Un comando como root. Pide permiso en pantalla (KernelSU/Magisk)."""
        done = subprocess.run(
            [self.adb_path, "-s", self.serial, "shell", f"su -c {shlex.quote(command)}"],
            capture_output=True,
            timeout=timeout,
            **NO_WINDOW,
        )
        return (done.stdout + done.stderr).decode("utf-8", "replace").strip()

    def dump_app_data(self, package: str, local_dir) -> Path:
        """Copia con root los datos de la app a una carpeta que el shell puede leer."""
        remote = "/data/local/tmp/muvluv_dump"
        base = f"/data/data/{package}"
        out = self.root_shell(
            f"rm -rf {remote}; mkdir -p {remote}; "
            f"cp -r {base}/shared_prefs {base}/files {base}/databases {base}/app_webview "
            f"{remote}/ 2>/dev/null; chmod -R 777 {remote}; ls -ld {remote}"
        )
        if "No such file" in out or not out:
            raise AdbError(f"no pude copiar los datos de la app: {out[:300]}")
        self.last_dump_output = out
        local = Path(local_dir)
        local.mkdir(parents=True, exist_ok=True)
        self.run("pull", remote, str(local))
        return local / Path(remote).name

    # -- pantalla -----------------------------------------------------------
    def screencap(self, attempts: int = 3):
        """Captura de pantalla como imagen PIL.

        Usa un archivo remoto con nombre único y reintenta: dos capturas a la
        vez, o un `pull` lento, pueden dejar el PNG a medias.
        """
        from PIL import Image

        last_error = None
        for attempt in range(1, attempts + 1):
            remote = f"/sdcard/muvluv_shot_{os.getpid()}_{attempt}.png"
            handle, temp_name = tempfile.mkstemp(suffix=".png")
            os.close(handle)
            try:
                self.run("shell", f"screencap -p {remote}")
                self.run("pull", remote, temp_name)
                with Image.open(temp_name) as opened:
                    opened.load()
                    image = opened.convert("RGB")
                return image
            except Exception as exc:  # noqa: BLE001 - reintento de captura
                last_error = exc
                time.sleep(0.5)
            finally:
                try:
                    self.run("shell", f"rm -f {remote}")
                except Exception:  # noqa: BLE001 - limpieza best effort
                    pass
                try:
                    Path(temp_name).unlink(missing_ok=True)
                except OSError:
                    pass
        raise AdbError(f"no pude capturar la pantalla: {last_error}")

    def tap(self, x: int, y: int) -> None:
        self.run("shell", f"input tap {int(x)} {int(y)}")

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int = 300) -> None:
        self.run("shell", f"input swipe {int(x1)} {int(y1)} {int(x2)} {int(y2)} {int(ms)}")

    def size(self) -> tuple[int, int]:
        text = self.shell("wm size")
        for token in text.replace("\n", " ").split():
            if "x" in token:
                width, _, height = token.partition("x")
                if width.isdigit() and height.isdigit():
                    return int(width), int(height)
        raise AdbError(f"no pude leer el tamaño de pantalla: {text!r}")

    # -- app ----------------------------------------------------------------
    def launch(self) -> None:
        self.run("shell", f"monkey -p {self.package} -c android.intent.category.LAUNCHER 1")

    def stop(self) -> None:
        self.run("shell", f"am force-stop {self.package}")

    def activity(self) -> str:
        text = self.shell("dumpsys window")
        for line in text.splitlines():
            if "mCurrentFocus" in line:
                return line.strip()
        return ""
