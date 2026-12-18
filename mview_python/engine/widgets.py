"""
Concrete OLED Canvas Widgets
Text, VU Meter (Analog Needle / LED / Bar), Spectrum Analyzer,
Progress Bar, Graph, Battery, Clock, Icon, and Shape widgets.
"""

from typing import Dict, Any, List, Optional, Tuple
import math
import time
import re
from collections import deque
import numpy as np

from engine.widget_base import WidgetBase, WidgetContext
from engine.canvas import Canvas128x64
from engine.icons import list_icons


# ==========================================
# 1. TEXT WIDGET (With Marquee & Expressions)
# ==========================================
class TextWidget(WidgetBase):
    WIDGET_TYPE = "text"

    def __init__(
        self,
        name: str = "Text",
        x: int = 0,
        y: int = 0,
        w: int = 60,
        h: int = 12,
        template: str = "{cpu}% CPU",
        font_size: int = 8,
        font_family: str = "Pixel (Classic 5x7)",
        align: str = "left",
        valign: str = "center",
        line_spacing: int = 2,
        marquee: bool = False,
        marquee_speed: int = 2,
        inverted: bool = False,
        visible: bool = True
    ):
        super().__init__(name, x, y, w, h, visible)
        self.template = template
        self.font_size = font_size
        self.font_family = font_family
        self.align = align
        self.valign = valign
        self.line_spacing = line_spacing
        self.marquee = marquee
        self.marquee_speed = marquee_speed
        self.inverted = inverted
        self._scroll_offset = 0
        self._last_scroll_time = time.time()
        self._tokens = set(re.findall(r'\{([a-zA-Z0-9_]+)\}', self.template))

    def _resolve_template(self, ctx: WidgetContext) -> str:
        if not self._tokens:
            return self.template

        s = ctx.system
        m = ctx.media
        toks = self._tokens
        rendered = self.template

        if "cpu" in toks:
            rendered = rendered.replace("{cpu}", f"{s.cpu_percent:.0f}")
        if "cpu_temp" in toks:
            rendered = rendered.replace("{cpu_temp}", f"{s.cpu_temp:.0f}")
        if "cpu_freq" in toks:
            rendered = rendered.replace("{cpu_freq}", f"{s.cpu_freq_mhz:.0f}")
        if "cpu_freq_ghz" in toks:
            rendered = rendered.replace("{cpu_freq_ghz}", f"{s.cpu_freq_mhz / 1000.0:.2f}")
        if "cpu_count" in toks:
            rendered = rendered.replace("{cpu_count}", str(s.cpu_count))
        if "ram" in toks:
            rendered = rendered.replace("{ram}", f"{s.ram_percent:.0f}")
        if "ram_used_gb" in toks:
            rendered = rendered.replace("{ram_used_gb}", f"{s.ram_used_gb:.1f}")
        if "ram_total_gb" in toks:
            rendered = rendered.replace("{ram_total_gb}", f"{s.ram_total_gb:.1f}")
        if "gpu" in toks:
            rendered = rendered.replace("{gpu}", f"{s.gpu_percent:.0f}")
        if "gpu_temp" in toks:
            rendered = rendered.replace("{gpu_temp}", f"{s.gpu_temp:.0f}")
        if "gpu_name" in toks:
            rendered = rendered.replace("{gpu_name}", s.gpu_name)
        if "vram" in toks:
            rendered = rendered.replace("{vram}", f"{s.vram_percent:.0f}")
        if "vram_used" in toks:
            rendered = rendered.replace("{vram_used}", f"{s.vram_used_gb:.1f}")
        if "vram_total" in toks:
            rendered = rendered.replace("{vram_total}", f"{s.vram_total_gb:.1f}")
        if "disk" in toks:
            rendered = rendered.replace("{disk}", f"{s.disk_percent:.0f}")
        if "net_down" in toks:
            down_str = f"{s.net_down_kbs:.1f}K" if s.net_down_kbs < 1000 else f"{s.net_down_kbs/1024:.1f}M"
            rendered = rendered.replace("{net_down}", down_str)
        if "net_up" in toks:
            up_str = f"{s.net_up_kbs:.1f}K" if s.net_up_kbs < 1000 else f"{s.net_up_kbs/1024:.1f}M"
            rendered = rendered.replace("{net_up}", up_str)
        if "ping" in toks:
            rendered = rendered.replace("{ping}", str(s.ping_ms))
        if "uptime" in toks:
            rendered = rendered.replace("{uptime}", s.uptime_str)
        if "bat_pc" in toks:
            rendered = rendered.replace("{bat_pc}", str(s.battery_pc_percent))
        if "bat_esp" in toks:
            rendered = rendered.replace("{bat_esp}", str(s.battery_esp_percent))
        if "media_title" in toks:
            rendered = rendered.replace("{media_title}", m.title)
        if "media_artist" in toks:
            rendered = rendered.replace("{media_artist}", m.artist)
        if "media_status" in toks:
            rendered = rendered.replace("{media_status}", "PLAY" if m.is_playing else "PAUSE")
        if "vol" in toks:
            rendered = rendered.replace("{vol}", str(m.volume_percent))
        if "mic_peak" in toks:
            mic_peak = int(ctx.audio_mic.get("peak", 0.0) * 100)
            rendered = rendered.replace("{mic_peak}", f"{mic_peak}%")
        if "out_peak" in toks:
            out_peak = int(ctx.audio_output.get("peak", 0.0) * 100)
            rendered = rendered.replace("{out_peak}", f"{out_peak}%")
        if any(t in toks for t in ("time", "time_hm", "date", "day")):
            now = time.localtime(ctx.timestamp)
            if "time" in toks:
                rendered = rendered.replace("{time}", time.strftime("%H:%M:%S", now))
            if "time_hm" in toks:
                rendered = rendered.replace("{time_hm}", time.strftime("%H:%M", now))
            if "date" in toks:
                rendered = rendered.replace("{date}", time.strftime("%d/%m/%Y", now))
            if "day" in toks:
                rendered = rendered.replace("{day}", time.strftime("%a", now).upper())
        if "active_win" in toks:
            rendered = rendered.replace("{active_win}", s.active_window)

        return rendered

    def render(self, canvas: Canvas128x64, ctx: WidgetContext):
        if not self.visible:
            return

        text_str = self._resolve_template(ctx)
        tw, th = canvas.text_size(text_str, self.font_size, font_family=self.font_family, line_spacing=self.line_spacing)

        draw_x = self.x

        # Vertical alignment inside widget bounding box
        if self.valign == "center" and self.h > th:
            draw_y = self.y + (self.h - th) // 2
        elif self.valign == "bottom" and self.h > th:
            draw_y = self.y + (self.h - th)
        else:
            draw_y = self.y

        # Marquee logic if text is wider than widget bounding box
        if self.marquee and tw > self.w:
            now = time.time()
            if now - self._last_scroll_time >= 0.05:
                self._scroll_offset += self.marquee_speed
                # Reset when scrolled past with gap
                if self._scroll_offset > tw + 20:
                    self._scroll_offset = 0
                self._last_scroll_time = now

            draw_x = self.x - self._scroll_offset

            # Inverted banner if requested
            if self.inverted:
                canvas.fill_rect(self.x, self.y, self.w, self.h, color=1)
                canvas.text(draw_x, draw_y, text_str, font_size=self.font_size, color=0, font_family=self.font_family, line_spacing=self.line_spacing)
            else:
                canvas.text(draw_x, draw_y, text_str, font_size=self.font_size, color=1, font_family=self.font_family, line_spacing=self.line_spacing)

            # Mask out overflow outside widget box
            if self.x > 0:
                canvas.fill_rect(0, self.y, self.x, self.h, color=0)
            if self.x + self.w < 128:
                canvas.fill_rect(self.x + self.w, self.y, 128 - (self.x + self.w), self.h, color=0)

        else:
            # Alignment inside box
            if self.align == "center":
                draw_x = self.x + max(0, (self.w - tw) // 2)
            elif self.align == "right":
                draw_x = self.x + max(0, self.w - tw)

            if self.inverted:
                canvas.fill_rect(self.x, self.y, self.w, self.h, color=1)
                canvas.text(draw_x, draw_y, text_str, font_size=self.font_size, color=0, font_family=self.font_family, line_spacing=self.line_spacing)
            else:
                canvas.text(draw_x, draw_y, text_str, font_size=self.font_size, color=1, font_family=self.font_family, line_spacing=self.line_spacing)

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "template": self.template,
            "font_size": self.font_size,
            "font_family": self.font_family,
            "align": self.align,
            "valign": self.valign,
            "line_spacing": self.line_spacing,
            "marquee": self.marquee,
            "marquee_speed": self.marquee_speed,
            "inverted": self.inverted,
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TextWidget":
        return cls(
            name=data.get("name", "Text"),
            x=data.get("x", 0),
            y=data.get("y", 0),
            w=data.get("w", 60),
            h=data.get("h", 12),
            template=data.get("template", "{cpu}%"),
            font_size=data.get("font_size", 8),
            font_family=data.get("font_family", "Pixel (Classic 5x7)"),
            align=data.get("align", "left"),
            valign=data.get("valign", "center"),
            line_spacing=data.get("line_spacing", 2),
            marquee=data.get("marquee", False),
            marquee_speed=data.get("marquee_speed", 2),
            inverted=data.get("inverted", False),
            visible=data.get("visible", True)
        )

    def get_property_schema(self) -> List[Dict[str, Any]]:
        s = super().get_property_schema()
        s.extend([
            {"name": "template", "label": "Text / Variables", "type": "str"},
            {"name": "font_family", "label": "Font Family", "type": "select", "options": ["Pixel (Classic 5x7)", "Segoe UI Bold", "Segoe UI", "Tahoma", "Consolas", "Arial"]},
            {"name": "font_size", "label": "Font Size", "type": "select", "options": [6, 7, 8, 9, 10, 11, 12, 14, 16, 20]},
            {"name": "align", "label": "Horizontal Align", "type": "select", "options": ["left", "center", "right"]},
            {"name": "valign", "label": "Vertical Align", "type": "select", "options": ["center", "top", "bottom"]},
            {"name": "line_spacing", "label": "Line Spacing", "type": "int", "min": 0, "max": 8},
            {"name": "marquee", "label": "Marquee Auto-Scroll", "type": "bool"},
            {"name": "marquee_speed", "label": "Scroll Speed", "type": "int", "min": 1, "max": 5},
            {"name": "inverted", "label": "Inverted Colors", "type": "bool"},
        ])
        return s


# ==========================================
# 2. VU METER WIDGET (Analog Needle / LED / Bar)
# ==========================================
class VUMeterWidget(WidgetBase):
    WIDGET_TYPE = "vu_meter"

    def __init__(
        self,
        name: str = "VU Meter",
        x: int = 0,
        y: int = 0,
        w: int = 60,
        h: int = 30,
        source: str = "output",            # 'output', 'mic', 'split_both'
        style: str = "analog_needle",       # 'analog_needle', 'segmented_led', 'solid_bar'
        show_labels: bool = True,
        peak_hold: bool = True,
        visible: bool = True
    ):
        super().__init__(name, x, y, w, h, visible)
        self.source = source
        self.style = style
        self.show_labels = show_labels
        self.peak_hold = peak_hold

    def render(self, canvas: Canvas128x64, ctx: WidgetContext):
        if not self.visible:
            return

        if self.source == "split_both":
            self._render_split_both(canvas, ctx)
        else:
            val_needle, val_peak = self._get_audio_vals(self.source, ctx)
            if self.style == "analog_needle":
                self._render_analog_needle(canvas, self.x, self.y, self.w, self.h, val_needle, val_peak, self.source.upper())
            elif self.style == "segmented_led":
                self._render_segmented_led(canvas, self.x, self.y, self.w, self.h, val_needle, val_peak, self.source.upper())
            else:
                self._render_solid_bar(canvas, self.x, self.y, self.w, self.h, val_needle, val_peak, self.source.upper())

    def _get_audio_vals(self, src: str, ctx: WidgetContext):
        if src == "mic":
            return ctx.audio_mic.get("needle", 0.0), ctx.audio_mic.get("peak_hold", 0.0)
        else:
            return ctx.audio_output.get("needle", 0.0), ctx.audio_output.get("peak_hold", 0.0)

    def _render_split_both(self, canvas: Canvas128x64, ctx: WidgetContext):
        """Dual stacked meters: Top = Out, Bottom = Mic"""
        half_h = (self.h - 2) // 2
        out_n, out_p = self._get_audio_vals("output", ctx)
        mic_n, mic_p = self._get_audio_vals("mic", ctx)

        if self.style == "analog_needle":
            half_w = (self.w - 4) // 2
            # Side by side needles
            self._render_analog_needle(canvas, self.x, self.y, half_w, self.h, out_n, out_p, "OUT")
            self._render_analog_needle(canvas, self.x + half_w + 4, self.y, half_w, self.h, mic_n, mic_p, "MIC")
        else:
            # Top = OUT, Bottom = MIC
            self._render_segmented_led(canvas, self.x, self.y, self.w, half_h, out_n, out_p, "OUT")
            self._render_segmented_led(canvas, self.x, self.y + half_h + 2, self.w, half_h, mic_n, mic_p, "MIC")

    def _render_analog_needle(
        self,
        canvas: Canvas128x64,
        bx: int,
        by: int,
        bw: int,
        bh: int,
        val_needle: float,
        val_peak: float,
        label: str
    ):
        """
        Renders classic vintage Hi-Fi analog needle meter with:
        - Outer frame and curved scale arc
        - Scale markings (-20, -7, 0, +3 dB red zone)
        - Physics-damped moving needle with pivot
        - Center label
        """
        # Outer border
        canvas.rect(bx, by, bw, bh, color=1)

        # Precompute & cache static arc points and scale ticks for bounding box geometry
        cache_key = (bx, by, bw, bh)
        if getattr(self, "_cached_needle_geom_key", None) != cache_key:
            self._cached_needle_geom_key = cache_key
            cx = bx + bw // 2
            cy = by + bh + 4
            radius = bh + 2

            arc_pts = []
            for a in range(-45, 46, 3):
                ar = math.radians(a - 90)
                ax = int(cx + (radius - 4) * math.cos(ar))
                ay = int(cy + (radius - 4) * math.sin(ar))
                if bx + 1 < ax < bx + bw - 1 and by + 1 < ay < by + bh - 1:
                    arc_pts.append((ax, ay))

            ticks = []
            for ta in [-45, -25, 0, 25, 45]:
                tar = math.radians(ta - 90)
                ticks.append((
                    int(cx + (radius - 6) * math.cos(tar)),
                    int(cy + (radius - 6) * math.sin(tar)),
                    int(cx + (radius - 2) * math.cos(tar)),
                    int(cy + (radius - 2) * math.sin(tar)),
                ))
            for rz in [35, 45]:
                rz_rad = math.radians(rz - 90)
                ticks.append((
                    int(cx + (radius - 6) * math.cos(rz_rad)),
                    int(cy + (radius - 6) * math.sin(rz_rad)),
                    int(cx + (radius - 1) * math.cos(rz_rad)),
                    int(cy + (radius - 1) * math.sin(rz_rad)),
                ))
            self._cached_needle_cx = cx
            self._cached_needle_cy = cy
            self._cached_needle_radius = radius
            self._cached_needle_arc = arc_pts
            self._cached_needle_ticks = ticks

        cx = self._cached_needle_cx
        cy = self._cached_needle_cy
        radius = self._cached_needle_radius

        # Draw precomputed static curved scale arc
        for ax, ay in self._cached_needle_arc:
            canvas.point(ax, ay, 1)

        # Draw precomputed scale tick marks
        for x0, y0, x1, y1 in self._cached_needle_ticks:
            canvas.line(x0, y0, x1, y1, color=1, width=1)

        # Dynamic needle angle range: -45 deg (min) to +45 deg (max)
        val_needle = min(1.0, max(0.0, val_needle))
        angle_deg = -45.0 + val_needle * 90.0
        angle_rad = math.radians(angle_deg - 90) # 0 deg is right

        # Needle line
        nx = int(cx + (radius - 2) * math.cos(angle_rad))
        ny = int(cy + (radius - 2) * math.sin(angle_rad))
        nx = max(bx + 2, min(bx + bw - 2, nx))
        ny = max(by + 2, min(by + bh - 2, ny))
        canvas.line(cx, by + bh - 1, nx, ny, color=1, width=1)

        # Pivot cap
        canvas.circle(cx, by + bh - 1, 2, color=1, fill=True)

        # Optional label
        if self.show_labels:
            canvas.text(bx + 3, by + bh - 9, label, font_size=8, color=1)

    def _render_segmented_led(
        self,
        canvas: Canvas128x64,
        bx: int,
        by: int,
        bw: int,
        bh: int,
        val_needle: float,
        val_peak: float,
        label: str
    ):
        """
        Renders classic segmented LED ladder bar with peak hold dot
        """
        label_offset = 0
        if self.show_labels and bw > 30:
            canvas.text(bx, by + 1, label[:3], font_size=8, color=1)
            label_offset = 18

        bar_x = bx + label_offset
        bar_w = bw - label_offset
        if bar_w <= 4:
            return

        # Outer border
        canvas.rect(bar_x, by, bar_w, bh, color=1)

        inner_x = bar_x + 2
        inner_y = by + 2
        inner_w = bar_w - 4
        inner_h = bh - 4
        if inner_w <= 0 or inner_h <= 0:
            return

        num_segments = max(4, inner_w // 4)
        active_segments = int(round(val_needle * num_segments))
        peak_segment = int(round(val_peak * num_segments))

        seg_width = inner_w / num_segments
        for i in range(num_segments):
            sx = int(inner_x + i * seg_width)
            sw = max(1, int(seg_width - 1))
            if i < active_segments:
                canvas.fill_rect(sx, inner_y, sw, inner_h, color=1)

        # Floating peak hold dot
        if self.peak_hold and peak_segment > 0:
            px = min(inner_x + inner_w - 2, int(inner_x + (peak_segment - 1) * seg_width))
            canvas.fill_rect(px, inner_y, 2, inner_h, color=1)

    def _render_solid_bar(
        self,
        canvas: Canvas128x64,
        bx: int,
        by: int,
        bw: int,
        bh: int,
        val_needle: float,
        val_peak: float,
        label: str
    ):
        """Renders smooth solid bar with peak tick"""
        label_offset = 0
        if self.show_labels and bw > 30:
            canvas.text(bx, by + 1, label[:3], font_size=8, color=1)
            label_offset = 18

        bar_x = bx + label_offset
        bar_w = bw - label_offset
        if bar_w <= 4:
            return

        canvas.rect(bar_x, by, bar_w, bh, color=1)
        fill_w = int((bar_w - 4) * min(1.0, max(0.0, val_needle)))
        if fill_w > 0:
            canvas.fill_rect(bar_x + 2, by + 2, fill_w, bh - 4, color=1)

        if self.peak_hold:
            pk_x = int(bar_x + 2 + (bar_w - 4) * min(1.0, max(0.0, val_peak)))
            if pk_x < bar_x + bar_w - 2:
                canvas.line(pk_x, by + 1, pk_x, by + bh - 2, color=1)

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "source": self.source,
            "style": self.style,
            "show_labels": self.show_labels,
            "peak_hold": self.peak_hold,
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VUMeterWidget":
        return cls(
            name=data.get("name", "VU Meter"),
            x=data.get("x", 0),
            y=data.get("y", 0),
            w=data.get("w", 60),
            h=data.get("h", 30),
            source=data.get("source", "output"),
            style=data.get("style", "analog_needle"),
            show_labels=data.get("show_labels", True),
            peak_hold=data.get("peak_hold", True),
            visible=data.get("visible", True)
        )

    def get_property_schema(self) -> List[Dict[str, Any]]:
        s = super().get_property_schema()
        s.extend([
            {"name": "source", "label": "Audio Source", "type": "select", "options": ["output", "mic", "split_both"]},
            {"name": "style", "label": "Meter Style", "type": "select", "options": ["analog_needle", "segmented_led", "solid_bar"]},
            {"name": "show_labels", "label": "Show Labels", "type": "bool"},
            {"name": "peak_hold", "label": "Peak Hold", "type": "bool"},
        ])
        return s


# ==========================================
# 3. SPECTRUM ANALYZER WIDGET (FFT Bars)
# ==========================================
class SpectrumWidget(WidgetBase):
    WIDGET_TYPE = "spectrum"

    def __init__(
        self,
        name: str = "Spectrum",
        x: int = 0,
        y: int = 0,
        w: int = 64,
        h: int = 24,
        source: str = "output",        # 'output' or 'mic'
        num_bars: int = 18,
        bar_spacing: int = 2,
        algorithm: str = "pink_noise", # pink_noise, logarithmic, mel, linear, bark
        peak_dots: bool = True,
        draw_baseline: bool = True,
        visible: bool = True
    ):
        super().__init__(name, x, y, w, h, visible)
        self.source = source
        self.num_bars = max(2, min(64, int(num_bars)))
        self.bar_spacing = max(0, min(8, int(bar_spacing)))
        self.algorithm = algorithm
        self.peak_dots = bool(peak_dots)
        self.draw_baseline = bool(draw_baseline)
        self._peaks = np.zeros(self.num_bars, dtype=np.float32)

    def render(self, canvas: Canvas128x64, ctx: WidgetContext):
        if not self.visible or self.w <= 0 or self.h <= 0:
            return

        num_bars = max(2, min(64, int(self.num_bars)))

        # Dynamic array resizing if num_bars was adjusted at runtime
        if len(self._peaks) != num_bars:
            self._peaks = np.zeros(num_bars, dtype=np.float32)

        if self.source == "mic":
            fft_data = ctx.audio_mic.get("fft", np.zeros(num_bars))
        elif self.source == "split":
            # Dual Split: Left half = Speaker Output, Right half = Microphone Input
            half = num_bars // 2
            out_raw = ctx.audio_output.get("fft", np.zeros(half))
            mic_raw = ctx.audio_mic.get("fft", np.zeros(num_bars - half))
            x_o = np.linspace(0, 1, max(1, len(out_raw)))
            x_m = np.linspace(0, 1, max(1, len(mic_raw)))
            out_half = np.interp(np.linspace(0, 1, half), x_o, out_raw) if len(out_raw) > 0 else np.zeros(half)
            mic_half = np.interp(np.linspace(0, 1, num_bars - half), x_m, mic_raw) if len(mic_raw) > 0 else np.zeros(num_bars - half)
            fft_data = np.concatenate([out_half, mic_half])
        elif self.source in ("max_mix", "mix", "both"):
            # Mix: Takes the highest peak between Speaker and Microphone per band
            out_raw = ctx.audio_output.get("fft", np.zeros(num_bars))
            mic_raw = ctx.audio_mic.get("fft", np.zeros(num_bars))
            if len(out_raw) != num_bars and len(out_raw) > 0:
                out_vals = np.interp(np.linspace(0, 1, num_bars), np.linspace(0, 1, len(out_raw)), out_raw)
            else:
                out_vals = out_raw
            if len(mic_raw) != num_bars and len(mic_raw) > 0:
                mic_vals = np.interp(np.linspace(0, 1, num_bars), np.linspace(0, 1, len(mic_raw)), mic_raw)
            else:
                mic_vals = mic_raw
            fft_data = np.maximum(out_vals, mic_vals)
        else:
            fft_data = ctx.audio_output.get("fft", np.zeros(num_bars))

        if len(fft_data) != num_bars:
            if len(fft_data) > 0:
                x_old = np.linspace(0, 1, len(fft_data))
                x_new = np.linspace(0, 1, num_bars)
                fft_vals = np.interp(x_new, x_old, fft_data)
            else:
                fft_vals = np.zeros(num_bars, dtype=np.float32)
        else:
            fft_vals = fft_data

        baseline_y = self.y + self.h - 1
        if self.draw_baseline:
            canvas.line(self.x, baseline_y, min(127, self.x + self.w - 1), baseline_y, color=1)

        # Precomputed bar slot bounds (avoids redundant divisions on every render tick)
        slots_key = (self.x, self.w, num_bars, self.bar_spacing)
        if getattr(self, "_cached_slots_key", None) != slots_key:
            self._cached_slots_key = slots_key
            slots = []
            for i in range(num_bars):
                x0 = int(i * self.w / num_bars)
                x1 = int((i + 1) * self.w / num_bars)
                slot_w = max(1, x1 - x0)
                if self.bar_spacing > 0 and slot_w > self.bar_spacing:
                    bar_w = max(1, slot_w - self.bar_spacing)
                elif self.bar_spacing > 0 and slot_w > 1:
                    bar_w = max(1, slot_w - 1)
                else:
                    bar_w = max(1, slot_w)
                bx = self.x + x0
                if bx >= 128:
                    break
                actual_w = min(bar_w, 128 - bx)
                slots.append((bx, actual_w))
            self._cached_slots = slots

        max_bar_h = self.h - 2
        for i, (bx, actual_w) in enumerate(self._cached_slots):
            val = float(fft_vals[i])
            bar_h = max(0, min(max_bar_h, int(val * max_bar_h)))
            by = baseline_y - bar_h

            if bar_h > 0 and actual_w > 0:
                canvas.fill_rect(bx, by, actual_w, bar_h, color=1)

            # Peak hold dot
            if self.peak_dots:
                if val >= self._peaks[i]:
                    self._peaks[i] = val
                else:
                    self._peaks[i] = max(0.0, self._peaks[i] - 0.04)

                pk_h = int(self._peaks[i] * max_bar_h)
                pk_y = baseline_y - pk_h
                canvas.line(bx, pk_y, min(127, bx + actual_w - 1), pk_y, color=1)

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "source": self.source,
            "num_bars": int(self.num_bars),
            "bar_spacing": int(self.bar_spacing),
            "algorithm": self.algorithm,
            "peak_dots": self.peak_dots,
            "draw_baseline": self.draw_baseline,
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SpectrumWidget":
        return cls(
            name=data.get("name", "Spectrum"),
            x=data.get("x", 0),
            y=data.get("y", 0),
            w=data.get("w", 64),
            h=data.get("h", 24),
            source=data.get("source", "output"),
            num_bars=int(data.get("num_bars", 18)),
            bar_spacing=int(data.get("bar_spacing", 2)),
            algorithm=data.get("algorithm", "pink_noise"),
            peak_dots=data.get("peak_dots", True),
            draw_baseline=data.get("draw_baseline", True),
            visible=data.get("visible", True)
        )

    def get_property_schema(self) -> List[Dict[str, Any]]:
        s = super().get_property_schema()
        s.extend([
            {"name": "source", "label": "Audio Source", "type": "select", "options": ["output", "mic", "split", "mix"]},
            {"name": "num_bars", "label": "Number of Bands", "type": "int", "min": 4, "max": 64},
            {"name": "algorithm", "label": "Frequency Scale", "type": "select", "options": ["pink_noise", "logarithmic", "mel", "linear", "bark"]},
            {"name": "bar_spacing", "label": "Bar Spacing", "type": "int", "min": 0, "max": 4},
            {"name": "peak_dots", "label": "Peak Hold Dots", "type": "bool"},
            {"name": "draw_baseline", "label": "Draw Baseline", "type": "bool"},
        ])
        return s


# ==========================================
# 4. PROGRESS BAR WIDGET
# ==========================================
class ProgressBarWidget(WidgetBase):
    WIDGET_TYPE = "progress_bar"

    def __init__(
        self,
        name: str = "Bar",
        x: int = 0,
        y: int = 0,
        w: int = 60,
        h: int = 8,
        metric: str = "cpu",             # cpu, ram, gpu, disk, volume, track_progress, battery_pc, battery_esp
        show_border: bool = True,
        segmented: bool = False,
        show_label: bool = False,
        orientation: str = "horizontal", # "horizontal" or "vertical"
        visible: bool = True
    ):
        super().__init__(name, x, y, w, h, visible)
        self.metric = metric
        self.show_border = show_border
        self.segmented = segmented
        self.show_label = show_label
        self.orientation = orientation

    def _get_metric_val(self, ctx: WidgetContext) -> float:
        s = ctx.system
        m = ctx.media
        metric_map = {
            "cpu": s.cpu_percent,
            "cpu_temp": min(100.0, max(0.0, s.cpu_temp)),
            "ram": s.ram_percent,
            "gpu": s.gpu_percent,
            "gpu_temp": min(100.0, max(0.0, s.gpu_temp)),
            "vram": s.vram_percent,
            "disk": s.disk_percent,
            "ping": min(100.0, max(0.0, float(s.ping_ms) / 2.0)),
            "volume": float(m.volume_percent),
            "track_progress": m.progress_percent,
            "battery_pc": float(s.battery_pc_percent),
            "battery_esp": float(s.battery_esp_percent),
            "mic_level": ctx.audio_mic.get("peak", 0.0) * 100.0,
            "output_level": ctx.audio_output.get("peak", 0.0) * 100.0,
        }
        val = metric_map.get(self.metric, 0.0)
        return min(100.0, max(0.0, val))

    def render(self, canvas: Canvas128x64, ctx: WidgetContext):
        if not self.visible:
            return

        pct = self._get_metric_val(ctx)
        ratio = pct / 100.0

        if self.show_border:
            canvas.rect(self.x, self.y, self.w, self.h, color=1)
            inner_x = self.x + 1
            inner_y = self.y + 1
            inner_w = max(1, self.w - 2)
            inner_h = max(1, self.h - 2)
        else:
            inner_x = self.x
            inner_y = self.y
            inner_w = max(1, self.w)
            inner_h = max(1, self.h)

        if inner_w <= 0 or inner_h <= 0:
            return

        if self.orientation == "vertical":
            if self.segmented:
                seg_step = 3
                segs = max(2, inner_h // seg_step)
                active_segs = int(round(ratio * segs))
                for s in range(active_segs):
                    sy = inner_y + inner_h - (s + 1) * seg_step
                    canvas.fill_rect(inner_x, sy, inner_w, max(1, seg_step - 1), color=1)
            else:
                fill_h = int(round(inner_h * ratio))
                if fill_h > 0:
                    canvas.fill_rect(inner_x, inner_y + inner_h - fill_h, inner_w, fill_h, color=1)
        else:
            if self.segmented:
                seg_step = 4
                segs = max(2, inner_w // seg_step)
                active_segs = int(round(ratio * segs))
                for s in range(active_segs):
                    sx = inner_x + s * seg_step
                    canvas.fill_rect(sx, inner_y, max(1, seg_step - 1), inner_h, color=1)
            else:
                fill_w = int(round(inner_w * ratio))
                if fill_w > 0:
                    canvas.fill_rect(inner_x, inner_y, fill_w, inner_h, color=1)

        if self.show_label:
            txt = f"{int(pct)}%"
            tw, th = canvas.text_size(txt, 8)
            tx = self.x + (self.w - tw) // 2
            ty = self.y + (self.h - th) // 2
            # Draw inverted text in the middle
            canvas.text(tx, ty, txt, font_size=8, color=1)
            canvas.invert_rect(tx, ty, tw, th)

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "metric": self.metric,
            "show_border": self.show_border,
            "segmented": self.segmented,
            "show_label": self.show_label,
            "orientation": self.orientation,
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProgressBarWidget":
        return cls(
            name=data.get("name", "Bar"),
            x=data.get("x", 0),
            y=data.get("y", 0),
            w=data.get("w", 60),
            h=data.get("h", 8),
            metric=data.get("metric", "cpu"),
            show_border=data.get("show_border", True),
            segmented=data.get("segmented", False),
            show_label=data.get("show_label", False),
            orientation=data.get("orientation", "horizontal"),
            visible=data.get("visible", True)
        )

    def get_property_schema(self) -> List[Dict[str, Any]]:
        s = super().get_property_schema()
        s.extend([
            {"name": "metric", "label": "Metric", "type": "select", "options": [
                "cpu", "cpu_temp", "ram", "gpu", "gpu_temp", "vram", "disk", "ping", "volume", "track_progress", "battery_pc", "battery_esp", "mic_level", "output_level"
            ]},
            {"name": "orientation", "label": "Orientation", "type": "select", "options": ["horizontal", "vertical"]},
            {"name": "show_border", "label": "Border", "type": "bool"},
            {"name": "segmented", "label": "Segmented", "type": "bool"},
            {"name": "show_label", "label": "Show Percentage", "type": "bool"},
        ])
        return s


# ==========================================
# 5. GRAPH WIDGET (Scrolling History Sparkline)
# ==========================================
class GraphWidget(WidgetBase):
    WIDGET_TYPE = "graph"

    def __init__(
        self,
        name: str = "Graph",
        x: int = 0,
        y: int = 0,
        w: int = 60,
        h: int = 20,
        metric: str = "cpu",
        fill_under: bool = True,
        show_border: bool = True,
        style: str = "area",       # 'area', 'line', 'bars', 'dots', 'step'
        show_grid: bool = False,
        show_label: bool = False,
        autoscale: bool = False,
        visible: bool = True
    ):
        super().__init__(name, x, y, w, h, visible)
        self.metric = metric
        self.fill_under = fill_under
        self.show_border = show_border
        self.style = style
        self.show_grid = show_grid
        self.show_label = show_label
        self.autoscale = autoscale
        self._history = deque(maxlen=max(10, w))

    def _get_metric_val(self, ctx: WidgetContext) -> Tuple[float, str]:
        """Calculates normalized value (0.0 to 1.0) and display badge for any system metric"""
        s = ctx.system
        met = self.metric

        if met == "cpu":
            v = s.cpu_percent
            return (min(1.0, max(0.0, v / 100.0)), f"{int(v)}%")
        elif met == "cpu_temp":
            v = s.cpu_temp
            return (min(1.0, max(0.0, v / 100.0)), f"{int(v)}C")
        elif met == "cpu_freq":
            v = s.cpu_freq_mhz
            return (min(1.0, max(0.0, v / 5000.0)), f"{int(v)}M")
        elif met == "gpu":
            v = s.gpu_percent
            return (min(1.0, max(0.0, v / 100.0)), f"{int(v)}%")
        elif met == "gpu_temp":
            v = s.gpu_temp
            return (min(1.0, max(0.0, v / 100.0)), f"{int(v)}C")
        elif met == "vram":
            v = s.vram_percent
            return (min(1.0, max(0.0, v / 100.0)), f"{int(v)}%")
        elif met == "ram":
            v = s.ram_percent
            return (min(1.0, max(0.0, v / 100.0)), f"{int(v)}%")
        elif met == "ram_gb":
            v = s.ram_used_gb
            tot = max(1.0, s.ram_total_gb)
            return (min(1.0, max(0.0, v / tot)), f"{v:.1f}G")
        elif met == "disk":
            v = s.disk_percent
            return (min(1.0, max(0.0, v / 100.0)), f"{int(v)}%")
        elif met == "disk_read":
            v = s.disk_read_mbs
            return (min(1.0, max(0.0, v / 100.0)), f"{v:.1f}M")
        elif met == "disk_write":
            v = s.disk_write_mbs
            return (min(1.0, max(0.0, v / 100.0)), f"{v:.1f}M")
        elif met == "net_down":
            v = s.net_down_kbs
            disp = f"{v:.0f}K" if v < 1000 else f"{v/1024:.1f}M"
            return (min(1.0, max(0.0, v / 5000.0)), disp)
        elif met == "net_up":
            v = s.net_up_kbs
            disp = f"{v:.0f}K" if v < 1000 else f"{v/1024:.1f}M"
            return (min(1.0, max(0.0, v / 2000.0)), disp)
        elif met == "ping":
            v = float(s.ping_ms)
            return (min(1.0, max(0.0, v / 200.0)), f"{int(v)}ms")
        elif met == "battery_pc":
            v = float(s.battery_pc_percent)
            return (min(1.0, max(0.0, v / 100.0)), f"{int(v)}%")
        elif met == "battery_esp":
            v = float(s.battery_esp_percent)
            return (min(1.0, max(0.0, v / 100.0)), f"{int(v)}%")
        elif met == "mic":
            v = ctx.audio_mic.get("peak", 0.0)
            return (min(1.0, max(0.0, v)), f"{int(v * 100)}%")
        elif met == "output":
            v = ctx.audio_output.get("peak", 0.0)
            return (min(1.0, max(0.0, v)), f"{int(v * 100)}%")
        return (0.0, "")

    def render(self, canvas: Canvas128x64, ctx: WidgetContext):
        if not self.visible:
            return

        norm_val, disp_str = self._get_metric_val(ctx)
        self._history.append(norm_val)

        if self.show_border:
            canvas.rect(self.x, self.y, self.w, self.h, color=1)
            inner_x = self.x + 1
            inner_y = self.y + 1
            inner_w = max(1, self.w - 2)
            inner_h = max(1, self.h - 2)
        else:
            inner_x = self.x
            inner_y = self.y
            inner_w = max(1, self.w)
            inner_h = max(1, self.h)

        baseline_y = inner_y + inner_h - 1

        # Dotted center grid line
        if self.show_grid and inner_h >= 10:
            mid_y = inner_y + inner_h // 2
            for gx in range(inner_x, inner_x + inner_w, 3):
                canvas.point(gx, mid_y, color=1)

        hist_list = list(self._history)
        if len(hist_list) < 2:
            return

        # Optional autoscale
        if self.autoscale:
            min_h = min(hist_list)
            max_h = max(hist_list)
            rng = max(0.05, max_h - min_h)
            scaled_hist = [(v - min_h) / rng for v in hist_list]
        else:
            scaled_hist = hist_list

        pts = []
        for i, h_val in enumerate(scaled_hist):
            px = inner_x + inner_w - len(scaled_hist) + i
            if px < inner_x:
                continue
            py = int(baseline_y - h_val * (inner_h - 1))
            py = max(inner_y, min(baseline_y, py))
            pts.append((px, py))

        if len(pts) < 2:
            return

        use_style = self.style
        if self.fill_under and use_style == "line":
            use_style = "area"

        if use_style == "bars":
            for px, py in pts:
                canvas.line(px, py, px, baseline_y, color=1)

        elif use_style == "dots":
            for px, py in pts:
                canvas.point(px, py, color=1)

        elif use_style == "step":
            for i in range(len(pts) - 1):
                x0, y0 = pts[i]
                x1, y1 = pts[i + 1]
                canvas.line(x0, y0, x1, y0, color=1)
                canvas.line(x1, y0, x1, y1, color=1)
                if self.fill_under:
                    for fx in range(x0, x1 + 1):
                        canvas.line(fx, y0, fx, baseline_y, color=1)

        elif use_style == "line":
            for i in range(len(pts) - 1):
                canvas.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], color=1)

        else:  # "area"
            for i in range(len(pts) - 1):
                canvas.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], color=1)
                canvas.line(pts[i][0], pts[i][1], pts[i][0], baseline_y, color=1)
            canvas.line(pts[-1][0], pts[-1][1], pts[-1][0], baseline_y, color=1)

        # Value label badge
        if self.show_label and inner_w >= 24 and inner_h >= 10 and disp_str:
            lbl_w, lbl_h = canvas.text_size(disp_str, font_size=8)
            lx = inner_x + inner_w - lbl_w - 2
            ly = inner_y + 1
            if lx > inner_x:
                canvas.fill_rect(lx - 1, ly - 1, lbl_w + 2, lbl_h + 2, color=0)
                canvas.text(lx, ly, disp_str, font_size=8, color=1)

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "metric": self.metric,
            "fill_under": self.fill_under,
            "show_border": self.show_border,
            "style": self.style,
            "show_grid": self.show_grid,
            "show_label": self.show_label,
            "autoscale": self.autoscale,
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GraphWidget":
        return cls(
            name=data.get("name", "Graph"),
            x=data.get("x", 0),
            y=data.get("y", 0),
            w=data.get("w", 60),
            h=data.get("h", 20),
            metric=data.get("metric", "cpu"),
            fill_under=data.get("fill_under", True),
            show_border=data.get("show_border", True),
            style=data.get("style", "area"),
            show_grid=data.get("show_grid", False),
            show_label=data.get("show_label", False),
            autoscale=data.get("autoscale", False),
            visible=data.get("visible", True)
        )

    def get_property_schema(self) -> List[Dict[str, Any]]:
        s = super().get_property_schema()
        s.extend([
            {
                "name": "metric",
                "label": "Data Metric",
                "type": "select",
                "options": [
                    "cpu", "cpu_temp", "cpu_freq",
                    "gpu", "gpu_temp", "vram",
                    "ram", "ram_gb",
                    "disk", "disk_read", "disk_write",
                    "net_down", "net_up", "ping",
                    "battery_pc", "battery_esp",
                    "mic", "output"
                ]
            },
            {"name": "style", "label": "Graph Style", "type": "select", "options": ["area", "line", "bars", "dots", "step"]},
            {"name": "fill_under", "label": "Fill Area", "type": "bool"},
            {"name": "show_border", "label": "Show Border", "type": "bool"},
            {"name": "show_grid", "label": "Show Grid", "type": "bool"},
            {"name": "show_label", "label": "Show Badge", "type": "bool"},
            {"name": "autoscale", "label": "Autoscale", "type": "bool"},
        ])
        return s


