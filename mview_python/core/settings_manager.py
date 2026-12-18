"""
Settings & Configuration Autosave Manager
Persists application preferences, audio calibration, COM ports,
OLED screen tuning, and theme settings with atomic write safety.
Works seamlessly in development and frozen PyInstaller standalone executable mode.
"""

import os
import sys
import json
import threading
from typing import Dict, Any, Optional


def get_base_dir() -> str:
    """Returns directory where persistent user files (settings.json, templates.json) reside"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def get_resource_path(relative_path: str) -> str:
    """Returns path to bundled assets (fonts, icons, presets), supporting PyInstaller _MEIPASS"""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", relative_path))


DEFAULT_SETTINGS: Dict[str, Any] = {
    # Theme & Screen
    "theme_mode": "dark",
    "oled_glow": "Cyan",
    "hardware_contrast": 200,

    # Device & Communication
    "selected_port": "",
    "baud_rate": 115200,
    "target_fps": 30,

    # Audio Engine & Physics
    "audio_mic_device": None,
    "audio_output_device": None,
    "audio_spec_source": "output",
    "spectrum_algorithm": "pink_noise",
    "treble_boost": 0.75,
    "spectrum_dynamic_range": 36.0,
    "output_gain": 1.0,
    "mic_gain": 1.8,
    "decay_speed": 0.18,

    # Workspace & Scene
    "active_nav": "Dashboard",
    "current_template_index": 0
}


class SettingsManager:
    _instance = None
    _lock = threading.RLock()

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            with cls._lock:
                if not cls._instance:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, filename: str = "settings.json"):
        if getattr(self, "_initialized", False):
            return
        self.filename = filename
        self.filepath = os.path.join(get_base_dir(), self.filename)
        self._data: Dict[str, Any] = dict(DEFAULT_SETTINGS)
        self._dirty = False
        self._file_lock = threading.RLock()
        self.load()
        self._initialized = True

    def load(self):
        """Loads settings from settings.json if exists, merging with defaults"""
        with self._file_lock:
            if not os.path.exists(self.filepath):
                self._data = dict(DEFAULT_SETTINGS)
                self._write_to_disk()
                return

            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    # Merge loaded over defaults to preserve newly added keys
                    for k, v in DEFAULT_SETTINGS.items():
                        self._data[k] = loaded.get(k, v)
            except Exception:
                self._data = dict(DEFAULT_SETTINGS)

    def save(self):
        """Atomically saves settings to disk"""
        with self._file_lock:
            self._write_to_disk()

    def _write_to_disk(self):
        try:
            temp_path = self.filepath + ".tmp"
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2)
            # Atomic replace on Windows
            if os.path.exists(self.filepath):
                os.replace(temp_path, self.filepath)
            else:
                os.rename(temp_path, self.filepath)
            self._dirty = False
        except Exception:
            pass

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default if default is not None else DEFAULT_SETTINGS.get(key))

    def set(self, key: str, value: Any, auto_save: bool = True):
        """Updates a setting and auto-saves immediately"""
        if self._data.get(key) != value:
            self._data[key] = value
            self._dirty = True
            if auto_save:
                self.save()

    def update_multiple(self, updates: Dict[str, Any], auto_save: bool = True):
        for k, v in updates.items():
            self._data[k] = v
        self._dirty = True
        if auto_save:
            self.save()

    def flush(self):
        if self._dirty:
            self.save()
