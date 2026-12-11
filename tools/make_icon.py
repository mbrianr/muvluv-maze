"""Dibuja assets/maze.ico (el icono de la app).

  .venv/Scripts/python.exe tools/make_icon.py

El laberinto se genera con una semilla fija, así que el archivo sale siempre
igual. Cambia la semilla si quieres otro laberinto.
"""

from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 1024
MARGIN = 104
CELLS = 7
SEED = 7
WALL = (127, 240, 200, 255)
DOT = (255, 179, 92, 255)
TOP = (13, 14, 26)
BOTTOM = (41, 27, 84)


def background() -> Image.Image:
    column = Image.new("RGB", (1, SIZE))
    for y in range(SIZE):
        mix = y / (SIZE - 1)
        column.putpixel((0, y), tuple(round(TOP[i] + (BOTTOM[i] - TOP[i]) * mix) for i in range(3)))
    image = column.resize((SIZE, SIZE)).convert("RGBA")
    mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], radius=int(SIZE * 0.23), fill=255)
    rounded = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    rounded.paste(image, (0, 0), mask)
    return rounded


def walls() -> set[tuple[tuple[int, int], tuple[int, int]]]:
    """Paredes del laberinto, en coordenadas de rejilla (0..CELLS)."""
    segments = set()
    for y in range(CELLS + 1):
        for x in range(CELLS):
            segments.add(((x, y), (x + 1, y)))
    for x in range(CELLS + 1):
        for y in range(CELLS):
            segments.add(((x, y), (x, y + 1)))

    rng = random.Random(SEED)
    seen = {(0, 0)}
    stack = [(0, 0)]
    while stack:
        x, y = stack[-1]
        options = [
            (x + dx, y + dy, (x, y), (x + dx, y + dy))
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
            if 0 <= x + dx < CELLS and 0 <= y + dy < CELLS and (x + dx, y + dy) not in seen
        ]
        if not options:
            stack.pop()
            continue
        nx, ny, a, b = rng.choice(options)
        seen.add((nx, ny))
        stack.append((nx, ny))
        left, right = sorted((a, b))
        segments.discard((left, right))  # se quita la pared entre las dos celdas

    # Entrada a la izquierda y salida arriba.
    segments.discard(((0, CELLS // 2), (0, CELLS // 2 + 1)))
    segments.discard(((CELLS // 2, 0), (CELLS // 2 + 1, 0)))
    return segments


def draw() -> Image.Image:
    image = background()
    painter = ImageDraw.Draw(image)
    step = (SIZE - 2 * MARGIN) / CELLS

    def point(node: tuple[int, int]) -> tuple[float, float]:
        return (MARGIN + node[0] * step, MARGIN + node[1] * step)

    width = int(step * 0.19)
    for a, b in walls():
        painter.line([point(a), point(b)], fill=WALL, width=width, joint="curve")

    # Última celda: el jugador.
    center = (MARGIN + (CELLS - 0.5) * step, MARGIN + (CELLS - 0.5) * step)
    radius = step * 0.17
    painter.ellipse(
        [center[0] - radius * 2, center[1] - radius * 2, center[0] + radius * 2, center[1] + radius * 2],
        fill=DOT[:3] + (46,),
    )
    painter.ellipse(
        [center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius],
        fill=DOT,
    )
    return image


def main() -> int:
    image = draw()
    target = Path(__file__).resolve().parents[1] / "assets" / "maze.ico"
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"escrito {target} ({target.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
