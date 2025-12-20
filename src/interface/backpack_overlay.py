import pygame as pg
from src.utils import GameSettings, Position
from src.utils.elements import get_element_icon_sprite
from src.sprites import Sprite
from src.interface.components import Button
from src.core.services import resource_manager, input_manager
from src.data.bag import Bag

class BackpackOverlay:
    def __init__(self, close_callback, bag: Bag | None = None):
        self.visible = False
        self.close_callback = close_callback
        self.bag = bag
        
        # Frame
        self.frame = Sprite("UI/raw/UI_Flat_Frame01a.png", (700, 500))
        
        # Close button (X)
        # Position will be calculated in draw or update relative to frame
        self.close_button = Button(
            "UI/button_x.png", "UI/button_x_hover.png",
            0, 0, 70, 70,
            self.close
        )
        
        try:
            self.font = resource_manager.get_font("Minecraft.ttf", 40)
        except Exception:
            self.font = None
        try:
            self.item_font = resource_manager.get_font("Minecraft.ttf", 22)
        except Exception:
            self.item_font = None
        try:
            self.monster_font = resource_manager.get_font("Minecraft.ttf", 26)
        except Exception:
            self.monster_font = None
        try:
            self.monster_name_font = resource_manager.get_font("Minecraft.ttf", 22)
        except Exception:
            self.monster_name_font = None
        try:
            self.hp_font = resource_manager.get_font("Minecraft.ttf", 16)
        except Exception:
            self.hp_font = None

        self.item_icon_size = (35, 35)
        self.monster_sprite_size = (50, 50)
        self._sprite_cache: dict[tuple[str, tuple[int, int]], Sprite] = {}
        self.banner_sprite = Sprite("UI/raw/UI_Flat_Banner04a.png", (350, 90))
        self.featured_monster_fallback = {
            "name": "Pikachu",
            "level": 25,
            "hp": 85,
            "max_hp": 100,
            "sprite_path": "menu_sprites/menusprite1.png",
        }
        self.fallback_monsters = [self.featured_monster_fallback]
        self.default_items = [
            {"name": "Heal Potion", "count": 0, "sprite_path": "ingame_ui/potion.png"},
            {"name": "Strength Potion", "count": 0, "sprite_path": "ingame_ui/potion.png"},
            {"name": "Defense Potion", "count": 0, "sprite_path": "ingame_ui/potion.png"},
            {"name": "Coins", "count": 0, "sprite_path": "ingame_ui/coin.png"},
            {"name": "Pokeball", "count": 0, "sprite_path": "ingame_ui/ball.png"},
        ]
        self.monster_index = 0
        self.selected_item_name: str | None = None
        self.monster_entry_size = (350, 90)
        self.item_select_sprite = Sprite("UI/raw/UI_Flat_Select01a_1.png", (260, 70))
        self.monster_select_sprite = Sprite("UI/raw/UI_Flat_Select01a_1.png", self.monster_entry_size)
        self.monster_scroll = 0
        self.item_scroll = 0
        self.scroll_step = 30
        self.monster_area_rect = pg.Rect(0, 0, 0, 0)
        self.item_area_rect = pg.Rect(0, 0, 0, 0)

    def set_bag(self, bag: Bag | None) -> None:
        self.bag = bag
        self.selected_item_name = None
        self.monster_index = 0
        self.monster_scroll = 0
        self.item_scroll = 0

    def _get_cached_sprite(self, path: str, size: tuple[int, int]) -> Sprite:
        key = (path, size)
        sprite = self._sprite_cache.get(key)
        if sprite is None:
            sprite = Sprite(path, size)
            self._sprite_cache[key] = sprite
        return sprite

    def _get_monster_entries(self) -> list[dict[str, object]]:
        if self.bag:
            monsters = self.bag.get_monsters()
            if monsters:
                return monsters
            return []
        return self.fallback_monsters

    def _get_selected_monster_entry(self) -> dict[str, object] | None:
        monsters = self._get_monster_entries()
        if not monsters:
            return None
        if self.monster_index >= len(monsters):
            self.monster_index = max(0, len(monsters) - 1)
        return monsters[self.monster_index]

    def _get_inventory_items(self) -> list[dict[str, object]]:
        if self.bag:
            items = self.bag.get_items()
            if items:
                return items
        return self.default_items

    def _advance_monster_selection(self) -> None:
        monsters = self._get_monster_entries()
        if not monsters:
            self.monster_index = 0
            return
        self.monster_index = (self.monster_index + 1) % len(monsters)

    def _set_monster_selection(self, index: int) -> None:
        monsters = self._get_monster_entries()
        if not monsters:
            self.monster_index = 0
            return
        if 0 <= index < len(monsters):
            self.monster_index = index

    def _draw_hp_bar(self, screen: pg.Surface, bar_rect: pg.Rect, ratio: float) -> None:
        ratio = max(0.0, min(1.0, ratio))
        pg.draw.rect(screen, (60, 60, 60), bar_rect, border_radius=6)
        if ratio <= 0:
            return
        fill_width = max(1, int(bar_rect.width * ratio))
        fill_rect = pg.Rect(bar_rect.x, bar_rect.y, fill_width, bar_rect.height)
        pg.draw.rect(screen, (76, 187, 23), fill_rect, border_radius=6)

    def _handle_item_click(self, item: dict[str, object]) -> None:
        item_name = str(item.get("name", ""))
        self.selected_item_name = item_name
        if item_name in {"Heal Potion", "Potion"}:
            self._consume_potion()

    def _consume_potion(self) -> None:
        if not self.bag:
            return
        monster_entry = self._get_selected_monster_entry()
        if not monster_entry:
            return
        if not self.bag.use_item("Heal Potion"):
            if not self.bag.use_item("Potion"):
                return
        current_hp = monster_entry.get("hp", 0)
        max_hp = monster_entry.get("max_hp", 0)
        monster_entry["hp"] = min(current_hp + 10, max_hp)

    def open(self):
        self.visible = True

    def close(self):
        self.visible = False
        if self.close_callback:
            self.close_callback()

    def update(self, dt: float):
        if not self.visible:
            return
        self.close_button.update(dt)

    def draw(self, screen: pg.Surface):
        if not self.visible:
            return

        mouse_pressed = input_manager.mouse_pressed(1)
        mouse_pos = getattr(input_manager, "mouse_pos", pg.mouse.get_pos())
        wheel_delta = getattr(input_manager, "mouse_wheel", 0)

        # Darken background
        dark = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        dark.fill((0, 0, 0, 150))
        screen.blit(dark, (0, 0))

        # Center frame
        frame_w, frame_h = self.frame.image.get_size()
        frame_x = (GameSettings.SCREEN_WIDTH - frame_w) // 2
        frame_y = (GameSettings.SCREEN_HEIGHT - frame_h) // 2
        self.frame.update_pos(Position(frame_x, frame_y))
        self.frame.draw(screen)

        # Title
        title_text = "BAG"
        title_padding = 24
        title_x = frame_x + title_padding
        title_y = frame_y + title_padding
        
        if self.font:
            title_surf = self.font.render(title_text, False, (0, 0, 0))
            screen.blit(title_surf, (title_x, title_y))
        else:
            default_font = pg.font.SysFont(None, 40)
            title_surf = default_font.render(title_text, False, (0, 0, 0))
            screen.blit(title_surf, (title_x, title_y))

        # Close button at top right of the frame
        # Adjust position
        btn_size = 50
        btn_x = frame_x + frame_w - btn_size - 35
        btn_y = frame_y + 20
        self.close_button.hitbox.topleft = (btn_x, btn_y)
        self.close_button.draw(screen)

        # Areas for lists
        monsters = self._get_monster_entries()
        monster_entry_w, monster_entry_h = self.monster_entry_size
        monster_area_x = frame_x + 30
        monster_area_y = frame_y + 110
        monster_area_h = frame_h - 160
        monster_area_rect = pg.Rect(monster_area_x, monster_area_y, monster_entry_w, monster_area_h)
        self.monster_area_rect = monster_area_rect
        monster_spacing = 12
        monster_count = len(monsters)
        monster_content_h = monster_count * (monster_entry_h + monster_spacing) - (monster_spacing if monster_count else 0)
        max_monster_scroll = max(0, monster_content_h - monster_area_h)
        if max_monster_scroll <= 0:
            self.monster_scroll = 0
        else:
            self.monster_scroll = max(0, min(self.monster_scroll, max_monster_scroll))

        items = self._get_inventory_items()
        selection_height = self.item_select_sprite.image.get_height()
        item_area_w = self.item_select_sprite.image.get_width()
        item_area_x = frame_x + frame_w - item_area_w - 40
        item_area_y = monster_area_y
        item_area_h = monster_area_h
        item_area_rect = pg.Rect(item_area_x, item_area_y, item_area_w, item_area_h)
        self.item_area_rect = item_area_rect
        item_spacing = 12
        item_count = len(items)
        item_content_h = item_count * (selection_height + item_spacing) - (item_spacing if item_count else 0)
        max_item_scroll = max(0, item_content_h - item_area_h)
        if max_item_scroll <= 0:
            self.item_scroll = 0
        else:
            self.item_scroll = max(0, min(self.item_scroll, max_item_scroll))

        if wheel_delta:
            if max_monster_scroll > 0 and monster_area_rect.collidepoint(mouse_pos):
                self.monster_scroll = max(0, min(max_monster_scroll, self.monster_scroll - wheel_delta * self.scroll_step))
            elif max_item_scroll > 0 and item_area_rect.collidepoint(mouse_pos):
                self.item_scroll = max(0, min(max_item_scroll, self.item_scroll - wheel_delta * self.scroll_step))

        name_font = self.monster_name_font or pg.font.SysFont(None, 22)
        hp_font = self.hp_font or pg.font.SysFont(None, 16)
        item_font = self.item_font or pg.font.SysFont(None, 22)

        # Draw monster list with clipping
        prev_clip = screen.get_clip()
        screen.set_clip(monster_area_rect)
        start_y = monster_area_y - self.monster_scroll
        monster_stride = monster_entry_h + monster_spacing
        if not monsters:
            fallback_font = self.monster_font or pg.font.SysFont(None, 24)
            msg_surface = fallback_font.render("No monsters", True, (0, 0, 0))
            screen.blit(msg_surface, (monster_area_x, monster_area_y + 10))
        for idx, monster in enumerate(monsters):
            row_y = start_y + idx * monster_stride
            if row_y + monster_entry_h < monster_area_y:
                continue
            if row_y > monster_area_rect.bottom:
                break
            row_rect = pg.Rect(monster_area_x, row_y, monster_entry_w, monster_entry_h)
            if idx == self.monster_index:
                self.monster_select_sprite.update_pos(Position(row_rect.x, row_rect.y))
                self.monster_select_sprite.draw(screen)
            self.banner_sprite.update_pos(Position(row_rect.x, row_rect.y))
            self.banner_sprite.draw(screen)
            sprite = self._get_cached_sprite(monster.get("sprite_path", "menu_sprites/menusprite1.png"), self.monster_sprite_size)
            sprite_x = row_rect.x + 30
            sprite_y = row_rect.y + (monster_entry_h - self.monster_sprite_size[1]) // 2
            sprite.update_pos(Position(sprite_x, sprite_y))
            sprite.draw(screen)

            name_surface = name_font.render(str(monster.get("name", "???")), True, (0, 0, 0))
            name_x = sprite_x + self.monster_sprite_size[0] + 15
            name_y = row_rect.y + 24
            screen.blit(name_surface, (name_x, name_y))
            element_icon = get_element_icon_sprite(monster.get("element"))
            if element_icon:
                icon_x_pos = name_x + name_surface.get_width() + 6
                icon_y_pos = name_y + (name_surface.get_height() - element_icon.rect.height) // 2
                element_icon.update_pos(Position(icon_x_pos, icon_y_pos))
                element_icon.draw(screen)

            level_surface = name_font.render(f"lv{monster.get('level', '?')}", True, (0, 0, 0))
            level_x = row_rect.right - level_surface.get_width() - 15
            bar_y = name_y + name_surface.get_height() + 2
            bar_height = 12
            bar_width = max(10, level_x - name_x - 15)
            max_hp_val = monster.get("max_hp", 0)
            safe_max_hp = max_hp_val if max_hp_val else 1
            current_hp = monster.get("hp", 0)
            bar_rect = pg.Rect(name_x, bar_y, bar_width, bar_height)
            self._draw_hp_bar(screen, bar_rect, current_hp / safe_max_hp)
            level_y = bar_y - 4
            screen.blit(level_surface, (level_x, level_y))

            hp_text = f"{current_hp} / {max_hp_val}"
            hp_surface = hp_font.render(hp_text, True, (0, 0, 0))
            hp_y = bar_y + bar_height + 2
            screen.blit(hp_surface, (name_x, hp_y))

            if mouse_pressed and row_rect.collidepoint(mouse_pos):
                self._set_monster_selection(idx)
        screen.set_clip(prev_clip)

        # Draw item list with clipping
        prev_clip = screen.get_clip()
        screen.set_clip(item_area_rect)
        item_start_y = item_area_y - self.item_scroll
        item_stride = selection_height + item_spacing
        for idx, item in enumerate(items):
            row_y = item_start_y + idx * item_stride
            if row_y + selection_height < item_area_y:
                continue
            if row_y > item_area_rect.bottom:
                break
            row_rect = pg.Rect(item_area_x, row_y, item_area_w, selection_height)
            if self.selected_item_name == item.get("name"):
                self.item_select_sprite.update_pos(Position(row_rect.x, row_rect.y))
                self.item_select_sprite.draw(screen)

            icon_x = row_rect.x + 15
            icon_y = row_rect.y + (selection_height - self.item_icon_size[1]) // 2
            item_sprite = self._get_cached_sprite(item.get("sprite_path", "ingame_ui/ball.png"), self.item_icon_size)
            item_sprite.update_pos(Position(icon_x, icon_y))
            item_sprite.draw(screen)

            text_surface = item_font.render(f"{item.get('name', 'Item')}  x {item.get('count', 0)}", True, (0, 0, 0))
            text_x = icon_x + self.item_icon_size[0] + 15
            text_y = row_rect.y + (selection_height - text_surface.get_height()) // 2
            screen.blit(text_surface, (text_x, text_y))

            if mouse_pressed and row_rect.collidepoint(mouse_pos):
                self._handle_item_click(item)
        screen.set_clip(prev_clip)
