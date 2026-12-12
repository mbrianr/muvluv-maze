"""Camino B: flujo del laberinto por pantalla, a 3440x1440.

Cómo funciona:
1. Toma una captura.
2. Reconoce la pantalla por el color de unos pocos puntos fijos
   (botón SKIP, botón Next, botón Select Route, botón SELECT de las cartas).
3. Actúa: saltar batalla, siguiente, elegir reliquia, elegir ruta.
4. Repite hasta que la pantalla no sea conocida.

La ruta se elige leyendo la etiqueta de cada nodo (BATTLE, RISKY_BATTLE,
EVENT...) y comparándola con las plantillas de assets/templates. Se evita
RISKY_BATTLE y se prefiere descanso con la vida baja.

En el tune-up final pone el multiplicador en MAX y compra en las cuatro
pestañas. La reliquia y el ayudante se eligen por posición fija
(adb.relic_pick, adb.helper_slot), no por su texto.
"""

from __future__ import annotations

import time
from pathlib import Path

from PIL import Image, ImageChops

from core import paths
from core.log import Log
from tools.adb import Adb
from tools.digits import AreaReader

DESIGN = (3440, 1440)

# Puntos fijos de la pantalla de diseño.
POINT_SKIP = (3295, 110)
POINT_NEXT = (2850, 1340)
POINT_SELECT_ROUTE = (2855, 1317)
POINT_RELIC = [(980, 420), (1720, 420), (2460, 420)]

# Etiquetas de los nodos: (x1, y1, x2, y2) y el punto donde se toca la carta.
ROUTE_SLOTS = [
    ((565, 165, 785, 200), (735, 350)),
    ((1145, 165, 1360, 200), (1315, 350)),
    ((1730, 165, 2100, 200), (1910, 350)),
    ((575, 805, 760, 840), (735, 1030)),
    ((1145, 805, 1360, 840), (1315, 1030)),
    ((1730, 805, 2100, 840), (1910, 1030)),
]

LABEL_SIZE = (220, 35)
TITLE_BOXES = [(1150, 0, 2290, 130), (1600, 330, 2500, 430)]
TITLE_SIZE = (570, 65)
TITLE_THRESHOLD = 0.92

# Pantalla "Select type for Support": tres botones SELECT.
POINT_HELPER_TYPE = [(1548, 997), (2081, 997), (2614, 997)]

# Lista de ayudantes: zona donde buscar los botones "Join" rosas.
JOIN_BOX = (2100, 380, 3250, 1150)

# Tune-up: pestañas de la izquierda y zona de botones "Purchase".
TUNEUP_TABS = [
    ("Daily", (189, 447)),
    ("Type Gear", (189, 688)),
    ("Mining", (189, 928)),
    ("Artifacts", (189, 1168)),
]
PURCHASE_BOX = (1400, 380, 3150, 1120)

# Sub-pestañas de cada pestaña: (nombre en config, punto donde se tocan).
# Mining no tiene: se compra lo que muestre la pantalla.
TUNEUP_SUBTABS = {
    "daily": [
        ("skillBook1", (920, 250)),
        ("skillBook2", (1240, 250)),
        ("disk", (1540, 250)),
        ("unit", (1850, 250)),
    ],
    "type_gear": [("physics", (920, 250)), ("en", (1240, 250)), ("agility", (1540, 250))],
    "artifacts": [("physics", (920, 250)), ("en", (1240, 250)), ("agility", (1540, 250))],
}

# Tune-up: la caja gris del multiplicador (x1, x10, MAX). Al pulsarla cambia.
POINT_MULT = (2807, 257)
MULT_BOX = (2730, 240, 2880, 285)
POINT_LEAVE = (3100, 1341)

# Formación ("Select Helper"): botones Reset y OK.
POINT_RESET = (2407, 1341)
POINT_OK = (2900, 1341)

# Menú del laberinto: flechas del Start Area (bajan y suben de uno en uno).
POINT_AREA_DOWN = (1760, 510)
POINT_AREA_UP = (2953, 512)

