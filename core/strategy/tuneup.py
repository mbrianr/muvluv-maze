"""Carrito de tune-up.

Orden: primero los objetos diarios con límite, luego mejoras de
gear -> mining -> artifacts mientras alcance el oro. Portado de Oxcygen.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .. import payloads as P


@dataclass
class TuneupPlan:
    cart: list = field(default_factory=list)
    start_ore: int = 0
    rem_ore: int = 0
    upgrade_bought: int = 0
    remaining_upgrades: int = 0
    lines: list = field(default_factory=list)

    @property
    def spent(self) -> int:
        return self.start_ore - self.rem_ore


def plan(raw) -> TuneupPlan | None:
    items, limits = P.tuneup_items(raw)
    if items is None:
        return None

    ore = P.get(raw, P.ORE, 0) or 0
    start_ore = ore
    cart: dict = {}

    def add(item_id, cost) -> None:
        nonlocal ore
        ore -= cost
        cart[item_id] = cart.get(item_id, 0) + 1

    daily_limits = {}
    for group in limits:
        daily_limits[P.get(group, 0)] = int(P.get(group, 2, 0) or 0)

    daily_items = [P.get(it, P.T_ITEM) for it in items if P.get(it, P.T_KIND) == P.KIND_DAILY]
    buying = True
    while buying and ore > 0:
        buying = False
        for entry in daily_items:
            item_id = P.get(entry, 0)
            price = int(P.get(entry, 2, 0) or 0)
            group = P.get(entry, 4)
            remaining = daily_limits.get(group, 0)
            if remaining > 0 and ore >= price:
                add(item_id, price)
                daily_limits[group] = remaining - 1
                buying = True

    upgrades = []
    for entry in items:
        kind = P.get(entry, P.T_KIND)
        if kind not in (P.KIND_GEAR, P.KIND_MINING, P.KIND_ARTIFACTS):
            continue
        body = P.get(entry, P.T_ITEM)
        costs = list(P.get(body, 5) or [])
        upgrades.append(
            {
                "type": kind,
                "id": P.get(body, 0),
                "lv": P.get(body, 2, 0) if isinstance(P.get(body, 2), int) else 0,
                "cap": P.get(body, 3, 0) if isinstance(P.get(body, 3), int) else 0,
                "bought": 0,
                "costs": costs,
            }
        )

    bought_upgrades = 0
    bought_any = True
    while bought_any and ore > 0:
        bought_any = False
        for upgrade in upgrades:
            while upgrade["costs"] and ore >= upgrade["costs"][0]:
                add(upgrade["id"], upgrade["costs"].pop(0))
                upgrade["bought"] += 1
                bought_upgrades += 1
                bought_any = True

    result = TuneupPlan(
        cart=[[item_id, count] for item_id, count in cart.items()],
        start_ore=start_ore,
        rem_ore=ore,
        upgrade_bought=bought_upgrades,
        remaining_upgrades=sum(1 for up in upgrades if up["costs"]),
    )

    names = {P.KIND_GEAR: "gear", P.KIND_MINING: "mining", P.KIND_ARTIFACTS: "artifacts"}
    for kind in (P.KIND_GEAR, P.KIND_MINING, P.KIND_ARTIFACTS):
        group = [up for up in upgrades if up["type"] == kind]
        if not group:
            continue
        result.lines.append(f"-- {names[kind]}")
        for up in group:
            level = up["lv"] + up["bought"]
            nxt = f"sig. {up['costs'][0]}" if up["costs"] else "MAX"
            extra = f" (+{up['bought']})" if up["bought"] else ""
            result.lines.append(f"  #{up['id']} Lv.{level}/{up['cap']}{extra}  {nxt}")
    return result
