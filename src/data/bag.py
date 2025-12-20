import pygame as pg
import json
from src.utils import GameSettings
from src.utils.elements import ensure_monster_element
from src.utils.definition import Monster, Item


class Bag:
    _monsters_data: list[Monster]
    _items_data: list[Item]

    def __init__(self, monsters_data: list[Monster] | None = None, items_data: list[Item] | None = None):
        self._monsters_data = monsters_data if monsters_data else []
        for monster in self._monsters_data:
            ensure_monster_element(monster)
        self._items_data = items_data if items_data else []

    def update(self, dt: float):
        pass

    def draw(self, screen: pg.Surface):
        pass

    def get_monsters(self) -> list[Monster]:
        return self._monsters_data

    def get_items(self) -> list[Item]:
        return self._items_data

    def get_monster(self, index: int) -> Monster | None:
        if 0 <= index < len(self._monsters_data):
            return self._monsters_data[index]
        return None

    def find_item(self, name: str) -> Item | None:
        target = name.lower()
        for item in self._items_data:
            if item.get("name", "").lower() == target:
                return item
        return None

    def get_item_count(self, name: str) -> int:
        item = self.find_item(name)
        if item is None:
            return 0
        return int(item.get("count", 0))

    def remove_item(self, name: str, amount: int = 1) -> bool:
        if amount <= 0:
            return False
        item = self.find_item(name)
        if item is None or int(item.get("count", 0)) < amount:
            return False
        item["count"] = int(item.get("count", 0)) - amount
        if item["count"] <= 0:
            try:
                self._items_data.remove(item)
            except ValueError:
                pass
        return True

    def use_item(self, name: str, amount: int = 1) -> bool:
        if amount <= 0:
            return False
        item = self.find_item(name)
        if item is None or item.get("count", 0) < amount:
            return False
        item["count"] -= amount
        if item["count"] <= 0:
            try:
                self._items_data.remove(item)
            except ValueError:
                pass
        return True

    def add_item(self, name: str, amount: int = 1, sprite_path: str | None = None) -> None:
        if amount <= 0:
            return
        item = self.find_item(name)
        if item is not None:
            item["count"] = item.get("count", 0) + amount
            if sprite_path and not item.get("sprite_path"):
                item["sprite_path"] = sprite_path
            return
        self._items_data.append(
            {
                "name": name,
                "count": amount,
                "sprite_path": sprite_path or "",
            }
        )

    def add_coins(self, amount: int) -> None:
        if amount <= 0:
            return
        self.add_item("Coins", amount, "ingame_ui/coin.png")

    def spend_coins(self, amount: int) -> bool:
        if amount <= 0:
            return True
        coin_entry = self.find_item("Coins")
        if coin_entry is None or int(coin_entry.get("count", 0)) < amount:
            return False
        coin_entry["count"] = int(coin_entry.get("count", 0)) - amount
        if coin_entry["count"] <= 0:
            try:
                self._items_data.remove(coin_entry)
            except ValueError:
                pass
        return True

    def add_monster(self, monster: Monster | None) -> None:
        if not monster:
            return
        new_monster = dict(monster)
        ensure_monster_element(new_monster)
        self._monsters_data.append(new_monster)

    def to_dict(self) -> dict[str, object]:
        return {
            "monsters": list(self._monsters_data),
            "items": list(self._items_data)
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Bag":
        monsters = data.get("monsters") or []
        items = data.get("items") or []
        bag = cls(monsters, items)
        return bag