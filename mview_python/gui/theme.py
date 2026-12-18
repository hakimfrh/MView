"""
Modern Design System & Palette for MView Windows Studio
Refined Obsidian Slate & Electric Indigo palette inspired by modern developer/creative tools.
Supports instant Dark and Light mode transitions with cohesive contrast and hierarchy.
"""

from typing import Tuple, Callable, List
import customtkinter as ctk


class Theme:
    # Mode ("dark" or "light")
    CURRENT_MODE: str = "dark"
    _listeners: List[Callable[[str], None]] = []

    # Window & Structural Surfaces (Light, Dark)
    BG_WINDOW: Tuple[str, str] = ("#f4f6f8", "#090c10")       # App base canvas
    SIDEBAR_BG: Tuple[str, str] = ("#ffffff", "#0d1117")      # Left navigation drawer
    SIDEBAR_BORDER: Tuple[str, str] = ("#e2e8f0", "#161b22")  # 1px divider
    HEADER_BG: Tuple[str, str] = ("#ffffff", "#0d1117")       # Top header bar
    HEADER_BORDER: Tuple[str, str] = ("#e2e8f0", "#161b22")   # Header bottom border

    # Card & Group Surfaces (Light, Dark)
    CARD_BG: Tuple[str, str] = ("#ffffff", "#121720")         # Primary card background
    CARD_SUB_BG: Tuple[str, str] = ("#f8fafc", "#161c28")     # Sub-group / item background
    CARD_BORDER: Tuple[str, str] = ("#e2e8f0", "#1e2636")     # Subtle border
    CARD_HOVER: Tuple[str, str] = ("#f1f5f9", "#1a2232")      # Card hover

    # Text & Typography (Light, Dark)
    TEXT_PRIMARY: Tuple[str, str] = ("#0f172a", "#f8fafc")    # High emphasis
    TEXT_SECONDARY: Tuple[str, str] = ("#475569", "#94a3b8")  # Medium emphasis
    TEXT_MUTED: Tuple[str, str] = ("#94a3b8", "#64748b")      # Low emphasis / hints

    # Brand & Action Accents (Electric Indigo)
    ACCENT: Tuple[str, str] = ("#4f46e5", "#6366f1")          # Primary brand action
    ACCENT_HOVER: Tuple[str, str] = ("#4338ca", "#4f46e5")    # Primary hover
    ACCENT_TEXT: Tuple[str, str] = ("#ffffff", "#ffffff")
    ACCENT_SUBTLE: Tuple[str, str] = ("#e0e7ff", "#1e1b4b")  # Soft background tint

    # Secondary Audio / Visual Accent (Cyan / Teal)
    CYAN_ACCENT: Tuple[str, str] = ("#0284c7", "#06b6d4")     # Audio / Frequency spectrum
    CYAN_HOVER: Tuple[str, str] = ("#0369a1", "#0891b2")

    # Navigation Item Styling (Light, Dark)
    NAV_INACTIVE_BG: str = "transparent"
    NAV_INACTIVE_TEXT: Tuple[str, str] = ("#475569", "#94a3b8")
    NAV_INACTIVE_HOVER: Tuple[str, str] = ("#e2e8f0", "#161b22")
    NAV_ACTIVE_BG: Tuple[str, str] = ("#e0e7ff", "#1e1e38")
    NAV_ACTIVE_TEXT: Tuple[str, str] = ("#4338ca", "#818cf8")

    # Secondary Controls & Buttons
    BTN_BG: Tuple[str, str] = ("#e2e8f0", "#1a2232")          # Neutral button
    BTN_HOVER: Tuple[str, str] = ("#cbd5e1", "#242e42")       # Neutral hover
    BTN_TEXT: Tuple[str, str] = ("#1e293b", "#e2e8f0")

    # Input Fields & Controls
    INPUT_BG: Tuple[str, str] = ("#ffffff", "#0b0f16")        # Text entry / ComboBox
    INPUT_BORDER: Tuple[str, str] = ("#cbd5e1", "#242e42")

    # Semantic Status Badges & Indicators
    SUCCESS: Tuple[str, str] = ("#059669", "#10b981")         # Connected / Normal
    SUCCESS_BG: Tuple[str, str] = ("#d1fae5", "#064e3b")
    DANGER: Tuple[str, str] = ("#dc2626", "#ef4444")          # Disconnected / Error
    DANGER_BG: Tuple[str, str] = ("#fee2e2", "#7f1d1d")
    WARNING: Tuple[str, str] = ("#d97706", "#f59e0b")         # Simulating / In progress
    WARNING_BG: Tuple[str, str] = ("#fef3c7", "#78350f")
    NEUTRAL_BADGE: Tuple[str, str] = ("#e2e8f0", "#161c28")

    @classmethod
    def set_mode(cls, mode: str):
        """Sets appearance mode ('dark' or 'light') and notifies subscribers"""
        cls.CURRENT_MODE = mode.lower()
        ctk.set_appearance_mode(cls.CURRENT_MODE)
        for listener in cls._listeners:
            try:
                listener(cls.CURRENT_MODE)
            except Exception:
                pass

    @classmethod
    def toggle_mode(cls) -> str:
        new_mode = "light" if cls.CURRENT_MODE == "dark" else "dark"
        cls.set_mode(new_mode)
        return new_mode

    @classmethod
    def is_dark(cls) -> bool:
        return cls.CURRENT_MODE == "dark"

    @classmethod
    def resolve(cls, color) -> str:
        """Resolves a (light, dark) tuple to a single hex string for Tkinter widgets"""
        if isinstance(color, tuple):
            return color[1] if cls.CURRENT_MODE == "dark" else color[0]
        return color

    @classmethod
    def register_listener(cls, callback: Callable[[str], None]):
        if callback not in cls._listeners:
            cls._listeners.append(callback)
