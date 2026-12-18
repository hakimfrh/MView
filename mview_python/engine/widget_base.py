"""
Widget Base Architecture
Defines base class and context dataclasses for modular OLED canvas widgets.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
import time

from core.hardware_monitor import SystemState
from core.media_controller import MediaState
from engine.canvas import Canvas128x64


@dataclass
class WidgetContext:
    system: SystemState
    media: MediaState
    audio_mic: Dict[str, Any]      # {'rms', 'peak', 'needle', 'peak_hold', 'db', 'fft'}
    audio_output: Dict[str, Any]   # {'rms', 'peak', 'needle', 'peak_hold', 'db', 'fft'}
    timestamp: float = field(default_factory=time.time)
    frame_index: int = 0


class WidgetBase:
    WIDGET_TYPE = "base"

    def __init__(self, name: str, x: int = 0, y: int = 0, w: int = 20, h: int = 10, visible: bool = True):
        self.name = name
        self.widget_type = self.WIDGET_TYPE
        self.x = int(x)
        self.y = int(y)
        self.w = int(w)
        self.h = int(h)
        self.visible = visible
        self.z_index: int = 0

    def render(self, canvas: Canvas128x64, ctx: WidgetContext):
        """Draw widget onto canvas. Subclasses must implement."""
        raise NotImplementedError

    def to_dict(self) -> Dict[str, Any]:
        """Serialize widget state for JSON storage"""
        return {
            "type": self.widget_type,
            "name": self.name,
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
            "visible": self.visible,
            "z_index": self.z_index,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WidgetBase":
        """Deserialize widget from JSON dictionary"""
        raise NotImplementedError

    def get_property_schema(self) -> List[Dict[str, Any]]:
        """
        Returns editable property descriptors for the UI inspector.
        Format: [{'name': 'x', 'label': 'X Pos', 'type': 'int', 'min': 0, 'max': 127}, ...]
        """
        return [
            {"name": "name", "label": "Widget Name", "type": "str"},
            {"name": "x", "label": "X Coordinate", "type": "int", "min": 0, "max": 127},
            {"name": "y", "label": "Y Coordinate", "type": "int", "min": 0, "max": 63},
            {"name": "w", "label": "Width", "type": "int", "min": 1, "max": 128},
            {"name": "h", "label": "Height", "type": "int", "min": 1, "max": 64},
            {"name": "visible", "label": "Visible", "type": "bool"},
        ]
