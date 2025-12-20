from __future__ import annotations

import copy
import random
from typing import Callable

import pygame as pg

from src.core.services import input_manager, resource_manager
from src.data.bag import Bag
from src.interface.components import Button
from src.sprites import Sprite
from src.utils import GameSettings, Position
from src.utils.elements import ensure_monster_element, get_element_icon_sprite


class ShopOverlay:
    def __init__(self, close_callback: Callable[[], None] | None = None, bag: Bag | None = None) -> None:
        self.visible = False
        self.close_callback = close_callback
        self.bag = bag
        self.frame = Sprite("UI/raw/UI_Flat_Frame02a.png", (780, 520))
        self.close_button = Button(
            "UI/button_x.png",
            "UI/button_x_hover.png",
            0,
            0,
            60,
            60,
            self.close,
        )
        self.refresh_button = Button(
            "UI/raw/UI_Flat_Button01a_3.png",
            "UI/raw/UI_Flat_Button01a_4.png",
            0,
            0,
            55,
            55,
            self._manual_refresh,
        )
        try:
            self.title_font = resource_manager.get_font("Minecraft.ttf", 42)
        except Exception:
            self.title_font = None
        try:
            self.body_font = resource_manager.get_font("Minecraft.ttf", 24)
        except Exception:
            self.body_font = None
        try:
            self.small_font = resource_manager.get_font("Minecraft.ttf", 20)
        except Exception:
            self.small_font = None
        try:
            self.coins_font = resource_manager.get_font("Minecraft.ttf", 30)
        except Exception:
            self.coins_font = None

        self.banner_texture_path = "UI/raw/UI_Flat_Banner04a.png"
        self._banner_cache: dict[tuple[int, int], Sprite] = {}
        self.buy_button_size = (40, 40)
        self.buy_button_default = Sprite("UI/button_shop.png", self.buy_button_size)
        self.buy_button_hover = Sprite("UI/button_shop_hover.png", self.buy_button_size)
        self.sell_button_size = self.buy_button_size
        self.sell_button_default = Sprite("UI/button_shop.png", self.sell_button_size)
        self.sell_button_hover = Sprite("UI/button_shop_hover.png", self.sell_button_size)
        self.coin_icon = Sprite("ingame_ui/coin.png", (30, 30))
        self.coin_banner = Sprite("UI/raw/UI_Flat_InputField01a.png", (150, 50))
        self.price_coin_icon = Sprite("ingame_ui/coin.png", (22, 22))

        self._sprite_cache: dict[tuple[str, tuple[int, int]], Sprite] = {}
        self._base_prices: dict[str, int] = {}
        self.catalog = self._build_catalog()
        self.stock: list[dict[str, object]] = []
        self.max_visible_stock = 5
        self.refresh_interval = 300.0  # 5 minutes
        self._time_since_refresh = 0.0
        self._status_message = ""
        self._status_timer = 0.0
        self._rng = random.Random()
        self._refresh_stock(force=True)

    def set_bag(self, bag: Bag | None) -> None:
        self.bag = bag

    def open(self) -> None:
        if not self.stock:
            self._refresh_stock(force=True)
        self.visible = True

    def close(self) -> None:
        self.visible = False
        if self.close_callback:
            self.close_callback()

    def update(self, dt: float) -> None:
        if self.refresh_interval > 0:
            self._time_since_refresh = min(self.refresh_interval, self._time_since_refresh + dt)
            if self._time_since_refresh >= self.refresh_interval:
                self._refresh_stock()
        if self._status_timer > 0:
            self._status_timer = max(0.0, self._status_timer - dt)
            if self._status_timer == 0:
                self._status_message = ""
        if not self.visible:
            return
        self.close_button.update(dt)
        self.refresh_button.update(dt)
        if input_manager.key_pressed(pg.K_ESCAPE):
            self.close()

    def draw(self, screen: pg.Surface) -> None:
        if not self.visible:
            return
        overlay = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        overlay.fill((0, 0, 0, 185))
        screen.blit(overlay, (0, 0))

        frame_w, frame_h = self.frame.image.get_size()
        frame_x = (GameSettings.SCREEN_WIDTH - frame_w) // 2
        frame_y = (GameSettings.SCREEN_HEIGHT - frame_h) // 2
        self.frame.update_pos(Position(frame_x, frame_y))
        self.frame.draw(screen)

        title_font = self.title_font or pg.font.SysFont(None, 40)
        body_font = self.body_font or pg.font.SysFont(None, 22)
        small_font = self.small_font or pg.font.SysFont(None, 18)

        title_surface = title_font.render("SHOP", True, (0, 0, 0))
        screen.blit(title_surface, (frame_x + 30, frame_y + 25))

        coins = self._get_coin_count()
        banner_w, banner_h = self.coin_banner.image.get_size()
        banner_x = frame_x + 200
        banner_y = frame_y + 18
        self.coin_banner.update_pos(Position(banner_x, banner_y))
        self.coin_banner.draw(screen)
        icon_w, icon_h = self.coin_icon.image.get_size()
        icon_x = banner_x + 12
        icon_y = banner_y + (banner_h - icon_h) // 2
        self.coin_icon.update_pos(Position(icon_x, icon_y))
        self.coin_icon.draw(screen)
        coins_font = self.coins_font or body_font
        coins_surface = coins_font.render(f"{coins}", True, (30, 30, 30))
        text_x = self.coin_icon.rect.right + 12
        text_y = banner_y + (banner_h - coins_surface.get_height()) // 2
        screen.blit(coins_surface, (text_x, text_y))

        countdown = max(0.0, self.refresh_interval - self._time_since_refresh)
        minutes = int(countdown) // 60
        seconds = int(countdown) % 60
        countdown_surface = small_font.render(f"Refresh in {minutes:02d}:{seconds:02d}", True, (50, 50, 50))

        self.refresh_button.hitbox.topleft = (frame_x + frame_w - 150, frame_y + 22)
        self.close_button.hitbox.topleft = (frame_x + frame_w - 80, frame_y + 20)
        self.refresh_button.draw(screen)
        screen.blit(countdown_surface, (self.refresh_button.hitbox.x - 115, self.refresh_button.hitbox.y + 18))
        self.close_button.draw(screen)

        mouse_pressed = input_manager.mouse_pressed(1)
        mouse_pos = input_manager.mouse_pos
        content_margin = 30
        column_gap = 30
        content_y = frame_y + 100
        content_h = frame_h - 170
        column_width = (frame_w - content_margin * 2 - column_gap) // 2
        stock_area = pg.Rect(frame_x + content_margin, content_y, column_width, content_h)
        sell_area = pg.Rect(stock_area.right + column_gap, content_y, column_width, content_h)
        buy_header_surface = body_font.render("Buy", True, (0, 0, 0))
        screen.blit(buy_header_surface, (stock_area.x, stock_area.y - 30))
        self._draw_stock(screen, stock_area, mouse_pressed, mouse_pos, body_font, small_font)
        self._draw_sell_panel(screen, sell_area, mouse_pressed, mouse_pos, body_font, small_font)

        if self._status_message:
            is_refresh_msg = self._status_message.lower() == "shelf refreshed"
            status_color = (200, 40, 40) if is_refresh_msg else (20, 20, 20)
            status_surface = body_font.render(self._status_message, True, status_color)
            if is_refresh_msg:
                status_x = frame_x + (frame_w - status_surface.get_width()) // 2
                status_y = frame_y - status_surface.get_height() - 14
            else:
                status_x = frame_x + (frame_w - status_surface.get_width()) // 2
                status_y = frame_y + frame_h - status_surface.get_height() - 20
            screen.blit(status_surface, (status_x, status_y))

    def _draw_stock(
        self,
        screen: pg.Surface,
        area: pg.Rect,
        mouse_pressed: bool,
        mouse_pos: tuple[int, int],
        body_font: pg.font.Font,
        small_font: pg.font.Font,
    ) -> None:
        row_h = 72
        spacing = 10
        for idx, entry in enumerate(self.stock[: self.max_visible_stock]):
            row_y = area.y + idx * (row_h + spacing)
            row_rect = pg.Rect(area.x, row_y, area.width, row_h)
            self._draw_banner_row(screen, row_rect)
            icon_rect = pg.Rect(row_rect.x + 30, row_rect.y + 20, 38, 38)
            self._draw_icon(screen, entry.get("sprite_path", ""), icon_rect.size, icon_rect.topleft)
            name = str(entry.get("name", "Mystery"))
            price = int(entry.get("price", 0))
            #details = entry.get("description", "")
            quantity = int(entry.get("quantity", 1)) if entry.get("type") == "item" else None

            name_surface = body_font.render(name, True, (0, 0, 0))
            name_x = icon_rect.right + 12
            name_y = row_rect.y + 25
            screen.blit(name_surface, (name_x, name_y))
            element_icon = None
            if entry.get("type") == "monster":
                element_icon = get_element_icon_sprite(entry.get("element"))
            if element_icon:
                icon_x = name_x + name_surface.get_width() + 6
                icon_y = name_y + (name_surface.get_height() - element_icon.rect.height) // 2
                element_icon.update_pos(Position(icon_x, icon_y))
                element_icon.draw(screen)
            if quantity is not None and quantity > 1:
                qty_surface = small_font.render(f"x{quantity}", True, (70, 70, 70))
                screen.blit(qty_surface, (icon_rect.right + 15, row_rect.y + 47))
            '''if details:
                detail_surface = small_font.render(details, True, (80, 80, 80))
                screen.blit(detail_surface, (icon_rect.right + 80, row_rect.y + 38))'''
            price_surface = body_font.render(f"{price}", True, (10, 10, 10))
            p_icon_w, p_icon_h = self.price_coin_icon.image.get_size()
            total_price_w = p_icon_w + 6 + price_surface.get_width()
            price_x = row_rect.right - self.buy_button_size[0] - 20 - total_price_w
            price_y = row_rect.y + (row_h - price_surface.get_height()) // 2
            coin_y = row_rect.y + (row_h - p_icon_h) // 2 - 4
            self.price_coin_icon.update_pos(Position(price_x, coin_y))
            self.price_coin_icon.draw(screen)
            screen.blit(price_surface, (price_x + p_icon_w + 6, price_y-3))

            sold_out = bool(entry.get("sold_out"))
            if sold_out:
                dim_surface = pg.Surface(row_rect.size, pg.SRCALPHA)
                dim_surface.fill((0, 0, 0, 140))
                screen.blit(dim_surface, row_rect.topleft)
                sold_surface = body_font.render("SOLD OUT", True, (220, 60, 60))
                sold_x = row_rect.x + (row_rect.width - sold_surface.get_width()) // 2
                sold_y = row_rect.y + (row_rect.height - sold_surface.get_height()) // 2
                screen.blit(sold_surface, (sold_x, sold_y))
                continue

            buy_rect = pg.Rect(
                row_rect.right - self.buy_button_size[0] - 18,
                row_rect.y + (row_h - self.buy_button_size[1]) // 2,
                *self.buy_button_size,
            )
            clicked = self._draw_sprite_button(
                screen,
                buy_rect,
                self.buy_button_default,
                self.buy_button_hover,
                "",
                small_font,
                mouse_pos,
                mouse_pressed,
            )
            if clicked:
                self._attempt_purchase(entry)

    def _draw_sell_panel(
        self,
        screen: pg.Surface,
        area: pg.Rect,
        mouse_pressed: bool,
        mouse_pos: tuple[int, int],
        body_font: pg.font.Font,
        small_font: pg.font.Font,
    ) -> None:
        header_surface = body_font.render("Sell", True, (0, 0, 0))
        screen.blit(header_surface, (area.x, area.y - 30))
        if not self.bag:
            return
        sellables = [item for item in self.bag.get_items() if item.get("name", "").lower() != "coins"]
        if not sellables:
            info_surface = small_font.render("No items to sell.", True, (60, 60, 60))
            screen.blit(info_surface, (area.x, area.y))
            return
        row_h = 72
        spacing = 10
        max_rows = min(len(sellables), self.max_visible_stock)
        candy_entry = next((item for item in sellables if str(item.get("name", "")).lower() == "candy"), None)
        visible_items = list(sellables[:max_rows])
        if candy_entry and candy_entry not in visible_items:
            if visible_items:
                visible_items[-1] = candy_entry
            else:
                visible_items.append(candy_entry)
        for idx, item in enumerate(visible_items):
            row_y = area.y + idx * (row_h + spacing)
            row_rect = pg.Rect(area.x, row_y, area.width, row_h)
            self._draw_banner_row(screen, row_rect)
            icon_rect = pg.Rect(row_rect.x + 30, row_rect.y + 20, 38, 38)
            self._draw_icon(screen, item.get("sprite_path", "ingame_ui/ball.png"), icon_rect.size, icon_rect.topleft)
            name_surface = body_font.render(str(item.get("name", "Item")), True, (0, 0, 0))
            screen.blit(name_surface, (icon_rect.right + 12, row_rect.y + 20))
            count_surface = small_font.render(f"x{item.get('count', 0)}", True, (80, 80, 80))
            screen.blit(count_surface, (icon_rect.right + 12, row_rect.y + 45))
            price = self._get_sell_price(str(item.get("name", "")))
            price_surface = body_font.render(f"{price}", True, (30, 30, 30))
            p_icon_w, p_icon_h = self.price_coin_icon.image.get_size()
            total_price_w = p_icon_w + 6 + price_surface.get_width()
            price_x = row_rect.right - self.sell_button_size[0] - 20 - total_price_w
            price_y = row_rect.y + (row_h - price_surface.get_height()) // 2
            coin_y = row_rect.y + (row_h - p_icon_h) // 2 - 4
            self.price_coin_icon.update_pos(Position(price_x, coin_y))
            self.price_coin_icon.draw(screen)
            screen.blit(price_surface, (price_x + p_icon_w + 6, price_y-3))
            sell_rect = pg.Rect(
                row_rect.right - self.sell_button_size[0] - 18,
                row_rect.y + (row_h - self.sell_button_size[1]) // 2,
                *self.sell_button_size,
            )
            clicked = self._draw_sprite_button(
                screen,
                sell_rect,
                self.sell_button_default,
                self.sell_button_hover,
                "",
                small_font,
                mouse_pos,
                mouse_pressed,
            )
            if clicked:
                self._sell_item(str(item.get("name", "")), price)

    def _draw_banner_row(self, screen: pg.Surface, rect: pg.Rect) -> None:
        banner = self._get_banner_sprite(rect.width, rect.height)
        banner.update_pos(Position(rect.x, rect.y))
        banner.draw(screen)

    def _get_banner_sprite(self, width: int, height: int) -> Sprite:
        key = (width, height)
        sprite = self._banner_cache.get(key)
        if sprite is None:
            sprite = Sprite(self.banner_texture_path, (width, height))
            self._banner_cache[key] = sprite
        return sprite

    def _draw_sprite_button(
        self,
        screen: pg.Surface,
        rect: pg.Rect,
        default_sprite: Sprite,
        hover_sprite: Sprite,
        label: str,
        label_font: pg.font.Font,
        mouse_pos: tuple[int, int],
        mouse_pressed: bool,
    ) -> bool:
        hovered = rect.collidepoint(mouse_pos)
        sprite = hover_sprite if hovered else default_sprite
        sprite.update_pos(Position(rect.x, rect.y))
        sprite.draw(screen)
        if label:
            font = label_font or pg.font.SysFont(None, 18)
            text_surface = font.render(label, True, (0, 0, 0))
            text_x = rect.x + (rect.width - text_surface.get_width()) // 2
            text_y = rect.y + (rect.height - text_surface.get_height()) // 2
            screen.blit(text_surface, (text_x, text_y))
        return hovered and mouse_pressed

    def _draw_icon(self, screen: pg.Surface, sprite_path: str, size: tuple[int, int], topleft: tuple[int, int]) -> None:
        key = (sprite_path, size)
        sprite = self._sprite_cache.get(key)
        if sprite is None:
            sprite = Sprite(sprite_path or "ingame_ui/ball.png", size)
            self._sprite_cache[key] = sprite
        sprite.update_pos(Position(topleft[0], topleft[1]))
        sprite.draw(screen)

    def _attempt_purchase(self, entry: dict[str, object]) -> None:
        if not self.bag:
            return
        if entry.get("sold_out"):
            self._set_status_message("Item sold out.")
            return
        price = int(entry.get("price", 0))
        if price <= 0:
            self._set_status_message("Cannot purchase this item right now.")
            return
        if not self.bag.spend_coins(price):
            self._set_status_message("Not enough coins.")
            return
        entry_type = entry.get("type")
        if entry_type == "monster":
            monster_data = copy.deepcopy(entry.get("monster", {}))
            if monster_data:
                if entry.get("element") and not monster_data.get("element"):
                    monster_data["element"] = entry.get("element")
                self.bag.add_monster(monster_data)
                entry["sold_out"] = True
                self._set_status_message(f"Recruited {entry.get('name', 'ally')}!")
                return
        else:
            quantity = int(entry.get("quantity", 1))
            sprite_path = str(entry.get("sprite_path", ""))
            self.bag.add_item(str(entry.get("name", "Item")), max(1, quantity), sprite_path)
            entry["sold_out"] = True
            self._set_status_message(f"Purchased {entry.get('name', 'item')}")

    def _sell_item(self, item_name: str, price: int) -> None:
        if not self.bag:
            return
        if not self.bag.remove_item(item_name, 1):
            self._set_status_message("You do not have that item.")
            return
        self.bag.add_coins(price)
        self._set_status_message(f"Sold {item_name}")

    def _refresh_stock(self, force: bool = False) -> None:
        self._time_since_refresh = 0.0
        limit = min(self.max_visible_stock, len(self.catalog))
        if limit <= 0:
            self.stock = []
            return
        if limit == len(self.catalog):
            selected = [copy.deepcopy(entry) for entry in self.catalog]
        else:
            selected = [copy.deepcopy(entry) for entry in self._rng.sample(self.catalog, limit)]
        self.stock = selected
        if self.visible:
            self._set_status_message("Shelf refreshed")

    def _manual_refresh(self) -> None:
        self._refresh_stock(force=True)

    def _set_status_message(self, text: str, duration: float = 2.5) -> None:
        self._status_message = text
        self._status_timer = duration

    def _get_coin_count(self) -> int:
        if not self.bag:
            return 0
        return self.bag.get_item_count("Coins")

    def _build_catalog(self) -> list[dict[str, object]]:
        catalog: list[dict[str, object]] = []
        def register(entry: dict[str, object]) -> None:
            catalog.append(entry)
            name = str(entry.get("name", ""))
            price = int(entry.get("price", 0))
            if name:
                key = name.lower()
                prev = self._base_prices.get(key)
                if prev is None or price > prev:
                    self._base_prices[key] = price
        register(
            {
                "id": "heal_potion",
                "name": "Heal Potion",
                "type": "item",
                "price": 25,
                "quantity": 1,
                "sprite_path": "ingame_ui/potion.png",
                #"description": "Restore HP",
            }
        )
        register(
            {
                "id": "heal_potion_pack",
                "name": "Heal Potion",
                "type": "item",
                "price": 110,
                "quantity": 5,
                "sprite_path": "ingame_ui/potion.png",
                #"description": "Five-pack bundle",
            }
        )
        register(
            {
                "id": "strength_potion",
                "name": "Strength Potion",
                "type": "item",
                "price": 80,
                "quantity": 1,
                "sprite_path": "ingame_ui/potion.png",
                #"description": "Boost attack",
            }
        )
        register(
            {
                "id": "defense_potion",
                "name": "Defense Potion",
                "type": "item",
                "price": 80,
                "quantity": 1,
                "sprite_path": "ingame_ui/potion.png",
                #"description": "Boost defense",
            }
        )
        register(
            {
                "id": "pokeball",
                "name": "Pokeball",
                "type": "item",
                "price": 35,
                "quantity": 1,
                "sprite_path": "ingame_ui/ball.png",
                #"description": "Standard capture ball",
            }
        )
        register(
            {
                "id": "pokeball_bundle",
                "name": "Pokeball",
                "type": "item",
                "price": 95,
                "quantity": 3,
                "sprite_path": "ingame_ui/ball.png",
                #"description": "Three balls discounted",
            }
        )
        register(
            {
                "id": "candy",
                "name": "Candy",
                "type": "item",
                "price": 120,
                "quantity": 1,
                "sprite_path": "ingame_ui/options6.png",
                #"description": "Instant level boost",
            }
        )
        register(
            {
                "id": "energy_candy",
                "name": "Candy",
                "type": "item",
                "price": 180,
                "quantity": 2,
                "sprite_path": "ingame_ui/options6.png",
                #"description": "Double treat pack",
            }
        )
        monsters = [
            {
                "name": "Pikachu",
                "hp": 80,
                "max_hp": 80,
                "level": 20,
                "sprite_path": "menu_sprites/menusprite1.png",
            },
            {
                "name": "Charizard",
                "hp": 150,
                "max_hp": 150,
                "level": 34,
                "sprite_path": "menu_sprites/menusprite2.png",
            },
            {
                "name": "Blastoise",
                "hp": 140,
                "max_hp": 160,
                "level": 32,
                "sprite_path": "menu_sprites/menusprite3.png",
            },
            {
                "name": "Venusaur",
                "hp": 135,
                "max_hp": 150,
                "level": 31,
                "sprite_path": "menu_sprites/menusprite4.png",
            },
            {
                "name": "Gengar",
                "hp": 120,
                "max_hp": 130,
                "level": 33,
                "sprite_path": "menu_sprites/menusprite5.png",
            },
            {
                "name": "Dragonite",
                "hp": 190,
                "max_hp": 200,
                "level": 40,
                "sprite_path": "menu_sprites/menusprite6.png",
            },
            {
                "name": "Firetle",
                "hp": 150,
                "max_hp": 170,
                "level": 30,
                "sprite_path": "menu_sprites/menusprite7.png",
            },
            {
                "name": "Firegon",
                "hp": 170,
                "max_hp": 200,
                "level": 35,
                "sprite_path": "menu_sprites/menusprite8.png",
            },
            {
                "name": "Firebos",
                "hp": 200,
                "max_hp": 230,
                "level": 40,
                "sprite_path": "menu_sprites/menusprite9.png",
            },
            {
                "name": "Starrat",
                "hp": 90,
                "max_hp": 120,
                "level": 27,
                "sprite_path": "menu_sprites/menusprite10.png",
            },
            {
                "name": "Lightake",
                "hp": 170,
                "max_hp": 200,
                "level": 35,
                "sprite_path": "menu_sprites/menusprite11.png",
            },
            {
                "name": "Solphen",
                "hp": 140,
                "max_hp": 180,
                "level": 30,
                "sprite_path": "menu_sprites/menusprite12.png",
            },
            {
                "name": "Molphen",
                "hp": 150,
                "max_hp": 190,
                "level": 35,
                "sprite_path": "menu_sprites/menusprite13.png",
            },
            {
                "name": "Golphen",
                "hp": 180,
                "max_hp": 240,
                "level": 43,
                "sprite_path": "menu_sprites/menusprite14.png",
            },
            {
                "name": "Grassit",
                "hp": 100,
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
        for monster in monsters:
            ensure_monster_element(monster)
        for idx, monster in enumerate(monsters):
            register(
                {
                    "id": f"mon_{monster['name'].lower()}",
                    "name": monster["name"],
                    "type": "monster",
                    "price": 320 + idx * 40,
                    "sprite_path": monster["sprite_path"],
                    "element": monster.get("element"),
                    #"description": "Ready to join your party",
                    "monster": monster,
                }
            )
        return catalog

    def _get_sell_price(self, item_name: str) -> int:
        key = item_name.lower()
        base_price = self._base_prices.get(key, 30)
        return max(1, base_price // 2)