from __future__ import annotations

import math

import pygame as pg

from src.core import GameManager
from src.entities.entity import Entity
from src.sprites import Animation, Sprite
from src.utils import GameSettings, Position, PositionCamera


class Shopkeeper(Entity):
    def __init__(
        self,
        x: float,
        y: float,
        game_manager: GameManager,
        *,
        name: str = "Merchant",
        radius_tiles: float = 2.0,
        sprite_path: str = "character/ow7.png",
    ) -> None:
        super().__init__(x, y, game_manager)
        self.animation = Animation(
            sprite_path,
            ["down", "left", "right", "up"],
            4,
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE),
        )
        self.animation.update_pos(self.position)
        self.name = name
        self.interaction_radius = max(GameSettings.TILE_SIZE, radius_tiles * GameSettings.TILE_SIZE)
        self._player_in_range = False
        self._player_in_front = False
        self.warning_sign = Sprite("exclamation.png", (GameSettings.TILE_SIZE // 2, GameSettings.TILE_SIZE // 2))
        self._update_warning_sign_position()

    def update(self, dt: float) -> None:
        super().update(dt)
        player = self.game_manager.player
        if player is None:
            self._player_in_range = False
            self._player_in_front = False
            return
        dx = player.position.x - self.position.x
        dy = player.position.y - self.position.y
        distance = math.hypot(dx, dy)
        self._player_in_range = distance <= self.interaction_radius
        self._player_in_front = self._check_player_in_front(player)
        self._update_warning_sign_position()

    def draw(self, screen: pg.Surface, camera: PositionCamera) -> None:
        super().draw(screen, camera)
        if self._player_in_range and self._player_in_front:
            self.warning_sign.draw(screen, camera)

    def can_interact(self) -> bool:
        return self._player_in_range and self._player_in_front

    def distance_to_player(self) -> float:
        player = self.game_manager.player
        if player is None:
            return float("inf")
        return math.hypot(player.position.x - self.position.x, player.position.y - self.position.y)

    def get_display_name(self) -> str:
        return self.name

    def _update_warning_sign_position(self) -> None:
        offset_x = GameSettings.TILE_SIZE // 4
        offset_y = GameSettings.TILE_SIZE // 2
        self.warning_sign.update_pos(Position(self.position.x + offset_x, self.position.y - offset_y))

    def warning_sign_screen_rect(self, camera: PositionCamera | None) -> pg.Rect | None:
        if camera is None:
            return None
        return camera.transform_rect(self.warning_sign.rect.copy())

    def warning_sign_contains(self, camera: PositionCamera | None, point: tuple[int, int]) -> bool:
        rect = self.warning_sign_screen_rect(camera)
        if rect is None:
            return False
        return rect.collidepoint(point)

    def _check_player_in_front(self, player) -> bool:
        player_rect = player.animation.rect
        keeper_rect = self.animation.rect
        tolerance = GameSettings.TILE_SIZE // 2
        front_rect = pg.Rect(
            keeper_rect.x - tolerance,
            keeper_rect.bottom,
            keeper_rect.width + tolerance * 2,
            GameSettings.TILE_SIZE,
        )
        return front_rect.colliderect(player_rect)