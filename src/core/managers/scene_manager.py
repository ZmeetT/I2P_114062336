import pygame as pg
import math

from src.scenes.scene import Scene
from src.utils import Logger

class SceneManager:
    
    _scenes: dict[str, Scene]
    _current_scene: Scene | None = None
    _next_scene: str | None = None
    
    def __init__(self):
        Logger.info("Initializing SceneManager")
        self._scenes = {}
        self._transition_active = False
        self._transition_time = 0.0
        self._transition_duration = 1.2
        self._transition_triangles = 8
        
    def register_scene(self, name: str, scene: Scene) -> None:
        self._scenes[name] = scene
        
    def get_scene(self, name: str) -> Scene | None:
        return self._scenes.get(name)

    def change_scene(self, scene_name: str) -> None:
        if scene_name in self._scenes:
            if scene_name in {"battle", "catch"} and self._current_scene is not None:
                self._start_transition(scene_name)
            else:
                Logger.info(f"Changing scene to '{scene_name}'")
                self._next_scene = scene_name
        else:
            raise ValueError(f"Scene '{scene_name}' not found")
            
    def update(self, dt: float) -> None:
        # Handle scene transition or animation overlay
        if self._transition_active:
            self._update_transition(dt)
        elif self._next_scene is not None:
            self._perform_scene_switch()
            
        # Update current scene
        if self._current_scene:
            self._current_scene.update(dt)
            
    def draw(self, screen: pg.Surface) -> None:
        if self._current_scene:
            self._current_scene.draw(screen)
        if self._transition_active:
            self._draw_transition(screen)
            
    def _perform_scene_switch(self) -> None:
        if self._next_scene is None:
            return
            
        # Exit current scene
        if self._current_scene:
            self._current_scene.exit()
        
        self._current_scene = self._scenes[self._next_scene]
        
        # Enter new scene
        if self._current_scene:
            Logger.info(f"Entering {self._next_scene} scene")
            self._current_scene.enter()
            
        # Clear the transition request
        self._next_scene = None

    def _start_transition(self, scene_name: str) -> None:
        Logger.info(f"Starting transition to '{scene_name}'")
        self._transition_active = True
        self._transition_time = 0.0
        self._next_scene = scene_name

    def _update_transition(self, dt: float) -> None:
        self._transition_time += dt
        if self._transition_time >= self._transition_duration:
            self._transition_active = False
            self._perform_scene_switch()

    def _draw_transition(self, screen: pg.Surface) -> None:
        width, height = screen.get_size()
        center = (width / 2, height / 2)
        max_radius = math.hypot(width, height) * 1.2
        progress = min(1.0, self._transition_time / self._transition_duration)
        rotation = progress * math.tau
        spread = math.pi / max(1, self._transition_triangles)

        for idx in range(self._transition_triangles):
            angle = (2 * math.pi * idx / self._transition_triangles) + rotation
            outer_radius = max_radius * progress
            color = (0, 0, 0)
            left_angle = angle - spread * 0.6
            right_angle = angle + spread * 0.6
            points = [
                center,
                (
                    center[0] + math.cos(left_angle) * outer_radius,
                    center[1] + math.sin(left_angle) * outer_radius,
                ),
                (
                    center[0] + math.cos(right_angle) * outer_radius,
                    center[1] + math.sin(right_angle) * outer_radius,
                ),
            ]
            pg.draw.polygon(screen, color, [(int(x), int(y)) for x, y in points])
        