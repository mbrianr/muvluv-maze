"""Hace assets/maze.ico desde assets/app.png.

  .venv/Scripts/python.exe tools/make_icon.py

Windows saca el icono del .exe, y la ventana lo carga de aquí. Cambia
assets/app.png y vuelve a correr esto para tener otro icono.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets" / "app.png"
TARGET = ROOT / "assets" / "maze.ico"
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
CORNER = 0.20  # esquinas redondeadas, como las de una app de Windows


def rounded(image: Image.Image) -> Image.Image:
    width, height = image.size
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, width - 1, height - 1], radius=int(width * CORNER), fill=255
    )
    result = image.copy()
    result.putalpha(mask)
    return result


def main() -> int:
    if not SOURCE.exists():
        print(f"falta {SOURCE}")
        return 1
    image = Image.open(SOURCE).convert("RGB")
    if image.width != image.height:
        side = min(image.size)
        left = (image.width - side) // 2
        top = (image.height - side) // 2
        image = image.crop((left, top, left + side, top + side))

    base = rounded(image.resize((512, 512), Image.Resampling.LANCZOS))
    base.save(TARGET, format="ICO", sizes=SIZES)
    print(f"escrito {TARGET} ({TARGET.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
