"""Elección de ayudante y formación con huecos por KO.

Portado de Oxcygen: prefiere el ayudante de más poder, evita duplicar
personajes que ya están en el equipo, y al elegir formación deja quietos a los
supervivientes y rellena solo los huecos.
"""

from __future__ import annotations

from ..models import HelperCandidate, Team

SLOTS = 6
ACTIVE = 5
DEFAULT_SLOTS = [0, 1, 2, 3, 5]


def best_helper(candidates: list[HelperCandidate], team: Team) -> HelperCandidate | None:
    if not candidates:
        return None
    active = {c[2] for c in team.deployed if isinstance(c, (list, tuple)) and len(c) > 2}
    ranked = sorted(
        candidates,
        key=lambda c: c.power + c.rarity * 1000 + c.level * 50 - (200000 if c.master in active else 0),
        reverse=True,
    )
    return ranked[0]


def build_formation(team: Team, initial_slots: list[int] | None = None) -> tuple[list, list[int]]:
    """Devuelve (slots de 6 con id único o None, slots iniciales actualizados)."""
    slots: list = [None] * SLOTS
    used: set = set()

    for unit in team.deployed:
        pos = unit[3] if len(unit) > 3 else None
        if isinstance(pos, int) and 0 <= pos < SLOTS and slots[pos] is None:
            slots[pos] = unit[0]
            used.add(unit[0])

    alive = sum(1 for s in slots if s is not None)
    if alive == ACTIVE:
        return slots, sorted(unit[3] for unit in team.deployed if isinstance(unit[3], int))

    if alive < ACTIVE and team.benched:
        subs = [
            unit
            for unit in team.benched
            if unit[0] not in used
        ]
        subs.sort(
            key=lambda u: (
                -(u[9] if len(u) > 9 else 0),
                -(u[6] if len(u) > 6 else 0),
                -(u[4] if len(u) > 4 else 0),
                -(u[0] if isinstance(u[0], int) else 0),
            )
        )
        preferred = list(dict.fromkeys(list(initial_slots or DEFAULT_SLOTS) + [0, 1, 2, 3, 5, 4]))
        for pos in preferred:
            if alive >= ACTIVE or not subs:
                break
            if 0 <= pos < SLOTS and slots[pos] is None:
                slots[pos] = subs.pop(0)[0]
                used.add(slots[pos])
                alive += 1

    keep = initial_slots or DEFAULT_SLOTS
    return slots, list(keep)
