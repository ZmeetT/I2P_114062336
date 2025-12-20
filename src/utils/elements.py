from __future__ import annotations

from typing import Any

from src.sprites import Sprite

KNOWN_ELEMENTS = {"Grass", "Land", "Light", "Water", "Fire", "Ice"}
NAME_TO_ELEMENT = {
    "pikachu": "Grass",
    "charizard": "Grass",
    "blastoise": "Grass",
    "grassit": "Grass",
    "grassbug": "Grass",
    "venusaur": "Land",
    "gengar": "Land",
    "dragonite": "Ice",
    "firetle": "Fire",
    "firegon": "Fire",
    "firebos": "Fire",
    "solphen": "Water",
    "molphen": "Water",
    "golphen": "Water",
    "lightake": "Light",
    "starrat": "Light",
}
ELEMENT_CYCLE = ("Water", "Fire", "Grass", "Land", "Light")
ELEMENT_STRENGTH = {
    ELEMENT_CYCLE[idx]: ELEMENT_CYCLE[(idx + 1) % len(ELEMENT_CYCLE)] for idx in range(len(ELEMENT_CYCLE))
}
ELEMENT_DAMAGE_BONUS = 20
ELEMENT_ICON_PATHS = {
    "Grass": "Elements/Grass.png",
    "Land": "Elements/Land.png",
    "Light": "Elements/Light.png",
    "Water": "Elements/Water.png",
    "Fire": "Elements/Fire.png",
    "Ice": "Elements/Ice.png",
}
_ELEMENT_ICON_CACHE: dict[tuple[str, tuple[int, int]], Sprite] = {}


def normalize_element(value: Any | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    normalized = text[0].upper() + text[1:].lower()
    if normalized not in KNOWN_ELEMENTS:
        return None
    return normalized


def infer_element_from_name(name: Any | None) -> str | None:
    if name is None:
        return None
    key = str(name).strip().lower()
    if not key:
        return None
    return NAME_TO_ELEMENT.get(key)


def ensure_monster_element(monster: dict[str, object] | None) -> str | None:
    if not monster:
        return None
    element = normalize_element(monster.get("element"))
    if not element:
        element = infer_element_from_name(monster.get("name"))
    if element:
        monster["element"] = element
    elif "element" in monster:
        monster.pop("element", None)
    return element


def get_monster_element(monster: dict[str, object] | None) -> str | None:
    if not monster:
        return None
    element = normalize_element(monster.get("element"))
    if element:
        return element
    return ensure_monster_element(monster)


def is_strong_against(attacker_element: Any | None, defender_element: Any | None) -> bool:
    attacker = normalize_element(attacker_element)
    defender = normalize_element(defender_element)
    if not attacker or not defender:
        return False
    target = ELEMENT_STRENGTH.get(attacker)
    return target == defender


def get_element_icon_path(element: Any | None) -> str | None:
    normalized = normalize_element(element)
    if not normalized:
        return None
    return ELEMENT_ICON_PATHS.get(normalized)


def get_element_icon_sprite(element: Any | None, size: tuple[int, int] = (30, 30)) -> Sprite | None:
    path = get_element_icon_path(element)
    if not path:
        return None
    key = (path, size)
    sprite = _ELEMENT_ICON_CACHE.get(key)
    if sprite is None:
        sprite = Sprite(path, size)
        _ELEMENT_ICON_CACHE[key] = sprite
    return sprite


__all__ = [
    "KNOWN_ELEMENTS",
    "ELEMENT_CYCLE",
    "ELEMENT_STRENGTH",
    "ELEMENT_DAMAGE_BONUS",
    "ELEMENT_ICON_PATHS",
    "NAME_TO_ELEMENT",
    "normalize_element",
    "infer_element_from_name",
    "ensure_monster_element",
    "get_monster_element",
    "is_strong_against",
    "get_element_icon_path",
    "get_element_icon_sprite",
]
