"""Índices del estado del laberinto. Si el juego cambia, se toca aquí y nada más.

El payload es el que devuelve POST /api/maze/1: listas anidadas, sin nombres.
Todos los índices que usa el resto del programa viven en este archivo.
"""

from __future__ import annotations

from enum import IntEnum

from .models import (
    HelperCandidate,
    MazeState,
    NodeOption,
    RelicOption,
    ShopItem,
    Team,
)

# --- Nivel superior del payload -------------------------------------------
SELF_ID = 0
PHASE = 2  # [subestado, payload]
ORE = 3
ROSTER = 8
OWNED_RELICS = 10
STEP = 11  # [paso actual, paso máximo]


class Sub(IntEnum):
    """Subestados conocidos de una corrida."""

    IDLE = 1
    ROUTE = 2
    BATTLE = 3
    RELIC = 4
    SUMMARY = 5
    TUNEUP = 6
    SHOP = 8
    EVENT = 9
    EVENT_DONE = 10
    HELPER_POOL = 11
    HELPER_PICK = 12
    FORMATION = 13


# --- Entrada del equipo ----------------------------------------------------
R_ID = 0
R_MASTER = 2
R_SLOT = 3
R_HP = 4
R_POWER = 9

# --- Opción de ruta --------------------------------------------------------
N_CHOICE = 0
N_TYPE = 2
N_ORE = 5
N_NEXT = 6
NEXT_TYPE = 2

# --- Opción de reliquia ----------------------------------------------------
C_CHOICE = 0
C_NAME = 1
C_ID = 2
C_DESC = 3
C_RARITY = 4

# --- Artículo de tienda ----------------------------------------------------
S_CHOICE = 0
S_NAME = 1
S_ID = 2
S_DESC = 3
S_PRICE = 5
S_DISCOUNT = 6
S_SOLD = 7

# --- Ayudante --------------------------------------------------------------
H_CHOICE = 0
H_MASTER = 1
H_LEVEL = 3
H_POWER = 4
H_RARITY = 5

# --- Tune-up ---------------------------------------------------------------
T_KIND = 0
T_ITEM = 1
T_LIMITS = 1  # segunda lista dentro del payload de tune-up

KIND_GEAR = 0
KIND_MINING = 1
KIND_ARTIFACTS = 2
KIND_DAILY = 3


def get(seq, idx, default=None):
    """Lectura segura de una lista anidada."""
    if isinstance(seq, (list, tuple)) and 0 <= idx < len(seq):
        return seq[idx]
    return default


def parse_state(raw) -> MazeState | None:
    """Convierte el payload crudo en MazeState. None si no es un estado válido."""
    if not isinstance(raw, (list, tuple)) or not raw:
        return None
    phase = get(raw, PHASE)
    if not isinstance(phase, (list, tuple)) or not phase:
        return None

    sub = int(get(phase, 0, 0) or 0)
    payload = get(phase, 1)

    roster = get(raw, ROSTER)
    if not isinstance(roster, list):
        roster = []
    deployed = [
        c
        for c in roster
        if get(c, R_SLOT) is not None and float(get(c, R_HP, 0) or 0) > 0
    ]
    benched = [
        c
        for c in roster
        if get(c, R_SLOT) is None and float(get(c, R_HP, 0) or 0) > 0
    ]
    hps = [float(get(c, R_HP, 0) or 0) for c in deployed]
    step_arr = get(raw, STEP) or [0, 0]

    team = Team(
        roster=roster,
        deployed=deployed,
        benched=benched,
        min_hp=min(hps) if hps else 0.0,
        avg_hp=(sum(hps) / len(hps)) if hps else 0.0,
        dead_count=max(0, 5 - len(deployed)),
        ore=int(get(raw, ORE, 0) or 0),
        step=int(get(step_arr, 0, 0) or 0),
        max_step=int(get(step_arr, 1, 0) or 0),
        owned_relics=get(raw, OWNED_RELICS) or [],
    )
    return MazeState(raw=raw, sub=sub, payload=payload, team=team)


def parse_nodes(payload) -> list[NodeOption]:
    options = get(payload, 0)
    if not isinstance(options, list):
        return []
    out = []
    for opt in options:
        nxt = get(opt, N_NEXT)
        next_kinds = []
        if isinstance(nxt, list):
            next_kinds = [str(get(n, NEXT_TYPE, "") or "").lower() for n in nxt]
        out.append(
            NodeOption(
                choice=int(get(opt, N_CHOICE, 0) or 0),
                kind=str(get(opt, N_TYPE, "") or "").lower(),
                ore=int(get(opt, N_ORE, 0) or 0),
                next_kinds=next_kinds,
            )
        )
    return out


def parse_relics(payload) -> list[RelicOption]:
    options = get(payload, 0)
    if not isinstance(options, list):
        return []
    out = []
    for opt in options:
        out.append(
            RelicOption(
                choice=int(get(opt, C_CHOICE, 0) or 0),
                name=str(get(opt, C_NAME, "") or ""),
                id_str=str(get(opt, C_ID, "") or ""),
                desc=str(get(opt, C_DESC, "") or ""),
                rarity=int(get(opt, C_RARITY, 1) or 1),
            )
        )
    return out


def parse_shop(payload) -> list[ShopItem]:
    items = get(payload, 0)
    if not isinstance(items, list):
        return []
    out = []
    for item in items:
        price = get(item, S_DISCOUNT)
        if price is None:
            price = get(item, S_PRICE, 0)
        out.append(
            ShopItem(
                choice=int(get(item, S_CHOICE, 0) or 0),
                name=str(get(item, S_NAME, "") or ""),
                id_str=str(get(item, S_ID, "") or ""),
                desc=str(get(item, S_DESC, "") or ""),
                price=int(price or 0),
                sold=bool(get(item, S_SOLD, False)),
            )
        )
    return out


def parse_helpers(payload) -> list[HelperCandidate]:
    candidates = get(payload, 0)
    if not isinstance(candidates, list):
        return []
    out = []
    for c in candidates:
        out.append(
            HelperCandidate(
                choice=int(get(c, H_CHOICE, 0) or 0),
                master=get(c, H_MASTER),
                level=int(get(c, H_LEVEL, 0) or 0),
                power=int(get(c, H_POWER, 0) or 0),
                rarity=int(get(c, H_RARITY, 0) or 0),
            )
        )
    return out


def parse_event(payload) -> tuple[str, list]:
    """Devuelve (título, opciones). Cada opción es [índice, etiqueta]."""
    title = str(get(payload, 0, "") or "")
    options = get(payload, 4)
    if not isinstance(options, list):
        options = []
    return title, options


def parse_helper_pools(payload) -> list:
    pools = get(payload, 0)
    return pools if isinstance(pools, list) else []


def tuneup_items(raw):
    """Devuelve (artículos, límites diarios) del payload de tune-up, o (None, None)."""
    phase = get(raw, PHASE)
    if not isinstance(phase, (list, tuple)) or int(get(phase, 0, 0) or 0) != Sub.TUNEUP:
        return None, None
    body = get(phase, 1)
    items = get(get(body, 0), 0)
    limits = get(get(body, 0), T_LIMITS)
    if not isinstance(items, list):
        return None, None
    if not isinstance(limits, list):
        limits = []
    return items, limits
