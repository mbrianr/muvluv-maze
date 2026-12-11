"""Puntaje de reliquias gratis.

Portado de Oxcygen: sube el tier por rareza, premia daño, ataque, skill level
y sostén cuando la vida está baja; castiga reliquias que solo valen en Risky
Battle y las utilidades repetidas.
"""

from __future__ import annotations

import re

from ..models import RelicOption, Team

_S_TIER = re.compile(r"skill lv|absolute force")
_ATK = re.compile(r"\+\d+%\s*atk|atk increases|increases.*atk|power force|resonance|double strike")
_DMG = re.compile(r"more dmg|dmg dealt|crit|explosion")
_ALL_OR_OVERRIDE = re.compile(r"deals.*dmg.*all enemies|override")
_BARRIER = re.compile(r"dmg received\s*1\b|x-tome")
_ENEMY_ATK = re.compile(r"enemies'?\s*atk decreases|worm crush")
_ENEMY_SP = re.compile(r"enemy\s*sp lowers|exorcism")
_SPD = re.compile(r"spd increases|decreases.*enemies'?\s*spd|boost gear|fast code|phase shift")
_POST_BOSS_HEAL = re.compile(r"restored by 50%.*boss|nova recovery")
_BATTLE_HEAL = re.compile(r"recover.*hp at battle start|vital core")
_REVIVE = re.compile(r"revival|anticipation|restores.*50% hp")
_MAX_HP = re.compile(r"max hp")
_DMG_CUT = re.compile(r"-\d+%\s*dmg|lowering dmg taken|dmg cut|hull shield|downforce")
_SHOP_HEAL = re.compile(r"restores.*hp.*shop|increases hlg|neo regen")
_CLEANSE = re.compile(r"immune to.*atk reduction|removes.*debuffs")
_REFLECT = re.compile(r"physical dmg.*enemies|reflect")
_ORE_BONUS = re.compile(r"loses its effects.*shop|tatsumiya core")
_REST = re.compile(r"during rest|when you rest")
_RISKY = re.compile(r"risky battle")
_NOT_STACKABLE = re.compile(r"immune|removes|risky battle|during rest|shop")


def score(relic: RelicOption, team: Team, avoid_risky_only: bool = True) -> tuple[float, str]:
    text = f"{relic.name} {relic.desc}".lower()
    value = relic.rarity * 12.0
    why = f"rareza {relic.rarity}"

    if avoid_risky_only and (_RISKY.search(text) or relic.id_str in {"2001", "2003"}):
        value -= 90
        why += ", solo risky"

    if _S_TIER.search(text) or relic.id_str == "1008":
        value += 80
        why += ", skill"
    if _ATK.search(text):
        value += 58
        why += ", atk"
    if _DMG.search(text):
        value += 52
    if _ALL_OR_OVERRIDE.search(text) or relic.id_str == "1019":
        value += 56
    if _BARRIER.search(text) or relic.id_str == "1026":
        value += 54

    if _ENEMY_ATK.search(text):
        value += 46
    if _ENEMY_SP.search(text):
        value += 44
    if _SPD.search(text):
        value += 38

    low_hp = 28 if team.min_hp < 75 else 0
    if _POST_BOSS_HEAL.search(text):
        value += 46 + low_hp
        why += ", cura"
    if _BATTLE_HEAL.search(text):
        value += 42 + low_hp
        why += ", cura"
    if _REVIVE.search(text):
        value += 44 + low_hp
    if _MAX_HP.search(text):
        found = re.search(r"(\d+)%", relic.desc)
        value += 26 + (int(found.group(1)) if found else 10)
    if _DMG_CUT.search(text):
        value += 36
    if _SHOP_HEAL.search(text):
        value += 20 + int(low_hp * 0.7)
    if _CLEANSE.search(text):
        value += 24
    if _REFLECT.search(text):
        value += 28

    if _ORE_BONUS.search(text):
        value += 16
    if _REST.search(text):
        value += 18 if team.min_hp < 65 else 6

    owned = any(str(r[1]) == relic.id_str for r in team.owned_relics if isinstance(r, (list, tuple)) and len(r) > 1)
    if owned and _NOT_STACKABLE.search(text):
        value -= 45
        why += ", ya lo tienes"

    return value, why


def rank(relics: list[RelicOption], team: Team, avoid_risky_only: bool = True) -> list[RelicOption]:
    scored = []
    for relic in relics:
        value, _ = score(relic, team, avoid_risky_only)
        relic.score = value
        scored.append(relic)
    return sorted(scored, key=lambda r: r.score, reverse=True)
