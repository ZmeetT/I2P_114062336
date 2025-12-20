from __future__ import annotations
from src.utils import Logger, GameSettings, Teleport
import json, os, shutil
import pygame as pg
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.maps.map import Map
    from src.entities.player import Player
    from src.entities.enemy_trainer import EnemyTrainer
    from src.data.bag import Bag

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

class GameManager:
    # Entities
    player: Player | None
    enemy_trainers: dict[str, list[EnemyTrainer]]
    bag: "Bag"
    
    # Map properties
    current_map_key: str
    maps: dict[str, Map]
    
    # Changing Scene properties
    should_change_scene: bool
    next_map: str
    
    def __init__(self, maps: dict[str, Map], start_map: str, 
                 player: Player | None,
                 enemy_trainers: dict[str, list[EnemyTrainer]], 
                 bag: Bag | None = None):
                     
        from src.data.bag import Bag
        # Game Properties
        self.maps = maps
        self.current_map_key = start_map
        self.player = player
        self.enemy_trainers = enemy_trainers
        self.bag = bag if bag is not None else Bag([], [])
        self.shopkeepers_by_map: dict[str, list[Entity]] = {}
        
        # Check If you should change scene
        self.should_change_scene = False
        self.next_map = ""
        
    @property
    def current_map(self) -> Map:
        return self.maps[self.current_map_key]
        
    @property
    def current_enemy_trainers(self) -> list[EnemyTrainer]:
        return self.enemy_trainers[self.current_map_key]
        
    @property
    def current_teleporter(self) -> list[Teleport]:
        return self.maps[self.current_map_key].teleporters
    
    def switch_map(self, target: str) -> None:
        if target not in self.maps:
            Logger.warning(f"Map '{target}' not loaded; cannot switch.")
            return
        
        self.next_map = target
        self.should_change_scene = True
            
    def try_switch_map(self) -> None:
        if self.should_change_scene:
            self.current_map_key = self.next_map
            self.next_map = ""
            self.should_change_scene = False
            if self.player:
                # If the destination map has a recorded teleport entrance position, use it
                # so the player returns to where they entered the other scene. Otherwise
                # fall back to the map's default spawn.
                target_map = self.maps[self.current_map_key]
                spawn_pos = target_map.last_teleport_entrance_pos if getattr(target_map, "last_teleport_entrance_pos", None) is not None else target_map.spawn
                # assign a copy if possible to avoid aliasing
                try:
                    self.player.position = spawn_pos.copy()
                except Exception:
                    self.player.position = spawn_pos
                # clear the recorded entrance so it's only used once
                try:
                    target_map.last_teleport_entrance_pos = None
                except Exception:
                    pass
            
    def check_collision(self, rect: pg.Rect) -> bool:
        if self.maps[self.current_map_key].check_collision(rect):
            return True
        for entity in self.enemy_trainers[self.current_map_key]:
            if rect.colliderect(entity.animation.rect):
                return True
        shopkeepers = self.shopkeepers_by_map.get(self.current_map_key, []) if hasattr(self, "shopkeepers_by_map") else []
        for shopkeeper in shopkeepers:
            if rect.colliderect(shopkeeper.animation.rect):
                return True
        
        return False
        
    def save(self, path: str) -> None:
        try:
            with open(path, "w") as f:
                json.dump(self.to_dict(), f, indent=2)
            Logger.info(f"Game saved to {path}")
        except Exception as e:
            Logger.warning(f"Failed to save game: {e}")
             
    @classmethod
    def load(cls, path: str, fallback_path: str | None = None) -> "GameManager | None":
        primary_path = cls._resolve_path(path)
        resolved_fallback = cls._resolve_path(fallback_path) if fallback_path else os.path.join(os.path.dirname(primary_path), "backup.json")

        cls._repair_if_empty(primary_path, resolved_fallback)

        data = cls._safe_read_json(primary_path)
        if data is None:
            data = cls._restore_from_fallback(primary_path, resolved_fallback)

        if data is None:
            Logger.error("Unable to load any save data; aborting.")
            return None

        return cls.from_dict(data)

    @staticmethod
    def _resolve_path(path: str | None) -> str | None:
        if path is None:
            return None
        return path if os.path.isabs(path) else os.path.abspath(os.path.join(PROJECT_ROOT, path))

    @staticmethod
    def _safe_read_json(path: str | None) -> dict[str, object] | None:
        if path is None:
            return None
        try:
            with open(path, "r") as f:
                return json.load(f)
        except FileNotFoundError:
            Logger.error(f"No file found: {path}")
        except json.JSONDecodeError as exc:
            Logger.error(f"Save file '{path}' is corrupted: {exc}")
        except Exception as exc:
            Logger.error(f"Unexpected error while loading '{path}': {exc}")
        return None

    @staticmethod
    def _repair_if_empty(primary_path: str, fallback_path: str | None) -> None:
        if not primary_path:
            return
        if not os.path.exists(primary_path):
            if fallback_path and os.path.exists(fallback_path):
                GameManager._copy_file(fallback_path, primary_path)
            return
        if os.path.getsize(primary_path) > 0:
            return
        Logger.warning(f"Save file '{primary_path}' was empty; attempting to restore.")
        if fallback_path and os.path.exists(fallback_path):
            GameManager._copy_file(fallback_path, primary_path)

    @staticmethod
    def _copy_file(source: str, destination: str) -> None:
        dest_dir = os.path.dirname(destination)
        if dest_dir:
            os.makedirs(dest_dir, exist_ok=True)
        try:
            shutil.copyfile(source, destination)
            Logger.info(f"Rebuilt '{destination}' from '{source}'.")
        except Exception as exc:
            Logger.warning(f"Failed to copy save file from '{source}' to '{destination}': {exc}")

    @staticmethod
    def _restore_from_fallback(primary_path: str, fallback_path: str | None) -> dict[str, object] | None:
        if not fallback_path:
            return None
        if not os.path.exists(fallback_path):
            Logger.error(f"Fallback save '{fallback_path}' not found; cannot recover game state.")
            return None
        data = GameManager._safe_read_json(fallback_path)
        if data is None:
            return None
        try:
            with open(primary_path, "w") as f:
                json.dump(data, f, indent=2)
            Logger.info("Primary save rebuilt from fallback data.")
        except Exception as exc:
            Logger.warning(f"Unable to write restored save '{primary_path}': {exc}")
        return data

    def to_dict(self) -> dict[str, object]:
        map_blocks: list[dict[str, object]] = []
        for key, m in self.maps.items():
            block = m.to_dict()
            block["enemy_trainers"] = [t.to_dict() for t in self.enemy_trainers.get(key, [])]
            map_blocks.append(block)

        return {
            "map": map_blocks,
            "current_map": self.current_map_key,
            "player": self.player.to_dict() if self.player is not None else None,
            "bag": self.bag.to_dict(),
            "settings": {
                "audio_volume": GameSettings.AUDIO_VOLUME,
                "audio_muted": GameSettings.AUDIO_MUTED,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "GameManager":
        from src.maps.map import Map
        from src.entities.player import Player
        from src.entities.enemy_trainer import EnemyTrainer
        from src.data.bag import Bag
        
        settings_block = data.get("settings")
        if isinstance(settings_block, dict):
            audio_volume = settings_block.get("audio_volume")
            if audio_volume is not None:
                try:
                    GameSettings.AUDIO_VOLUME = max(0.0, min(1.0, float(audio_volume)))
                except (TypeError, ValueError):
                    Logger.warning("Invalid audio volume in save file; keeping defaults.")

            audio_muted = settings_block.get("audio_muted")
            if audio_muted is not None:
                if isinstance(audio_muted, bool):
                    GameSettings.AUDIO_MUTED = audio_muted
                elif isinstance(audio_muted, (int, float)):
                    GameSettings.AUDIO_MUTED = bool(audio_muted)
                elif isinstance(audio_muted, str):
                    GameSettings.AUDIO_MUTED = audio_muted.strip().lower() in {"1", "true", "yes", "on"}

            try:
                from src.core.services import sound_manager
                if sound_manager.current_bgm:
                    target_volume = 0.0 if GameSettings.AUDIO_MUTED else GameSettings.AUDIO_VOLUME
                    sound_manager.current_bgm.set_volume(target_volume)
            except Exception:
                pass

        Logger.info("Loading maps")
        maps_data = data["map"]
        maps: dict[str, Map] = {}
        trainers: dict[str, list[EnemyTrainer]] = {}

        for entry in maps_data:
            path = entry["path"]
            maps[path] = Map.from_dict(entry)
        current_map = data["current_map"]
        gm = cls(
            maps, current_map,
            None, # Player
            trainers,
            bag=None
        )
        gm.current_map_key = current_map
        
        Logger.info("Loading enemy trainers")
        for m in data["map"]:
            raw_data = m["enemy_trainers"]
            gm.enemy_trainers[m["path"]] = [EnemyTrainer.from_dict(t, gm) for t in raw_data]
        
        Logger.info("Loading Player")
        if data.get("player"):
            gm.player = Player.from_dict(data["player"], gm)
        
        Logger.info("Loading bag")
        from src.data.bag import Bag as _Bag
        gm.bag = Bag.from_dict(data.get("bag", {})) if data.get("bag") else _Bag([], [])

        return gm