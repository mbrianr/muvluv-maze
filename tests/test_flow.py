"""Pruebas del camino B que no necesitan el emulador.

  python tests/test_flow.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.log import Log  # noqa: E402
from drivers import adb_flow  # noqa: E402


def test_colores():
    assert adb_flow._is_pink((255, 44, 132))
    assert not adb_flow._is_pink((255, 255, 255))
    assert adb_flow._is_light_pink((255, 153, 192))
    assert not adb_flow._is_light_pink((255, 255, 255))
    assert adb_flow._is_white((251, 253, 255))
    assert not adb_flow._is_white((200, 200, 200))
    assert adb_flow._is_dark((31, 35, 35))
    assert adb_flow._is_blue((16, 148, 185))


def test_ruta_evita_riesgosa():
    flow = adb_flow.AdbFlow({}, Log())
    routes = [
        ("risky", 1.0, (100, 100)),
        ("battle", 0.9, (200, 200)),
        ("event", 0.9, (300, 300)),
    ]
    best = flow.choose_route(routes)
    assert best[1] == "battle", best


def test_ruta_sin_datos_elige_neutro():
    flow = adb_flow.AdbFlow({}, Log())
    routes = [("unknown", 0.0, (100, 100)), ("risky", 1.0, (200, 200))]
    best = flow.choose_route(routes)
    assert best[1] == "unknown", best


def test_limites_de_configuracion():
    flow = adb_flow.AdbFlow({}, Log(), relic_pick=9, helper_type=0, helper_slot=0)
    assert flow.relic_pick == 3
    assert flow.helper_type == 1
    assert flow.helper_slot == 1


def run_all() -> int:
    failures = 0
    names = [name for name in globals() if name.startswith("test_")]
    for name in sorted(names):
        try:
            globals()[name]()
            print(f"ok   {name}")
        except AssertionError as exc:
            failures += 1
            print(f"FALLA {name}: {exc}")
    print(f"\n{len(names) - failures} pruebas ok, {failures} fallas")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(run_all())