# Menú del laberinto y preparación del equipo.
POINT_PREPARE = (2700, 1190)
POINT_PREPARE_TAP = (2752, 1190)
POINT_EXPLORE = (2780, 1342)
# Zonas de los dos botones. Un solo píxel falla mientras la pantalla entra:
# en el menú el 38% de la caja de Prepare es rosa, y en preparación el 50% de
# la de Explore. Se mira la proporción, no un punto.
PREPARE_BOX = (2580, 1120, 3020, 1260)
EXPLORE_BOX = (2540, 1280, 3020, 1400)
PINK_MIN = 0.2

# Tune-up: botones Suspend (oscuro) y Done (blanco).
POINT_SUSPEND = (2338, 1341)
POINT_DONE = (2600, 1341)

# Diálogo de confirmación: Cancel (blanco) y OK (rosa).
POINT_CANCEL = (1450, 1093)
POINT_CONFIRM = (2000, 1093)

KIND_SCORE = {
    "battle": 120,
    "event": 80,
    "boss_battle": 100,
    "rest": 320,
    "helper": 350,
    "shop": 60,
    "elite_battle": -1000,
}


def _is_blue(pixel) -> bool:
    r, g, b = pixel[:3]
    return b > 140 and r < 80 and g > 100


def _is_purchase(pixel) -> bool:
    """Botón de compra del tune-up.

    Rojo oscuro si queda la compra normal (99, 20, 57) y rosa si el objeto
    ofrece subir al máximo de una vez ("Max 249"). El botón naranja "LvMAX"
    es el del objeto ya al máximo: no se compra.
    """
    r, g, b = pixel[:3]
    if 70 < r < 140 and g < 95 and 25 < b < 115 and r > g + 30:
        return True
    return r > 200 and g < 130 and 100 < b < 215 and r > b + 50


def _is_light_grey(pixel) -> bool:
    r, g, b = pixel[:3]
    return r > 150 and g > 150 and b > 150 and max(r, g, b) - min(r, g, b) < 40


def _is_light_pink(pixel) -> bool:
    r, g, b = pixel[:3]
    # Rosa claro: el rojo domina al verde y el azul supera al verde.
    # El blanco puro no cuenta (r-g = 0).
    return r > 240 and g > 140 and r - g > 40 and b - g > 15


def _is_white(pixel) -> bool:
    return min(pixel[:3]) > 245


def _is_dark(pixel) -> bool:
    return max(pixel[:3]) < 120


def _is_pink(pixel) -> bool:
    r, g, b = pixel[:3]
    return r > 240 and g < 110 and b > 90


