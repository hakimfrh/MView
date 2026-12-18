"""
Template & Scene Manager
Manages layout scenes, active cycle rotation, preset templates, and JSON persistence.
"""

import json
import os
import sys
import shutil
from typing import List, Dict, Any, Optional

from engine.widget_base import WidgetBase, WidgetContext
from engine.widgets import (
    TextWidget, VUMeterWidget, SpectrumWidget, ProgressBarWidget,
    GraphWidget, BatteryWidget, IconWidget, ShapeWidget, ScreenMirrorWidget,
    create_widget_from_dict
)
from engine.canvas import Canvas128x64


def resolve_templates_path(custom_path: Optional[str] = None) -> str:
    """Returns persistent templates.json path next to .exe or project root"""
    if custom_path:
        return custom_path
    if getattr(sys, "frozen", False):
        base_dir = os.path.dirname(sys.executable)
        user_path = os.path.join(base_dir, "templates.json")
        if not os.path.exists(user_path) and hasattr(sys, "_MEIPASS"):
            bundled = os.path.join(sys._MEIPASS, "templates.json")
            if os.path.exists(bundled):
                try:
                    shutil.copyfile(bundled, user_path)
                except Exception:
                    pass
        return user_path
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "templates.json"))


class Template:
    def __init__(self, name: str, cycle_active: bool = True, widgets: Optional[List[WidgetBase]] = None):
        self.name = name
        self.cycle_active = cycle_active
        self.widgets: List[WidgetBase] = widgets or []

    def render(self, canvas: Canvas128x64, ctx: WidgetContext):
        # Sort widgets by z_index
        sorted_widgets = sorted(self.widgets, key=lambda w: w.z_index)
        for w in sorted_widgets:
            if w.visible:
                try:
                    w.render(canvas, ctx)
                except Exception:
                    pass

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "cycle_active": self.cycle_active,
            "widgets": [w.to_dict() for w in self.widgets]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Template":
        name = data.get("name", "Untitled")
        cycle_active = data.get("cycle_active", True)
        widgets_data = data.get("widgets", [])
        widgets = []
        for wd in widgets_data:
            try:
                widgets.append(create_widget_from_dict(wd))
            except Exception:
                pass
        return cls(name, cycle_active, widgets)


