from __future__ import annotations

import random
from copy import deepcopy
from typing import Sequence

_MONSTER_TEMPLATES: list[dict[str, object]] = [
    {
        "name": "Pikachu",
        "hp": 100,
        "max_hp": 100,
        "level": 25,
        "sprite_path": "menu_sprites/menusprite1.png",
    },
    {
        "name": "Charizard",
        "hp": 200,
        "max_hp": 200,
        "level": 36,
        "sprite_path": "menu_sprites/menusprite2.png",
    },
    {
        "name": "Blastoise",
        "hp": 180,
        "max_hp": 180,
        "level": 32,
        "sprite_path": "menu_sprites/menusprite3.png",
    },
    {
        "name": "Venusaur",
        "hp": 160,
        "max_hp": 160,
        "level": 30,
        "sprite_path": "menu_sprites/menusprite4.png",
    },
    {
        "name": "Gengar",
        "hp": 140,
        "max_hp": 140,
        "level": 28,
        "sprite_path": "menu_sprites/menusprite5.png",
    },
    {
        "name": "Dragonite",
        "hp": 220,
        "max_hp": 220,
        "level": 40,
        "sprite_path": "menu_sprites/menusprite6.png",
    },
    {
        "name": "Firetle",
        "hp": 170,
        "max_hp": 170,
        "level": 30,
        "sprite_path": "menu_sprites/menusprite7.png",
    },
    {
        "name": "Firegon",
        "hp": 200,
        "max_hp": 200,
        "level": 35,
        "sprite_path": "menu_sprites/menusprite8.png",
    },
    {
        "name": "Firebos",
        "hp": 230,
        "max_hp": 230,
        "level": 40,
        "sprite_path": "menu_sprites/menusprite9.png",
    },
    {
        "name": "Starrat",
        "hp": 120,
        "max_hp": 120,
        "level": 27,
        "sprite_path": "menu_sprites/menusprite10.png",
    },
    {
        "name": "Lightake",
        "hp": 200,
        "max_hp": 200,
        "level": 35,
        "sprite_path": "menu_sprites/menusprite11.png",
    },
    {
        "name": "Solphen",
        "hp": 180,
        "max_hp": 180,
        "level": 30,
        "sprite_path": "menu_sprites/menusprite12.png",
    },
    {
        "name": "Molphen",
        "hp": 190,
        "max_hp": 190,
        "level": 35,
        "sprite_path": "menu_sprites/menusprite13.png",
    },
    {
        "name": "Golphen",
        "hp": 240,
        "max_hp": 240,
        "level": 43,
        "sprite_path": "menu_sprites/menusprite14.png",
    },
    {
        "name": "Grassit",
        "hp": 130,
        "max_hp": 130,
        "level": 20,
        "sprite_path": "menu_sprites/menusprite15.png",
    },
    {
        "name": "Grassbug",
        "hp": 160,
        "max_hp": 160,
        "level": 37,
        "sprite_path": "menu_sprites/menusprite16.png",
    },
]

_MONSTER_LOOKUP = {entry["name"].lower(): entry for entry in _MONSTER_TEMPLATES}


def list_monster_templates() -> list[dict[str, object]]:
    return [deepcopy(entry) for entry in _MONSTER_TEMPLATES]


def get_monster_template(name: str | None) -> dict[str, object] | None:
    if not name:
        return None
    entry = _MONSTER_LOOKUP.get(str(name).strip().lower())
    if entry is None:
        return None
    return deepcopy(entry)


def get_random_monster_template(names: Sequence[str] | None = None) -> dict[str, object] | None:
    pool: list[dict[str, object]] = []
    if names:
        for name in names:
            entry = _MONSTER_LOOKUP.get(str(name).strip().lower())
            if entry:
                pool.append(entry)
    if not pool:
        pool = _MONSTER_TEMPLATES
    if not pool:
        return None
    return deepcopy(random.choice(pool))


__all__ = [
    "list_monster_templates",
    "get_monster_template",
    "get_random_monster_template",
]
