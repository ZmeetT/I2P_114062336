from __future__ import annotations

import re
import pygame as pg
from typing import TYPE_CHECKING, Callable, override

from src.scenes.scene import Scene
from src.core.services import input_manager, scene_manager, resource_manager
from src.interface.monster_select_overlay import MonsterSelectOverlay
from src.interface.components import Button
from src.utils import GameSettings, Position
from src.utils.elements import (
    ELEMENT_DAMAGE_BONUS,
    ensure_monster_element,
    get_element_icon_sprite,
    get_monster_element,
    is_strong_against,
)
from src.utils.monster_catalog import get_monster_template, get_random_monster_template
from src.sprites import Sprite

HEAL_POTION_AMOUNT = 40
STRENGTH_POTION_BONUS = 5
DEFENSE_POTION_BONUS = 5
CANDY_COST_FOR_EVOLUTION = 5
EVOLUTION_CHAIN = {
    "pikachu": "Charizard",
    "charizard": "Blastoise",
    "firetle": "Firegon",
    "firegon": "Firebos",
    "starrat": "Lightake",
    "solphen": "Molphen",
    "molphen": "Golphen",
    "grassit": "Grassbug",
}

if TYPE_CHECKING:
    from src.entities.enemy_trainer import EnemyTrainer


class BattleScene(Scene):
    def __init__(self) -> None:
        super().__init__()
        try:
            self.bar_font = resource_manager.get_font("Minecraft.ttf", 20)
        except Exception:
            self.bar_font = None
        try:
            self.button_font = resource_manager.get_font("Minecraft.ttf", 18)
        except Exception:
            self.button_font = None
        try:
            self.player_button_font = resource_manager.get_font("Minecraft.ttf", 18)
        except Exception:
            self.player_button_font = None
        try:
            self.info_name_font = resource_manager.get_font("Minecraft.ttf", 22)
        except Exception:
            self.info_name_font = None
        try:
            self.info_hp_font = resource_manager.get_font("Minecraft.ttf", 16)
        except Exception:
            self.info_hp_font = None
        try:
            self.victory_title_font = resource_manager.get_font("Minecraft.ttf", 32)
        except Exception:
            self.victory_title_font = None
        try:
            self.victory_body_font = resource_manager.get_font("Minecraft.ttf", 22)
        except Exception:
            self.victory_body_font = None
        try:
            self.victory_button_font = resource_manager.get_font("Minecraft.ttf", 24)
        except Exception:
            self.victory_button_font = None

        self.background = Sprite("backgrounds/background1.png", (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        self.accept_icon = Sprite("UI/raw/UI_Flat_IconCheck01a.png", (40, 40))
        self.decline_icon = Sprite("UI/raw/UI_Flat_IconCross01a.png", (40, 40))
        self.player_select_button = Sprite("UI/raw/UI_Flat_Select01a_1.png", (200, 70))
        self.info_banner = Sprite("UI/raw/UI_Flat_Banner04a.png", (320, 90))
        self.victory_frame = Sprite("UI/raw/UI_Flat_Frame01a.png", (560, 360))
        self.action_icons = [
            Sprite("ingame_ui/options1.png", (48, 48)),
            Sprite("ingame_ui/options2.png", (48, 48)),
            Sprite("ingame_ui/options3.png", (48, 48)),
            Sprite("ingame_ui/options4.png", (48, 48)),
            Sprite("ingame_ui/options7.png", (48, 48)),
        ]
        self.victory_button = Button(
            "UI/button_play.png",
            "UI/button_play_hover.png",
            0,
            0,
            90,
            90,
            self._on_victory_next_pressed,
        )

        self.bar_height = 180
        self.default_monster = {
            "name": "Venusaur",
            "sprite_path": "menu_sprites/menusprite4.png",
        }
        self.monster_scale_start = 20
        self.monster_scale_target = 170
        self.monster_anim_duration = 0.6
        self._info_sprite_cache: dict[tuple[str, tuple[int, int]], pg.Surface] = {}
        self._victory_icon_cache: dict[str, Sprite] = {}
        self.player_select_overlay = MonsterSelectOverlay(self._on_player_monster_selected)
        self.player_select_button_rect: pg.Rect | None = None
        self.action_button_rects: list[pg.Rect] = []
        self.action_button_defs = []
        self.player_intro_duration = 0.7
        self.enemy_base_damage = 10
        self.enemy_anger = 5
        self.player_damage_message_duration = 1.2
        self.enemy_damage_message_duration = 1.2
        self._victory_button_text_pos: tuple[int, int] = (0, 0)

        self._reset_state()

    def _reset_state(self) -> None:
        self.current_enemy: EnemyTrainer | None = None
        self.enemy_monster: dict[str, object] | None = None
        self.enemy_battle_state: dict[str, object] | None = None
        self.monster_surface: pg.Surface | None = None
        self.enemy_attack_frames: list[pg.Surface] = []
        self.enemy_monster_rect: pg.Rect | None = None
        self.phase = "idle"
        self.bar_message = ""
        self.accept_button_rect: pg.Rect | None = None
        self.decline_button_rect: pg.Rect | None = None
        self.monster_scale = self.monster_scale_start
        self.monster_anim_time = 0.0
        self.monster_animating = False
        self.show_monster = False
        self.player_select_button_rect = None
        self.player_monster: dict[str, object] | None = None
        self.player_monster_source: dict[str, object] | None = None
        self.player_battle_state: dict[str, object] | None = None
        self.player_monster_surface: pg.Surface | None = None
        self.player_attack_frames: list[pg.Surface] = []
        self.player_monster_scale = self.monster_scale_start
        self.player_monster_anim_time = 0.0
        self.player_monster_animating = False
        self.show_player_monster = False
        self.waiting_for_player_monster = False
        self.pending_switch = False
        self.message_timer = 0.0
        self.post_message_phase: str | None = None
        self.post_message_callback: Callable[[], None] | None = None
        self.pending_enemy_attack = False
        self.rewards_granted = False
        self.victory_overlay_visible = False
        self.victory_rewards_display: list[tuple[str, int, str]] = []
        self.player_monster_rect: pg.Rect | None = None
        self.player_attack_offset = 0.0
        self.enemy_attack_offset = 0.0
        self.attack_anim_subject: str | None = None
        self.attack_anim_timer = 0.0
        self.attack_anim_duration = 0.3
        self.attack_travel_distance = 300
        self.use_menu_visible = False
        self.use_menu_rect: pg.Rect | None = None
        self.use_option_rects: list[pg.Rect] = []
        self.use_button_rect: pg.Rect | None = None
        self.player_attack_bonus = 0
        self.player_defense_bonus = 0

    def start_battle(self, enemy: EnemyTrainer | None) -> None:
        self._reset_state()
        self.current_enemy = enemy
        raw_enemy: dict[str, object] | None = None
        if enemy is not None:
            random_enemy = get_random_monster_template()
            raw_enemy = random_enemy if random_enemy else enemy.get_encounter_monster()
        if not raw_enemy:
            raw_enemy = dict(self.default_monster)
        self.enemy_monster = self._build_battle_state(raw_enemy)
        self.enemy_battle_state = self.enemy_monster
        self._load_enemy_monster_assets()
        self._sync_player_overlay_bag()
        self._prepare_prompt_ui()

    @override
    def enter(self) -> None:
        pass

    @override
    def exit(self) -> None:
        self._reset_state()

    def _return_to_game(self) -> None:
        self._update_player_source_stats()
        scene_manager.change_scene("game")

    @override
    def update(self, dt: float) -> None:
        if self.victory_overlay_visible:
            frame_rect = self._get_victory_frame_rect()
            self._layout_victory_button(frame_rect)
            self.victory_button.update(dt)
            if input_manager.key_pressed(pg.K_RETURN):
                self._on_victory_next_pressed()
            return

        if self.player_select_overlay.visible:
            self.player_select_overlay.update(dt)
            if self.player_select_overlay.visible:
                self._update_monster_animation(dt)
                self._update_player_monster_animation(dt)
                self._update_attack_animation(dt)
                self._update_message_timer(dt)
                if input_manager.key_pressed(pg.K_ESCAPE):
                    self._return_to_game()
                return

        if self.pending_switch and self.waiting_for_player_monster and not self.player_select_overlay.visible:
            self.pending_switch = False
            self.waiting_for_player_monster = False
            if self.player_monster:
                self.phase = "player_turn"
                self._on_player_turn_started()

        if self.phase == "prompt":
            self._handle_prompt_input()
        elif self.phase == "accepted":
            self._handle_player_select_button()
        elif self.phase == "player_turn":
            self._handle_player_turn_input()
        elif self.phase == "enemy_turn":
            if self.pending_enemy_attack:
                self.pending_enemy_attack = False
                self._execute_enemy_attack()

        self._update_monster_animation(dt)
        self._update_player_monster_animation(dt)
        self._update_attack_animation(dt)
        self._update_message_timer(dt)

        if input_manager.key_pressed(pg.K_ESCAPE):
            self._return_to_game()

    @override
    def draw(self, screen: pg.Surface) -> None:
        self.background.update_pos(Position(0, 0))
        self.background.draw(screen)

        if self.show_monster:
            self._draw_enemy_monster(screen)
            self._draw_monster_status_bar(screen, self.enemy_monster, self.enemy_monster_rect)
            self._draw_enemy_info_card(screen)

        if self.show_player_monster:
            self._draw_player_monster(screen)
            self._draw_monster_status_bar(screen, self.player_monster, self.player_monster_rect)
            self._draw_player_info_card(screen)

        if self.phase == "accepted" and self.waiting_for_player_monster and not self.player_select_overlay.visible:
            self._draw_player_select_button(screen)

        bar_rect = pg.Rect(0, GameSettings.SCREEN_HEIGHT - self.bar_height, GameSettings.SCREEN_WIDTH, self.bar_height)
        pg.draw.rect(screen, (70, 70, 70), bar_rect)
        self._draw_bar_contents(screen, bar_rect)

        self.player_select_overlay.draw(screen)
        if self.victory_overlay_visible:
            self._draw_victory_overlay(screen)

    def _prepare_prompt_ui(self) -> None:
        self.phase = "prompt"
        self.bar_message = "Rival challenge you to a battle"
        self._layout_prompt_buttons()

    def _layout_prompt_buttons(self) -> None:
        bar_top = GameSettings.SCREEN_HEIGHT - self.bar_height
        bar_font = self.bar_font or pg.font.SysFont(None, 20)
        text_height = bar_font.get_height()
        button_font = self.button_font or pg.font.SysFont(None, 18)
        label_height = button_font.get_height()
        icon_height = self.accept_icon.image.get_height()
        button_height = max(icon_height, label_height) + 20
        accept_text_width, _ = button_font.size("Accept")
        decline_text_width, _ = button_font.size("Decline")
        def button_width(text_width: int) -> int:
            return self.accept_icon.image.get_width() + 10 + text_width + 20

        accept_width = button_width(accept_text_width)
        decline_width = button_width(decline_text_width)
        button_y = bar_top + 20 + text_height + 20
        center = GameSettings.SCREEN_WIDTH // 2
        spacing = 40
        self.accept_button_rect = pg.Rect(center - spacing // 2 - accept_width, button_y, accept_width, button_height)
        self.decline_button_rect = pg.Rect(center + spacing // 2, button_y, decline_width, button_height)

    def _handle_prompt_input(self) -> None:
        if self.accept_button_rect is None or self.decline_button_rect is None:
            self._layout_prompt_buttons()
        if not input_manager.mouse_pressed(1):
            return
        mouse_pos = input_manager.mouse_pos
        if self.accept_button_rect and self.accept_button_rect.collidepoint(mouse_pos):
            self._on_accept()
        elif self.decline_button_rect and self.decline_button_rect.collidepoint(mouse_pos):
            self._on_decline()

    def _on_accept(self) -> None:
        monster_name = self.enemy_monster.get("name", "???") if self.enemy_monster else "???"
        self.bar_message = f"Rival sent out {monster_name}"
        self.phase = "accepted"
        self.accept_button_rect = None
        self.decline_button_rect = None
        self.monster_anim_time = 0.0
        self.monster_scale = self.monster_scale_start
        self.monster_animating = True
        self.show_monster = True
        self.waiting_for_player_monster = True

    def _on_decline(self) -> None:
        self._return_to_game()

    def _load_enemy_monster_assets(self) -> None:
        sprite_path = None
        if self.enemy_monster:
            sprite_path = self.enemy_monster.get("sprite_path")
        if not sprite_path:
            sprite_path = self.default_monster["sprite_path"]
        try:
            self.monster_surface = resource_manager.get_image(sprite_path)
        except Exception:
            self.monster_surface = None
        self.enemy_attack_frames = self._load_attack_frames(sprite_path)

    def _sync_player_overlay_bag(self) -> None:
        bag = self._get_player_bag()
        self.player_select_overlay.set_bag(bag)

    def _get_player_bag(self):
        game_scene = scene_manager.get_scene("game")
        manager = getattr(game_scene, "game_manager", None)
        return getattr(manager, "bag", None)

    def _update_player_source_stats(self) -> None:
        if not self.player_monster or not self.player_monster_source:
            return
        source = self.player_monster_source
        source["hp"] = self.player_monster.get("hp", source.get("hp", 0))
        source["max_hp"] = self.player_monster.get("max_hp", source.get("max_hp", 0))
        source["shield"] = self.player_monster.get("shield", source.get("shield", 0))

    def _build_battle_state(self, data: dict[str, object] | None) -> dict[str, object]:
        base = dict(data or {})
        name = str(base.get("name", "???"))
        level = int(base.get("level", 1) or 1)
        max_hp = int(base.get("max_hp") or base.get("hp") or 60)
        max_hp = max(1, max_hp)
        hp = int(base.get("hp", max_hp) or max_hp)
        hp = max(0, min(hp, max_hp))
        shield = int(base.get("shield", 0) or 0)
        shield = max(0, min(shield, max_hp))
        sprite_path = base.get("sprite_path") or self.default_monster["sprite_path"]
        base.update(
            {
                "name": name,
                "level": level,
                "max_hp": max_hp,
                "hp": hp,
                "shield": shield,
                "sprite_path": sprite_path,
            }
        )
        ensure_monster_element(base)
        return base

    def _compute_element_damage(
        self,
        attacker: dict[str, object] | None,
        defender: dict[str, object] | None,
        base_damage: int,
    ) -> int:
        bonus = 0
        if is_strong_against(get_monster_element(attacker), get_monster_element(defender)):
            bonus = ELEMENT_DAMAGE_BONUS
        return max(1, base_damage + bonus)

    def _apply_damage(self, target: dict[str, object] | None, amount: int) -> int:
        if not target or amount <= 0:
            return 0
        remaining = amount
        shield = int(target.get("shield", 0) or 0)
        absorbed = min(shield, remaining)
        shield -= absorbed
        remaining -= absorbed
        target["shield"] = shield
        current_hp = int(target.get("hp", 0) or 0)
        new_hp = max(0, current_hp - remaining)
        target["hp"] = new_hp
        if target is self.player_monster:
            self._update_player_source_stats()
        return current_hp - new_hp

    def _add_shield(self, target: dict[str, object] | None, amount: int) -> int:
        if not target or amount <= 0:
            return 0
        max_hp = int(target.get("max_hp", 1) or 1)
        current = int(target.get("shield", 0) or 0)
        new_value = min(max_hp, current + amount)
        target["shield"] = new_value
        if target is self.player_monster:
            self._update_player_source_stats()
        return new_value - current

    def _queue_enemy_turn(self, delay: float | None = None) -> None:
        self._close_use_menu()
        if delay and delay > 0:
            self.phase = "player_message"
            self._schedule_phase_transition(delay, "enemy_turn", self._enable_enemy_attack)
            return
        self.phase = "enemy_turn"
        self.pending_enemy_attack = True

    def _enable_enemy_attack(self) -> None:
        self.pending_enemy_attack = True

    def _execute_enemy_attack(self) -> None:
        if not self.player_monster or not self.enemy_monster:
            return
        self._start_attack_animation("enemy")
        base_damage = max(1, int(self.enemy_monster.get("level", 1) or 1))
        base_damage = max(1, base_damage - max(0, self.player_defense_bonus))
        total_damage = self._compute_element_damage(self.enemy_monster, self.player_monster, base_damage)
        actual = self._apply_damage(self.player_monster, total_damage)
        enemy_name = self.enemy_monster.get("name", "Enemy")
        player_name = self.player_monster.get("name", "player")
        self.bar_message = f"{enemy_name} attacked {player_name} for {actual} damage!"
        if self._check_battle_outcome():
            return
        self.phase = "enemy_message"
        self._schedule_phase_transition(
            self.enemy_damage_message_duration, "player_turn", self._on_player_turn_started
        )

    def _check_battle_outcome(self) -> bool:
        if self.enemy_monster and self.enemy_monster.get("hp", 0) <= 0:
            self._handle_player_victory()
            return True
        if self.player_monster and self.player_monster.get("hp", 0) <= 0:
            self._handle_player_defeat()
            return True
        return False

    def _handle_player_victory(self) -> None:
        if not self.rewards_granted:
            self._grant_victory_rewards()
        self.phase = "victory"
        self.bar_message = "You won! Rewards collected."
        self.message_timer = 0.0
        self.post_message_phase = None
        self.post_message_callback = None
        self.pending_enemy_attack = False
        self._show_victory_overlay()

    def _handle_player_defeat(self) -> None:
        self.phase = "defeat"
        player_name = self.player_monster.get("name", "Your Pokemon") if self.player_monster else "Your Pokemon"
        self.bar_message = f"{player_name} fainted..."
        self.message_timer = 0.0
        self.post_message_phase = None
        self.post_message_callback = None
        self.pending_enemy_attack = False

    def _grant_victory_rewards(self) -> None:
        bag = self._get_player_bag()
        rewards = [
            ("Coins", 100, "ingame_ui/coin.png"),
            ("Heal Potion", 2, "ingame_ui/potion.png"),
            ("Pokeball", 5, "ingame_ui/ball.png"),
        ]
        if bag is not None:
            for name, amount, sprite_path in rewards:
                bag.add_item(name, amount, sprite_path)
        self.rewards_granted = True
        self.victory_rewards_display = rewards

    def _schedule_phase_transition(
        self,
        duration: float,
        next_phase: str,
        callback: Callable[[], None] | None = None,
    ) -> None:
        self.message_timer = max(0.0, duration)
        self.post_message_phase = next_phase
        self.post_message_callback = callback

    def _update_message_timer(self, dt: float) -> None:
        if self.message_timer <= 0:
            return
        self.message_timer = max(0.0, self.message_timer - dt)
        if self.message_timer > 0:
            return
        if not self.post_message_phase:
            return
        next_phase = self.post_message_phase
        self.post_message_phase = None
        self.phase = next_phase
        callback = self.post_message_callback
        self.post_message_callback = None
        if callback:
            callback()

    def _on_player_turn_started(self) -> None:
        if self.phase == "player_turn" and self.player_monster and self.enemy_monster:
            self.bar_message = "Choose an action"

    def _start_player_intro(self, next_phase: str, queue_enemy_attack: bool = False) -> None:
        if not self.player_monster:
            return
        monster_name = self.player_monster.get("name", "???")
        self.phase = "player_intro"
        self.bar_message = f"Go {monster_name}!"
        if queue_enemy_attack:
            self.pending_enemy_attack = True
        callback = self._on_player_turn_started if next_phase == "player_turn" else None
        self._schedule_phase_transition(self.player_intro_duration, next_phase, callback)

    def _update_monster_animation(self, dt: float) -> None:
        if not self.monster_animating:
            return
        self.monster_anim_time = min(self.monster_anim_time + dt, self.monster_anim_duration)
        progress = self.monster_anim_time / self.monster_anim_duration
        self.monster_scale = int(
            self.monster_scale_start + (self.monster_scale_target - self.monster_scale_start) * progress
        )
        if self.monster_anim_time >= self.monster_anim_duration:
            self.monster_animating = False
            self.monster_scale = self.monster_scale_target

    def _update_player_monster_animation(self, dt: float) -> None:
        if not self.player_monster_animating:
            return
        self.player_monster_anim_time = min(self.player_monster_anim_time + dt, self.monster_anim_duration)
        progress = self.player_monster_anim_time / self.monster_anim_duration
        self.player_monster_scale = int(
            self.monster_scale_start + (self.monster_scale_target - self.monster_scale_start) * progress
        )
        if self.player_monster_anim_time >= self.monster_anim_duration:
            self.player_monster_animating = False
            self.player_monster_scale = self.monster_scale_target

    def _start_attack_animation(self, subject: str) -> None:
        if subject not in {"player", "enemy"}:
            return
        self.attack_anim_subject = subject
        self.attack_anim_timer = 0.0

    def _update_attack_animation(self, dt: float) -> None:
        if not self.attack_anim_subject:
            self.player_attack_offset = 0.0
            self.enemy_attack_offset = 0.0
            return
        self.attack_anim_timer = min(self.attack_anim_timer + dt, self.attack_anim_duration)
        progress = self.attack_anim_timer / self.attack_anim_duration
        if progress >= 1.0:
            self.attack_anim_subject = None
            self.player_attack_offset = 0.0
            self.enemy_attack_offset = 0.0
            return
        self.player_attack_offset = 0.0
        self.enemy_attack_offset = 0.0

    def _draw_enemy_monster(self, screen: pg.Surface) -> None:
        surface = self._get_monster_surface_for_draw("enemy")
        if not surface:
            return
        size = max(self.monster_scale_start, min(self.monster_scale_target, self.monster_scale))
        scaled = pg.transform.smoothscale(surface, (size, size))
        center_x = GameSettings.SCREEN_WIDTH - 290 + int(self.enemy_attack_offset)
        center_y = GameSettings.SCREEN_HEIGHT // 2 - 40
        top_left = (center_x - size // 2, center_y - size // 2)
        screen.blit(scaled, top_left)
        self.enemy_monster_rect = pg.Rect(top_left[0], top_left[1], size, size)

    def _draw_player_monster(self, screen: pg.Surface) -> None:
        surface = self._get_monster_surface_for_draw("player")
        if not surface:
            return
        size = max(self.monster_scale_start, min(self.monster_scale_target, self.player_monster_scale))
        scaled = pg.transform.smoothscale(surface, (size, size))
        center_x = 220 + int(self.player_attack_offset)
        center_y = GameSettings.SCREEN_HEIGHT - self.bar_height - 80 - 200
        top_left = (center_x - size // 2, center_y - size // 2)
        screen.blit(scaled, top_left)
        self.player_monster_rect = pg.Rect(top_left[0], top_left[1], size, size)

    def _draw_bar_contents(self, screen: pg.Surface, bar_rect: pg.Rect) -> None:
        if self.bar_message:
            font = self.bar_font or pg.font.SysFont(None, 20)
            text_surface = font.render(self.bar_message, True, (255, 255, 255))
            text_x = bar_rect.x + (bar_rect.width - text_surface.get_width()) // 2
            text_y = bar_rect.y + 12
            screen.blit(text_surface, (text_x, text_y))

        if self.phase == "prompt":
            self._draw_prompt_buttons(screen)
        elif self.phase == "player_turn" and self.player_monster and not self.player_select_overlay.visible:
            self._draw_action_buttons(screen)
            if self.use_menu_visible:
                self._draw_use_menu(screen)

    def _draw_prompt_buttons(self, screen: pg.Surface) -> None:
        if self.accept_button_rect is None or self.decline_button_rect is None:
            self._layout_prompt_buttons()
        font = self.button_font or pg.font.SysFont(None, 18)
        self._draw_icon_button(screen, self.accept_button_rect, self.accept_icon, "Accept", font)
        self._draw_icon_button(screen, self.decline_button_rect, self.decline_icon, "Decline", font)

    def _draw_icon_button(
        self,
        screen: pg.Surface,
        rect: pg.Rect | None,
        icon: Sprite,
        label: str,
        font: pg.font.Font,
    ) -> None:
        if rect is None:
            return
        hover = rect.collidepoint(input_manager.mouse_pos)
        base_color = (100, 100, 100)
        highlight_color = (130, 130, 130)
        pg.draw.rect(screen, highlight_color if hover else base_color, rect, border_radius=12)
        icon_x = rect.x + 10
        icon_y = rect.y + (rect.height - icon.image.get_height()) // 2
        icon.update_pos(Position(icon_x, icon_y))
        icon.draw(screen)
        text_surface = font.render(label, True, (255, 255, 255))
        text_x = icon_x + icon.image.get_width() + 10
        text_y = rect.y + (rect.height - text_surface.get_height()) // 2
        screen.blit(text_surface, (text_x, text_y))

    def _ensure_action_button_defs(self) -> None:
        if self.action_button_defs:
            return
        self.action_button_defs = [
            {"label": "Attack", "icon": self.action_icons[0], "handler": self._handle_action_attack},
            {"label": "Defense", "icon": self.action_icons[1], "handler": self._handle_action_defense},
            {"label": "Switch", "icon": self.action_icons[2], "handler": self._handle_action_switch},
            {"label": "Use", "icon": self.action_icons[3], "handler": self._handle_action_use},
            {"label": "Evolve", "icon": self.action_icons[4], "handler": self._handle_action_evolve},
        ]

    def _compute_action_button_rects(self) -> list[pg.Rect]:
        self._ensure_action_button_defs()
        width = 150
        height = 70
        spacing = 18
        total = len(self.action_button_defs)
        total_width = total * width + (total - 1) * spacing
        start_x = max(40, (GameSettings.SCREEN_WIDTH - total_width) // 2)
        y = GameSettings.SCREEN_HEIGHT - self.bar_height + 70
        rects: list[pg.Rect] = []
        for idx in range(total):
            rects.append(pg.Rect(start_x + idx * (width + spacing), y, width, height))
        self.action_button_rects = rects
        self.use_button_rect = None
        for idx, rect in enumerate(rects):
            if self.action_button_defs[idx].get("handler") == self._handle_action_use:
                self.use_button_rect = rect
                break
        return rects

    def _draw_action_buttons(self, screen: pg.Surface) -> None:
        rects = self._compute_action_button_rects()
        font = self.button_font or pg.font.SysFont(None, 18)
        for rect, button in zip(rects, self.action_button_defs):
            hover = rect.collidepoint(input_manager.mouse_pos)
            pg.draw.rect(screen, (110, 110, 110) if hover else (85, 85, 85), rect, border_radius=12)
            icon: Sprite = button["icon"]
            icon_x = rect.x + 12
            icon_y = rect.y + (rect.height - icon.image.get_height()) // 2
            icon.update_pos(Position(icon_x, icon_y))
            icon.draw(screen)
            label_surface = font.render(button["label"], True, (255, 255, 255))
            text_x = icon_x + icon.image.get_width() + 12
            text_y = rect.y + (rect.height - label_surface.get_height()) // 2
            screen.blit(label_surface, (text_x, text_y))

    def _handle_player_turn_input(self) -> None:
        if not self.player_monster or not self.enemy_monster:
            return
        if self.phase != "player_turn" or self.message_timer > 0:
            return
        rects = self.action_button_rects or self._compute_action_button_rects()
        if not input_manager.mouse_pressed(1):
            return
        mouse_pos = input_manager.mouse_pos
        if self.use_menu_visible:
            if self.use_menu_rect and self.use_menu_rect.collidepoint(mouse_pos):
                if self._handle_use_menu_click(mouse_pos):
                    return
                return
            if not (self.use_button_rect and self.use_button_rect.collidepoint(mouse_pos)):
                self._close_use_menu()
        for rect, button in zip(rects, self.action_button_defs):
            if rect.collidepoint(mouse_pos):
                handler = button.get("handler")
                if callable(handler):
                    handler()
                break

    def _handle_action_attack(self) -> None:
        if not self.player_monster or not self.enemy_monster:
            return
        self._start_attack_animation("player")
        level = int(self.player_monster.get("level", 1) or 1)
        base_damage = max(1, level + max(0, self.player_attack_bonus))
        total_damage = self._compute_element_damage(self.player_monster, self.enemy_monster, base_damage)
        actual = self._apply_damage(self.enemy_monster, total_damage)
        attacker = self.player_monster.get("name", "Pokemon")
        defender = self.enemy_monster.get("name", "enemy")
        self.bar_message = f"{attacker} attacked {defender} for {actual} damage!"
        if self._check_battle_outcome():
            return
        self._queue_enemy_turn(self.player_damage_message_duration)

    def _handle_action_defense(self) -> None:
        if not self.player_monster:
            return
        gain = self._add_shield(self.player_monster, int(self.player_monster.get("level", 1) or 1))
        name = self.player_monster.get("name", "Pokemon")
        self.bar_message = f"{name} fortified their shield +{gain}."
        self._queue_enemy_turn(self.player_damage_message_duration)

    def _handle_action_switch(self) -> None:
        if self.player_select_overlay.visible:
            return
        if self._get_player_bag() is None:
            return
        self._close_use_menu()
        self.bar_message = "Choose a Pokemon to switch in."
        self.pending_switch = True
        self.waiting_for_player_monster = True
        self.player_monster_source = None
        self.phase = "switch_select"
        self._sync_player_overlay_bag()
        self.player_select_overlay.open()

    def _handle_action_use(self) -> None:
        if not self.player_monster:
            return
        if self.use_menu_visible:
            self._close_use_menu()
            return
        bag = self._get_player_bag()
        if bag is None:
            self.bar_message = "You do not have a bag."
            return
        if not self._any_potions_available():
            self.bar_message = "No battle items available."
            return
        self.use_menu_visible = True

    def _handle_action_evolve(self) -> None:
        if not self.player_monster:
            return
        bag = self._get_player_bag()
        if bag is None:
            self.bar_message = "You do not have a bag."
            return
        next_form = self._get_next_evolution_name(self.player_monster)
        if not next_form:
            name = self.player_monster.get("name", "Pokemon")
            self.bar_message = f"{name} cannot evolve."
            return
        if bag.get_item_count("Candy") < CANDY_COST_FOR_EVOLUTION:
            self.bar_message = f"You need {CANDY_COST_FOR_EVOLUTION} Candies."
            return
        if not bag.use_item("Candy", CANDY_COST_FOR_EVOLUTION):
            self.bar_message = f"You need {CANDY_COST_FOR_EVOLUTION} Candies."
            return
        self._apply_player_evolution(next_form)

    def _get_next_evolution_name(self, monster: dict[str, object] | None) -> str | None:
        if not monster:
            return None
        name = str(monster.get("name", "")).strip()
        if not name:
            return None
        return EVOLUTION_CHAIN.get(name.lower())

    def _apply_player_evolution(self, target_name: str) -> None:
        if not self.player_monster:
            return
        template = get_monster_template(target_name) or {"name": target_name}
        old_name = self.player_monster.get("name", "Pokemon")
        new_name = template.get("name", target_name)
        sprite_path = template.get("sprite_path", self.player_monster.get("sprite_path"))
        current_level = int(self.player_monster.get("level", 1) or 1)
        template_level = int(template.get("level", current_level) or current_level)
        new_level = max(current_level, template_level)
        template_max = int(template.get("max_hp", self.player_monster.get("max_hp", 1)) or 1)
        current_max = int(self.player_monster.get("max_hp", template_max) or template_max)
        new_max_hp = max(current_max, template_max)
        self.player_monster.update(
            {
                "name": new_name,
                "sprite_path": sprite_path,
                "level": new_level,
                "max_hp": new_max_hp,
                "hp": new_max_hp,
                "shield": 0,
            }
        )
        ensure_monster_element(self.player_monster)
        self._update_player_source_after_evolution()
        self._load_player_monster_assets()
        self.bar_message = f"{old_name} evolved into {new_name}!"
        self._queue_enemy_turn(self.player_damage_message_duration)

    def _update_player_source_after_evolution(self) -> None:
        if not self.player_monster_source or not self.player_monster:
            return
        fields = ("name", "sprite_path", "level", "max_hp", "hp", "shield")
        for field in fields:
            self.player_monster_source[field] = self.player_monster.get(field)
        ensure_monster_element(self.player_monster_source)
        self._sync_player_overlay_bag()

    def _any_potions_available(self) -> bool:
        return any(option.get("count", 0) > 0 for option in self._get_use_menu_options())

    def _get_use_menu_options(self) -> list[dict[str, object]]:
        bag = self._get_player_bag()
        if not bag:
            return []
        options = [
            {
                "label": "Heal Potion",
                "item_name": "Heal Potion",
                "description": f"+{HEAL_POTION_AMOUNT} HP",
                "handler": self._use_heal_potion,
            },
            {
                "label": "Strength Potion",
                "item_name": "Strength Potion",
                "description": f"+{STRENGTH_POTION_BONUS} Attack",
                "handler": self._use_strength_potion,
            },
            {
                "label": "Defense Potion",
                "item_name": "Defense Potion",
                "description": f"-{DEFENSE_POTION_BONUS} Damage",
                "handler": self._use_defense_potion,
            },
        ]
        for option in options:
            option["count"] = bag.get_item_count(option["item_name"])
        return options

    def _draw_use_menu(self, screen: pg.Surface) -> None:
        options = self._get_use_menu_options()
        if not options:
            self._close_use_menu()
            return
        anchor = self.use_button_rect
        if anchor is None:
            self._close_use_menu()
            return
        width = 280
        option_height = 56
        height = option_height * len(options) + 18
        bar_top = GameSettings.SCREEN_HEIGHT - self.bar_height
        x = max(24, min(GameSettings.SCREEN_WIDTH - width - 24, anchor.right - width))
        y = anchor.y - height - 12
        if y < bar_top + 8:
            y = min(GameSettings.SCREEN_HEIGHT - height - 14, anchor.bottom + 12)
        self.use_menu_rect = pg.Rect(x, y, width, height)
        pg.draw.rect(screen, (35, 35, 35), self.use_menu_rect, border_radius=14)
        pg.draw.rect(screen, (200, 200, 200), self.use_menu_rect, 2, border_radius=14)
        font = self.button_font or pg.font.SysFont(None, 18)
        sub_font = self.info_hp_font or pg.font.SysFont(None, 14)
        self.use_option_rects = []
        for idx, option in enumerate(options):
            row_rect = pg.Rect(x + 10, y + 8 + idx * option_height, width - 20, option_height - 12)
            self.use_option_rects.append(row_rect)
            count = int(option.get("count", 0))
            available = count > 0
            hover = row_rect.collidepoint(input_manager.mouse_pos) and available
            base_color = (80, 80, 80) if available else (50, 50, 50)
            fill_color = (120, 120, 120) if hover else base_color
            pg.draw.rect(screen, fill_color, row_rect, border_radius=10)
            label_color = (255, 255, 255) if available else (170, 170, 170)
            label_surface = font.render(option["label"], True, label_color)
            screen.blit(label_surface, (row_rect.x + 12, row_rect.y + 4))
            desc_surface = sub_font.render(option.get("description", ""), True, label_color)
            screen.blit(desc_surface, (row_rect.x + 12, row_rect.bottom - desc_surface.get_height() - 6))
            count_surface = font.render(f"x{count}", True, label_color)
            screen.blit(count_surface, (row_rect.right - count_surface.get_width() - 12, row_rect.y + 8))

    def _handle_use_menu_click(self, mouse_pos: tuple[int, int]) -> bool:
        options = self._get_use_menu_options()
        if not options or not self.use_option_rects:
            return False
        for rect, option in zip(self.use_option_rects, options):
            if not rect.collidepoint(mouse_pos):
                continue
            if option.get("count", 0) <= 0:
                self.bar_message = f"No {option['label']} left."
                return True
            handler = option.get("handler")
            if callable(handler):
                handler()
                return True
        return False

    def _close_use_menu(self) -> None:
        self.use_menu_visible = False
        self.use_menu_rect = None
        self.use_option_rects = []

    def _use_heal_potion(self) -> None:
        if not self.player_monster:
            return
        bag = self._get_player_bag()
        if bag is None:
            self.bar_message = "No bag available."
            self._close_use_menu()
            return
        max_hp = int(self.player_monster.get("max_hp", 0) or 0)
        current_hp = int(self.player_monster.get("hp", 0) or 0)
        if max_hp <= 0 or current_hp >= max_hp:
            name = self.player_monster.get("name", "Pokemon")
            self.bar_message = f"{name} is already at full HP."
            self._close_use_menu()
            return
        if not bag.use_item("Heal Potion"):
            if not bag.use_item("Potion"):
                self.bar_message = "No Heal Potions left."
                self._close_use_menu()
                return
        heal_amount = min(HEAL_POTION_AMOUNT, max_hp - current_hp)
        self.player_monster["hp"] = current_hp + heal_amount
        self._update_player_source_stats()
        name = self.player_monster.get("name", "Pokemon")
        self.bar_message = f"{name} recovered {heal_amount} HP!"
        self._close_use_menu()
        self._queue_enemy_turn(self.player_damage_message_duration)

    def _use_strength_potion(self) -> None:
        if not self.player_monster:
            return
        bag = self._get_player_bag()
        if bag is None or not bag.use_item("Strength Potion"):
            self.bar_message = "No Strength Potions left."
            self._close_use_menu()
            return
        self.player_attack_bonus += STRENGTH_POTION_BONUS
        name = self.player_monster.get("name", "Pokemon")
        self.bar_message = f"{name}'s attack rose (+{STRENGTH_POTION_BONUS})."
        self._close_use_menu()
        self._queue_enemy_turn(self.player_damage_message_duration)

    def _use_defense_potion(self) -> None:
        if not self.player_monster:
            return
        bag = self._get_player_bag()
        if bag is None or not bag.use_item("Defense Potion"):
            self.bar_message = "No Defense Potions left."
            self._close_use_menu()
            return
        self.player_defense_bonus += DEFENSE_POTION_BONUS
        name = self.player_monster.get("name", "Pokemon")
        self.bar_message = f"{name}'s defense hardened (+{DEFENSE_POTION_BONUS})."
        self._close_use_menu()
        self._queue_enemy_turn(self.player_damage_message_duration)

    def _draw_player_select_button(self, screen: pg.Surface) -> None:
        if not self.waiting_for_player_monster:
            self.player_select_button_rect = None
            return
        width, height = self.player_select_button.image.get_size()
        button_x = 100
        button_y = GameSettings.SCREEN_HEIGHT // 2 - height // 2
        self.player_select_button.update_pos(Position(button_x, button_y))
        self.player_select_button.draw(screen)
        self.player_select_button_rect = pg.Rect(button_x, button_y, width, height)
        font = self.player_button_font or pg.font.SysFont(None, 18)
        label = "Choose Pokemon"
        text_surface = font.render(label, True, (0, 0, 0))
        text_x = button_x + (width - text_surface.get_width()) // 2
        text_y = button_y + (height - text_surface.get_height()) // 2
        screen.blit(text_surface, (text_x, text_y))

    def _handle_player_select_button(self) -> None:
        if not self.waiting_for_player_monster or self.player_select_overlay.visible:
            return
        if self.player_select_button_rect is None:
            return
        if not input_manager.mouse_pressed(1):
            return
        if self.player_select_button_rect.collidepoint(input_manager.mouse_pos):
            if self._get_player_bag() is None:
                return
            self._sync_player_overlay_bag()
            self.player_select_overlay.open()

    def _on_player_monster_selected(self, monster: dict[str, object]) -> None:
        self.player_monster_source = monster
        self.player_battle_state = self._build_battle_state(monster)
        self.player_monster = self.player_battle_state
        self.player_monster_scale = self.monster_scale_start
        self.player_monster_anim_time = 0.0
        self.player_monster_animating = True
        self.show_player_monster = True
        self._load_player_monster_assets()
        next_phase = "player_turn"
        queue_enemy = False
        if self.pending_switch and self.phase != "accepted":
            next_phase = "enemy_turn"
            queue_enemy = True
        self._update_player_source_stats()
        self.waiting_for_player_monster = False
        self.pending_switch = False
        self._start_player_intro(next_phase, queue_enemy_attack=queue_enemy)

    def _load_player_monster_assets(self) -> None:
        sprite_path = None
        if self.player_monster:
            sprite_path = self.player_monster.get("sprite_path")
        if not sprite_path:
            sprite_path = self.default_monster["sprite_path"]
        try:
            self.player_monster_surface = resource_manager.get_image(sprite_path)
        except Exception:
            self.player_monster_surface = None
        self.player_attack_frames = self._load_attack_frames(sprite_path)

    def _extract_sprite_index(self, sprite_path: object) -> int | None:
        if not sprite_path:
            return None
        match = re.search(r"(\d+)(?!.*\d)", str(sprite_path))
        if not match:
            return None
        try:
            return int(match.group(1))
        except ValueError:
            return None

    def _derive_attack_sprite_path(self, sprite_path: object) -> str | None:
        index = self._extract_sprite_index(sprite_path)
        if index is None:
            return None
        return f"sprites/sprite{index}_attack.png"

    def _load_attack_frames(self, sprite_path: object) -> list[pg.Surface]:
        attack_path = self._derive_attack_sprite_path(sprite_path)
        if not attack_path:
            return []
        try:
            sheet = resource_manager.get_image(attack_path)
        except Exception:
            return []
        return self._slice_attack_frames(sheet, frame_count=4)

    def _slice_attack_frames(self, sheet: pg.Surface, frame_count: int) -> list[pg.Surface]:
        if frame_count <= 1:
            return [sheet.copy()]
        width, height = sheet.get_size()
        if width <= 0 or height <= 0:
            return []
        frame_width = width // frame_count
        if frame_width <= 0:
            return [sheet.copy()]
        frames: list[pg.Surface] = []
        for idx in range(frame_count):
            rect = pg.Rect(idx * frame_width, 0, frame_width, height)
            rect.clamp_ip(pg.Rect(0, 0, width, height))
            frame = sheet.subsurface(rect).copy()
            frames.append(frame)
        return frames if frames else [sheet.copy()]

    def _should_use_attack_sprite(self, subject: str) -> bool:
        return self.attack_anim_subject == subject

    def _get_monster_surface_for_draw(self, subject: str) -> pg.Surface | None:
        if subject == "player":
            if self._should_use_attack_sprite("player"):
                frame = self._get_attack_frame(self.player_attack_frames)
                if frame:
                    return frame
            return self.player_monster_surface
        if subject == "enemy":
            if self._should_use_attack_sprite("enemy"):
                frame = self._get_attack_frame(self.enemy_attack_frames)
                if frame:
                    return frame
            return self.monster_surface
        return None

    def _get_attack_frame(self, frames: list[pg.Surface]) -> pg.Surface | None:
        if not frames or self.attack_anim_duration <= 0:
            return None
        progress = max(0.0, min(1.0, self.attack_anim_timer / self.attack_anim_duration))
        index = min(len(frames) - 1, int(progress * len(frames)))
        return frames[index] if 0 <= index < len(frames) else None

    def _draw_enemy_info_card(self, screen: pg.Surface) -> None:
        if not self.enemy_monster:
            return
        margin = 20
        banner_w, banner_h = self.info_banner.image.get_size()
        x = GameSettings.SCREEN_WIDTH - banner_w - margin
        y = margin
        self._draw_info_card(screen, self.enemy_monster, Position(x, y))

    def _draw_player_info_card(self, screen: pg.Surface) -> None:
        if not self.player_monster:
            return
        margin = 20
        banner_w, banner_h = self.info_banner.image.get_size()
        x = margin
        y = GameSettings.SCREEN_HEIGHT - self.bar_height - banner_h - margin
        self._draw_info_card(screen, self.player_monster, Position(x, y))

    def _draw_info_card(self, screen: pg.Surface, monster: dict[str, object], pos: Position) -> None:
        self.info_banner.update_pos(pos)
        self.info_banner.draw(screen)
        icon_size = (60, 60)
        sprite = self._get_info_sprite(monster.get("sprite_path"), icon_size)
        icon_x = pos.x + 20
        icon_y = pos.y + (self.info_banner.image.get_height() - icon_size[1]) // 2
        if sprite:
            screen.blit(sprite, (icon_x, icon_y))
        name_font = self.info_name_font or pg.font.SysFont(None, 22)
        hp_font = self.info_hp_font or pg.font.SysFont(None, 16)
        name = str(monster.get("name", "???"))
        name_surface = name_font.render(name, True, (0, 0, 0))
        name_x = icon_x + icon_size[0] + 14
        name_y = pos.y + 18
        screen.blit(name_surface, (name_x, name_y))
        element_icon = get_element_icon_sprite(monster.get("element"))
        if element_icon:
            icon_x_pos = name_x + name_surface.get_width() + 6
            icon_y_pos = name_y + (name_surface.get_height() - element_icon.rect.height) // 2
            element_icon.update_pos(Position(icon_x_pos, icon_y_pos))
            element_icon.draw(screen)
        level_surface = name_font.render(f"lv{monster.get('level', '?')}", True, (0, 0, 0))
        level_x = pos.x + self.info_banner.image.get_width() - level_surface.get_width() - 20
        screen.blit(level_surface, (level_x, name_y))
        bar_y = name_y + name_surface.get_height() + 6
        bar_rect = pg.Rect(name_x, bar_y, max(60, level_x - name_x - 20), 12)
        self._draw_info_hp_bar(screen, bar_rect, monster)
        hp_text = f"{monster.get('hp', 0)} / {monster.get('max_hp', 0)}"
        hp_surface = hp_font.render(hp_text, True, (0, 0, 0))
        shield_rect = pg.Rect(bar_rect.x, bar_rect.bottom + 3, bar_rect.width, 5)
        self._draw_shield_bar(screen, shield_rect, monster)
        info_y = shield_rect.bottom + 4
        screen.blit(hp_surface, (name_x, info_y))

    def _draw_info_hp_bar(self, screen: pg.Surface, rect: pg.Rect, monster: dict[str, object]) -> None:
        pg.draw.rect(screen, (60, 60, 60), rect, border_radius=6)
        max_hp = monster.get("max_hp", 1) or 1
        hp = max(0, min(monster.get("hp", 0), max_hp))
        ratio = hp / max_hp
        if ratio <= 0:
            return
        fill_rect = rect.copy()
        fill_rect.width = max(4, int(rect.width * ratio))
        pg.draw.rect(screen, (76, 187, 23), fill_rect, border_radius=6)

    def _draw_shield_bar(self, screen: pg.Surface, rect: pg.Rect, monster: dict[str, object]) -> None:
        pg.draw.rect(screen, (20, 20, 30), rect, border_radius=3)
        max_hp = monster.get("max_hp", 1) or 1
        shield = max(0, min(monster.get("shield", 0), max_hp))
        if shield <= 0:
            return
        ratio = shield / max_hp
        fill_rect = rect.copy()
        fill_rect.width = max(2, int(rect.width * ratio))
        pg.draw.rect(screen, (64, 149, 255), fill_rect, border_radius=3)

    def _draw_monster_status_bar(
        self, screen: pg.Surface, monster: dict[str, object] | None, rect: pg.Rect | None
    ) -> None:
        if not monster or rect is None:
            return
        bar_width = max(160, rect.width)
        center_x = rect.centerx
        hp_rect = pg.Rect(center_x - bar_width // 2, rect.top - 26, bar_width, 12)
        hp_rect.clamp_ip(pg.Rect(20, 20, GameSettings.SCREEN_WIDTH - 40, GameSettings.SCREEN_HEIGHT - 40))
        self._draw_info_hp_bar(screen, hp_rect, monster)
        shield_rect = pg.Rect(hp_rect.x, hp_rect.bottom + 2, bar_width, 5)
        shield_rect.clamp_ip(pg.Rect(20, 20, GameSettings.SCREEN_WIDTH - 40, GameSettings.SCREEN_HEIGHT - 40))
        self._draw_shield_bar(screen, shield_rect, monster)

    def _get_info_sprite(self, path: object, size: tuple[int, int]) -> pg.Surface | None:
        if not path:
            path = self.default_monster["sprite_path"]
        key = (str(path), size)
        cached = self._info_sprite_cache.get(key)
        if cached is not None:
            return cached
        try:
            image = resource_manager.get_image(str(path))
        except Exception:
            return None
        scaled = pg.transform.smoothscale(image, size)
        self._info_sprite_cache[key] = scaled
        return scaled

    def _get_victory_frame_rect(self) -> pg.Rect:
        frame_w, frame_h = self.victory_frame.image.get_size()
        frame_x = (GameSettings.SCREEN_WIDTH - frame_w) // 2
        frame_y = (GameSettings.SCREEN_HEIGHT - frame_h) // 2
        return pg.Rect(frame_x, frame_y, frame_w, frame_h)

    def _layout_victory_button(self, frame_rect: pg.Rect) -> None:
        btn_width = self.victory_button.hitbox.width
        btn_height = self.victory_button.hitbox.height
        combined_width = btn_width + 120
        start_x = frame_rect.x + (frame_rect.width - combined_width) // 2
        btn_x = start_x
        btn_y = frame_rect.bottom - btn_height - 30
        self.victory_button.hitbox.topleft = (btn_x, btn_y)
        font = self.victory_button_font or pg.font.SysFont(None, 24)
        text_x = btn_x + btn_width + 12
        text_y = btn_y + (btn_height - font.get_height()) // 2
        self._victory_button_text_pos = (text_x, text_y)

    def _draw_victory_overlay(self, screen: pg.Surface) -> None:
        dark = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
        dark.fill((0, 0, 0, 160))
        screen.blit(dark, (0, 0))
        frame_rect = self._get_victory_frame_rect()
        self._layout_victory_button(frame_rect)
        self.victory_frame.update_pos(Position(frame_rect.x, frame_rect.y))
        self.victory_frame.draw(screen)
        title_font = self.victory_title_font or pg.font.SysFont(None, 32)
        title_surface = title_font.render("Battle Rewards", True, (0, 0, 0))
        title_x = frame_rect.x + (frame_rect.width - title_surface.get_width()) // 2
        title_y = frame_rect.y + 28
        screen.blit(title_surface, (title_x, title_y))
        body_font = self.victory_body_font or pg.font.SysFont(None, 22)
        icon_size = (72, 72)
        spacing = 50
        total = len(self.victory_rewards_display)
        if total > 0:
            total_width = total * icon_size[0] + (total - 1) * spacing
            start_x = frame_rect.x + (frame_rect.width - total_width) // 2
            center_y = frame_rect.y + 160
            for idx, reward in enumerate(self.victory_rewards_display):
                name, amount, sprite_path = reward
                icon = self._get_victory_icon_sprite(sprite_path, icon_size)
                icon_x = start_x + idx * (icon_size[0] + spacing)
                icon_y = center_y - icon_size[1] // 2
                label_surface = body_font.render(name, True, (0, 0, 0))
                label_x = icon_x + (icon_size[0] - label_surface.get_width()) // 2
                label_y = icon_y - label_surface.get_height() - 6
                screen.blit(label_surface, (label_x, label_y))
                if icon:
                    icon.update_pos(Position(icon_x, icon_y))
                    icon.draw(screen)
                number_surface = body_font.render(str(amount), True, (0, 0, 0))
                num_x = icon_x + (icon_size[0] - number_surface.get_width()) // 2
                num_y = icon_y + icon_size[1] + 8
                screen.blit(number_surface, (num_x, num_y))
        self.victory_button.draw(screen)
        label_font = self.victory_button_font or pg.font.SysFont(None, 24)
        text_surface = label_font.render("Next", True, (0, 0, 0))
        screen.blit(text_surface, self._victory_button_text_pos)

    def _get_victory_icon_sprite(self, path: str, size: tuple[int, int]) -> Sprite | None:
        if not path:
            return None
        key = f"{path}_{size[0]}x{size[1]}"
        sprite = self._victory_icon_cache.get(key)
        if sprite is None:
            try:
                sprite = Sprite(path, size)
            except Exception:
                return None
            self._victory_icon_cache[key] = sprite
        return sprite

    def _show_victory_overlay(self) -> None:
        self.victory_overlay_visible = True
        self.phase = "victory_overlay"

    def _on_victory_next_pressed(self) -> None:
        if not self.victory_overlay_visible:
            return
        self.victory_overlay_visible = False
        self._return_to_game()

