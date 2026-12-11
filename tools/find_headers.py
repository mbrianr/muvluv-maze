"""Busca nombres de cabeceras HTTP dentro del APK del juego.

  python tools/find_headers.py            # lista cabeceras candidatas
  python tools/find_headers.py --grep auth

Extrae del APK los archivos donde Unity guarda los textos
(libil2cpp.so y global-metadata.dat) y muestra cadenas con pinta de cabecera.
"""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import config as cfg_mod  # noqa: E402
from tools.adb import Adb  # noqa: E402

STRING = re.compile(rb"[\x20-\x7e]{6,120}")
HEADER_HINT = re.compile(r"^(x-[a-z0-9-]{2,32}|authorization|proxy-authorization|authtoken|auth-token|access-token|accesstoken|token|bearer|user-agent|cookie)$", re.I)
INTERESTING = ("il2cpp.so", "global-metadata.dat", ".dll")


def strings_of(data: bytes):
    for match in STRING.finditer(data):
        yield match.group().decode("ascii", "replace")


def show_context(apk_path: Path, needle: str, window: int = 12) -> int:
    """Muestra las cadenas vecinas a un texto (por ejemplo la clave del cliente)."""
    with zipfile.ZipFile(apk_path) as archive:
        for name in archive.namelist():
            if not any(hint in name for hint in INTERESTING):
                continue
            data = archive.read(name)
            texts = [t for t in strings_of(data)]
            for index, text in enumerate(texts):
                if needle.lower() not in text.lower():
                    continue
                print(f"--- {name} #{index}: {text}")
                for other in texts[max(0, index - window) : index + window]:
                    print(f"    {other}")
                return 0
    print("sin coincidencias")
    return 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Cabeceras HTTP dentro del APK.")
    parser.add_argument("--grep", default=None, help="filtrar por texto")
    parser.add_argument("--context", default=None, help="cadenas alrededor de este texto")
    parser.add_argument("--package", default=None)
    parser.add_argument("--apk", default=None, help="usar un APK ya descargado")
    args = parser.parse_args(argv)

    cfg = cfg_mod.load()
    package = args.package or cfg_mod.get(cfg, "adb.package", "com.erolabs.kms.muvluvgg")

    apk_path = Path(args.apk) if args.apk else ROOT / "logs" / "base.apk"
    if not apk_path.exists():
        adb = Adb(adb_path=cfg_mod.get(cfg, "adb.adb_path"), serial=cfg_mod.get(cfg, "adb.serial"))
        adb.connect()
        if not adb.is_root() and not adb.try_root():
            print("hace falta root para sacar el APK")
            return 2
        paths = adb.root_shell(f"pm path {package}")
        base = next((line.split(":", 1)[1] for line in paths.splitlines() if line.startswith("package:")), "")
        if not base:
            print(f"no encuentro el APK: {paths}")
            return 2
        print(f"copiando {base}")
        adb.run("pull", base, str(apk_path))

    if args.context:
        return show_context(apk_path, args.context)

    found: set[str] = set()
    with zipfile.ZipFile(apk_path) as archive:
        for name in archive.namelist():
            if not any(hint in name for hint in INTERESTING):
                continue
            try:
                data = archive.read(name)
            except (KeyError, zipfile.BadZipFile):
                continue
            for text in strings_of(data):
                if HEADER_HINT.match(text):
                    found.add(text)

    for header in sorted(found, key=str.lower):
        if args.grep and args.grep.lower() not in header.lower():
            continue
        print(header)
    print(f"\n{len(found)} candidatas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
