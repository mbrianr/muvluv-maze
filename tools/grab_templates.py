"""Captura la pantalla del emulador y recorta plantillas para el camino B.

  python tools/grab_templates.py --snap route
  python tools/grab_templates.py --cut 180 2100 520 140 --name route_battle.png
  python tools/grab_templates.py --match route_battle.png
  python tools/grab_templates.py --list
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import config as cfg_mod  # noqa: E402
from tools.adb import Adb  # noqa: E402


def templates_dir(cfg: dict) -> Path:
    path = Path(cfg_mod.get(cfg, "adb.templates_dir", "assets/templates"))
    if not path.is_absolute():
        path = ROOT / path
    path.mkdir(parents=True, exist_ok=True)
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Plantillas del camino B.")
    parser.add_argument("--snap", metavar="NAME", help="captura la pantalla y la guarda")
    parser.add_argument("--cut", nargs=4, type=int, metavar=("X", "Y", "W", "H"), help="recorta del último snapshot")
    parser.add_argument("--source", help="snapshot de origen para --cut")
    parser.add_argument("--name", help="nombre de la plantilla de salida")
    parser.add_argument("--match", help="busca esa plantilla en la pantalla actual")
    parser.add_argument("--list", action="store_true", help="lista plantillas y snapshots")
    args = parser.parse_args(argv)

    cfg = cfg_mod.load()
    folder = templates_dir(cfg)
    # Fuera de assets/templates: si no, PyInstaller mete las capturas en el .exe.
    snaps = ROOT / "_snaps" / "templates"
    snaps.mkdir(parents=True, exist_ok=True)

    if args.list:
        for path in sorted(folder.glob("*.png")):
            print(f"plantilla  {path.name}  {path.stat().st_size // 1024} KB")
        for path in sorted(snaps.glob("*.png")):
            print(f"snapshot   {path.name}")
        return 0

    adb_cfg = cfg_mod.get(cfg, "adb", {}) or {}
    adb = Adb(
        adb_path=adb_cfg.get("adb_path"),
        serial=adb_cfg.get("serial"),
        package=adb_cfg.get("package") or "com.erolabs.kms.muvluvgg",
    )

    if args.snap or (args.match and not args.cut):
        adb.connect()
        image = adb.screencap()
        if args.snap:
            path = snaps / f"{args.snap}.png"
            image.save(path)
            print(f"captura {image.size[0]}x{image.size[1]} -> {path}")
            if not args.match:
                return 0
        if args.match:
            template_path = folder / args.match
            if not template_path.exists():
                print(f"no existe {template_path}")
                return 2
            threshold = float(adb_cfg.get("threshold") or 0.86)
            from drivers.adb_driver import AdbDriver

            driver = AdbDriver(adb_cfg)
            hit = driver.find(image, args.match)
            if not hit:
                print("sin coincidencia")
                return 1
            score, point = hit
            print(f"{args.match}: {score:.3f} en {point} (umbral {threshold})")
            return 0 if score >= threshold else 1

    if args.cut:
        from PIL import Image

        source = Path(args.source) if args.source else max(snaps.glob("*.png"), default=None)
        if source is None:
            print("no hay snapshot: corre --snap primero")
            return 2
        x, y, w, h = args.cut
        name = args.name or "template.png"
        out = folder / name
        with Image.open(source) as image:
            image.crop((x, y, x + w, y + h)).save(out)
        print(f"plantilla {out} ({w}x{h}) desde {Path(source).name}")
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
