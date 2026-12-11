"""Lee el numero de Start Area en la pantalla del laberinto.

No usa OCR: recorta la zona del numero, separa cada digito por columnas
oscuras y compara cada digito con las plantillas digit_0.png ... digit_9.png
de assets/templates.

Las plantillas se cortaron de la pantalla real (3440x1440) con
tools/cut_digits.py.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

DESIGN_WIDTH = 3440

# Zona del numero en la pantalla de diseño (3440x1440).
NUMBER_BOX = (2180, 390, 2800, 590)

# Tamaño al que se normaliza cada digito antes de comparar.
GLYPH_SIZE = (48, 80)

# Diferencia media aceptada (0 = igual, 255 = nada que ver).
MAX_DIFF = 45.0

# Umbrales de oscuridad: el primero para texto ya dibujado, el segundo para
# el texto que aún se está aclarando con la animación.
THRESHOLDS = (120, 165)


def _binarize(crop, threshold: int = 120):
    """Texto oscuro sobre fondo claro: el digito se queda en blanco."""
    return crop.convert("L").point(lambda value: 255 if value < threshold else 0)


def glyph_boxes(
    crop, min_width: int = 15, min_height: int = 40, threshold: int = 120
) -> list[tuple[int, int, int, int]]:
    """Cajas (izquierda, arriba, derecha, abajo) de cada digito del recorte."""
    image = _binarize(crop, threshold)
    width, height = image.size
    pixels = image.load()

    runs = []
    start = None
    for x in range(width):
        dark = any(pixels[x, y] for y in range(height))
        if dark and start is None:
            start = x
        elif not dark and start is not None:
            if x - start >= min_width:
                runs.append((start, x - 1))
            start = None
    if start is not None and width - start >= min_width:
        runs.append((start, width - 1))

    boxes = []
    for left, right in runs:
        rows = [y for y in range(height) if any(pixels[x, y] for x in range(left, right + 1))]
        if not rows or rows[-1] - rows[0] + 1 < min_height:
            continue
        boxes.append((left, rows[0], right + 1, rows[-1] + 1))
    return boxes


def glyph_image(crop, box, threshold: int = 120) -> Image.Image:
    return _binarize(crop, threshold).crop(box).resize(GLYPH_SIZE)


def number_box(image) -> tuple[int, int, int, int]:
    scale = image.width / DESIGN_WIDTH
    return tuple(int(value * scale) for value in NUMBER_BOX)  # type: ignore[return-value]


class AreaReader:
    """Compara los digitos de la pantalla con las plantillas guardadas."""

    def __init__(self, templates: Path) -> None:
        self.templates = Path(templates)
        self._cache: dict[str, Image.Image] = {}

    def has_templates(self) -> bool:
        return any(self.templates.glob("digit_*.png"))

    def template(self, digit: int):
        key = str(digit)
        if key not in self._cache:
            path = self.templates / f"digit_{digit}.png"
            if not path.exists():
                return None
            self._cache[key] = Image.open(path).convert("L").resize(GLYPH_SIZE)
        return self._cache[key]

    def digits(self, image, threshold: int = 120) -> list[tuple[int, float, Image.Image]]:
        """Lista de (digito, diferencia, imagen normalizada) de cada digito."""
        crop = image.crop(number_box(image))
        found = []
        for box in glyph_boxes(crop, threshold=threshold):
            glyph = glyph_image(crop, box, threshold)
            pixels = list(glyph.getdata())
            best, best_diff = -1, 1e9
            for digit in range(10):
                template = self.template(digit)
                if template is None:
                    continue
                other = list(template.getdata())
                diff = sum(abs(a - b) for a, b in zip(pixels, other)) / len(pixels)
                if diff < best_diff:
                    best, best_diff = digit, diff
            found.append((best, best_diff, glyph))
        return found

    def read(self, image) -> int | None:
        """Numero del Start Area, o None si no se puede leer con confianza."""
        for threshold in THRESHOLDS:
            found = self.digits(image, threshold)
            if not found or len(found) > 4:
                continue
            text = ""
            for digit, diff, _ in found:
                if digit < 0 or diff > MAX_DIFF:
                    text = ""
                    break
                text += str(digit)
            if text:
                return int(text)
        return None