# ==========================================
# 6. BATTERY WIDGET (Dual-Mode: PC or ESP32)
# ==========================================
class BatteryWidget(WidgetBase):
    WIDGET_TYPE = "battery"

    def __init__(
        self,
        name: str = "Battery",
        x: int = 0,
        y: int = 0,
        w: int = 24,
        h: int = 10,
        target: str = "pc",             # 'pc' or 'esp32'
        show_text: bool = True,
        visible: bool = True
    ):
        super().__init__(name, x, y, w, h, visible)
        self.target = target
        self.show_text = show_text

    def render(self, canvas: Canvas128x64, ctx: WidgetContext):
        if not self.visible:
            return

        if self.target == "esp32":
            pct = ctx.system.battery_esp_percent
            plugged = False
        else:
            pct = ctx.system.battery_pc_percent
            plugged = ctx.system.battery_pc_plugged

        # Battery icon dimensions: 16x8 casing + 2x4 nipple
        casing_w = 14
        casing_h = self.h
        canvas.rect(self.x, self.y, casing_w, casing_h, color=1)
        # Nipple
        nipple_h = max(2, casing_h - 4)
        canvas.fill_rect(self.x + casing_w, self.y + 2, 2, nipple_h, color=1)

        # Fill inside
        inner_w = casing_w - 4
        inner_h = casing_h - 4
        fill_w = int(inner_w * (pct / 100.0))
        if fill_w > 0:
            canvas.fill_rect(self.x + 2, self.y + 2, fill_w, inner_h, color=1)

        # Lightning bolt if plugged
        if plugged:
            canvas.icon(self.x + 3, self.y + 1, "bolt_8")

        # Optional text next to battery
        if self.show_text:
            txt = f"{pct}%"
            canvas.text(self.x + casing_w + 5, self.y, txt, font_size=8, color=1)

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "target": self.target,
            "show_text": self.show_text,
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BatteryWidget":
        return cls(
            name=data.get("name", "Battery"),
            x=data.get("x", 0),
            y=data.get("y", 0),
            w=data.get("w", 24),
            h=data.get("h", 10),
            target=data.get("target", "pc"),
            show_text=data.get("show_text", True),
            visible=data.get("visible", True)
        )

    def get_property_schema(self) -> List[Dict[str, Any]]:
        s = super().get_property_schema()
        s.extend([
            {"name": "target", "label": "Device", "type": "select", "options": ["pc", "esp32"]},
            {"name": "show_text", "label": "Show Percentage", "type": "bool"},
        ])
        return s


