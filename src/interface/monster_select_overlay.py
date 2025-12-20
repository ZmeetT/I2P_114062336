from __future__ import annotations

import pygame as pg
from typing import Callable

from src.core.services import input_manager, resource_manager
from src.data.bag import Bag
from src.interface.components import Button
from src.sprites import Sprite
from src.utils import GameSettings, Position
from src.utils.elements import get_element_icon_sprite


class MonsterSelectOverlay:
    def __init__(self, on_select: Callable[[dict[str, object]], None] | None = None, bag: Bag | None = None) -> None:
        self.visible = False
        self.on_select = on_select
        self.bag = bag
        self.frame = Sprite("UI/raw/UI_Flat_Frame01a.png", (700, 500))
        self.close_button = Button(
            "UI/button_x.png",
            "UI/button_x_hover.png",
            0,
            0,
            50,
            50,
            self.close,
        )
        try:
            self.title_font = resource_manager.get_font("Minecraft.ttf", 36)
        except Exception:
            self.title_font = None
        try:
            self.entry_font = resource_manager.get_font("Minecraft.ttf", 24)
        except Exception:
            self.entry_font = None
        try:
            self.hp_font = resource_manager.get_font("Minecraft.ttf", 18)
        except Exception:
            self.hp_font = None
        self.selector_sprite = Sprite("UI/raw/UI_Flat_Select01a_1.png", (360, 90))
        self.banner_sprite = Sprite("UI/raw/UI_Flat_Banner04a.png", (360, 90))
        self.monster_sprite_size = (60, 60)
        self.scroll = 0
        self.scroll_step = 30
        self.list_area_rect = pg.Rect(0, 0, 0, 0)
        self.monster_spacing = 12
        self._sprite_cache: dict[str, Sprite] = {}
        self._allow_selection = False

    def set_bag(self, bag: Bag | None) -> None:
        self.bag = bag

    def open(self) -> None:
        if not self.bag:
            return
        self.visible = True
        self.scroll = 0
        self._allow_selection = False

    def close(self) -> None:
        self.visible = False
        self._allow_selection = False

    def update(self, dt: float) -> None:
        if not self.visible:
            return
        self.close_button.update(dt)
        if not self._allow_selection and not input_manager.mouse_pressed(1):
            self._allow_selection = True
        if input_manager.key_pressed(pg.K_ESCAPE):
            self.close()

    def draw(self, screen: pg.Surface) -> None:
        if not self.visible:
            return
        dark = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        dark.fill((0, 0, 0, 160))
        screen.blit(dark, (0, 0))

        frame_w, frame_h = self.frame.image.get_size()
        frame_x = (GameSettings.SCREEN_WIDTH - frame_w) // 2
        frame_y = (GameSettings.SCREEN_HEIGHT - frame_h) // 2
        self.frame.update_pos(Position(frame_x, frame_y))
        self.frame.draw(screen)

        title_font = self.title_font or pg.font.SysFont(None, 36)
        title_surface = title_font.render("SELECT POKEMON", True, (0, 0, 0))
        screen.blit(title_surface, (frame_x + 28, frame_y + 24))

        btn_x = frame_x + frame_w - self.close_button.hitbox.width - 30
        btn_y = frame_y + 20
        self.close_button.hitbox.topleft = (btn_x, btn_y)
        self.close_button.draw(screen)

        list_x = frame_x + 40
        list_y = frame_y + 100
        list_w = frame_w - 80
        list_h = frame_h - 140
        list_rect = pg.Rect(list_x, list_y, list_w, list_h)
        self.list_area_rect = list_rect

        monsters = self._get_monsters()
        entry_h = self.selector_sprite.image.get_height()
        total_h = max(0, len(monsters) * (entry_h + self.monster_spacing) - self.monster_spacing)
        max_scroll = max(0, total_h - list_h)
        self.scroll = max(0, min(self.scroll, max_scroll))

        wheel_delta = getattr(input_manager, "mouse_wheel", 0)
        mouse_pos = getattr(input_manager, "mouse_pos", pg.mouse.get_pos())
        if wheel_delta and list_rect.collidepoint(mouse_pos):
            self.scroll = max(0, min(max_scroll, self.scroll - wheel_delta * self.scroll_step))

        mouse_pressed = input_manager.mouse_pressed(1)
        prev_clip = screen.get_clip()
        screen.set_clip(list_rect)
        start_y = list_y - self.scroll
        name_font = self.entry_font or pg.font.SysFont(None, 24)
        hp_font = self.hp_font or pg.font.SysFont(None, 18)
        for idx, monster in enumerate(monsters):
            row_y = start_y + idx * (entry_h + self.monster_spacing)
            if row_y + entry_h < list_y:
                continue
            if row_y > list_rect.bottom:
                break
            row_rect = pg.Rect(list_x, row_y, list_w, entry_h)
            selector_rect = pg.Rect(row_rect.x, row_rect.y, self.selector_sprite.image.get_width(), entry_h)
            if selector_rect.width < row_rect.width:
                selector_rect.width = row_rect.width
            hover = row_rect.collidepoint(mouse_pos)
            if hover:
                self.selector_sprite.update_pos(Position(selector_rect.x, selector_rect.y))
                self.selector_sprite.draw(screen)
            self.banner_sprite.update_pos(Position(selector_rect.x, selector_rect.y))
            self.banner_sprite.draw(screen)

            sprite = self._get_monster_sprite(monster)
            icon_x = selector_rect.x + 24
            icon_y = selector_rect.y + (entry_h - self.monster_sprite_size[1]) // 2
            sprite.update_pos(Position(icon_x, icon_y))
            sprite.draw(screen)

            name = str(monster.get("name", "???"))
            name_surface = name_font.render(name, True, (0, 0, 0))
            name_x = icon_x + self.monster_sprite_size[0] + 16
            name_y = selector_rect.y + 18
            screen.blit(name_surface, (name_x, name_y))
            element_icon = get_element_icon_sprite(monster.get("element"))
            if element_icon:
                icon_x_pos = name_x + name_surface.get_width() + 6
                icon_y_pos = name_y + (name_surface.get_height() - element_icon.rect.height) // 2
                element_icon.update_pos(Position(icon_x_pos, icon_y_pos))
                element_icon.draw(screen)

            level_surface = name_font.render(f"lv{monster.get('level', '?')}", True, (0, 0, 0))
            banner_width = self.banner_sprite.image.get_width()
            level_x = selector_rect.x + banner_width - level_surface.get_width() - 24
            level_y = name_y
            screen.blit(level_surface, (level_x, level_y))

            bar_y = name_y + name_surface.get_height() + 6
            max_available = max(60, level_x - name_x - 20)
            bar_width = min(140, max_available)
            bar_rect = pg.Rect(name_x, bar_y, bar_width, 12)
            self._draw_hp_bar(screen, bar_rect, monster)

            hp_text = f"{monster.get('hp', 0)} / {monster.get('max_hp', 0)}"
            hp_surface = hp_font.render(hp_text, True, (0, 0, 0))
            hp_y = bar_rect.y + bar_rect.height + 4
            screen.blit(hp_surface, (name_x, hp_y))

            if self._allow_selection and mouse_pressed and row_rect.collidepoint(mouse_pos):
                self._select_monster(monster)
        if not monsters:
            fallback_font = self.entry_font or pg.font.SysFont(None, 24)
            msg = fallback_font.render("No monsters available", True, (0, 0, 0))
            screen.blit(msg, (list_x + 10, list_y + 10))
        screen.set_clip(prev_clip)

    def _get_monsters(self) -> list[dict[str, object]]:
        if self.bag:
            data = self.bag.get_monsters()
            if data:
                return data
        return []

    def _get_monster_sprite(self, monster: dict[str, object]) -> Sprite:
        path = monster.get("sprite_path", "menu_sprites/menusprite1.png")
        key = f"{path}_{self.monster_sprite_size[0]}x{self.monster_sprite_size[1]}"
        sprite = self._sprite_cache.get(key)
        if sprite is None:
            sprite = Sprite(path, self.monster_sprite_size)
            self._sprite_cache[key] = sprite
        return sprite

    def _draw_hp_bar(self, screen: pg.Surface, rect: pg.Rect, monster: dict[str, object]) -> None:
        pg.draw.rect(screen, (80, 80, 80), rect, border_radius=6)
        max_hp = monster.get("max_hp", 1) or 1
        hp = max(0, min(monster.get("hp", 0), max_hp))
        ratio = hp / max_hp
        if ratio <= 0:
            return
        fill_rect = rect.copy()
        fill_rect.width = max(4, int(rect.width * ratio))
        pg.draw.rect(screen, (82, 193, 35), fill_rect, border_radius=6)

    def _select_monster(self, monster: dict[str, object]) -> None:
        if self.on_select:
            try:
                self.on_select(monster)
            except Exception:
                pass
        self.close()
