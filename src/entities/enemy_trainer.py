from __future__ import annotations
import pygame
from enum import Enum
from dataclasses import dataclass
from typing import TYPE_CHECKING, override, cast
from copy import deepcopy

from .entity import Entity
from src.sprites import Sprite
from src.core import GameManager
from src.core.services import input_manager, scene_manager
from src.utils import GameSettings, Direction, Position, PositionCamera
from src.utils.elements import ensure_monster_element

if TYPE_CHECKING:
    from src.scenes.battle_scene import BattleScene


class EnemyTrainerClassification(Enum):
    STATIONARY = "stationary"

@dataclass
class IdleMovement:
    def update(self, enemy: "EnemyTrainer", dt: float) -> None:
        return

class EnemyTrainer(Entity):
    DEFAULT_MONSTER: dict[str, object] = {
        "name": "Venusaur",
        "hp": 160,
        "max_hp": 160,
        "level": 30,
        "sprite_path": "menu_sprites/menusprite4.png",
        "element": "Land",
    }

    classification: EnemyTrainerClassification
    max_tiles: int | None
    _movement: IdleMovement
    warning_sign: Sprite
    detected: bool
    los_direction: Direction

    @override
    def __init__(
        self,
        x: float,
        y: float,
        game_manager: GameManager,
        classification: EnemyTrainerClassification = EnemyTrainerClassification.STATIONARY,
        max_tiles: int | None = 2,
        facing: Direction | None = None,
        monster: dict[str, object] | None = None,
    ) -> None:
        super().__init__(x, y, game_manager)
        self.classification = classification
        self.max_tiles = max_tiles
        if classification == EnemyTrainerClassification.STATIONARY:
            self._movement = IdleMovement()
            if facing is None:
                raise ValueError("Idle EnemyTrainer requires a 'facing' Direction at instantiation")
            self._set_direction(facing)
        else:
            raise ValueError("Invalid classification")
        self.warning_sign = Sprite("exclamation.png", (GameSettings.TILE_SIZE // 2, GameSettings.TILE_SIZE // 2))
        self._update_warning_sign_position()
        self.detected = False
        self.encounter_monster = deepcopy(monster) if monster else deepcopy(self.DEFAULT_MONSTER)
        ensure_monster_element(self.encounter_monster)

    @override
    def update(self, dt: float) -> None:
        self._movement.update(self, dt)
        self._has_los_to_player()
        if self.detected:
            if input_manager.key_pressed(pygame.K_SPACE):
                self._start_battle()
            elif input_manager.mouse_pressed(1):
                self._check_warning_click()
        self._update_warning_sign_position()
        self.animation.update_pos(self.position)

    @override
    def draw(self, screen: pygame.Surface, camera: PositionCamera) -> None:
        # Draw trainer sprite without debug hitboxes
        self.animation.draw(screen, camera)
        if self.detected:
            self.warning_sign.draw(screen, camera)

    def _set_direction(self, direction: Direction) -> None:
        self.direction = direction
        if direction == Direction.RIGHT:
            self.animation.switch("right")
        elif direction == Direction.LEFT:
            self.animation.switch("left")
        elif direction == Direction.DOWN:
            self.animation.switch("down")
        else:
            self.animation.switch("up")
        self.los_direction = self.direction

    def _update_warning_sign_position(self) -> None:
        offset_x = GameSettings.TILE_SIZE // 4
        offset_y = GameSettings.TILE_SIZE // 2
        self.warning_sign.update_pos(Position(self.position.x + offset_x, self.position.y - offset_y))

    def _get_los_rect(self) -> pygame.Rect | None:
        tiles_ahead = self.max_tiles if self.max_tiles and self.max_tiles > 0 else 1
        tile = GameSettings.TILE_SIZE
        length = tiles_ahead * tile
        base_rect = pygame.Rect(self.position.x, self.position.y, tile, tile)
        direction = getattr(self, "los_direction", self.direction)

        if direction == Direction.UP:
            return pygame.Rect(base_rect.x, base_rect.y - length, tile, length)
        if direction == Direction.DOWN:
            return pygame.Rect(base_rect.x, base_rect.y + tile, tile, length)
        if direction == Direction.LEFT:
            return pygame.Rect(base_rect.x - length, base_rect.y, length, tile)
        if direction == Direction.RIGHT:
            return pygame.Rect(base_rect.x + tile, base_rect.y, length, tile)
        return None

    def _has_los_to_player(self) -> None:
        player = self.game_manager.player
        if player is None:
            self.detected = False
            return
        los_rect = self._get_los_rect()
        if los_rect is None:
            self.detected = False
            return
        player_rect = pygame.Rect(
            player.position.x,
            player.position.y,
            GameSettings.TILE_SIZE,
            GameSettings.TILE_SIZE,
        )
        self.detected = los_rect.colliderect(player_rect)

    def _warning_sign_screen_rect(self) -> pygame.Rect | None:
        player = self.game_manager.player
        if player is None:
            return None
        camera = getattr(player, "camera", None)
        if camera is None:
            return None
        return camera.transform_rect(self.warning_sign.rect.copy())

    def _check_warning_click(self) -> None:
        rect = self._warning_sign_screen_rect()
        if rect is None:
            return
        if rect.collidepoint(input_manager.mouse_pos):
            self._start_battle()

    def _start_battle(self) -> None:
        battle_scene = scene_manager.get_scene("battle")
        if battle_scene is None:
            return
        try:
            battle = cast("BattleScene", battle_scene)
            if hasattr(battle, "start_battle"):
                battle.start_battle(self)
        except Exception:
            pass
        scene_manager.change_scene("battle")

    def get_encounter_monster(self) -> dict[str, object]:
        return deepcopy(self.encounter_monster)

    @classmethod
    @override
    def from_dict(cls, data: dict, game_manager: GameManager) -> "EnemyTrainer":
        classification = EnemyTrainerClassification(data.get("classification", "stationary"))
        max_tiles = data.get("max_tiles")
        facing_val = data.get("facing")
        facing: Direction | None = None
        if facing_val is not None:
            if isinstance(facing_val, str):
                facing = Direction[facing_val]
            elif isinstance(facing_val, Direction):
                facing = facing_val
        if facing is None and classification == EnemyTrainerClassification.STATIONARY:
            facing = Direction.DOWN
        monster_data = data.get("monster")
        return cls(
            data["x"] * GameSettings.TILE_SIZE,
            data["y"] * GameSettings.TILE_SIZE,
            game_manager,
            classification,
            max_tiles,
            facing,
            monster_data,
        )

    @override
    def to_dict(self) -> dict[str, object]:
        base: dict[str, object] = super().to_dict()
        base["classification"] = self.classification.value
        base["facing"] = self.direction.name
        base["max_tiles"] = self.max_tiles
        base["monster"] = deepcopy(self.encounter_monster)
        return base