# ==========================================
# 7. ICON WIDGET
# ==========================================
class IconWidget(WidgetBase):
    WIDGET_TYPE = "icon"

    def __init__(
        self,
        name: str = "Icon",
        x: int = 0,
        y: int = 0,
        icon_name: str = "cpu_8",
        visible: bool = True
    ):
        super().__init__(name, x, y, 8, 8, visible)
        self.icon_name = icon_name

    def render(self, canvas: Canvas128x64, ctx: WidgetContext):
        if not self.visible:
            return
        canvas.icon(self.x, self.y, self.icon_name)

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({"icon_name": self.icon_name})
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "IconWidget":
        return cls(
            name=data.get("name", "Icon"),
            x=data.get("x", 0),
            y=data.get("y", 0),
            icon_name=data.get("icon_name", "cpu_8"),
            visible=data.get("visible", True)
        )

    def get_property_schema(self) -> List[Dict[str, Any]]:
        s = super().get_property_schema()
        s.append({"name": "icon_name", "label": "Icon", "type": "select", "options": list_icons()})
        return s


# ==========================================
# 8. SHAPE WIDGET (Lines, Rectangles, Masks)
# ==========================================
class ShapeWidget(WidgetBase):
    WIDGET_TYPE = "shape"

    def __init__(
        self,
        name: str = "Shape",
        x: int = 0,
        y: int = 0,
        w: int = 20,
        h: int = 10,
        shape_type: str = "rect",     # 'line_h', 'line_v', 'rect', 'fill_rect', 'invert_mask'
        visible: bool = True
    ):
        super().__init__(name, x, y, w, h, visible)
        self.shape_type = shape_type

    def render(self, canvas: Canvas128x64, ctx: WidgetContext):
        if not self.visible:
            return

        if self.shape_type == "line_h":
            canvas.line(self.x, self.y, self.x + self.w - 1, self.y, color=1)
        elif self.shape_type == "line_v":
            canvas.line(self.x, self.y, self.x, self.y + self.h - 1, color=1)
        elif self.shape_type == "fill_rect":
            canvas.fill_rect(self.x, self.y, self.w, self.h, color=1)
        elif self.shape_type == "invert_mask":
            canvas.invert_rect(self.x, self.y, self.w, self.h)
        else:
            canvas.rect(self.x, self.y, self.w, self.h, color=1)

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({"shape_type": self.shape_type})
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ShapeWidget":
        return cls(
            name=data.get("name", "Shape"),
            x=data.get("x", 0),
            y=data.get("y", 0),
            w=data.get("w", 20),
            h=data.get("h", 10),
            shape_type=data.get("shape_type", "rect"),
            visible=data.get("visible", True)
        )

    def get_property_schema(self) -> List[Dict[str, Any]]:
        s = super().get_property_schema()
        s.append({"name": "shape_type", "label": "Shape Type", "type": "select", "options": [
            "rect", "fill_rect", "line_h", "line_v", "invert_mask"
        ]})
        return s


