"""Corta las plantillas de los digitos del Start Area.

  python tools/cut_digits.py --from _snaps/area

Busca archivos llamados area-<numero>.png (por ejemplo area-104.png), separa
cada digito del numero y guarda assets/templates/digit_0.png ... digit_9.png.
Hace falta al menos una captura con cada digito que quieras reconocer.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image  # noqa: E402

from core import paths  # noqa: E402
from tools.digits import glyph_boxes, glyph_image, number_box  # noqa: E402

NAME = re.compile(r"area-(\d+)\.png$", re.IGNORECASE)


def cut(source: Path, target: Path) -> int:
    found: dict[str, Image.Image] = {}
    files = sorted(source.glob("area-*.png"))
    if not files:
        print(f"no hay capturas area-<numero>.png en {source}")
        return 1
    for path in files:
        match = NAME.search(path.name)
        if not match:
            continue
        number = match.group(1)
        image = Image.open(path)
        crop = image.convert("RGB").crop(number_box(image))
        boxes = glyph_boxes(crop)
        if len(boxes) != len(number):
            print(f"{path.name}: veo {len(boxes)} digitos y el nombre dice {len(number)}")
            continue
        for digit, box in zip(number, boxes):
            if digit not in found:  # la primera muestra es la que se guarda
                found[digit] = glyph_image(crop, box)
    target.mkdir(parents=True, exist_ok=True)
    for digit, glyph in sorted(found.items()):
        path = target / f"digit_{digit}.png"
        glyph.save(path)
        print(f"{path.name}: {glyph.size[0]}x{glyph.size[1]}")
    missing = [str(d) for d in range(10) if str(d) not in found]
    if missing:
        print(f"faltan los digitos: {', '.join(missing)}")
        return 1
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Corta los digitos del Start Area.")
    parser.add_argument("--from", dest="source", help="carpeta con area-<numero>.png")
    parser.add_argument("--to", dest="target", help="carpeta de plantillas")
    args = parser.parse_args(argv)
    source = Path(args.source or "_snaps/area")
    target = Path(args.target or paths.asset("assets", "templates"))
    return cut(source, target)


if __name__ == "__main__":
    raise SystemExit(main())
