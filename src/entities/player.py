from __future__ import annotations
import pygame as pg
from .entity import Entity
from src.core.services import input_manager
from src.utils import Position, PositionCamera, GameSettings, Logger, Direction
from src.core import GameManager
import math
from typing import override

class Player(Entity):
    speed: float = 4.0 * GameSettings.TILE_SIZE
    game_manager: GameManager

    def __init__(self, x: float, y: float, game_manager: GameManager) -> None:
        super().__init__(x, y, game_manager)
        self._teleport_cooldown = 0.0
        self._active_teleport_id: str | None = None
        self._movement_locked = False

    def lock_movement(self) -> None:
        self._movement_locked = True

    def unlock_movement(self) -> None:
        self._movement_locked = False

    @override
    def update(self, dt: float) -> None:
        dis = Position(0, 0)
        if self._movement_locked:
            super().update(dt)
            return
        '''
        [TODO HACKATHON 2]
        Calculate the distance change, and then normalize the distance
        
        [TODO HACKATHON 4]
        Check if there is collision, if so try to make the movement smooth
        Hint #1 : use entity.py _snap_to_grid function or create a similar function
        Hint #2 : Beware of glitchy teleportation, you must do
                    1. Update X
                    2. If collide, snap to grid
                    3. Update Y
                    4. If collide, snap to grid
                  instead of update both x, y, then snap to grid
        
        if input_manager.key_down(pg.K_LEFT) or input_manager.key_down(pg.K_a):
            dis.x -= ...
        if input_manager.key_down(pg.K_RIGHT) or input_manager.key_down(pg.K_d):
            dis.x += ...
        if input_manager.key_down(pg.K_UP) or input_manager.key_down(pg.K_w):
            dis.y -= ...
        if input_manager.key_down(pg.K_DOWN) or input_manager.key_down(pg.K_s):
            dis.y += ...
        
        self.position = ...
        '''
        raw_x = 0
        raw_y = 0
        if input_manager.key_down(pg.K_LEFT) or input_manager.key_down(pg.K_a):
            raw_x -= 1
        if input_manager.key_down(pg.K_RIGHT) or input_manager.key_down(pg.K_d):
            raw_x += 1
        if input_manager.key_down(pg.K_UP) or input_manager.key_down(pg.K_w):
            raw_y -= 1
        if input_manager.key_down(pg.K_DOWN) or input_manager.key_down(pg.K_s):
            raw_y += 1

        if raw_x != 0 or raw_y != 0:
            if abs(raw_x) >= abs(raw_y):
                self.direction = Direction.LEFT if raw_x < 0 else Direction.RIGHT
            else:
                self.direction = Direction.UP if raw_y < 0 else Direction.DOWN

        # If there is input, normalize so diagonal speed == straight speed
        if raw_x != 0 or raw_y != 0:
            length = math.hypot(raw_x, raw_y)
            nx = raw_x / length
            ny = raw_y / length

            # displacement in pixels = direction * speed(pixels/sec) * dt(seconds)
            dis.x = nx * self.speed * dt
            dis.y = ny * self.speed * dt

        # Move in X then Y and check collisions separately to avoid corner clipping
        if dis.x != 0:
            prev_x = self.position.x
            self.position.x += dis.x
            # update animation rect to reflect tentative position
            self.animation.update_pos(self.position)
            # if collision with map or enemies, snap to grid on X axis
            if self.game_manager.check_collision(self.animation.rect):
                # revert X movement and snap to grid to avoid getting stuck inside tiles
                self.position.x = self._snap_to_grid(prev_x)
                self.animation.update_pos(self.position)

        if dis.y != 0:
            prev_y = self.position.y
            self.position.y += dis.y
            self.animation.update_pos(self.position)
            if self.game_manager.check_collision(self.animation.rect):
                self.position.y = self._snap_to_grid(prev_y)
                self.animation.update_pos(self.position)
        
        # handle teleport debounce timer
        if self._teleport_cooldown > 0:
            self._teleport_cooldown = max(0.0, self._teleport_cooldown - dt)

        # Check teleportation
        tp = self.game_manager.current_map.check_teleport(self.position)
        if tp:
            teleport_id = f"{int(tp.pos.x)}:{int(tp.pos.y)}:{tp.destination}"
            if self._teleport_cooldown <= 0 and teleport_id != self._active_teleport_id:
                self.game_manager.switch_map(tp.destination)
                self._teleport_cooldown = 0.5
                self._active_teleport_id = teleport_id
        else:
            self._active_teleport_id = None
                
        super().update(dt)

    @override
    def draw(self, screen: pg.Surface, camera: PositionCamera) -> None:
        super().draw(screen, camera)
        
    @override
    def to_dict(self) -> dict[str, object]:
        return super().to_dict()
    
    @classmethod
    @override
    def from_dict(cls, data: dict[str, object], game_manager: GameManager) -> Player:
        return cls(data["x"] * GameSettings.TILE_SIZE, data["y"] * GameSettings.TILE_SIZE, game_manager)

