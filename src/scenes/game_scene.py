import math
import pygame as pg
import threading
import time

from typing import override

from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.core.services import input_manager, resource_manager, scene_manager, sound_manager
from src.entities.shopkeeper import Shopkeeper
from src.interface.backpack_overlay import BackpackOverlay
from src.interface.components import Button
from src.interface.shop_overlay import ShopOverlay
from src.sprites import Sprite
from src.utils import GameSettings, Logger, Position, PositionCamera

class GameScene(Scene):
    game_manager: GameManager
    online_manager: OnlineManager | None
    sprite_online: Sprite
    
    def __init__(self):
        super().__init__()
        # Game Manager
        manager = GameManager.load("saves/game0.json")
        if manager is None:
            Logger.error("Failed to load game manager")
            exit(1)
        self.game_manager = manager
        
        # Online Manager
        if GameSettings.IS_ONLINE:
            self.online_manager = OnlineManager()
        else:
            self.online_manager = None
        self.online_player_animations: dict[int, object] = {}  # player_id -> Animation
        self.online_player_positions: dict[int, Position] = {}  # player_id -> last known world pos
        self._last_player_pos: tuple[float, float] = (0.0, 0.0)  # Track local player movement
        self._dt: float = 0.016  # Store dt for online player animations

        # Chat UI
        self.chat_input: str = ""
        self.chat_focus: bool = False
        self.chat_messages: list[dict[str, object]] = []
        self.chat_bubbles: dict[int, dict[str, object]] = {}
        self._last_chat_seen_id: int = 0
        self._chat_reset_ts: float = 0.0
        self._pid_alias: dict[int, str] = {}
        try:
            self.chat_font = resource_manager.get_font("Minecraft.ttf", 18)
        except Exception:
            self.chat_font = None
        self._chat_caret_timer = 0.0
        chat_width = 420
        chat_input_h = 38
        chat_history_h = 150
        chat_x = 12
        chat_input_y = GameSettings.SCREEN_HEIGHT - chat_input_h - 12
        self.chat_input_rect = pg.Rect(chat_x, chat_input_y, chat_width - 90, chat_input_h)
        self.chat_send_rect = pg.Rect(self.chat_input_rect.right + 8, chat_input_y, 70, chat_input_h)
        self.chat_history_rect = pg.Rect(chat_x, chat_input_y - chat_history_h - 8, chat_width, chat_history_h)
        
        # Backpack UI
        self.backpack_overlay = BackpackOverlay(self._close_backpack, self.game_manager.bag)
        self.backpack_button = Button(
            "UI/button_backpack.png", "UI/button_backpack_hover.png",
            GameSettings.SCREEN_WIDTH - 90 - 80 - 10, 20, 70, 70,
            self._open_backpack
        )
        travel_button_x = self.backpack_button.hitbox.x - self.backpack_button.hitbox.width - 10
        self.travel_button = Button(
            "UI/button_play.png", "UI/button_play_hover.png",
            travel_button_x, 20, 70, 70,
            self._toggle_travel_overlay
        )
        self.travel_overlay_visible = False
        self.travel_overlay_rect = pg.Rect(0, 0, 0, 0)
        self.travel_overlay_frame = Sprite("UI/raw/UI_Flat_Frame01a.png", (520, 320))
        try:
            self.travel_overlay_font = resource_manager.get_font("Minecraft.ttf", 30)
        except Exception:
            self.travel_overlay_font = None
        self.travel_places = [
            {"name": "Start Point", "map": "map.tmx", "tile": (16, 30)},
            {"name": "Gym", "map": "map.tmx", "tile": (24, 23)},  # Gym teleport entrance on overworld
        ]
        self.travel_place_buttons: list[dict[str, object]] = []
        self._create_travel_place_buttons()
        self.active_navigation_place: dict[str, object] | None = None
        self.navigation_triangles: list[list[tuple[float, float]]] = []

        # Settings UI
        self.show_settings = False
        self.settings_button = Button(
            "UI/button_setting.png", "UI/button_setting_hover.png",
            GameSettings.SCREEN_WIDTH - 90, 20, 70, 70,
            self._open_settings
        )
        self.settings_frame = Sprite("UI/raw/UI_Flat_Frame03a.png", (600, 400))
        try:
            self.settings_font = resource_manager.get_font("Minecraft.ttf", 40)
        except Exception:
            self.settings_font = None
        try:
            self.volume_font = resource_manager.get_font("Minecraft.ttf", 25)
        except Exception:
            self.volume_font = None
        self.slider_handle = Sprite("UI/raw/UI_Flat_Button01a_2.png", (25, 25))
        self.slider_dragging = False
        self.muted = GameSettings.AUDIO_MUTED
        self._prev_volume = GameSettings.AUDIO_VOLUME
        self.toggle_off = Sprite("UI/raw/UI_Flat_ToggleLeftOff01a.png",(40,30))
        self.toggle_on = Sprite("UI/raw/UI_Flat_ToggleLeftOn01a.png",(40,30))
        self.back_button = Button(
            "UI/button_back.png", "UI/button_back_hover.png",
            0, 0, 70, 70,
            self._close_settings
        )
        self.save_file = "saves/game0.json"
        self.save_button = Button(
            "UI/button_save.png", "UI/button_save_hover.png",
            0, 0, 70, 70,
            self._save_game
        )
        self.load_button = Button(
            "UI/button_load.png", "UI/button_load_hover.png",
            0, 0, 70, 70,
            self._load_game
        )
        self.TRACK_PADDING = 35
        self.TRACK_HEIGHT = 15
        self.TRACK_WIDTH_SCALE = 0.85
        self._bush_cooldown = 0.0
        self._was_in_bush = False
        self.shop_overlay = ShopOverlay(self._close_shop_overlay, self.game_manager.bag)
        self.active_shopkeeper: Shopkeeper | None = None
        self.shopkeepers_by_map = self._create_shopkeepers()
        self.game_manager.shopkeepers_by_map = self.shopkeepers_by_map
        
    def _open_backpack(self) -> None:
        self._close_travel_overlay()
        self.backpack_overlay.open()

    def _close_backpack(self) -> None:
        # Callback passed to BackpackOverlay
        pass

    def _open_settings(self) -> None:
        self._close_travel_overlay()
        self.show_settings = True

    def _close_settings(self) -> None:
        self.show_settings = False

    def _toggle_travel_overlay(self) -> None:
        if self.travel_overlay_visible:
            self._close_travel_overlay()
            return
        self.travel_overlay_visible = True
        self._layout_travel_overlay()

    def _close_travel_overlay(self) -> None:
        self.travel_overlay_visible = False

    def _create_travel_place_buttons(self) -> None:
        self.travel_place_buttons = []
        button_w = 50
        button_h = 50
        for place in self.travel_places:
            btn = Button(
                "UI/button_back.png",
                "UI/button_back_hover.png",
                0,
                0,
                button_w,
                button_h,
                lambda p=place: self._on_travel_place_selected(p),
            )
            self.travel_place_buttons.append({"button": btn, "place": place})

    def _save_game(self) -> None:
        self.game_manager.save(self.save_file)

    def _load_game(self) -> None:
        new_manager = GameManager.load(self.save_file)
        if new_manager is None:
            Logger.warning("Failed to load game data.")
            return
        self.game_manager = new_manager
        self.backpack_overlay.set_bag(self.game_manager.bag)
        self.shop_overlay.set_bag(self.game_manager.bag)
        self.shopkeepers_by_map = self._create_shopkeepers()
        self.game_manager.shopkeepers_by_map = self.shopkeepers_by_map
        self.active_shopkeeper = None
        self.muted = GameSettings.AUDIO_MUTED
        self._apply_audio_state()
        Logger.info("Game state refreshed from save file.")

    def _apply_audio_state(self) -> None:
        volume = 0.0 if GameSettings.AUDIO_MUTED else GameSettings.AUDIO_VOLUME
        try:
            if sound_manager.current_bgm:
                sound_manager.current_bgm.set_volume(volume)
        except Exception:
            pass
        
    def _get_slider_rects(self):
        frame_w, frame_h = self.settings_frame.image.get_size()
        frame_x = (GameSettings.SCREEN_WIDTH - frame_w) // 2
        frame_y = (GameSettings.SCREEN_HEIGHT - frame_h) // 2
        
        title_padding = 24
        title_y = frame_y + title_padding
        
        title_h = self.settings_font.size("Settings")[1] if self.settings_font else 40
        
        vol_text = "Volume: 100%"
        vol_h = self.volume_font.size(vol_text)[1] if self.volume_font else 25
        
        vol_y = title_y + title_h + 8
        track_x = frame_x + self.TRACK_PADDING
        track_y = vol_y + vol_h + 25
        track_w = int(frame_w * self.TRACK_WIDTH_SCALE)
        track_h = self.TRACK_HEIGHT
        
        track_rect = pg.Rect(track_x, track_y, track_w, track_h)
        
        handle_w, handle_h = self.slider_handle.image.get_size()
        vol = GameSettings.AUDIO_VOLUME
        
        handle_x = int(track_x + vol * (track_w - handle_w))
        handle_y = track_y - (handle_h - track_h) // 2
        
        handle_rect = pg.Rect(handle_x, handle_y, handle_w, handle_h)
        
        return track_rect, handle_rect
        
    @override
    def enter(self) -> None:
        sound_manager.play_bgm("RBY 103 Pallet Town.ogg")
        if self.online_manager:
            self.online_manager.enter()
        # Clear chat state on re-enter
        self.chat_input = ""
        self.chat_messages = []
        self.chat_bubbles.clear()
        self._last_chat_seen_id = 0
        self._chat_reset_ts = time.time()
        self._pid_alias = {}
        if self.online_manager and hasattr(self.online_manager, "_lock"):
            try:
                with self.online_manager._lock:
                    if hasattr(self.online_manager, "_chat_messages"):
                        self.online_manager._chat_messages.clear()
                    if hasattr(self.online_manager, "_last_chat_id"):
                        self.online_manager._last_chat_id = 0
            except Exception:
                pass
        self.muted = GameSettings.AUDIO_MUTED
        self._apply_audio_state()
        if self.game_manager.player:
            self.game_manager.player.unlock_movement()
        
    @override
    def exit(self) -> None:
        if self.online_manager:
            self.online_manager.exit()
        
    @override
    def update(self, dt: float):
        self._dt = dt  # Store for use in draw()
        self.shop_overlay.update(dt)
        self._update_chat(dt)
        self._suppress_movement_if_chatting()
        if self.shop_overlay.visible:
            return

        if self.backpack_overlay.visible:
            self.backpack_overlay.update(dt)
            return

        if self.travel_overlay_visible:
            self._update_travel_overlay(dt)
            self.travel_button.update(dt)
            return

        if self.show_settings:
            if self.muted != GameSettings.AUDIO_MUTED:
                self.muted = GameSettings.AUDIO_MUTED
            self.back_button.update(dt)
            self.save_button.update(dt)
            self.load_button.update(dt)
            track_rect, handle_rect = self._get_slider_rects()
            mx, my = input_manager.mouse_pos
            
            if input_manager.mouse_pressed(1):
                if not self.muted and (handle_rect.collidepoint((mx, my)) or track_rect.inflate(0, 35).collidepoint((mx, my))):
                    self.slider_dragging = True

            if self.slider_dragging:
                if self.muted:
                    self.slider_dragging = False
                else:
                    if pg.mouse.get_pressed()[0]:
                        handle_w = handle_rect.width
                        usable_width = track_rect.width - handle_w
                        new_x = mx - track_rect.x - handle_w // 2
                        clamped_x = max(0, min(new_x, usable_width))
                        GameSettings.AUDIO_VOLUME = clamped_x / usable_width if usable_width > 0 else 0

                        if sound_manager.current_bgm:
                            sound_manager.current_bgm.set_volume(GameSettings.AUDIO_VOLUME)
                    else:
                        self.slider_dragging = False
            
            vol_font_local = self.volume_font or pg.font.SysFont(None, 25)
            mute_text = f"Mute: {'On' if self.muted else 'Off'}"
            text_w, text_h = vol_font_local.size(mute_text)
            mute_x = track_rect.x
            mute_y = track_rect.y + track_rect.height + 18
            switch_w, switch_h = self.toggle_off.image.get_size()
            switch_x = mute_x + 150
            switch_y = mute_y - (switch_h - text_h) // 2 - 2
            switch_rect = pg.Rect(switch_x, switch_y, switch_w, switch_h)
            if input_manager.mouse_pressed(1) and switch_rect.collidepoint((mx, my)):
                self.muted = not self.muted
                GameSettings.AUDIO_MUTED = self.muted
                if self.muted:
                    self._prev_volume = GameSettings.AUDIO_VOLUME
                self._apply_audio_state()
            return

        self.settings_button.update(dt)
        self.travel_button.update(dt)
        self.backpack_button.update(dt)

        # Check if there is assigned next scene
        self.game_manager.try_switch_map()
        current_shopkeepers = self._shopkeepers_for_current_map()
        if self.active_shopkeeper and self.active_shopkeeper not in current_shopkeepers:
            self.active_shopkeeper = None
        
        # Update player and other data
        if self.game_manager.player:
            self.game_manager.player.update(dt)
        for shopkeeper in current_shopkeepers:
            shopkeeper.update(dt)
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)
            
        # Update others
        self._check_shopkeeper_interaction()
        self.game_manager.bag.update(dt)
        self._handle_bush_encounter(dt)
        self._update_navigation_hint()
        
        if self.game_manager.player is not None and self.online_manager is not None:
            player = self.game_manager.player
            # Detect if player is moving by comparing position
            current_pos = (player.position.x, player.position.y)
            is_moving = (current_pos != self._last_player_pos)
            self._last_player_pos = current_pos
            
            _ = self.online_manager.update(
                player.position.x, 
                player.position.y,
                self.game_manager.current_map.path_name,
                player.direction.name.lower(),
                is_moving
            )
        
    @override
    def draw(self, screen: pg.Surface):        
        if self.game_manager.player:
            '''
            [TODO HACKATHON 3]
            Implement the camera algorithm logic here
            Right now it's hard coded, you need to follow the player's positions
            you may use the below example, but the function still incorrect, you may trace the entity.py
            
            camera = self.game_manager.player.camera
            '''
            camera = self.game_manager.player.camera
            self.game_manager.current_map.draw(screen, camera)
            self.game_manager.player.draw(screen, camera)
        else:
            camera = PositionCamera(0, 0)
            self.game_manager.current_map.draw(screen, camera)
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.draw(screen, camera)
        for shopkeeper in self._shopkeepers_for_current_map():
            shopkeeper.draw(screen, camera)

        self._draw_navigation_triangles(screen, camera)

        self.game_manager.bag.draw(screen)
        self._draw_minimap(screen, camera)
        
        if self.online_manager and self.game_manager.player:
            from src.sprites import Animation
            list_online = self.online_manager.get_list_players()
            local_id = getattr(self.online_manager, "player_id", -1)
            seen_ids: set[int] = set()

            # If not registered yet, skip rendering to avoid echo/ghosts
            if local_id == -1:
                self.online_player_animations.clear()
                self.online_player_positions.clear()
                list_online = []

            for player in list_online:
                if player["map"] == self.game_manager.current_map.path_name:
                    pid_raw = player.get("id")
                    # Normalize player id to int
                    if isinstance(pid_raw, str) and pid_raw.isdigit():
                        player_id = int(pid_raw)
                    elif isinstance(pid_raw, int):
                        player_id = pid_raw
                    else:
                        continue

                    # Skip rendering self if server echoes it or if id matches local
                    if player_id == local_id:
                        continue
                    seen_ids.add(player_id)
                    
                    # Create animation for new online players
                    if player_id not in self.online_player_animations:
                        anim = Animation(
                            "character/ow1.png", ["down", "left", "right", "up"], 4,
                            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
                        )
                        self.online_player_animations[player_id] = anim
                    
                    anim = self.online_player_animations[player_id]
                    direction = player.get("direction", "down")
                    moving = player.get("moving", False)
                    
                    # Switch animation direction and advance frames every frame so facing updates even when idle
                    anim.switch(direction)
                    anim.update(self._dt)
                    
                    # Update position and draw
                    pos = Position(player["x"], player["y"])
                    anim.update_pos(pos)
                    self.online_player_positions[player_id] = pos
                    cam = self.game_manager.player.camera
                    anim.draw(screen, cam)

            # Clean up animations for players no longer present
            stale_ids = [pid for pid in self.online_player_animations.keys() if pid not in seen_ids]
            for pid in stale_ids:
                del self.online_player_animations[pid]
                self.online_player_positions.pop(pid, None)

            # Refresh alias mapping so both clients see consistent 0/1 naming
            participant_ids = set(seen_ids)
            if local_id >= 0:
                participant_ids.add(local_id)
            self._refresh_pid_alias(participant_ids)

        self._draw_chat_bubbles(screen, camera)
        self.settings_button.draw(screen)
        self.backpack_button.draw(screen)
        self.travel_button.draw(screen)
        self.backpack_overlay.draw(screen)
        self.shop_overlay.draw(screen)
        if self.travel_overlay_visible:
            self._draw_travel_overlay(screen)

        self._draw_chat_overlay(screen)

        if self.show_settings:
            dark = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
            dark.fill((0, 0, 0, 150))
            screen.blit(dark, (0, 0))

            frame_w, frame_h = self.settings_frame.image.get_size()
            frame_x = (GameSettings.SCREEN_WIDTH - frame_w) // 2
            frame_y = (GameSettings.SCREEN_HEIGHT - frame_h) // 2
            self.settings_frame.update_pos(Position(frame_x, frame_y))
            self.settings_frame.draw(screen)

            title_padding = 24
            title_x = frame_x + title_padding
            title_y = frame_y + title_padding
            title_text = "Settings"
            if self.settings_font is not None:
                title_surf = self.settings_font.render(title_text, False, (0, 0, 0))
                screen.blit(title_surf, (title_x, title_y))
            else:
                default_font = pg.font.SysFont(None, 40)
                title_surf = default_font.render(title_text, False, (0, 0, 0))
                screen.blit(title_surf, (title_x, title_y))

            vol_text = f"Volume: {int(GameSettings.AUDIO_VOLUME * 100)}%"
            vol_font = self.volume_font or pg.font.SysFont(None, 30)
            vol_surf = vol_font.render(vol_text, True, (0, 0, 0))
            vol_x = title_x + 10
            vol_y = title_y + vol_font.size("Settings")[1] + 30
            screen.blit(vol_surf, (vol_x, vol_y))

            track_rect, handle_rect = self._get_slider_rects()
            track_rect = pg.Rect(track_rect.x, track_rect.y, track_rect.width, track_rect.height)
            screen.fill((210, 210, 210), track_rect)

            self.slider_handle.update_pos(Position(handle_rect.x, handle_rect.y))
            self.slider_handle.draw(screen)

            padding = 22
            back_x = frame_x + padding
            back_y = frame_y + frame_h - self.back_button.hitbox.height - padding
            self.back_button.hitbox.topleft = (back_x, back_y)
            self.back_button.draw(screen)
            save_x = frame_x + frame_w - padding - self.save_button.hitbox.width
            save_y = frame_y + frame_h - self.save_button.hitbox.height - padding
            self.save_button.hitbox.topleft = (save_x, save_y)
            self.save_button.draw(screen)

            load_x = save_x - 10 - self.load_button.hitbox.width
            load_y = save_y
            self.load_button.hitbox.topleft = (load_x, load_y)
            self.load_button.draw(screen)
            
            mute_text = f"Mute: {'On' if self.muted else 'Off'}"
            text_w, text_h = vol_font.size(mute_text)
            mute_x = track_rect.x
            mute_y = track_rect.y + track_rect.height + 18
            screen.blit(vol_font.render(mute_text, True, (0,0,0)), (mute_x, mute_y))

            toggle_sprite = self.toggle_on if self.muted else self.toggle_off
            switch_w, switch_h = toggle_sprite.image.get_size()
            switch_x = mute_x + 150
            switch_y = mute_y - (switch_h - text_h)//2 - 2
            toggle_sprite.update_pos(Position(switch_x, switch_y))
            toggle_sprite.draw(screen)

    def _layout_travel_overlay(self) -> None:
        frame_w, frame_h = self.travel_overlay_frame.image.get_size()
        width = frame_w
        height = frame_h
        x = (GameSettings.SCREEN_WIDTH - width) // 2
        y = (GameSettings.SCREEN_HEIGHT - height) // 2
        self.travel_overlay_rect = pg.Rect(x, y, width, height)
        button_spacing = 24
        for idx, entry in enumerate(self.travel_place_buttons):
            button = entry["button"]
            btn_rect = button.hitbox
            btn_rect.topleft = (
                x + 70,
                y + 90 + idx * (btn_rect.height + button_spacing),
            )

    def _update_travel_overlay(self, dt: float) -> None:
        self._layout_travel_overlay()
        if input_manager.key_pressed(pg.K_ESCAPE):
            self._close_travel_overlay()
            return
        if input_manager.mouse_pressed(1) and not self.travel_overlay_rect.collidepoint(input_manager.mouse_pos):
            self._close_travel_overlay()
            return
        for entry in self.travel_place_buttons:
            entry["button"].update(dt)

    def _draw_travel_overlay(self, screen: pg.Surface) -> None:
        dark = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        dark.fill((0, 0, 0, 140))
        screen.blit(dark, (0, 0))
        rect = self.travel_overlay_rect
        if rect.width == 0:
            self._layout_travel_overlay()
            rect = self.travel_overlay_rect
        self.travel_overlay_frame.update_pos(Position(rect.x, rect.y))
        self.travel_overlay_frame.draw(screen)
        title_font = self.travel_overlay_font or pg.font.SysFont(None, 30)
        title_surface = title_font.render("Navigate To", True, (0, 0, 0))
        screen.blit(title_surface, (rect.centerx - title_surface.get_width() // 2, rect.y + 30))
        info_font = self.travel_overlay_font or pg.font.SysFont(None, 24)
        for entry in self.travel_place_buttons:
            button: Button = entry["button"]
            button.draw(screen)
            name = str(entry["place"].get("name", ""))
            text_surface = info_font.render(name, True, (0, 0, 0))
            text_x = button.hitbox.right + 16
            text_y = button.hitbox.centery - text_surface.get_height() // 2
            screen.blit(text_surface, (text_x, text_y))

    def _on_travel_place_selected(self, place: dict[str, object]) -> None:
        self.active_navigation_place = place
        self._close_travel_overlay()
        self.navigation_triangles = self._build_navigation_triangles(place)

    def _get_target_tile_for_current_map(self, place: dict[str, object]) -> tuple[int, int] | None:
        """Get the target tile for the given place on the current map."""
        current_map = getattr(self.game_manager, "current_map", None)
        if current_map is None:
            return None
        current_map_name = current_map.path_name
        # If we're on the destination map, return the main tile
        if current_map_name == place.get("map"):
            return place.get("tile", (0, 0))
        # Otherwise, check if there's an entry point on the current map
        entry_points = place.get("entry_points", {})
        if isinstance(entry_points, dict) and current_map_name in entry_points:
            return entry_points[current_map_name]
        return None

    def _build_navigation_triangles(self, place: dict[str, object] | None) -> list[list[tuple[float, float]]]:
        if place is None:
            return []
        player = getattr(self.game_manager, "player", None)
        current_map = getattr(self.game_manager, "current_map", None)
        if not player or current_map is None:
            return []
        # Get the target tile for the current map (either destination or entry point)
        target = self._get_target_tile_for_current_map(place)
        if target is None:
            return []
        tile_x, tile_y = target
        tile_size = GameSettings.TILE_SIZE
        player_tile = (int(player.position.x // tile_size), int(player.position.y // tile_size))
        if player_tile == (tile_x, tile_y):
            return []
        target_x = tile_x * tile_size + tile_size / 2
        target_y = tile_y * tile_size + tile_size / 2
        player_x = player.position.x + tile_size / 2
        player_y = player.position.y + tile_size / 2
        dx = target_x - player_x
        dy = target_y - player_y
        distance = math.hypot(dx, dy)
        if distance < 1:
            return []
        # Use denser spacing so the navigation path is clearer
        steps = max(3, min(10, int(distance // 140) + 2))
        if steps <= 0:
            return []
        step_spacing = distance / steps
        unit_x = dx / distance
        unit_y = dy / distance
        perp_x = -unit_y
        perp_y = unit_x
        marker_size = 16.0
        triangles: list[list[tuple[float, float]]] = []
        for idx in range(1, steps + 1):
            center_x = player_x + unit_x * step_spacing * idx
            center_y = player_y + unit_y * step_spacing * idx
            tip = (center_x + unit_x * marker_size, center_y + unit_y * marker_size)
            base_center_x = center_x - unit_x * marker_size
            base_center_y = center_y - unit_y * marker_size
            left = (
                base_center_x + perp_x * marker_size * 0.6,
                base_center_y + perp_y * marker_size * 0.6,
            )
            right = (
                base_center_x - perp_x * marker_size * 0.6,
                base_center_y - perp_y * marker_size * 0.6,
            )
            triangles.append([tip, left, right])
        return triangles

    def _update_navigation_hint(self) -> None:
        if not self.active_navigation_place:
            self.navigation_triangles = []
            return
        player = getattr(self.game_manager, "player", None)
        if not player:
            self.active_navigation_place = None
            self.navigation_triangles = []
            return
        tile_size = GameSettings.TILE_SIZE
        player_tile = (
            int(player.position.x // tile_size),
            int(player.position.y // tile_size),
        )
        # Get the target tile for the current map
        target = self._get_target_tile_for_current_map(self.active_navigation_place)
        if target is None:
            # No valid target on this map, clear navigation
            self.navigation_triangles = []
            return
        if tuple(player_tile) == tuple(target):
            # Check if we're at the final destination
            current_map = getattr(self.game_manager, "current_map", None)
            if current_map and current_map.path_name == self.active_navigation_place.get("map"):
                # We're at the destination on the destination map, clear navigation
                self.active_navigation_place = None
            self.navigation_triangles = []
            return
        self.navigation_triangles = self._build_navigation_triangles(self.active_navigation_place)

    def _draw_navigation_triangles(self, screen: pg.Surface, camera: PositionCamera) -> None:
        if not self.navigation_triangles:
            return
        color = (255, 150, 150)
        for triangle in self.navigation_triangles:
            points = []
            for x, y in triangle:
                pos = camera.transform_position(Position(x, y))
                points.append(pos)
            if len(points) == 3:
                pg.draw.polygon(screen, color, points)

    def _handle_bush_encounter(self, dt: float) -> None:
        if self._bush_cooldown > 0:
            self._bush_cooldown = max(0.0, self._bush_cooldown - dt)
            return
        player = self.game_manager.player
        if player is None:
            self._was_in_bush = False
            return
        current_map = self.game_manager.current_map
        if not hasattr(current_map, "check_bush_collision"):
            self._was_in_bush = False
            return
        rect = player.animation.rect
        in_bush = current_map.check_bush_collision(rect)
        if not in_bush:
            self._was_in_bush = False
            return
        if self._was_in_bush:
            return
        catch_scene = scene_manager.get_scene("catch")
        if catch_scene is None or not hasattr(catch_scene, "start_encounter"):
            return
        try:
            catch_scene.start_encounter(self.game_manager.bag)
        except Exception:
            return
        if player:
            player.lock_movement()
        self._was_in_bush = True
        scene_manager.change_scene("catch")
        self._bush_cooldown = 1.0

    def _shopkeepers_for_current_map(self) -> list[Shopkeeper]:
        key = getattr(self.game_manager, "current_map_key", None)
        if key is None:
            return []
        return self.shopkeepers_by_map.get(key, [])

    def _check_shopkeeper_interaction(self) -> None:
        if (
            self.shop_overlay.visible
            or self.show_settings
            or self.backpack_overlay.visible
            or self.travel_overlay_visible
        ):
            return
        player = self.game_manager.player
        if player is None:
            return
        camera = getattr(player, "camera", None)
        mouse_clicked = input_manager.mouse_pressed(1)
        for shopkeeper in self._shopkeepers_for_current_map():
            if not shopkeeper.can_interact():
                continue
            triggered = input_manager.key_pressed(pg.K_SPACE)
            if (
                not triggered
                and mouse_clicked
                and shopkeeper.warning_sign_contains(camera, input_manager.mouse_pos)
            ):
                triggered = True
            if triggered:
                self._open_shop_overlay(shopkeeper)
                break

    def _open_shop_overlay(self, shopkeeper: Shopkeeper) -> None:
        if self.shop_overlay.visible:
            return
        self._close_travel_overlay()
        self.active_shopkeeper = shopkeeper
        self.shop_overlay.set_bag(self.game_manager.bag)
        self.shop_overlay.open()
        player = self.game_manager.player
        if player:
            player.lock_movement()

    def _close_shop_overlay(self) -> None:
        self.active_shopkeeper = None
        player = self.game_manager.player
        if player:
            player.unlock_movement()

    def _create_shopkeepers(self) -> dict[str, list[Shopkeeper]]:
        placements: dict[str, list[dict[str, object]]] = {
            "map.tmx": [
                {"tile": (18, 28), "name": "Iris", "sprite": "character/ow7.png", "radius": 2.4},
            ],
            "gym.tmx": [
                {"tile": (12, 10), "name": "Gym Vendor", "sprite": "character/ow5.png", "radius": 2.0},
            ],
        }
        result: dict[str, list[Shopkeeper]] = {}
        for key in self.game_manager.maps.keys():
            result[key] = []
        tile_size = GameSettings.TILE_SIZE
        for map_key, entries in placements.items():
            if map_key not in result:
                continue
            for entry in entries:
                tile_x, tile_y = entry.get("tile", (0, 0))
                px = tile_x * tile_size
                py = tile_y * tile_size
                result[map_key].append(
                    Shopkeeper(
                        px,
                        py,
                        self.game_manager,
                        name=str(entry.get("name", "Merchant")),
                        radius_tiles=float(entry.get("radius", 2.0)),
                        sprite_path=str(entry.get("sprite", "character/ow7.png")),
                    )
                )
        return result

    def _draw_minimap(self, screen: pg.Surface, camera: PositionCamera) -> None:
        # Renders a scaled-down view of the current map and overlays the active camera bounds.
        current_map = getattr(self.game_manager, "current_map", None)
        if current_map is None or not hasattr(current_map, "get_minimap_surface"):
            return
        minimap_surface, scale = current_map.get_minimap_surface((220, 220))
        if minimap_surface is None or scale <= 0:
            return
        mm_rect = minimap_surface.get_rect()
        padding = 16
        mm_rect.topleft = (padding, padding)
        bg_rect = mm_rect.inflate(12, 12)
        backdrop = pg.Surface(bg_rect.size, pg.SRCALPHA)
        backdrop.fill((15, 15, 25, 160))
        screen.blit(backdrop, bg_rect.topleft)
        screen.blit(minimap_surface, mm_rect.topleft)

        map_w, map_h = current_map.get_pixel_size()
        if map_w <= 0 or map_h <= 0:
            pg.draw.rect(screen, (220, 220, 220), mm_rect, 2)
            return
        visible_w = min(GameSettings.SCREEN_WIDTH, map_w)
        visible_h = min(GameSettings.SCREEN_HEIGHT, map_h)
        max_x = max(0, map_w - visible_w)
        max_y = max(0, map_h - visible_h)
        cam_x = min(max(camera.x, 0), max_x)
        cam_y = min(max(camera.y, 0), max_y)

        scaled_rect = pg.Rect(
            mm_rect.x + int(cam_x * scale),
            mm_rect.y + int(cam_y * scale),
            max(2, int(visible_w * scale)),
            max(2, int(visible_h * scale)),
        )
        if scaled_rect.right > mm_rect.right:
            scaled_rect.width = mm_rect.right - scaled_rect.x
        if scaled_rect.bottom > mm_rect.bottom:
            scaled_rect.height = mm_rect.bottom - scaled_rect.y

        pg.draw.rect(screen, (220, 220, 220), mm_rect, 2)
        pg.draw.rect(screen, (255, 255, 255), scaled_rect, 2)

    def _suppress_movement_if_chatting(self) -> None:
        if not self.chat_focus:
            return
        block_keys = [
            pg.K_w,
            pg.K_a,
            pg.K_s,
            pg.K_d,
            pg.K_UP,
            pg.K_DOWN,
            pg.K_LEFT,
            pg.K_RIGHT,
        ]
        for k in block_keys:
            input_manager._down_keys.discard(k)
            input_manager._pressed_keys.discard(k)

    def _update_chat(self, dt: float) -> None:
        self._chat_caret_timer = (self._chat_caret_timer + dt) % 1.0

        mx, my = input_manager.mouse_pos
        if input_manager.mouse_pressed(1):
            if self.chat_input_rect.collidepoint((mx, my)):
                self.chat_focus = True
            elif self.chat_send_rect.collidepoint((mx, my)):
                self.chat_focus = True
                self._send_chat_message()
            else:
                self.chat_focus = False

        if self.chat_focus:
            if input_manager.text_input:
                for ch in input_manager.text_input:
                    if len(self.chat_input) < 140:
                        self.chat_input += ch
            if input_manager.text_backspace or input_manager.key_pressed(pg.K_BACKSPACE):
                self.chat_input = self.chat_input[:-1]
            if input_manager.text_submit:
                self._send_chat_message()
        else:
            if input_manager.text_submit and not self.chat_input:
                self.chat_focus = True

        if self.online_manager:
            messages = sorted(
                self.online_manager.get_recent_chat(limit=50),
                key=lambda m: int(m.get("id", 0)),
            )
            fresh: list[dict[str, object]] = []
            for msg in messages:
                ts = float(msg.get("ts", self._chat_reset_ts))
                if ts < self._chat_reset_ts:
                    continue
                fresh.append(msg)
            self.chat_messages = fresh[-30:]
            for msg in fresh:
                mid = int(msg.get("id", 0))
                if mid > self._last_chat_seen_id:
                    self._register_chat_bubble(msg)
                    self._last_chat_seen_id = mid
        else:
            self.chat_messages = self.chat_messages[-30:]

    def _send_chat_message(self) -> None:
        text = self.chat_input.strip()
        if not text:
            return

        sent = False
        if self.online_manager:
            sent = self.online_manager.send_chat(text)
            if sent:
                local_id = getattr(self.online_manager, "player_id", -1)
                self._register_chat_bubble({
                    "from": local_id,
                    "text": text,
                    "id": self._last_chat_seen_id,
                    "ts": time.time(),
                })
        else:
            local_msg = {
                "id": len(self.chat_messages) + 1,
                "from": 0,
                "text": text,
                "ts": time.time(),
            }
            self.chat_messages.append(local_msg)
            self._register_chat_bubble(local_msg)
            sent = True

        if sent:
            self.chat_input = ""
            # Ensure alias includes local id for display in chat immediately
            local_id = getattr(self.online_manager, "player_id", -1) if self.online_manager else 0
            if local_id not in self._pid_alias:
                self._refresh_pid_alias({local_id, *self._pid_alias.keys()})

    def _register_chat_bubble(self, message: dict[str, object]) -> None:
        sender = int(message.get("from", -1))
        text = str(message.get("text", ""))[:120]
        if not text:
            return
        self.chat_bubbles[sender] = {
            "text": text,
            "expires": time.time() + 4.0,
        }

    def _display_name_for_pid(self, pid: int) -> str:
        if pid in self._pid_alias:
            return self._pid_alias[pid]
        # Fallback: consistent but arbitrary
        return "0" if pid in (0, -1) else "1"

    def _draw_chat_overlay(self, screen: pg.Surface) -> None:
        font = self.chat_font or pg.font.SysFont(None, 18)

        history_bg = pg.Surface(self.chat_history_rect.size, pg.SRCALPHA)
        history_bg.fill((0, 0, 0, 170))
        screen.blit(history_bg, self.chat_history_rect.topleft)

        lines: list[str] = []
        for msg in self.chat_messages[-10:]:
            sender = self._display_name_for_pid(int(msg.get("from", -1)))
            text = str(msg.get("text", ""))
            lines.append(f"{sender}: {text}")

        y = self.chat_history_rect.bottom - 6
        for line in reversed(lines):
            surf = font.render(line, True, (230, 230, 230))
            y -= surf.get_height()
            if y < self.chat_history_rect.top + 4:
                break
            screen.blit(surf, (self.chat_history_rect.x + 8, y))

        input_bg_rect = pg.Rect(
            self.chat_history_rect.x,
            self.chat_input_rect.y,
            self.chat_send_rect.right - self.chat_history_rect.x,
            self.chat_input_rect.height,
        )
        input_bg = pg.Surface(input_bg_rect.size, pg.SRCALPHA)
        input_bg.fill((0, 0, 0, 170))
        screen.blit(input_bg, input_bg_rect.topleft)

        pg.draw.rect(screen, (70, 70, 70), self.chat_input_rect, border_radius=6)
        border_color = (180, 220, 255) if self.chat_focus else (200, 200, 200)
        pg.draw.rect(screen, border_color, self.chat_input_rect, 2, border_radius=6)

        text_display = self.chat_input
        while font.size(text_display)[0] > self.chat_input_rect.width - 16 and len(text_display) > 0:
            text_display = text_display[1:]
        text_surf = font.render(text_display, True, (240, 240, 240))
        screen.blit(
            text_surf,
            (self.chat_input_rect.x + 8, self.chat_input_rect.centery - text_surf.get_height() // 2),
        )

        if self.chat_focus and self._chat_caret_timer < 0.5:
            caret_x = self.chat_input_rect.x + 8 + text_surf.get_width() + 2
            caret_y_top = self.chat_input_rect.y + 8
            caret_y_bottom = self.chat_input_rect.y + self.chat_input_rect.height - 8
            pg.draw.line(screen, (240, 240, 240), (caret_x, caret_y_top), (caret_x, caret_y_bottom), 1)

        pg.draw.rect(screen, (90, 90, 90), self.chat_send_rect, border_radius=6)
        pg.draw.rect(screen, (230, 230, 230), self.chat_send_rect, 2, border_radius=6)
        send_label = font.render("Send", True, (240, 240, 240))
        screen.blit(
            send_label,
            (
                self.chat_send_rect.centerx - send_label.get_width() // 2,
                self.chat_send_rect.centery - send_label.get_height() // 2,
            ),
        )

    def _draw_chat_bubbles(self, screen: pg.Surface, camera: PositionCamera) -> None:
        now = time.time()
        font = self.chat_font or pg.font.SysFont(None, 18)
        expired: list[int] = []

        for pid, data in self.chat_bubbles.items():
            if float(data.get("expires", 0.0)) < now:
                expired.append(pid)
                continue

            text = str(data.get("text", ""))
            if not text:
                continue

            pos: Position | None = None
            if pid == getattr(self.online_manager, "player_id", -1) and self.game_manager.player:
                pos = Position(self.game_manager.player.position.x, self.game_manager.player.position.y)
            if pos is None:
                pos = self.online_player_positions.get(pid)
            if pos is None and self.game_manager.player:
                pos = Position(self.game_manager.player.position.x, self.game_manager.player.position.y)
            if pos is None:
                continue

            world_x = pos.x + GameSettings.TILE_SIZE / 2
            world_y = pos.y - 12
            screen_px, screen_py = camera.transform_position(Position(world_x, world_y))

            text_surf = font.render(text, True, (0, 0, 0))
            pad_x, pad_y = 8, 6
            bubble_w = text_surf.get_width() + pad_x * 2
            bubble_h = text_surf.get_height() + pad_y * 2
            bubble = pg.Surface((bubble_w, bubble_h), pg.SRCALPHA)
            bubble.fill((255, 255, 255, 230))
            pg.draw.rect(bubble, (40, 40, 40), bubble.get_rect(), 2, border_radius=6)
            bubble.blit(text_surf, (pad_x, pad_y))

            bubble_x = screen_px - bubble_w // 2
            bubble_y = screen_py - bubble_h - 12
            screen.blit(bubble, (bubble_x, bubble_y))

            tri_points = [
                (screen_px, screen_py - 6),
                (screen_px - 8, screen_py - 12),
                (screen_px + 8, screen_py - 12),
            ]
            pg.draw.polygon(screen, (255, 255, 255), tri_points)
            pg.draw.polygon(screen, (40, 40, 40), tri_points, 1)

        for pid in expired:
            self.chat_bubbles.pop(pid, None)

    def _refresh_pid_alias(self, participant_ids: set[int]) -> None:
        if not participant_ids:
            return
        sorted_ids = sorted(participant_ids)[:2]
        alias: dict[int, str] = {}
        for idx, pid in enumerate(sorted_ids):
            alias[pid] = str(idx)
        self._pid_alias = alias
