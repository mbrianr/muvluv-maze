"""Modelos de datos. Nada de lógica aquí."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Team:
    """Estado del equipo y de la corrida en un momento dado."""

    roster: list = field(default_factory=list)
    deployed: list = field(default_factory=list)
    benched: list = field(default_factory=list)
    min_hp: float = 0.0
    avg_hp: float = 0.0
    dead_count: int = 0
    ore: int = 0
    step: int = 0
    max_step: int = 0
    owned_relics: list = field(default_factory=list)


@dataclass
class MazeState:
    """Un estado del laberinto leído de la API (o de la pantalla)."""

    raw: Any
    sub: int
    payload: Any
    team: Team

    @property
    def is_idle(self) -> bool:
        """Sin corrida activa: no hay id de jugador o el subestado es 1."""
        if self.sub == 1:
            return True
        raw = self.raw
        return isinstance(raw, (list, tuple)) and (not raw or raw[0] is None)

    def signature(self) -> tuple:
        """Firma corta para detectar que el estado no avanza."""
        return (self.sub, self.team.step, round(self.team.min_hp), self.team.ore)


@dataclass
class NodeOption:
    """Una opción de ruta (subestado 2)."""

    choice: int
    kind: str
    ore: int
    next_kinds: list = field(default_factory=list)


@dataclass
class RelicOption:
    """Una reliquia gratis para elegir (subestado 4)."""

    choice: int
    name: str
    id_str: str
    desc: str
    rarity: int
    score: float = 0.0


@dataclass
class ShopItem:
    """Un artículo de la tienda del laberinto (subestado 8)."""

    choice: int
    name: str
    id_str: str
    desc: str
    price: int
    sold: bool


@dataclass
class HelperCandidate:
    """Un ayudante que se puede reclutar (subestado 12)."""

    choice: int
    master: Any
    level: int
    power: int
    rarity: int


@dataclass
class Decision:
    """Lo que el motor decidió hacer.

    kind: nombre corto para el log.
    api:  carga para /api/maze/1/command, o None si el conductor no usa la API.
    text: una línea para el log.
    target: nombre de plantilla o (x, y) para el camino B.
    """

    kind: str
    api: list | None
    text: str
    target: Any = None
