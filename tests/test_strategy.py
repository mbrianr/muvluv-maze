"""Pruebas de la estrategia con estados del juego guardados a mano.

  python tests/test_strategy.py      # sin pytest
  python -m pytest tests             # con pytest
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import payloads as P  # noqa: E402
from core.strategy import helper, relic, route, shop, tuneup  # noqa: E402


def roster(min_hp: float = 90.0, dead: int = 0, ore: int = 300):
    units = []
    for slot in range(5):
        hp = 0.0 if slot < dead else min_hp
        units.append([slot + 1, 100, 500 + slot, None if slot < dead else slot, hp, 0, 3, 0, 0, 1000 + slot])
    bench = [[99, 100, 777, None, 100.0, 0, 3, 0, 0, 5000]]
    return units + bench, ore


def state(sub: int, payload, min_hp: float = 90.0, dead: int = 0, ore: int = 300, relics=None):
    units, ore = roster(min_hp, dead, ore)
    raw = [1, None, [sub, payload], ore, None, None, None, None, units, None, relics or [], [3, 15]]
    return P.parse_state(raw)


def test_route_avoids_elite():
    payload = [
        [
            [0, 1, "elite_battle", "", None, 100, [], None],
            [1, 2, "battle", "", None, 20, [], None],
        ]
    ]
    s = state(P.Sub.ROUTE, payload)
    nodes = P.parse_nodes(s.payload)
    best = route.rank(nodes, s.team, 70)[0][2]
    assert best.kind == "battle", best.kind


def test_route_prefers_rest_when_hurt():
    payload = [
        [
            [0, 2, "battle", "", None, 40, [], None],
            [1, 3, "rest", "", None, 0, [], None],
        ]
    ]
    s = state(P.Sub.ROUTE, payload, min_hp=30.0)
    nodes = P.parse_nodes(s.payload)
    best = route.rank(nodes, s.team, 70)[0][2]
    assert best.kind == "rest"


def test_route_lookahead_avoids_dead_end():
    payload = [
        [
            [0, 2, "battle", "", None, 60, [[0, 0, "elite_battle"], [1, 0, "elite_battle"]], None],
            [1, 2, "battle", "", None, 10, [[0, 0, "battle"]], None],
        ]
    ]
    s = state(P.Sub.ROUTE, payload)
    nodes = P.parse_nodes(s.payload)
    best = route.rank(nodes, s.team, 70)[0][2]
    assert best.choice == 1, best.choice


def test_relic_prefers_skill_and_avoids_risky():
    payload = [
        [
            [0, "Risky Boost", "2001", "only in risky battle", 3, 0],
            [1, "Absolute Force", "1008", "Skill Lv +2", 2, 0],
            [2, "Ore Trickle", "3001", "+5 ore", 1, 0],
        ]
    ]
    s = state(P.Sub.RELIC, payload)
    relics = P.parse_relics(s.payload)
    best = relic.rank(relics, s.team)[0]
    assert best.name == "Absolute Force", best.name


def test_shop_buys_life_core_only_when_hurt():
    payload = [
        [
            [0, "Life Core", "4002", "Fully heals HP", 3, 120, None, False, 0],
            [1, "Shiny Rock", "1001", "nothing", 1, 40, None, False, 0],
        ]
    ]
    hurt = state(P.Sub.SHOP, payload, min_hp=20.0, ore=300)
    items = P.parse_shop(hurt.payload)
    assert shop.find_life_core(items, hurt.team.ore) is not None
    assert shop.find_life_core(items, 10) is None
    assert shop.find_life_core(items, 300) is not None


def test_helper_avoids_duplicate_and_fills_ko_slot():
    units, _ = roster(dead=1)
    raw = [1, None, [P.Sub.HELPER_PICK, [[[0, 500, "dup", 60, 20000, 3, []], [1, 777, "bench", 60, 21000, 3, []]]]], 300, None, None, None, None, units, None, [], [3, 15]]
    s = P.parse_state(raw)
    candidates = P.parse_helpers(s.payload)
    best = helper.best_helper(candidates, s.team)
    assert best.choice == 1, best.choice

    slots, _ = helper.build_formation(s.team, [0, 1, 2, 3, 5])
    filled = [slot for slot in slots if slot is not None]
    assert len(filled) == 5, filled
    assert slots[0] == 99, slots  # el hueco por KO se rellena
    assert slots[1:5] == [2, 3, 4, 5], slots  # los vivos no se mueven


def test_tuneup_buys_daily_then_gear():
    items = [
        [3, [10, 0, 50, 0, 1]],
        [0, [20, 0, 0, 5, None, [100, 100, 100, 100, 100]]],
        [1, [30, 0, 0, 5, None, [500]]],
    ]
    limits = [[1, 0, 2]]
    raw = [1, None, [P.Sub.TUNEUP, [[items, limits]]], 260, None, None, None, None, [], None, [], [15, 15]]
    plan = tuneup.plan(raw)
    assert plan is not None
    assert [item[0] for item in plan.cart][0] == 10, plan.cart  # diario primero
    assert plan.spent == 200, plan.spent  # 2 diarios (100) + 1 gear (100)
    assert plan.rem_ore == 60, plan.rem_ore
    assert plan.upgrade_bought == 1, plan.upgrade_bought
    assert plan.remaining_upgrades == 2, plan.remaining_upgrades


def test_parse_state_of_idle_payload():
    assert P.parse_state([None, None, [1, []], 0, None, None, None, None, [], None, [], [0, 0]]).is_idle
    assert P.parse_state(None) is None


def run_all() -> int:
    failures = 0
    for name, function in sorted(globals().items()):
        if not name.startswith("test_") or not callable(function):
            continue
        try:
            function()
            print(f"ok   {name}")
        except AssertionError as exc:
            failures += 1
            print(f"FALLA {name}: {exc}")
    print(f"\n{len([n for n in globals() if n.startswith('test_')]) - failures} pruebas ok, {failures} fallas")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(run_all())