# ==========================================
# 9. SCREEN MIRROR WIDGET (Hardware Accelerated)
# ==========================================
class ScreenMirrorWidget(WidgetBase):
    WIDGET_TYPE = "screen_mirror"

    def __init__(
        self,
        name: str = "Screen Mirror",
        x: int = 0,
        y: int = 0,
        w: int = 128,
        h: int = 64,
        source_mode: str = "entire_screen",   # "entire_screen", "specific_app", "specific_area"
        screen_index: str = "Primary",        # "Primary", "Screen 1", "Screen 2", "All Displays"
        app_title: str = "",
        area_x: int = 0,
        area_y: int = 0,
        area_w: int = 400,
        area_h: int = 200,
        contrast_mode: str = "auto",          # "auto" (Otsu bimodal threshold) or "manual"
        contrast_val: int = 128,              # 0 to 255
        dither: bool = True,                  # Bayer 4x4 matrix dithering
        invert: bool = False,
        visible: bool = True
    ):
        super().__init__(name, x, y, w, h, visible)
        self.source_mode = source_mode
        self.screen_index = screen_index
        self.app_title = app_title
        self.area_x = area_x
        self.area_y = area_y
        self.area_w = area_w
        self.area_h = area_h
        self.contrast_mode = contrast_mode
        self.contrast_val = contrast_val
        self.dither = dither
        self.invert = invert

    def render(self, canvas: Canvas128x64, ctx: WidgetContext):
        if not self.visible or self.w <= 0 or self.h <= 0:
            return

        from core.screen_mirror_engine import get_screen_mirror_engine
        engine = get_screen_mirror_engine()

        engine.configure(
            key=self.name,
            source_mode=self.source_mode,
            screen_index=self.screen_index,
            app_title=self.app_title,
            area_x=self.area_x,
            area_y=self.area_y,
            area_w=self.area_w,
            area_h=self.area_h,
            contrast_mode=self.contrast_mode,
            contrast_val=self.contrast_val,
            dither=self.dither,
            invert=self.invert,
            target_w=self.w,
            target_h=self.h
        )

        frame = engine.get_frame(self.w, self.h, key=self.name)
        if frame is not None:
            canvas.image.paste(frame, (self.x, self.y))

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "source_mode": self.source_mode,
            "screen_index": self.screen_index,
            "app_title": self.app_title,
            "area_x": self.area_x,
            "area_y": self.area_y,
            "area_w": self.area_w,
            "area_h": self.area_h,
            "contrast_mode": self.contrast_mode,
            "contrast_val": self.contrast_val,
            "dither": self.dither,
            "invert": self.invert,
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScreenMirrorWidget":
        return cls(
            name=data.get("name", "Screen Mirror"),
            x=data.get("x", 0),
            y=data.get("y", 0),
            w=data.get("w", 128),
            h=data.get("h", 64),
            source_mode=data.get("source_mode", "entire_screen"),
            screen_index=data.get("screen_index", "Primary"),
            app_title=data.get("app_title", ""),
            area_x=data.get("area_x", 0),
            area_y=data.get("area_y", 0),
            area_w=data.get("area_w", 400),
            area_h=data.get("area_h", 200),
            contrast_mode=data.get("contrast_mode", "auto"),
            contrast_val=data.get("contrast_val", 128),
            dither=data.get("dither", True),
            invert=data.get("invert", False),
            visible=data.get("visible", True)
        )

    def get_property_schema(self) -> List[Dict[str, Any]]:
        s = super().get_property_schema()
        s.append({
            "name": "source_mode",
            "label": "Source",
            "type": "select",
            "options": ["entire_screen", "specific_app", "specific_area"]
        })
        if self.source_mode == "entire_screen":
            mon_opts = ["Primary", "Screen 1", "Screen 2", "All Displays"]
            try:
                from core.screen_mirror_engine import get_screen_mirror_engine
                engine = get_screen_mirror_engine()
                mon_opts = [m["label"] for m in engine.list_monitors()] + ["All Displays"]
            except Exception:
                pass
            s.append({
                "name": "screen_index",
                "label": "Display Monitor",
                "type": "select",
                "options": mon_opts
            })
        elif self.source_mode == "specific_app":
            s.append({
                "name": "app_title",
                "label": "App Name/Exe",
                "type": "str"
            })
        elif self.source_mode == "specific_area":
            s.append({"name": "area_x", "label": "Area X", "type": "int", "min": 0, "max": 3840})
            s.append({"name": "area_y", "label": "Area Y", "type": "int", "min": 0, "max": 2160})
            s.append({"name": "area_w", "label": "Area W", "type": "int", "min": 10, "max": 3840})
            s.append({"name": "area_h", "label": "Area H", "type": "int", "min": 10, "max": 2160})

        s.append({
            "name": "contrast_mode",
            "label": "Contrast",
            "type": "select",
            "options": ["auto", "manual"]
        })
        if self.contrast_mode == "manual":
            s.append({
                "name": "contrast_val",
                "label": "Threshold",
                "type": "int",
                "min": 0,
                "max": 255
            })
        s.append({"name": "dither", "label": "Bayer Dither", "type": "bool"})
        s.append({"name": "invert", "label": "Invert", "type": "bool"})
        return s


# Widget Registry for factory deserialization
WIDGET_REGISTRY = {
    TextWidget.WIDGET_TYPE: TextWidget,
    VUMeterWidget.WIDGET_TYPE: VUMeterWidget,
    SpectrumWidget.WIDGET_TYPE: SpectrumWidget,
    ProgressBarWidget.WIDGET_TYPE: ProgressBarWidget,
    GraphWidget.WIDGET_TYPE: GraphWidget,
    BatteryWidget.WIDGET_TYPE: BatteryWidget,
    IconWidget.WIDGET_TYPE: IconWidget,
    ShapeWidget.WIDGET_TYPE: ShapeWidget,
    ScreenMirrorWidget.WIDGET_TYPE: ScreenMirrorWidget,
}


def create_widget_from_dict(data: Dict[str, Any]) -> WidgetBase:
    wtype = data.get("type", "text")
    cls = WIDGET_REGISTRY.get(wtype, TextWidget)
    return cls.from_dict(data)
