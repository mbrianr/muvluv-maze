"""Elección de ruta con mirada de un paso (anti Risky Battle).

Portado del userscript de Oxcygen: evita 'elite_battle', busca descanso con
la vida baja y ayudante si hay unidades KO, y penaliza callejones sin salida.
"""

from __future__ import annotations

from ..models import NodeOption, Team

RISKY = "elite_battle"


def score(node: NodeOption, team: Team, heal_below: int) -> tuple[float, str]:
    """Devuelve (puntaje, motivo). Más puntaje = mejor opción."""
    need_heal = team.min_hp < heal_below or team.avg_hp < (heal_below + 10)
    need_helper = team.dead_count > 0

    value = 0.0
    why = node.kind or "?"

    if node.kind == RISKY:
        value -= 1000
        why += " (riesgosa)"
    elif node.kind == "rest":
        value += 320 if need_heal else 25
        why += " (cura)" if need_heal else ""
    elif node.kind == "helper":
        value += 350 if need_helper else 35
        why += " (ayudante)" if need_helper else ""
    elif node.kind == "battle":
        value += 120 + min(node.ore * 0.25, 30)
    elif node.kind == "event":
        value += 80
    elif node.kind == "boss_battle":
        value += 100
    else:
        value += 90

    # Mirada de un paso: no entrar donde todo lo siguiente es riesgoso.
    if node.next_kinds:
        all_risky = all(kind == RISKY for kind in node.next_kinds)
        safe_next = any(kind != RISKY for kind in node.next_kinds)
        if all_risky:
            value -= 500
            why += ", sin salida segura"
        elif safe_next:
            value += 20
        if need_helper and "helper" in node.next_kinds:
            value += 90
        if need_heal and "rest" in node.next_kinds:
            value += 80

    return value, why


def rank(nodes: list[NodeOption], team: Team, heal_below: int) -> list[tuple[float, str, NodeOption]]:
    table = [(score(n, team, heal_below)[0], score(n, team, heal_below)[1], n) for n in nodes]
    return sorted(table, key=lambda row: row[0], reverse=True)