class AdbFlow:
    def __init__(
        self,
        adb_cfg: dict,
        log: Log,
        relic_pick: int = 1,
        helper_type: int = 2,
        helper_slot: int = 1,
        buy_tuneup: bool = True,
        poll: float = 2.0,
        target_area: int = 0,
        tuneup_items: dict | None = None,
    ) -> None:
        self.cfg = adb_cfg or {}
        self.log = log
        self.adb = Adb(
            adb_path=self.cfg.get("adb_path"),
            serial=self.cfg.get("serial"),
            package=self.cfg.get("package") or "com.erolabs.kms.muvluvgg",
        )
        self.poll = float(self.cfg.get("poll") or poll)
        self.relic_pick = max(1, min(3, int(relic_pick)))
        self.helper_type = max(1, min(3, int(helper_type)))
        self.helper_slot = max(1, int(helper_slot))
        self.buy_tuneup = bool(buy_tuneup)
        self.target_area = max(0, int(target_area or 0))
        self.tuneup_items = tuneup_items or {}
        self.snap_tuneup = bool(self.cfg.get("snap_tuneup", True))
        self.templates = Path(self.cfg.get("templates_dir") or paths.asset("assets", "templates"))
        if not self.templates.is_absolute():
            self.templates = paths.app_dir() / self.templates
        self.threshold = float(self.cfg.get("label_threshold") or 0.55)
        self._label_cache: dict[str, object] = {}
        self.area_reader = AreaReader(self.templates)

    # -- geometría ----------------------------------------------------------
    def _scale(self, image) -> float:
        return image.width / DESIGN[0]

    def _point(self, image, point) -> tuple[int, int]:
        scale = self._scale(image)
        return int(point[0] * scale), int(point[1] * scale)

    def _box(self, image, box) -> tuple[int, int, int, int]:
        scale = self._scale(image)
        return tuple(int(value * scale) for value in box)  # type: ignore[return-value]

    # -- reconocimiento -----------------------------------------------------
    def _title(self, name: str):
        from PIL import Image

        key = f"title:{name}"
        if key in self._label_cache:
            return self._label_cache[key]
        path = self.templates / f"title_{name}.png"
        if not path.exists():
            return None
        image = Image.open(path).convert("L").resize(TITLE_SIZE)
        self._label_cache[key] = image
        return image

    def match_title(self, image) -> tuple[str, float]:
        """Lee el título de la pantalla (SELECT ROUTE, SELECT RELIC...)."""
        best_name, best_score = "unknown", 0.0
        for box in TITLE_BOXES:
            crop = image.convert("L").crop(self._box(image, box)).resize(TITLE_SIZE)
            # Sin texto blanco no hay título: evita falsos positivos en batalla.
            bright = sum(1 for value in crop.getdata() if value > 200) / (TITLE_SIZE[0] * TITLE_SIZE[1])
            if bright < 0.02:
                continue
            candidate = self._normalize(crop)
            for name in (
                "route",
                "relic",
                "victory",
                "defeat",
                "summary",
                "shop",
                "helper",
                "formation",
                "tuneup",
            ):
                template = self._title(name)
                if template is None:
                    continue
                reference = self._normalize(template)
                diff = 0
                pixels = list(candidate.getdata())
                other = list(reference.getdata())
                for a, b in zip(pixels, other):
                    diff += abs(a - b)
                score = 1.0 - diff / (255.0 * len(pixels))
                if score > best_score:
                    best_name, best_score = name, score
        if best_score < TITLE_THRESHOLD:
            return "unknown", best_score
        return best_name, best_score

    def template_score(self, image, name: str, box) -> float:
        """Parecido entre una zona de la pantalla y una plantilla (0..1)."""
        from PIL import Image

        key = f"tpl:{name}"
        if key not in self._label_cache:
            path = self.templates / name
            if not path.exists():
                return 0.0
            self._label_cache[key] = Image.open(path).convert("L")
        template = self._label_cache[key]
        crop = image.convert("L").crop(self._box(image, box)).resize(template.size)
        candidate = self._normalize(crop)
        reference = self._normalize(template)
        diff = 0
        pixels = list(candidate.getdata())
        other = list(reference.getdata())
        for a, b in zip(pixels, other):
            diff += abs(a - b)
        return 1.0 - diff / (255.0 * len(pixels))

    def clusters(self, image, box, test, min_cells: int = 12) -> list[tuple[int, int]]:
        """Centros de las zonas que cumplen `test`: rejilla gruesa + grupos."""
        box = self._box(image, box)
        crop = image.convert("RGB").crop(box)
        scale = 8
        small = crop.resize((max(1, crop.width // scale), max(1, crop.height // scale)))
        width, height = small.size
        marked = set()
        for y in range(height):
            for x in range(width):
                if test(small.getpixel((x, y))):
                    marked.add((x, y))

        centers = []
        while marked:
            start = marked.pop()
            group = [start]
            queue = [start]
            while queue:
                cx, cy = queue.pop()
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        neighbour = (cx + dx, cy + dy)
                        if neighbour in marked:
                            marked.remove(neighbour)
                            group.append(neighbour)
                            queue.append(neighbour)
            if len(group) < min_cells:
                continue
            gx = sum(p[0] for p in group) / len(group)
            gy = sum(p[1] for p in group) / len(group)
            centers.append((int(gx * scale) + box[0], int(gy * scale) + box[1]))
        return sorted(centers, key=lambda p: (p[1] // 120, p[0]))

    def join_buttons(self, image) -> list[tuple[int, int]]:
        """Centros de los botones rosas "Join" de la lista de ayudantes."""
        centers = self.clusters(
            image, JOIN_BOX, lambda p: p[0] > 230 and p[1] < 180 and p[2] > 140
        )
        # Solo las dos columnas de tarjetas; el resto es adorno rosa.
        return [c for c in centers if c[0] < 2450 or c[0] > 2900]

    def purchase_buttons(self, image, skip=()) -> list[tuple[int, int]]:
        """Botones de compra del tune-up: rojo oscuro o rosa "Max".

        Pide un grupo grande: el botón mide unos 480x90. Sin esto, los trozos
        rojos de los iconos cuentan como botones y el bot pulsa donde no hay
        nada que comprar. Los botones en `skip` ya fallaron y no se devuelven.
        """
        buttons = self.clusters(image, PURCHASE_BOX, _is_purchase, min_cells=90)
        return [
            point
            for point in buttons
            if not any(abs(point[0] - other[0]) < 80 and abs(point[1] - other[1]) < 80 for other in skip)
        ]

    def pink_ratio(self, image, box) -> float:
        """Proporción de rosa fuerte en una zona (0..1)."""
        data = image.convert("RGB").crop(self._box(image, box)).tobytes()
        if not data:
            return 0.0
        pixels = len(data) // 3
        pink = 0
        for index in range(0, len(data), 3):
            r, g, b = data[index], data[index + 1], data[index + 2]
            if r > 240 and g < 130 and b > 90:
                pink += 1
        return pink / pixels

    def classify(self, image) -> str:
        # El título manda: es lo más estable entre pantallas.
        title, score = self.match_title(image)
        if title != "unknown":
            return title
        if _is_blue(image.getpixel(self._point(image, POINT_SKIP))):
            return "battle"
        if self.pink_ratio(image, EXPLORE_BOX) > PINK_MIN:
            return "prep"
        if _is_pink(image.getpixel(self._point(image, POINT_OK))) and _is_light_grey(
            image.getpixel(self._point(image, POINT_RESET))
        ):
            return "formation"
        if self.template_score(image, "shop_panel.png", (600, 650, 1000, 1050)) > 0.9:
            return "shop"
        joins = self.join_buttons(image) if _is_light_grey(
            image.getpixel(self._point(image, POINT_LEAVE))
        ) else []
        if len(joins) >= 2:
            return "helper_list"
        if _is_pink(image.getpixel(self._point(image, POINT_CONFIRM))) and _is_white(
            image.getpixel(self._point(image, POINT_CANCEL))
        ):
            return "confirm"
        if _is_white(image.getpixel(self._point(image, POINT_DONE))) and _is_dark(
            image.getpixel(self._point(image, POINT_SUSPEND))
        ):
            return "tuneup"
        if self.pink_ratio(image, PREPARE_BOX) > PINK_MIN:
            return "menu"
        if joins or _is_light_grey(image.getpixel(self._point(image, POINT_LEAVE))):
            return "shop"
        return "unknown"

    def _label(self, name: str):
        from PIL import Image

        if name in self._label_cache:
            return self._label_cache[name]
        path = self.templates / f"route_label_{name}.png"
        if not path.exists():
            return None
        image = Image.open(path).convert("L").resize(LABEL_SIZE)
        self._label_cache[name] = image
        return image

    @staticmethod
    def _normalize(image):
        from PIL import ImageStat

        stats = ImageStat.Stat(image)
        mean = stats.mean[0]
        std = stats.stddev[0] or 1.0
        return image.point(lambda value: max(0, min(255, int((value - mean) * 64 / std + 128))))

    @staticmethod
    def _red_fraction(crop) -> float:
        """Proporción de píxeles rojos: la etiqueta RISKY_BATTLE es roja."""
        pixels = list(crop.convert("RGB").getdata())
        if not pixels:
            return 0.0
        red = sum(1 for r, g, b in pixels if r > 150 and g < 90 and b < 90)
        return red / len(pixels)

    def match_label(self, image, box) -> tuple[str, float]:
        """Devuelve (tipo, puntaje) de la etiqueta de un nodo."""
        raw = image.crop(self._box(image, box))
        red = self._red_fraction(raw)
        if red > 0.08:
            return "risky", min(1.0, 0.5 + red)
        crop = image.convert("L").crop(self._box(image, box))
        best_name, best_score = "unknown", 0.0
        for name in ("battle", "event", "rest", "helper", "shop", "boss"):
            template = self._label(name)
            if template is None:
                continue
            candidate = self._normalize(crop.resize(template.size))
            reference = self._normalize(template)
            diff = 0
            pixels = list(candidate.getdata())
            other = list(reference.getdata())
            for a, b in zip(pixels, other):
                diff += abs(a - b)
            score = 1.0 - diff / (255.0 * len(pixels))
            if score > best_score:
                best_name, best_score = name, score
        if best_score < self.threshold:
            return "unknown", best_score
        return best_name, best_score

    def read_routes(self, image) -> list[tuple[str, float, tuple[int, int]]]:
        routes = []
        for box, point in ROUTE_SLOTS:
            kind, score = self.match_label(image, box)
            routes.append((kind, score, self._point(image, point)))
        return routes

    # -- acciones -----------------------------------------------------------
    def choose_route(self, routes, heal_below: int = 70):
        """Elige el nodo con más puntaje. Sin datos de vida, no busca descanso."""
        best = None
        for kind, score, point in routes:
            value = KIND_SCORE.get(kind, 90)
            if kind == "unknown":
                value = 90
            if best is None or value > best[0]:
                best = (value, kind, score, point)
        return best

    def mult_state(self, image) -> str | None:
        """Estado del multiplicador del tune-up: "1", "10", "max" o None."""
        box = self._box(image, MULT_BOX)
        crop = image.convert("L").crop(box).resize((150, 45))
        best, best_diff = None, 1e9
        for name in ("max", "10", "1"):
            path = self.templates / f"mult_{name}.png"
            if not path.exists():
                continue
            tpl = Image.open(path).convert("L")
            if tpl.size != (150, 45):
                tpl = tpl.resize((150, 45))
            diff = sum(ImageChops.difference(crop, tpl).getdata()) / (150 * 45)
            if diff < best_diff:
                best, best_diff = name, diff
        return best if best_diff < 20 else None

    def read_area(self, image=None, tries: int = 4) -> int | None:
        """Número de Start Area. Reintenta porque la cifra se dibuja animada."""
        if not self.area_reader.has_templates():
            self.log.error(f"area templates missing in {self.templates}: digit_0..9.png")
            return None
        for attempt in range(tries):
            if image is None:
                image = self.adb.screencap()
            value = self.area_reader.read(image)
            if value is not None:
                return value
            if attempt + 1 < tries:
                time.sleep(0.5)
                image = None
        return None

    def select_area(self, image, target: int | None = None, tries: int = 40) -> str:
        """Pulsa las flechas del menú hasta que el Start Area sea el pedido."""
        target = int(target or self.target_area or 0)
        if target <= 0:
            return "no target area"
        current = self.read_area(image)
        if current is None:
            return "could not read the area"
        self.log.info(f"area: {current} -> {target}")
        for _ in range(tries):
            if current == target:
                return f"area at {target}"
            point = POINT_AREA_UP if target > current else POINT_AREA_DOWN
            self.adb.tap(*self._point(image, point))
            time.sleep(max(0.7, self.poll * 0.5))
            value = self.read_area()
            image = self.adb.screencap()
            if value is None or value == current:
                return f"the area does not change, still {current}"
            current = value
        return f"area at {current}, wanted {target}"

    def mult_state_retry(self, image=None, tries: int = 6) -> str | None:
        """Estado del multiplicador. Reintenta: la caja se anima al abrir."""
        for attempt in range(tries):
            if image is None:
                image = self.adb.screencap()
            state = self.mult_state(image)
            if state is not None:
                return state
            if attempt + 1 < tries:
                time.sleep(0.6)
                image = None
        return None

    def set_max_multiplier(self, image):
        """Deja el multiplicador en MAX. Si ya está, no lo toca."""
        pause = max(0.8, self.poll * 0.5)
        state = self.mult_state_retry(image)
        if state == "max":
            self.log.info("tune-up: multiplier already at max")
            return image
        for _ in range(3):
            if state is None:
                # Sin lectura no se pulsa a ciegas: el ciclo vuelve a x1.
                self.log.warn("tune-up: no multiplier on screen, leaving it alone")
                return image
            self.adb.tap(*self._point(image, POINT_MULT))
            time.sleep(pause)
            image = self.adb.screencap()
            state = self.mult_state_retry(image)
            if state == "max":
                break
        self.log.info(f"tune-up: multiplier at {state or '?'}")
        return image

    def tuneup_targets(self, key: str):
        """Qué sub-pestañas comprar. [] = la pantalla tal cual, None = saltar."""
        entries = TUNEUP_SUBTABS.get(key)
        if not entries:
            return []  # Mining: no hay nada que elegir
        if key not in self.tuneup_items:
            return entries  # sin configuracion, se compra todo
        chosen = self.tuneup_items.get(key) or []
        picked = [entry for entry in entries if entry[0] in chosen]
        return picked or None

    def changed(self, before, after, box=PURCHASE_BOX, min_fraction: float = 0.005) -> bool:
        """True si la zona de compra cambió de verdad entre las dos capturas.

        Cuenta los píxeles que cambian mucho (>40). Una compra mueve el stock,
        el nivel y el oro; el brillo de adorno no llega a ese umbral.
        """
        area = self._box(after, box)
        one = before.convert("L").crop(area)
        other = after.convert("L").crop(area)
        if one.size != other.size:
            return True
        data = list(ImageChops.difference(one, other).getdata())
        moved = sum(1 for value in data if value > 40)
        return moved / len(data) > min_fraction

    def buy_current(self, image, tries: int = 12, pause: float | None = None) -> int:
        """Compra lo que se pueda en la pantalla actual del tune-up.

        Si un botón no cambia nada (límite diario, oro, o ya está al máximo) se
        aparta y se prueba el siguiente de la misma pestaña. Así un objeto al
        máximo no impide comprar los demás.
        """
        bought = 0
        pause = pause or max(1.0, self.poll * 0.6)
        if self.mult_state_retry(image) != "max":
            image = self.set_max_multiplier(image)
        quiet = 0
        dead: list[tuple[int, int]] = []
        for _ in range(tries):
            buttons = self.purchase_buttons(image, dead)
            if not buttons:
                break
            before = image
            self.adb.tap(*buttons[0])
            time.sleep(pause)
            image = self.adb.screencap()
            if self.classify(image) == "confirm":
                self.adb.tap(*self._point(image, POINT_CONFIRM))
                time.sleep(pause)
                image = self.adb.screencap()
            if self.changed(before, image):
                bought += 1
                quiet = 0
                continue
            quiet += 1
            if quiet >= 2:
                dead.append(buttons[0])
                quiet = 0
                self.log.info(f"tune-up: {buttons[0]} buys nothing, trying another")
        if dead:
            self.log.info(f"tune-up: {len(dead)} button(s) bought nothing on this screen")
        return bought

    def shop_tuneup(self, image, tries: int = 16) -> int:
        """Recorre las pestañas del tune-up y compra lo marcado en la ventana."""
        bought = 0
        pause = max(1.0, self.poll * 0.6)
        image = self.set_max_multiplier(image)
        for name, tab in TUNEUP_TABS:
            key = name.lower().replace(" ", "_")
            self.adb.tap(*self._point(image, tab))
            time.sleep(pause)
            image = self.adb.screencap()
            if self.snap_tuneup:
                image.save(self.log.dir / f"tuneup_{key}.png")
            targets = self.tuneup_targets(key)
            if targets is None:
                self.log.info(f"tune-up: no items ticked for {name}, skipping it")
                continue
            if not targets:
                self.log.info(f"tune-up: tab {name}")
                got = self.buy_current(image, tries, pause)
                self.log.info(f"tune-up: {name}: {got} purchase(s)")
                bought += got
                continue
            for label, point in targets:
                self.log.info(f"tune-up: tab {name}, {label}")
                self.adb.tap(*self._point(image, point))
                time.sleep(pause)
                image = self.adb.screencap()
                got = self.buy_current(image, tries, pause)
                self.log.info(f"tune-up: {name}/{label}: {got} purchase(s)")
                bought += got
        return bought

    def step(self, image, dry_run: bool = False) -> tuple[str, str]:
        """Un paso. Devuelve (pantalla, texto de la decisión)."""
        screen = self.classify(image)
        if screen == "battle":
            point = self._point(image, POINT_SKIP)
            text = f"battle: SKIP at {point}"
        elif screen in ("victory", "summary"):
            point = self._point(image, POINT_NEXT)
            text = f"{screen}: Next at {point}"
        elif screen == "defeat":
            point = self._point(image, POINT_NEXT)
            text = f"defeat: Next at {point}"
        elif screen == "relic":
            point = self._point(image, POINT_RELIC[self.relic_pick - 1])
            text = f"relic: card {self.relic_pick} at {point}"
        elif screen == "helper":
            point = self._point(image, POINT_HELPER_TYPE[self.helper_type - 1])
            text = f"helper: type {self.helper_type} at {point}"
        elif screen == "formation":
            point = self._point(image, POINT_OK)
            text = f"formation: OK at {point}"
        elif screen == "shop":
            point = self._point(image, POINT_LEAVE)
            text = f"shop: leave without buying at {point}"
        elif screen == "menu":
            point = self._point(image, POINT_PREPARE_TAP)
            text = f"menu: prepare the team at {point}"
        elif screen == "prep":
            point = self._point(image, POINT_EXPLORE)
            text = f"team: explore at {point}"
        elif screen == "tuneup":
            bought = 0
            if self.buy_tuneup and not dry_run:
                bought = self.shop_tuneup(image)
                image = self.adb.screencap()
            point = self._point(image, POINT_DONE)
            text = f"tune-up: {bought} purchase(s), then Done at {point}"
        elif screen == "confirm":
            point = self._point(image, POINT_CONFIRM)
            text = f"confirm: OK at {point}"
        elif screen == "helper_list":
            buttons = self.join_buttons(image)
            if not buttons:
                return screen, "helpers: no Join buttons in sight"
            index = min(self.helper_slot, len(buttons)) - 1
            point = buttons[index]
            text = f"helper: Join #{index + 1} of {len(buttons)} at {point}"
        elif screen == "route":
            routes = self.read_routes(image)
            best = self.choose_route(routes)
            if best is None:
                return screen, "route: no readable nodes"
            _, kind, score, point = best
            detail = ", ".join(f"{k}:{s:.2f}" for k, s, _ in routes)
            text = f"route: {kind} ({score:.2f}) at {point} [{detail}]"
            if not dry_run:
                self.adb.tap(*point)
                time.sleep(1.0)
                self.adb.tap(*self._point(image, POINT_SELECT_ROUTE))
                time.sleep(self.poll)
            return screen, text
        else:
            return screen, "unknown screen"

        if not dry_run:
            self.adb.tap(*point)
            time.sleep(self.poll)
        return screen, text

    def run(
        self,
        dry_run: bool = False,
        heal_below: int = 70,
        waits: int = 8,
        area: int = 0,
    ) -> str:
        """Juega sin tope de pasos hasta que lo pares o la pantalla falle."""
        self.adb.connect()
        if area:
            self.target_area = int(area)
        last = None
        repeats = 0
        if self.target_area:
            # Solo se toca el area si estamos en el menu del laberinto.
            image = self.adb.screencap()
            if self.classify(image) == "menu":
                if dry_run:
                    self.log.info(f"area on screen: {self.read_area(image)}")
                else:
                    result = self.select_area(image)
                    self.log.info(f"area: {result}")
                    if result != f"area at {self.target_area}":
                        # Sin el area pedida no se empieza: seria otra zona.
                        image.save(self.log.dir / "area_fail.png")
                        return f"area: {result}"
        step = 0
        while True:
            step += 1
            image = self.adb.screencap()
            screen, text = self.step(image, dry_run=dry_run)
            if text == last:
                repeats += 1
                if repeats >= 6:
                    self.log.warn(f"same action {repeats} times in a row: stopping")
                    return "no progress"
            else:
                last, repeats = text, 0
            if screen == "unknown":
                # Animaciones de entrada y cargas: esperar antes de rendirse.
                for attempt in range(1, waits + 1):
                    self.log.info(f"unknown screen, waiting ({attempt}/{waits})")
                    time.sleep(self.poll)
                    image = self.adb.screencap()
                    screen, text = self.step(image, dry_run=dry_run)
                    if screen != "unknown":
                        break
                if screen == "unknown":
                    path = self.log.dir / f"unknown-{step}.png"
                    image.save(path)
                    self.log.warn(f"unknown screen, saved to {path}")
                    return "unknown screen"
            self.log.step(f"step {step}: {text}")
            if screen == "defeat":
                time.sleep(self.poll)
                return "defeat: end of the run"
            if dry_run:
                return f"dry-run: {screen}"
