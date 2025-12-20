import pygame as pg
import pytmx

from src.utils import load_tmx, Position, GameSettings, PositionCamera, Teleport

class Map:
    # Map Properties
    path_name: str
    tmxdata: pytmx.TiledMap
    # Position Argument
    spawn: Position
    teleporters: list[Teleport]

    last_teleport_entrance_pos: Position | None 

    # Rendering Properties
    _surface: pg.Surface
    _collision_map: list[pg.Rect]

    def __init__(self, path: str, tp: list[Teleport], spawn: Position):
        self.path_name = path
        self.tmxdata = load_tmx(path)
        self.spawn = spawn
        self.teleporters = tp
        self.last_teleport_entrance_pos = None

        pixel_w = self.tmxdata.width * GameSettings.TILE_SIZE
        pixel_h = self.tmxdata.height * GameSettings.TILE_SIZE

        # Prebake the map
        self._surface = pg.Surface((pixel_w, pixel_h), pg.SRCALPHA)
        self._render_all_layers(self._surface)
        # Prebake the collision map
        self._collision_map = self._create_collision_map()
        self._bush_rects = self._create_special_rects("bush")
        self._minimap_cache: dict[tuple[int, int], tuple[pg.Surface, float]] = {}

    def update(self, dt: float):
        return

    def draw(self, screen: pg.Surface, camera: PositionCamera):
        screen.blit(self._surface, camera.transform_position(Position(0, 0)))
        
        # Draw the hitboxes collision map
        if GameSettings.DRAW_HITBOXES:
            for rect in self._collision_map:
                pg.draw.rect(screen, (255, 0, 0), camera.transform_rect(rect), 1)
        
    def check_collision(self, rect: pg.Rect) -> bool:
        '''
        [TODO HACKATHON 4]
        Return True if collide if rect param collide with self._collision_map
        Hint: use API colliderect and iterate each rectangle to check
        '''

        for r in self._collision_map:
            if rect.colliderect(r):
                return True
        return False

    def check_bush_collision(self, rect: pg.Rect) -> bool:
        for bush in getattr(self, "_bush_rects", []) or []:
            if rect.colliderect(bush):
                return True
        return False
        
    def check_teleport(self, pos: Position) -> Teleport | None:
        '''[TODO HACKATHON 6] 
        Teleportation: Player can enter a building by walking into certain tiles defined inside saves/*.json, and the map will be changed
        Hint: Maybe there is an way to switch the map using something from src/core/managers/game_manager.py called switch_... 
        '''
        player_rect = pg.Rect(
            pos.x, 
            pos.y, 
            GameSettings.TILE_SIZE, 
            GameSettings.TILE_SIZE
        )
        
        for tp in self.teleporters:
            tp_rect = pg.Rect(
                tp.pos.x,
                tp.pos.y, 
                GameSettings.TILE_SIZE,
                GameSettings.TILE_SIZE
            )
            if player_rect.colliderect(tp_rect): 
                self.last_teleport_entrance_pos = pos.copy()
                return tp 
        return None

    def get_pixel_size(self) -> tuple[int, int]:
        return self._surface.get_size()

    def get_minimap_surface(self, max_size: tuple[int, int]) -> tuple[pg.Surface | None, float]:
        if max_size[0] <= 0 or max_size[1] <= 0:
            return None, 1.0
        map_w, map_h = self._surface.get_size()
        if map_w == 0 or map_h == 0:
            return None, 1.0
        key = (max_size[0], max_size[1])
        cached = self._minimap_cache.get(key)
        if cached:
            return cached
        scale = min(max_size[0] / map_w, max_size[1] / map_h)
        if scale <= 0:
            scale = min(1.0, max_size[0] / map_w if map_w else 1.0)
        scaled_w = max(1, int(map_w * scale))
        scaled_h = max(1, int(map_h * scale))
        scaled_surface = pg.transform.smoothscale(self._surface, (scaled_w, scaled_h))
        effective_scale = scaled_w / map_w if map_w else 1.0
        self._minimap_cache[key] = (scaled_surface, effective_scale)
        return self._minimap_cache[key]
    
    def _render_all_layers(self, target: pg.Surface) -> None:
        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer):
                self._render_tile_layer(target, layer)
            # elif isinstance(layer, pytmx.TiledImageLayer) and layer.image:
            #     target.blit(layer.image, (layer.x or 0, layer.y or 0))
 
    def _render_tile_layer(self, target: pg.Surface, layer: pytmx.TiledTileLayer) -> None:
        for x, y, gid in layer:
            if gid == 0:
                continue
            image = self.tmxdata.get_tile_image_by_gid(gid)
            if image is None:
                continue

            image = pg.transform.scale(image, (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))
            target.blit(image, (x * GameSettings.TILE_SIZE, y * GameSettings.TILE_SIZE))
    
    def _create_collision_map(self) -> list[pg.Rect]:
        rects = []
        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer) and ("collision" in layer.name.lower() or "house" in layer.name.lower()):
                for x, y, gid in layer:
                    if gid != 0:
                        '''
                        [TODO HACKATHON 4]
                        rects.append(pg.Rect(...))
                        Append the collision rectangle to the rects[] array
                        Remember scale the rectangle with the TILE_SIZE from settings
                        '''
                        rects.append(pg.Rect(
                            x * GameSettings.TILE_SIZE,
                            y * GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                        ))

        return rects

    def _create_special_rects(self, keyword: str) -> list[pg.Rect]:
        rects: list[pg.Rect] = []
        key = keyword.lower()
        for layer in self.tmxdata.visible_layers:
            name = getattr(layer, "name", "")
            if not isinstance(layer, pytmx.TiledTileLayer) or key not in name.lower():
                continue
            for x, y, gid in layer:
                if gid == 0:
                    continue
                rects.append(
                    pg.Rect(
                        x * GameSettings.TILE_SIZE,
                        y * GameSettings.TILE_SIZE,
                        GameSettings.TILE_SIZE,
                        GameSettings.TILE_SIZE,
                    )
                )
        return rects

    @classmethod
    def from_dict(cls, data: dict) -> "Map":
        tp = [Teleport.from_dict(t) for t in data["teleport"]]
        pos = Position(data["player"]["x"] * GameSettings.TILE_SIZE, data["player"]["y"] * GameSettings.TILE_SIZE)
        map_obj = cls(data["path"], tp, pos)
        last_tp = data.get("last_teleport_entrance")
        if isinstance(last_tp, dict):
            try:
                map_obj.last_teleport_entrance_pos = Position(
                    last_tp["x"] * GameSettings.TILE_SIZE,
                    last_tp["y"] * GameSettings.TILE_SIZE,
                )
            except Exception:
                map_obj.last_teleport_entrance_pos = None
        return map_obj

    def to_dict(self):
        data = {
            "path": self.path_name,
            "teleport": [t.to_dict() for t in self.teleporters],
            "player": {
                "x": self.spawn.x // GameSettings.TILE_SIZE,
                "y": self.spawn.y // GameSettings.TILE_SIZE,
            }
        }
        if self.last_teleport_entrance_pos is not None:
            data["last_teleport_entrance"] = {
                "x": self.last_teleport_entrance_pos.x / GameSettings.TILE_SIZE,
                "y": self.last_teleport_entrance_pos.y / GameSettings.TILE_SIZE,
            }
        return data
