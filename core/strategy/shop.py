"""Tienda de mitad de corrida: solo Life Core, y solo si hace falta.

Dejar el oro para el tune-up es la regla del userscript de Oxcygen y funciona.
"""

from __future__ import annotations

from ..models import ShopItem

FULL_HEAL_IDS = {"4002"}


def find_life_core(items: list[ShopItem], ore: int) -> ShopItem | None:
    """Life Core disponible y pagable, o None."""
    for item in items:
        if item.sold:
            continue
        text = f"{item.name} {item.desc}".lower()
        is_full_heal = item.id_str in FULL_HEAL_IDS or "life core" in text or "fully heals hp" in text
        if is_full_heal and ore >= item.price:
            return item
    return None
