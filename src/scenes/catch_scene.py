from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING, override

import pygame as pg

from src.scenes.scene import Scene
from src.core.services import resource_manager, input_manager, scene_manager
from src.utils import GameSettings, Position
from src.utils.monster_catalog import get_random_monster_template
from src.sprites import Sprite
from src.interface.components import Button

if TYPE_CHECKING:
    from src.data.bag import Bag


class CatchScene(Scene):
    def __init__(self) -> None:
        super().__init__()
        try:
            self.title_font = resource_manager.get_font("Minecraft.ttf", 42)
        except Exception:
            self.title_font = None
        try:
            self.message_font = resource_manager.get_font("Minecraft.ttf", 32)
        except Exception:
            self.message_font = None
        try:
            self.counter_font = resource_manager.get_font("Minecraft.ttf", 24)
        except Exception:
            self.counter_font = None
        try:
            self.overlay_font = resource_manager.get_font("Minecraft.ttf", 26)
        except Exception:
            self.overlay_font = None

        self.background = Sprite("backgrounds/background3.png", (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        self.overlay_frame = Sprite("UI/raw/UI_Flat_Frame01a.png", (520, 320))
        self.potion_icon = Sprite("ingame_ui/potion.png", (56, 56))
        self.candy_icon = Sprite("ingame_ui/options6.png", (56, 56))
        self.ball_sprite = Sprite("ingame_ui/ball.png", (80, 80))
        self.reward_button = Button(
            "UI/button_play.png",
            "UI/button_play_hover.png",
            0,
            0,
            64,
            64,
            self._exit_to_game,
        )

        self.pokemon_sprite_path = "menu_sprites/menusprite6.png"
        try:
            self.pokemon_surface = resource_manager.get_image(self.pokemon_sprite_path)
        except Exception:
            self.pokemon_surface = None
        self.pokemon_name = "Dragonite"
        self.pokemon_base_scale = 220
        self.capture_duration = 1.0
        self.capture_finish_delay = 1.5
        self.reappear_duration = 0.6
        self.max_anger = 10
        self.anger_increase_range = (1, 4)
        self.ball_threshold = 150
        self.ball_throw_speed = 850

        self.ball_anchor = [GameSettings.SCREEN_WIDTH // 2 - 40, GameSettings.SCREEN_HEIGHT - 140]
        self._reset_state()

    def _reset_state(self) -> None:
        self.bag: Bag | None = None
        self.pokeball_item: dict[str, object] | None = None
        self.pokeball_count = 0
        self.current_wild_monster: dict[str, object] | None = None
        self.pokemon_scale = self.pokemon_base_scale
        self.pokemon_visible = True
        self.capture_anim_active = False
        self.capture_progress = 0.0
        self.capture_anim_elapsed = 0.0
        self.capture_success = False
        self.capture_finish_timer = 0.0
        self._pending_capture_resolution = False
        self.reappear_anim_active = False
        self.reappear_progress = 0.0
        self.ball_position = list(self.ball_anchor)
        self.ball_dragging = False
        self.ball_drag_offset = (0, 0)
        self.ball_locked = False
        self.ball_throw_active = False
        self.ball_throw_dir = (0.0, 0.0)
        self.ball_throw_distance = 0.0
        self.ball_throw_max_distance = 0.0
        self.status_message = ""
        self.status_timer: float | None = None
        self.encounter_timer = 0.0
        self.anger = 0
        self.exit_timer = 0.0
        self.reward_overlay_visible = False
        self.reward_items: list[tuple[str, int, Sprite]] = []
        self.reward_button_text_pos = (0, 0)
        self.last_throw_success = False

    def _assign_random_wild_pokemon(self) -> None:
        template = get_random_monster_template()
        if template is None:
            return
        self.current_wild_monster = template
        sprite_path = template.get("sprite_path", self.pokemon_sprite_path)
        try:
            self.pokemon_surface = resource_manager.get_image(sprite_path)
            self.pokemon_sprite_path = sprite_path
        except Exception:
            self.pokemon_surface = None
            self.pokemon_sprite_path = sprite_path
        self.pokemon_name = template.get("name", self.pokemon_name)
        self.pokemon_scale = self.pokemon_base_scale

    def start_encounter(self, bag: Bag | None) -> None:
        self._reset_state()
        self._assign_random_wild_pokemon()
        self.bag = bag
        self.pokeball_item = bag.find_item("Pokeball") if bag else None
        self.pokeball_count = int(self.pokeball_item.get("count", 0)) if self.pokeball_item else 0
        self.encounter_timer = 2.5
        self._set_status_message("Drag a Pokeball to try a catch!", duration=2.5)

    @override
    def enter(self) -> None:
        pass

    @override
    def exit(self) -> None:
        self._reset_state()

    def update(self, dt: float) -> None:
        if self.encounter_timer > 0:
            self.encounter_timer = max(0.0, self.encounter_timer - dt)
        if input_manager.mouse_pressed(1):
            self.encounter_timer = 0.0
            self._clear_status_message()
        elif self.status_timer is not None:
            self.status_timer = max(0.0, self.status_timer - dt)
            if self.status_timer == 0:
                self._clear_status_message()

        if self.reward_overlay_visible:
            self._layout_reward_button()
            self.reward_button.update(dt)
            if input_manager.key_pressed(pg.K_RETURN):
                self._exit_to_game()
            return

        if self.exit_timer > 0:
            self.exit_timer = max(0.0, self.exit_timer - dt)
            if self.exit_timer == 0:
                self._exit_to_game()
            return

        self._update_ball_throw(dt)
        self._update_capture_animation(dt)
        self._update_capture_finish_delay(dt)
        self._update_reappear_animation(dt)
        self._handle_ball_dragging()

        if input_manager.key_pressed(pg.K_ESCAPE):
            self._exit_to_game()

    def draw(self, screen: pg.Surface) -> None:
        self.background.update_pos(Position(0, 0))
        self.background.draw(screen)

        pokemon_rect = self._draw_pokemon(screen)
        self._draw_encounter_message(screen, pokemon_rect)
        self._draw_status_message(screen)
        self._draw_pokeball(screen)
        self._draw_pokeball_counter(screen)

        if self.reward_overlay_visible:
            self._draw_reward_overlay(screen)

    def _draw_pokemon(self, screen: pg.Surface) -> pg.Rect | None:
        if not self.pokemon_surface or not self.pokemon_visible:
            return None
        size = max(0, int(self.pokemon_scale))
        if size <= 0:
            return None
        scaled = pg.transform.smoothscale(self.pokemon_surface, (size, size))
        center = (GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 - 30)
        top_left = (center[0] - size // 2, center[1] - size // 2)
        screen.blit(scaled, top_left)
        return pg.Rect(top_left[0], top_left[1], size, size)

    def _draw_encounter_message(self, screen: pg.Surface, pokemon_rect: pg.Rect | None) -> None:
        if self.encounter_timer <= 0:
            return
        font = self.title_font or pg.font.SysFont(None, 32)
        text = f"Wild {self.pokemon_name} appeared!"
        surface = font.render(text, True, (0, 0, 0))
        y = pokemon_rect.bottom + 12 if pokemon_rect else GameSettings.SCREEN_HEIGHT // 2
        x = (GameSettings.SCREEN_WIDTH - surface.get_width()) // 2
        screen.blit(surface, (x, min(GameSettings.SCREEN_HEIGHT - 200, y)))

    def _draw_status_message(self, screen: pg.Surface) -> None:
        if not self.status_message:
            return
        font = self.message_font or pg.font.SysFont(None, 24)
        surface = font.render(self.status_message, True, (0, 0, 0))
        x = (GameSettings.SCREEN_WIDTH - surface.get_width()) // 2
        y = GameSettings.SCREEN_HEIGHT - 220
        screen.blit(surface, (x, y))

    def _set_status_message(self, text: str, duration: float | None = None) -> None:
        if duration is not None and duration <= 0:
            self._clear_status_message()
            return
        self.status_message = text
        self.status_timer = duration

    def _clear_status_message(self) -> None:
        self.status_message = ""
        self.status_timer = None

    def _draw_pokeball(self, screen: pg.Surface) -> None:
        ball_rect = self._ball_rect()
        offset_x = 0
        offset_y = 0
        if self._pending_capture_resolution:
            shake_time = self.capture_finish_delay - self.capture_finish_timer
            offset_x = int(math.sin(shake_time * 18.0) * 6)
            offset_y = int(math.sin(shake_time * 24.0) * 4)
        self.ball_sprite.update_pos(Position(ball_rect.x + offset_x, ball_rect.y + offset_y))
        self.ball_sprite.draw(screen)

    def _draw_pokeball_counter(self, screen: pg.Surface) -> None:
        if (
            self.ball_throw_active
            or self.ball_dragging
            or self.capture_anim_active
            or self._pending_capture_resolution
            or self.reappear_anim_active
        ):
            return
        font = self.counter_font or pg.font.SysFont(None, 22)
        text = str(self.pokeball_count)
        surface = font.render(text, True, (0, 0, 0))
        rect = self._ball_rect()
        screen.blit(surface, (rect.right + 10, rect.bottom - surface.get_height() // 2 + 10))

    def _handle_ball_dragging(self) -> None:
        if (
            self.capture_anim_active
            or self.reappear_anim_active
            or self.reward_overlay_visible
            or self.ball_throw_active
        ):
            return
        if self.ball_locked:
            return
        if self.pokeball_count <= 0:
            return
        mouse_pos = input_manager.mouse_pos
        if input_manager.mouse_pressed(1) and self._ball_rect().collidepoint(mouse_pos):
            self.ball_dragging = True
            rect = self._ball_rect()
            self.ball_drag_offset = (mouse_pos[0] - rect.x, mouse_pos[1] - rect.y)
        if self.ball_dragging and input_manager.mouse_down(1):
            self.ball_position[0] = mouse_pos[0] - self.ball_drag_offset[0]
            self.ball_position[1] = mouse_pos[1] - self.ball_drag_offset[1]
        if self.ball_dragging and input_manager.mouse_released(1):
            self.ball_dragging = False
            self._complete_throw()
        if not self.ball_dragging and not self.ball_locked and not self.ball_throw_active:
            self.ball_position = list(self.ball_anchor)

    def _complete_throw(self) -> None:
        if self.capture_anim_active or self.reappear_anim_active or self.reward_overlay_visible:
            self.ball_position = list(self.ball_anchor)
            return
        if self.pokeball_count <= 0:
            self._set_status_message("No Pokeballs left!")
            return
        release_center = self._ball_rect().center
        anchor_center = self._ball_anchor_center()
        direction = (release_center[0] - anchor_center[0], release_center[1] - anchor_center[1])
        distance = math.hypot(*direction)
        self._consume_pokeball()
        if distance < 20:
            self._set_status_message("Need more power!")
            self.ball_position = list(self.ball_anchor)
            self._check_end_conditions()
            return
        dir_norm = (direction[0] / distance, direction[1] / distance)
        self.ball_throw_active = True
        self.ball_throw_dir = dir_norm
        self.ball_throw_distance = 0.0
        self.ball_throw_max_distance = max(distance * 2.0, GameSettings.SCREEN_HEIGHT * 0.8)
        self.ball_locked = True
        width, height = self.ball_sprite.image.get_size()
        self.ball_position = [release_center[0] - width // 2, release_center[1] - height // 2]
        self.capture_success = random.random() < 0.5
        self.capture_finish_timer = 0.0
        self._pending_capture_resolution = False

    def _consume_pokeball(self) -> None:
        self.pokeball_count = max(0, self.pokeball_count - 1)
        if self.pokeball_item is not None:
            self.pokeball_item["count"] = max(0, int(self.pokeball_item.get("count", 0)) - 1)

    def _distance_to_pokemon_center(self, point: tuple[int, int]) -> float:
        center = self._pokemon_center()
        return math.hypot(point[0] - center[0], point[1] - center[1])

    def _pokemon_center(self) -> tuple[int, int]:
        return (GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 - 30)

    def _ball_capture_position(self) -> list[int]:
        center = self._pokemon_center()
        width, height = self.ball_sprite.image.get_size()
        return [center[0] - width // 2, center[1] - height - 10]

    def _ball_rect(self) -> pg.Rect:
        width, height = self.ball_sprite.image.get_size()
        return pg.Rect(int(self.ball_position[0]), int(self.ball_position[1]), width, height)

    def _update_capture_animation(self, dt: float) -> None:
        if not self.capture_anim_active:
            return
        self.capture_anim_elapsed = min(self.capture_duration, self.capture_anim_elapsed + dt)
        self.capture_progress = self.capture_anim_elapsed / self.capture_duration
        self.pokemon_scale = max(0, int(self.pokemon_base_scale * (1.0 - self.capture_progress)))
        if self.capture_progress >= 1.0:
            self.capture_anim_active = False
            self.capture_anim_elapsed = 0.0
            self.pokemon_visible = False
            self.ball_locked = True
            self.capture_finish_timer = self.capture_finish_delay
            self._pending_capture_resolution = True
            self.capture_progress = 1.0

    def _update_ball_throw(self, dt: float) -> None:
        if not self.ball_throw_active:
            return
        step = self.ball_throw_speed * dt
        self.ball_throw_distance += step
        self.ball_position[0] += self.ball_throw_dir[0] * step
        self.ball_position[1] += self.ball_throw_dir[1] * step
        center = self._ball_rect().center
        if self._distance_to_pokemon_center(center) <= self.ball_threshold:
            self.ball_throw_active = False
            self._begin_capture_sequence()
            return
        if self.ball_throw_distance >= self.ball_throw_max_distance or not self._point_within_bounds(center):
            self.ball_throw_active = False
            self.ball_locked = False
            self.ball_position = list(self.ball_anchor)
            self._set_status_message("That throw went wide!")
            self._check_end_conditions()

    def _update_capture_finish_delay(self, dt: float) -> None:
        if not self._pending_capture_resolution:
            return
        self.capture_finish_timer = max(0.0, self.capture_finish_timer - dt)
        if self.capture_finish_timer > 0:
            return
        self._pending_capture_resolution = False
        self.ball_locked = False
        if self.capture_success:
            self._handle_catch_success()
        else:
            self._start_reappear_sequence()

    def _begin_capture_sequence(self) -> None:
        self.ball_throw_active = False
        self.ball_position = list(self._ball_capture_position())
        self.capture_anim_active = True
        self.capture_progress = 0.0
        self.capture_anim_elapsed = 0.0
        self.capture_finish_timer = 0.0
        self._pending_capture_resolution = False
        self._set_status_message("The Pokeball shakes...")

    def _update_reappear_animation(self, dt: float) -> None:
        if not self.reappear_anim_active:
            return
        self.reappear_progress = min(1.0, self.reappear_progress + dt / self.reappear_duration)
        self.pokemon_visible = True
        self.pokemon_scale = max(20, int(self.pokemon_base_scale * self.reappear_progress))
        if self.reappear_progress >= 1.0:
            self.reappear_anim_active = False
            self.pokemon_scale = self.pokemon_base_scale
            self.ball_position = list(self.ball_anchor)
            self._set_status_message("It broke free!")
            self._check_end_conditions()

    def _start_reappear_sequence(self) -> None:
        self.reappear_anim_active = True
        self.reappear_progress = 0.0
        addition = random.randint(*self.anger_increase_range)
        self.anger += addition
        if self.anger >= self.max_anger:
            self._set_status_message(f"{self.pokemon_name} grew too angry and fled!")
            self._schedule_exit(1.2)

    def _handle_catch_success(self) -> None:
        self._set_status_message(f"You caught {self.pokemon_name}!")
        self.ball_position = list(self._ball_capture_position())
        self.reward_overlay_visible = True
        self._grant_catch_rewards()

    def _grant_catch_rewards(self) -> None:
        if self.bag:
            template = self.current_wild_monster or {}
            level = int(template.get("level", 30) or 30)
            max_hp = int(template.get("max_hp", template.get("hp", 200)) or 200)
            monster_entry = {
                "name": self.pokemon_name,
                "level": level,
                "hp": max_hp,
                "max_hp": max_hp,
                "sprite_path": self.pokemon_sprite_path,
                "shield": 0,
            }
            self.bag.add_monster(monster_entry)
            self.bag.add_item("Heal Potion", 2, "ingame_ui/potion.png")
            self.bag.add_item("Candy", 5, "ingame_ui/options6.png")
        self.reward_items = [
            ("Heal Potion", 2, self.potion_icon),
            ("Candy", 5, self.candy_icon),
        ]

    def _check_end_conditions(self) -> None:
        if self.reward_overlay_visible:
            return
        if self.anger >= self.max_anger:
            return
        if self.pokeball_count <= 0:
            self._set_status_message("You ran out of Pokeballs!")
            self._schedule_exit(1.2)

    def _schedule_exit(self, duration: float) -> None:
        self.exit_timer = max(self.exit_timer, duration)

    def _layout_reward_button(self) -> None:
        frame_rect = self._reward_frame_rect()
        btn_width = self.reward_button.hitbox.width
        btn_height = self.reward_button.hitbox.height
        btn_x = frame_rect.centerx - btn_width - 30
        btn_y = frame_rect.bottom - btn_height - 30
        self.reward_button.hitbox.topleft = (btn_x, btn_y)
        font = self.overlay_font or pg.font.SysFont(None, 26)
        self.reward_button_text_pos = (btn_x + btn_width + 18, btn_y + (btn_height - font.get_height()) // 2)

    def _draw_reward_overlay(self, screen: pg.Surface) -> None:
        dark = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        dark.fill((0, 0, 0, 160))
        screen.blit(dark, (0, 0))
        frame_rect = self._reward_frame_rect()
        self.overlay_frame.update_pos(Position(frame_rect.x, frame_rect.y))
        self.overlay_frame.draw(screen)
        font = self.overlay_font or pg.font.SysFont(None, 26)
        title_surface = font.render("Pokemon Caught!", True, (0, 0, 0))
        title_x = frame_rect.x + (frame_rect.width - title_surface.get_width()) // 2
        screen.blit(title_surface, (title_x, frame_rect.y + 20))
        if self.pokemon_surface:
            size = 120
            scaled = pg.transform.smoothscale(self.pokemon_surface, (size, size))
            img_x = frame_rect.x + 60
            img_y = frame_rect.y + 50
            screen.blit(scaled, (img_x, img_y))
            name_surface = font.render(self.pokemon_name, True, (0, 0, 0))
            screen.blit(name_surface, (img_x, img_y + size + 8))
        start_x = frame_rect.x + frame_rect.width // 2 + 20
        y = frame_rect.y + 80
        for idx, (label, amount, icon_sprite) in enumerate(self.reward_items):
            if icon_sprite:
                icon_sprite.update_pos(Position(start_x, y + idx * 60))
                icon_sprite.draw(screen)
                text_surface = font.render(f"{label} x{amount}", True, (0, 0, 0))
                screen.blit(text_surface, (start_x + 70, y + idx * 60 + 6))
        self.reward_button.draw(screen)
        font_button = self.overlay_font or pg.font.SysFont(None, 26)
        text_surface = font_button.render("Next", True, (0, 0, 0))
        screen.blit(text_surface, self.reward_button_text_pos)

    def _reward_frame_rect(self) -> pg.Rect:
        frame_w, frame_h = self.overlay_frame.image.get_size()
        frame_x = (GameSettings.SCREEN_WIDTH - frame_w) // 2
        frame_y = (GameSettings.SCREEN_HEIGHT - frame_h) // 2
        return pg.Rect(frame_x, frame_y, frame_w, frame_h)

    def _ball_anchor_center(self) -> tuple[int, int]:
        width, height = self.ball_sprite.image.get_size()
        return (self.ball_anchor[0] + width // 2, self.ball_anchor[1] + height // 2)

    def _point_within_bounds(self, pt: tuple[int, int]) -> bool:
        margin = 40
        return (
            -margin <= pt[0] <= GameSettings.SCREEN_WIDTH + margin
            and -margin <= pt[1] <= GameSettings.SCREEN_HEIGHT + margin
        )

    def _exit_to_game(self) -> None:
        scene_manager.change_scene("game")

