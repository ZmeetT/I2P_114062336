import pygame as pg

from src.utils import GameSettings, Position, Logger
from src.sprites import BackgroundSprite, Sprite
from src.scenes.scene import Scene
from src.interface.components import Button
from src.core import GameManager
from src.core.services import scene_manager, sound_manager, input_manager, resource_manager
from typing import override

class MenuScene(Scene):
    # Background Image
    background: BackgroundSprite
    # Buttons
    play_button: Button
    
    def __init__(self):
        super().__init__()
        self.background = BackgroundSprite("backgrounds/background1.png")

        px, py = GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT * 3 // 4
        self.play_button = Button(
            "UI/button_play.png", "UI/button_play_hover.png",
            px + 50, py, 100, 100,
            lambda: scene_manager.change_scene("game")
        )
        # Settings button placed to the left of the play button
        settings_x = px - 150
        self.settings_button = Button(
            "UI/button_setting.png", "UI/button_setting_hover.png",
            settings_x, py, 100, 100,
            self._open_settings
        )

        # Overlay/frame/back button (created here, positioned during draw)
        self.show_settings = False
        self.settings_frame = Sprite("UI/raw/UI_Flat_Frame03a.png", (600, 400))
        # Pixel font for overlay title
        # Use a bundled pixel-style font (Minecraft.ttf) from assets/fonts
        try:
            self.settings_font = resource_manager.get_font("Minecraft.ttf", 40)
        except Exception:
            # Fallback to pygame default
            self.settings_font = None
        try:
            self.volume_font = resource_manager.get_font("Minecraft.ttf", 25)
        except Exception:
            self.volume_font = None
        # Slider handle sprite (raw path) - use button-style handle (scaled to fit track)
        self.slider_handle = Sprite("UI/raw/UI_Flat_Button01a_2.png", (25, 25))
        self.slider_dragging = False
        # Mute toggle images and state
        self.muted = GameSettings.AUDIO_MUTED
        self._prev_volume = GameSettings.AUDIO_VOLUME
        self.toggle_off = Sprite("UI/raw/UI_Flat_ToggleLeftOff01a.png",(40,30))
        self.toggle_on = Sprite("UI/raw/UI_Flat_ToggleLeftOn01a.png",(40,30))
        # back button will be positioned relative to frame when overlay opens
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
        
    def _open_settings(self) -> None:
        """Open the settings overlay."""
        self.show_settings = True

    def _close_settings(self) -> None:
        """Close the settings overlay."""
        self.show_settings = False

    def _save_game(self) -> None:
        target_volume = GameSettings.AUDIO_VOLUME
        target_muted = self.muted
        manager = GameManager.load(self.save_file)
        if manager is None:
            Logger.warning("Unable to save; no game data available.")
            return
        # Restore the current overlay state because GameManager.load() refreshes GameSettings
        GameSettings.AUDIO_VOLUME = target_volume
        GameSettings.AUDIO_MUTED = target_muted
        self._apply_audio_state()
        manager.save(self.save_file)
        Logger.info("Saved game data from menu settings.")

    def _load_game(self) -> None:
        manager = GameManager.load(self.save_file)
        if manager is None:
            Logger.warning("No save data found to load.")
            return
        # Sync mute toggle / slider with the freshly loaded settings
        self.muted = GameSettings.AUDIO_MUTED
        self._apply_audio_state()
        # We do not keep the manager here; loading re-syncs GameSettings (volume/mute)
        Logger.info("Loaded save data into memory (menu overlay).")

    def _apply_audio_state(self) -> None:
        volume = 0.0 if GameSettings.AUDIO_MUTED else GameSettings.AUDIO_VOLUME
        try:
            if sound_manager.current_bgm:
                sound_manager.current_bgm.set_volume(volume)
        except Exception:
            pass
        
    @override
    def enter(self) -> None:
        sound_manager.play_bgm("RBY 101 Opening (Part 1).ogg")
        self.muted = GameSettings.AUDIO_MUTED
        self._apply_audio_state()

    @override
    def exit(self) -> None:
        pass
    
    def _get_slider_rects(self):
        # 1. base frame position
        frame_w, frame_h = self.settings_frame.image.get_size()
        frame_x = (GameSettings.SCREEN_WIDTH - frame_w) // 2
        frame_y = (GameSettings.SCREEN_HEIGHT - frame_h) // 2
        
        # 2. simulate layout calculation in Draw (must match Draw)
        title_padding = 24
        title_y = frame_y + title_padding
        
        # get title height (use font height if available, else default 40)
        title_h = self.settings_font.size("Settings")[1] if self.settings_font else 40
        
        # get volume text height (use font height if available, else default 30)
        vol_text = "Volume: 100%"
        vol_h = self.volume_font.size(vol_text)[1] if self.volume_font else 25
        
        # 3. calculate track position
        # The spacing (8, 12) here must exactly match the spacing in your Draw
        vol_y = title_y + title_h + 8
        track_x = frame_x + self.TRACK_PADDING
        track_y = vol_y + vol_h + 25
        track_w = int(frame_w * self.TRACK_WIDTH_SCALE)
        track_h = self.TRACK_HEIGHT
        
        track_rect = pg.Rect(track_x, track_y, track_w, track_h)
        
        # 4. calculate handle position
        handle_w, handle_h = self.slider_handle.image.get_size()
        vol = GameSettings.AUDIO_VOLUME
        
        # calculate handle center position
        handle_x = int(track_x + vol * (track_w - handle_w))
        handle_y = track_y - (handle_h - track_h) // 2
        
        handle_rect = pg.Rect(handle_x, handle_y, handle_w, handle_h)
        
        return track_rect, handle_rect

    @override
    def update(self, dt: float) -> None:
        if input_manager.key_pressed(pg.K_SPACE):
            scene_manager.change_scene("game")
            return
        # When settings overlay is shown, only update overlay UI
        if self.show_settings:
            if self.muted != GameSettings.AUDIO_MUTED:
                self.muted = GameSettings.AUDIO_MUTED
            self.back_button.update(dt)
            self.save_button.update(dt)
            self.load_button.update(dt)
            track_rect, handle_rect = self._get_slider_rects()
            mx, my = input_manager.mouse_pos
            
            if input_manager.mouse_pressed(1):
                # only allow starting a drag if not muted
                if not self.muted and (handle_rect.collidepoint((mx, my)) or track_rect.inflate(0, 35).collidepoint((mx, my))):
                    self.slider_dragging = True

            if self.slider_dragging:
                # if muted, ignore dragging and immediately stop dragging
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
            # Mute toggle handling: compute switch rect just below the slider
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
                # toggle mute state
                self.muted = not self.muted
                GameSettings.AUDIO_MUTED = self.muted
                if self.muted:
                    # store previous volume and mute output, but don't change the stored GameSettings.AUDIO_VOLUME
                    self._prev_volume = GameSettings.AUDIO_VOLUME
                self._apply_audio_state()
        else:
            self.play_button.update(dt)
            self.settings_button.update(dt)

    @override
    def draw(self, screen: pg.Surface) -> None:
        self.background.draw(screen)
        # Draw main buttons
        self.play_button.draw(screen)
        self.settings_button.draw(screen)

        # If settings overlay active, darken background and draw centered frame + back button
        if self.show_settings:
            # Darken entire screen
            dark = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
            dark.fill((0, 0, 0, 150))
            screen.blit(dark, (0, 0))

            # Center the frame
            frame_w, frame_h = self.settings_frame.image.get_size()
            frame_x = (GameSettings.SCREEN_WIDTH - frame_w) // 2
            frame_y = (GameSettings.SCREEN_HEIGHT - frame_h) // 2
            self.settings_frame.update_pos(Position(frame_x, frame_y))
            self.settings_frame.draw(screen)

            # Draw "Settings" text in pixel style at top-left of the frame
            title_padding = 24
            title_x = frame_x + title_padding
            title_y = frame_y + title_padding
            title_text = "Settings"
            if self.settings_font is not None:
                # draw the title in black
                title_surf = self.settings_font.render(title_text, False, (0, 0, 0))
                screen.blit(title_surf, (title_x, title_y))
            else:
                # fallback: larger default font in black
                default_font = pg.font.SysFont(None, 40)
                title_surf = default_font.render(title_text, False, (0, 0, 0))
                screen.blit(title_surf, (title_x, title_y))

            # Draw volume text under the title
            vol_text = f"Volume: {int(GameSettings.AUDIO_VOLUME * 100)}%"
            vol_font = self.volume_font or pg.font.SysFont(None, 30)
            vol_surf = vol_font.render(vol_text, True, (0, 0, 0))
            vol_x = title_x + 10
            vol_y = title_y + vol_font.size("Settings")[1] + 30
            screen.blit(vol_surf, (vol_x, vol_y))

            track_rect, handle_rect = self._get_slider_rects()
            # draw track as a rectangular (sharp-corner) bar
            track_rect = pg.Rect(track_rect.x, track_rect.y, track_rect.width, track_rect.height)
            # use fill to ensure sharp square corners
            screen.fill((210, 210, 210), track_rect)

            self.slider_handle.update_pos(Position(handle_rect.x, handle_rect.y))
            self.slider_handle.draw(screen)

            # Position back button at bottom-left inside the frame with padding
            padding = 22
            back_x = frame_x + padding
            back_y = frame_y + frame_h - self.back_button.hitbox.height - padding
            self.back_button.hitbox.topleft = (back_x, back_y)
            # Update and draw back button (update handled elsewhere in update loop)
            self.back_button.draw(screen)
            # Save/Load buttons share bottom-right corner alignment with in-game overlay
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
            


