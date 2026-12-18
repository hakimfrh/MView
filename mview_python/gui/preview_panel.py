"""
Device Stage & OLED Simulator Rack (Right Column)
Persistent hardware control deck housing the live simulated OLED screen,
scene switcher, media keys, contrast adjustment, glow selector, and connection triggers.
"""

import tkinter as tk
import customtkinter as ctk
from PIL import ImageTk
from typing import Callable, Optional

from engine.canvas import Canvas128x64
from gui.theme import Theme
from core.settings_manager import SettingsManager


class PreviewPanel(ctk.CTkFrame):
    def __init__(
        self,
        master,
        canvas_engine: Canvas128x64,
        on_next_template: Callable[[], None],
        on_prev_template: Callable[[], None],
        on_media_playpause: Callable[[], None],
        on_media_next: Callable[[], None],
        on_media_prev: Callable[[], None],
        on_detach_floating: Callable[[], None],
        on_contrast_change: Optional[Callable[[int], None]] = None,
        on_connect_toggle: Optional[Callable[[], None]] = None,
        scale: int = 3,
        **kwargs
    ):
        super().__init__(
            master,
            fg_color=Theme.CARD_BG,
            corner_radius=10,
            border_width=1,
            border_color=Theme.CARD_BORDER,
            **kwargs
        )

        self.canvas_engine = canvas_engine
        self.scale = scale
        self.settings_mgr = SettingsManager()
        self.theme = self.settings_mgr.get("oled_glow", "Cyan")
        self.contrast = int(self.settings_mgr.get("hardware_contrast", 200))
        self.on_next_template = on_next_template
        self.on_prev_template = on_prev_template
        self.on_media_playpause = on_media_playpause
        self.on_media_next = on_media_next
        self.on_media_prev = on_media_prev
        self.on_detach_floating = on_detach_floating
        self.on_contrast_change = on_contrast_change
        self.on_connect_toggle = on_connect_toggle

        self._photo_ref = None

        self._build_ui()

    def _build_ui(self):
        # 1. Stage Header
        head_frame = ctk.CTkFrame(self, fg_color="transparent")
        head_frame.pack(fill="x", padx=16, pady=(14, 6))

        ctk.CTkLabel(
            head_frame, text="OLED Display Stage",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=Theme.TEXT_PRIMARY
        ).pack(anchor="w")

        ctk.CTkLabel(
            head_frame, text="128x64 I2C Hardware Canvas",
            font=ctk.CTkFont(size=10), text_color=Theme.TEXT_MUTED
        ).pack(anchor="w")

        # 2. Bezel & Live Screen Canvas
        screen_frame = ctk.CTkFrame(
            self,
            fg_color="#040609",
            corner_radius=8,
            border_width=2,
            border_color=Theme.CARD_BORDER
        )
        screen_frame.pack(padx=16, pady=8)

        self.lbl_screen = tk.Label(screen_frame, bg="#000000", bd=0)
        self.lbl_screen.pack(padx=6, pady=6)

        # 3. Scene Switcher Deck
        scene_deck = ctk.CTkFrame(self, fg_color=Theme.CARD_SUB_BG, corner_radius=8, border_width=1, border_color=Theme.CARD_BORDER)
        scene_deck.pack(fill="x", padx=16, pady=4)

        deck_top = ctk.CTkFrame(scene_deck, fg_color="transparent")
        deck_top.pack(fill="x", padx=8, pady=6)

        btn_prev_tpl = ctk.CTkButton(
            deck_top, text="<", width=28, height=26,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=4, font=ctk.CTkFont(size=11, weight="bold"),
            command=self.on_prev_template
        )
        btn_prev_tpl.pack(side="left")

        self.lbl_template_name = ctk.CTkLabel(
            deck_top, text="Template Name", font=ctk.CTkFont(size=11, weight="bold"),
            text_color=Theme.ACCENT
        )
        self.lbl_template_name.pack(side="left", expand=True, padx=4)

        btn_next_tpl = ctk.CTkButton(
            deck_top, text=">", width=28, height=26,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=4, font=ctk.CTkFont(size=11, weight="bold"),
            command=self.on_next_template
        )
        btn_next_tpl.pack(side="right")

        # 4. Media Playback Controls Deck
        media_deck = ctk.CTkFrame(self, fg_color=Theme.CARD_SUB_BG, corner_radius=8, border_width=1, border_color=Theme.CARD_BORDER)
        media_deck.pack(fill="x", padx=16, pady=4)

        ctk.CTkLabel(media_deck, text="Hardware Media Controls", font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.TEXT_MUTED).pack(anchor="w", padx=10, pady=(6, 2))

        m_row = ctk.CTkFrame(media_deck, fg_color="transparent")
        m_row.pack(fill="x", padx=8, pady=(0, 6))

        btn_prev = ctk.CTkButton(
            m_row, text="Prev", width=60, height=26,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=4, font=ctk.CTkFont(size=10), command=self.on_media_prev
        )
        btn_prev.pack(side="left", fill="x", expand=True, padx=2)

        btn_play = ctk.CTkButton(
            m_row, text="Play/Pause", width=80, height=26,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=4, font=ctk.CTkFont(size=10), command=self.on_media_playpause
        )
        btn_play.pack(side="left", fill="x", expand=True, padx=2)

        btn_next = ctk.CTkButton(
            m_row, text="Next", width=60, height=26,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=4, font=ctk.CTkFont(size=10), command=self.on_media_next
        )
        btn_next.pack(side="left", fill="x", expand=True, padx=2)

        # 5. Hardware Contrast & Glow Settings
        ctrl_card = ctk.CTkFrame(self, fg_color=Theme.CARD_SUB_BG, corner_radius=8, border_width=1, border_color=Theme.CARD_BORDER)
        ctrl_card.pack(fill="x", padx=16, pady=4)

        ctk.CTkLabel(ctrl_card, text="Hardware Screen Tuning", font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.TEXT_MUTED).pack(anchor="w", padx=10, pady=(6, 2))

        # Contrast slider
        cont_row = ctk.CTkFrame(ctrl_card, fg_color="transparent")
        cont_row.pack(fill="x", padx=10, pady=2)
        ctk.CTkLabel(cont_row, text="Contrast:", font=ctk.CTkFont(size=10), text_color=Theme.TEXT_SECONDARY).pack(side="left")
        self.lbl_contrast_val = ctk.CTkLabel(cont_row, text=str(self.contrast), font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.ACCENT)
        self.lbl_contrast_val.pack(side="right")

        self.slider_contrast = ctk.CTkSlider(
            ctrl_card, from_=0, to=255, height=14,
            button_color=Theme.ACCENT, progress_color=Theme.ACCENT,
            command=self._on_slider_contrast
        )
        self.slider_contrast.set(self.contrast)
        self.slider_contrast.pack(fill="x", padx=10, pady=(0, 6))

        # Phosphor Glow
        glow_row = ctk.CTkFrame(ctrl_card, fg_color="transparent")
        glow_row.pack(fill="x", padx=10, pady=(2, 8))
        ctk.CTkLabel(glow_row, text="Phosphor Glow:", font=ctk.CTkFont(size=10), text_color=Theme.TEXT_SECONDARY).pack(side="left")

        self.combo_theme = ctk.CTkComboBox(
            glow_row, values=["Cyan", "Amber", "White", "Green"], width=80, height=24,
            fg_color=Theme.INPUT_BG, border_color=Theme.INPUT_BORDER, text_color=Theme.TEXT_PRIMARY,
            dropdown_fg_color=Theme.CARD_BG, dropdown_text_color=Theme.TEXT_PRIMARY,
            command=self._on_theme_changed, state="readonly"
        )
        self.combo_theme.set(self.theme)
        self.combo_theme.pack(side="right")

        # 6. Action Buttons Deck (Floating HUD & Quick Connect)
        actions_frame = ctk.CTkFrame(self, fg_color="transparent")
        actions_frame.pack(fill="x", padx=16, pady=(6, 14))

        btn_detach = ctk.CTkButton(
            actions_frame, text="Detach Floating HUD", height=28,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=6, font=ctk.CTkFont(size=11),
            command=self.on_detach_floating
        )
        btn_detach.pack(fill="x", pady=(0, 6))

        self.btn_device_connect = ctk.CTkButton(
            actions_frame, text="Connect ESP32", height=32,
            fg_color=Theme.ACCENT, hover_color=Theme.ACCENT_HOVER, text_color=Theme.ACCENT_TEXT,
            corner_radius=6, font=ctk.CTkFont(size=11, weight="bold"),
            command=self._on_connect_click
        )
        self.btn_device_connect.pack(fill="x")

        # Initial frame render so preview is never blank on startup
        self.update_frame()

    def _on_connect_click(self):
        if self.on_connect_toggle:
            self.on_connect_toggle()

    def set_template_name(self, name: str):
        self.lbl_template_name.configure(text=name)

    def _on_theme_changed(self, choice: str):
        self.theme = choice
        self.settings_mgr.set("oled_glow", choice)
        self.update_frame()

    def _on_slider_contrast(self, val: float):
        ival = int(val)
        self.lbl_contrast_val.configure(text=str(ival))
        self.settings_mgr.set("hardware_contrast", ival)
        if self.on_contrast_change:
            self.on_contrast_change(ival)

    def update_frame(self):
        """Refreshes the simulated screen"""
        try:
            rgb_img = self.canvas_engine.to_rgb_preview(scale=self.scale, theme_name=self.theme, grid=True)
            self._photo_ref = ImageTk.PhotoImage(rgb_img)
            self.lbl_screen.configure(image=self._photo_ref)
        except Exception:
            pass

    def update_connection_state(self, state_text: str, is_connected: bool):
        if is_connected:
            self.btn_device_connect.configure(text="Disconnect ESP32", fg_color=Theme.DANGER, hover_color=Theme.DANGER_BG)
        else:
            self.btn_device_connect.configure(text="Connect ESP32", fg_color=Theme.ACCENT, hover_color=Theme.ACCENT_HOVER)