class TemplateManager:
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = resolve_templates_path(config_path)
        self.templates: List[Template] = []
        self.current_index: int = 0

        # Load from file or load defaults
        if not self.load_from_file():
            self._init_default_templates()
            self.save_to_file()

    def get_current_template(self) -> Optional[Template]:
        if 0 <= self.current_index < len(self.templates):
            return self.templates[self.current_index]
        return None

    def set_current_index(self, idx: int):
        if 0 <= idx < len(self.templates):
            self.current_index = idx
            self.save_to_file()

    def cycle_next(self) -> str:
        """Cycles to the next template that has cycle_active == True"""
        if not self.templates:
            return ""

        active_indices = [i for i, t in enumerate(self.templates) if t.cycle_active]
        if not active_indices:
            # Fallback to normal cycle if none marked active
            self.current_index = (self.current_index + 1) % len(self.templates)
            self.save_to_file()
            return self.templates[self.current_index].name

        # Find current position in active list
        try:
            curr_pos = active_indices.index(self.current_index)
            next_pos = (curr_pos + 1) % len(active_indices)
            self.current_index = active_indices[next_pos]
        except ValueError:
            self.current_index = active_indices[0]

        self.save_to_file()
        return self.templates[self.current_index].name

    def cycle_prev(self) -> str:
        """Cycles to previous template that has cycle_active == True"""
        if not self.templates:
            return ""

        active_indices = [i for i, t in enumerate(self.templates) if t.cycle_active]
        if not active_indices:
            self.current_index = (self.current_index - 1) % len(self.templates)
            self.save_to_file()
            return self.templates[self.current_index].name

        try:
            curr_pos = active_indices.index(self.current_index)
            prev_pos = (curr_pos - 1) % len(active_indices)
            self.current_index = active_indices[prev_pos]
        except ValueError:
            self.current_index = active_indices[-1]

        self.save_to_file()
        return self.templates[self.current_index].name

    def add_template(self, name: str) -> Template:
        tpl = Template(name=name, cycle_active=True, widgets=[])
        self.templates.append(tpl)
        self.save_to_file()
        return tpl

    def duplicate_template(self, index: int) -> Optional[Template]:
        if 0 <= index < len(self.templates):
            orig = self.templates[index]
            new_dict = orig.to_dict()
            new_dict["name"] = f"{orig.name} (Copy)"
            new_tpl = Template.from_dict(new_dict)
            self.templates.insert(index + 1, new_tpl)
            self.save_to_file()
            return new_tpl
        return None

    def delete_template(self, index: int) -> bool:
        if len(self.templates) <= 1:
            return False # Keep at least one template
        if 0 <= index < len(self.templates):
            del self.templates[index]
            if self.current_index >= len(self.templates):
                self.current_index = max(0, len(self.templates) - 1)
            self.save_to_file()
            return True
        return False

    def save_to_file(self):
        """Atomically saves templates and active current_index to JSON"""
        try:
            data = {
                "current_index": self.current_index,
                "templates": [t.to_dict() for t in self.templates]
            }
            temp_path = self.config_path + ".tmp"
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            if os.path.exists(self.config_path):
                os.replace(temp_path, self.config_path)
            else:
                os.rename(temp_path, self.config_path)
        except Exception:
            pass

    def load_from_file(self) -> bool:
        if not os.path.exists(self.config_path):
            return False
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                templates_data = raw.get("templates", [])
                self.current_index = int(raw.get("current_index", 0))
            elif isinstance(raw, list):
                templates_data = raw
                self.current_index = 0
            else:
                return False
            self.templates = [Template.from_dict(d) for d in templates_data]
            if self.templates:
                self.current_index = max(0, min(len(self.templates) - 1, self.current_index))
            return len(self.templates) > 0
        except Exception:
            return False
            return False

    def _init_default_templates(self):
        """Creates 8 rich, production-grade default templates"""
        self.templates = [
            # 1. Hi-Fi Twin VU Meters
            Template(
                name="Hi-Fi Twin VU Meters",
                cycle_active=True,
                widgets=[
                    # Header
                    ShapeWidget("HeaderLine", x=0, y=9, w=128, h=1, shape_type="line_h"),
                    TextWidget("Title", x=2, y=0, w=124, h=9, template="HI-FI STEREO VU DECK", font_size=8, align="center"),
                    # Twin Analog Meters side-by-side
                    VUMeterWidget("MasterOutVU", x=1, y=12, w=61, h=40, source="output", style="analog_needle", show_labels=True),
                    VUMeterWidget("MicInVU", x=66, y=12, w=61, h=40, source="mic", style="analog_needle", show_labels=True),
                    # Bottom Status Bar
                    ShapeWidget("FooterLine", x=0, y=53, w=128, h=1, shape_type="line_h"),
                    TextWidget("OutPeakTxt", x=2, y=55, w=60, h=8, template="OUT: {out_peak}", font_size=8, align="left"),
                    TextWidget("MicPeakTxt", x=68, y=55, w=60, h=8, template="MIC: {mic_peak}", font_size=8, align="left"),
                ]
            ),

            # 2. Audio Spectrum & Media
            Template(
                name="Audio Spectrum & Media",
                cycle_active=True,
                widgets=[
                    # Scrolling Now Playing Ticker
                    IconWidget("MusicIcon", x=1, y=1, icon_name="music_8"),
                    TextWidget("NowPlaying", x=12, y=0, w=116, h=11, template="{media_title} - {media_artist}", font_size=9, marquee=True, marquee_speed=2),
                    ShapeWidget("SepLine", x=0, y=12, w=128, h=1, shape_type="line_h"),
                    # 18-bar FFT Spectrum Analyzer (spans full 128px canvas)
                    SpectrumWidget("SpectrumBars", x=2, y=15, w=124, h=33, source="output", num_bars=18, bar_spacing=2, peak_dots=True),
                    # Volume & Battery Footer
                    IconWidget("SpkIcon", x=2, y=54, icon_name="speaker_8"),
                    ProgressBarWidget("VolBar", x=13, y=54, w=50, h=8, metric="volume", show_border=True),
                    TextWidget("ClockMin", x=70, y=54, w=56, h=8, template="{time_hm}", font_size=8, align="right"),
                ]
            ),

            # 3. System Performance Master
            Template(
                name="System Performance Master",
                cycle_active=True,
                widgets=[
                    # CPU Row
                    IconWidget("CpuIcon", x=1, y=2, icon_name="cpu_8"),
                    TextWidget("CpuLabel", x=12, y=1, w=45, h=10, template="CPU {cpu}%", font_size=9),
                    ProgressBarWidget("CpuBar", x=60, y=2, w=66, h=7, metric="cpu", show_border=True),
                    # RAM Row
                    IconWidget("RamIcon", x=1, y=13, icon_name="ram_8"),
                    TextWidget("RamLabel", x=12, y=12, w=45, h=10, template="RAM {ram}%", font_size=9),
                    ProgressBarWidget("RamBar", x=60, y=13, w=66, h=7, metric="ram", show_border=True),
                    # CPU Load History Sparkline Graph
                    GraphWidget("CpuGraph", x=1, y=23, w=126, h=24, metric="cpu", fill_under=True, show_border=True),
                    # Bottom Stats: Net & Disk
                    TextWidget("NetSpeed", x=2, y=51, w=60, h=10, template="DL:{net_down}", font_size=8),
                    TextWidget("DiskUsage", x=68, y=51, w=58, h=10, template="UP:{net_up}", font_size=8, align="right"),
                ]
            ),

            # 4. Streamer Dual Audio HUD
            Template(
                name="Streamer Dual Audio HUD",
                cycle_active=True,
                widgets=[
                    TextWidget("Banner", x=0, y=0, w=128, h=10, template="STREAMER AUDIO MONITOR", font_size=8, align="center", inverted=True),
                    # Speaker Output Segmented LED Bar
                    IconWidget("SpkIcon", x=2, y=14, icon_name="speaker_8"),
                    TextWidget("SpkTxt", x=13, y=14, w=25, h=8, template="OUT", font_size=8),
                    VUMeterWidget("SpkLED", x=40, y=13, w=86, h=10, source="output", style="segmented_led", show_labels=False, peak_hold=True),
                    # Mic Input Segmented LED Bar
                    IconWidget("MicIcon", x=2, y=28, icon_name="mic_8"),
                    TextWidget("MicTxt", x=13, y=28, w=25, h=8, template="MIC", font_size=8),
                    VUMeterWidget("MicLED", x=40, y=27, w=86, h=10, source="mic", style="segmented_led", show_labels=False, peak_hold=True),
                    # Dual Split 16-band Spectrum (Left: Speaker, Right: Microphone)
                    SpectrumWidget("DualSpec", x=2, y=41, w=124, h=21, source="split", num_bars=16, bar_spacing=2),
                ]
            ),

            # 5. Now Playing Studio HUD
            Template(
                name="Now Playing Studio HUD",
                cycle_active=True,
                widgets=[
                    # Track title in big font
                    TextWidget("BigTitle", x=2, y=2, w=124, h=16, template="{media_title}", font_size=12, marquee=True, marquee_speed=2),
                    # Artist
                    TextWidget("Artist", x=2, y=19, w=124, h=11, template="by {media_artist}", font_size=9, marquee=True),
                    # Progress Bar
                    ProgressBarWidget("TrackBar", x=2, y=34, w=124, h=7, metric="track_progress", show_border=True),
                    # Status & Volume
                    IconWidget("PlayStateIcon", x=2, y=47, icon_name="play_8"),
                    TextWidget("StatusTxt", x=14, y=46, w=50, h=10, template="{media_status}", font_size=9),
                    IconWidget("VolIcon", x=70, y=47, icon_name="speaker_8"),
                    TextWidget("VolPercent", x=82, y=46, w=44, h=10, template="{vol}%", font_size=9, align="right"),
                ]
            ),

            # 6. Gamer Overclock HUD
            Template(
                name="Gamer Overclock HUD",
                cycle_active=True,
                widgets=[
                    TextWidget("HeaderTitle", x=0, y=0, w=128, h=9, template="GAMER OVERCLOCK HUD", font_size=8, align="center", inverted=True),
                    ShapeWidget("CenterDivider", x=64, y=10, w=1, h=40, shape_type="fill_rect"),
                    # Left Column: CPU
                    TextWidget("CpuLoadText", x=2, y=11, w=60, h=8, template="CPU LOAD {cpu}%", font_size=8, align="left"),
                    ProgressBarWidget("CpuLoadBar", x=2, y=19, w=60, h=4, metric="cpu", show_border=True),
                    TextWidget("CpuTempText", x=2, y=25, w=60, h=8, template="CPU TEMP {cpu_temp}C", font_size=8, align="left"),
                    ProgressBarWidget("CpuTempBar", x=2, y=33, w=60, h=4, metric="cpu_temp", show_border=True),
                    TextWidget("CpuClockText", x=2, y=41, w=60, h=8, template="{cpu_freq}MHz", font_size=8, align="left"),
                    # Right Column: GPU
                    TextWidget("GpuLoadText", x=67, y=11, w=59, h=8, template="GPU LOAD {gpu}%", font_size=8, align="left"),
                    ProgressBarWidget("GpuLoadBar", x=67, y=19, w=59, h=4, metric="gpu", show_border=True),
                    TextWidget("GpuTempText", x=67, y=25, w=59, h=8, template="GPU TEMP {gpu_temp}C", font_size=8, align="left"),
                    ProgressBarWidget("GpuTempBar", x=67, y=33, w=59, h=4, metric="gpu_temp", show_border=True),
                    TextWidget("GpuVramText", x=67, y=41, w=59, h=8, template="VRAM {vram}%", font_size=8, align="left"),
                    # Footer
                    ShapeWidget("FooterDivider", x=0, y=50, w=128, h=1, shape_type="fill_rect"),
                    TextWidget("RamFooter", x=2, y=53, w=72, h=8, template="RAM {ram}% ({ram_used_gb}G)", font_size=8, align="left"),
                    TextWidget("SysFooter", x=76, y=53, w=50, h=8, template="PING {ping}ms", font_size=8, align="right"),
                ]
            ),

            # 7. Gamer Telemetry Bar Rack
            Template(
                name="Gamer Telemetry Bar Rack",
                cycle_active=True,
                widgets=[
                    TextWidget("HeaderTitle", x=0, y=0, w=128, h=9, template="HARDWARE TELEMETRY BARS", font_size=8, align="center", inverted=True),
                    TextWidget("CpuRowText", x=2, y=10, w=64, h=8, template="CPU {cpu}%  {cpu_temp}C", font_size=8, align="left"),
                    TextWidget("CpuClockText", x=68, y=10, w=58, h=8, template="{cpu_freq}MHz", font_size=8, align="right"),
                    ProgressBarWidget("CpuWideBar", x=2, y=18, w=124, h=4, metric="cpu", show_border=True),
                    TextWidget("GpuRowText", x=2, y=24, w=64, h=8, template="GPU {gpu}%  {gpu_temp}C", font_size=8, align="left"),
                    TextWidget("GpuVramText", x=68, y=24, w=58, h=8, template="VRAM {vram}%", font_size=8, align="right"),
                    ProgressBarWidget("GpuWideBar", x=2, y=32, w=124, h=4, metric="gpu", show_border=True),
                    TextWidget("RamRowText", x=2, y=38, w=70, h=8, template="RAM {ram}% ({ram_used_gb}G)", font_size=8, align="left"),
                    TextWidget("PingRowText", x=74, y=38, w=52, h=8, template="PING {ping}ms", font_size=8, align="right"),
                    ProgressBarWidget("RamWideBar", x=2, y=46, w=124, h=4, metric="ram", show_border=True),
                    ShapeWidget("FooterDivider", x=0, y=52, w=128, h=1, shape_type="fill_rect"),
                    TextWidget("DiskFooter", x=2, y=54, w=60, h=8, template="DISK {disk}%", font_size=8, align="left"),
                    TextWidget("UptimeFooter", x=64, y=54, w=62, h=8, template="UP {uptime}", font_size=8, align="right"),
                ]
            ),

            # 7. Network Bandwidth Waterfall
            Template(
                name="Network Bandwidth Waterfall",
                cycle_active=True,
                widgets=[
                    TextWidget("NetHead", x=2, y=1, w=124, h=10, template="NETWORK TRAFFIC (KB/s)", font_size=8, align="center"),
                    ShapeWidget("NetSep", x=0, y=11, w=128, h=1, shape_type="line_h"),
                    GraphWidget("NetDownGraph", x=2, y=14, w=124, h=33, metric="net_down", fill_under=True, show_border=True),
                    IconWidget("WifiIco", x=2, y=51, icon_name="wifi_8"),
                    TextWidget("DownSpeed", x=14, y=51, w=55, h=10, template="DL: {net_down}", font_size=8),
                    TextWidget("UpSpeed", x=72, y=51, w=54, h=10, template="UL: {net_up}", font_size=8, align="right"),
                ]
            ),

            # 8. Cyberpunk Clock & Battery
            Template(
                name="Cyberpunk Clock & Battery",
                cycle_active=True,
                widgets=[
                    # Big Digital Clock
                    TextWidget("BigClock", x=2, y=6, w=124, h=22, template="{time}", font_size=16, align="center"),
                    # Date & Day
                    TextWidget("DateDay", x=2, y=30, w=124, h=10, template="{day}, {date}", font_size=8, align="center"),
                    ShapeWidget("ClockLine", x=8, y=42, w=112, h=1, shape_type="line_h"),
                    # PC Battery + ESP32 Battery side by side
                    BatteryWidget("BatteryPC", x=8, y=48, w=24, h=10, target="pc", show_text=True),
                    BatteryWidget("BatteryESP", x=72, y=48, w=24, h=10, target="esp32", show_text=True),
                ]
            ),

            # 9. Live Screen Mirror
            Template(
                name="Live Screen Mirror",
                cycle_active=True,
                widgets=[
                    ScreenMirrorWidget(
                        name="ScreenStream",
                        x=0,
                        y=0,
                        w=128,
                        h=64,
                        source_mode="entire_screen",
                        contrast_mode="auto",
                        dither=True
                    )
                ]
            )
        ]
