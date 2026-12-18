"""
Audio & VU Meter Configuration Tab
Provides live audio monitoring meters, microphone & speaker device selection,
gain calibration, authentic analog ballistic damping, and FFT spectrum frequency balance
with selectable musical algorithms (Pink-Noise, Logarithmic, Mel, Linear, Bark).
"""

import customtkinter as ctk
import tkinter as tk
from typing import Callable, Optional

from core.audio_engine import AudioEngine
from gui.theme import Theme
from core.settings_manager import SettingsManager


class AudioTab(ctk.CTkScrollableFrame):
    def __init__(self, master, audio_engine: AudioEngine, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.audio_engine = audio_engine
        self.settings_mgr = SettingsManager()

        # Restore saved audio settings
        self._live_spec_source: str = self.settings_mgr.get("audio_spec_source", "output")
        self.audio_engine.spectrum_algorithm = self.settings_mgr.get("spectrum_algorithm", "pink_noise")
        self.audio_engine.treble_boost = float(self.settings_mgr.get("treble_boost", 0.75))
        self.audio_engine.spectrum_dynamic_range = float(self.settings_mgr.get("spectrum_dynamic_range", 36.0))
        self.audio_engine.output_gain = float(self.settings_mgr.get("output_gain", 1.0))
        self.audio_engine.mic_gain = float(self.settings_mgr.get("mic_gain", 1.8))
        self.audio_engine.decay_speed = float(self.settings_mgr.get("decay_speed", 0.18))

        saved_mic = self.settings_mgr.get("audio_mic_device")
        if saved_mic is not None:
            try:
                self.audio_engine.set_mic_device(int(saved_mic))
            except Exception:
                pass

        saved_out = self.settings_mgr.get("audio_output_device")
        if saved_out is not None:
            try:
                self.audio_engine.set_output_device(int(saved_out))
            except Exception:
                self.audio_engine.set_output_device(0)
        else:
            self.audio_engine.set_output_device(0)

        self._build_ui()
        self.refresh_devices()
        Theme.register_listener(self._on_theme_update)

    def _on_theme_update(self, mode: str):
        bg = "#0b0f16" if mode == "dark" else "#ffffff"
        self.spec_canvas.configure(bg=bg)

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # ==========================================
        # LEFT: Live Audio Meters & Visualizers
        # ==========================================
        left_col = ctk.CTkFrame(
            self,
            fg_color=Theme.CARD_BG,
            corner_radius=10,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=0)

        lbl_meter_title = ctk.CTkLabel(
            left_col, text="Live VU Meters & Monitoring",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=Theme.TEXT_PRIMARY
        )
        lbl_meter_title.pack(anchor="w", padx=16, pady=(14, 10))

        # 1. Output Sound VU Meter
        out_box = ctk.CTkFrame(
            left_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        out_box.pack(fill="x", padx=16, pady=6)

        out_header = ctk.CTkFrame(out_box, fg_color="transparent")
        out_header.pack(fill="x", padx=10, pady=(8, 2))
        ctk.CTkLabel(out_header, text="Master Output Level", font=ctk.CTkFont(size=11, weight="bold"), text_color=Theme.CYAN_ACCENT).pack(side="left")
        self.lbl_out_val = ctk.CTkLabel(out_header, text="0.0% (-60 dB)", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_MUTED)
        self.lbl_out_val.pack(side="right")

        self.progress_out = ctk.CTkProgressBar(out_box, height=12, fg_color=Theme.CARD_BG, progress_color=Theme.CYAN_ACCENT)
        self.progress_out.set(0.0)
        self.progress_out.pack(fill="x", padx=10, pady=(2, 10))

        # 2. Microphone Input VU Meter
        mic_box = ctk.CTkFrame(
            left_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        mic_box.pack(fill="x", padx=16, pady=6)

        mic_header = ctk.CTkFrame(mic_box, fg_color="transparent")
        mic_header.pack(fill="x", padx=10, pady=(8, 2))
        ctk.CTkLabel(mic_header, text="Microphone Input Level", font=ctk.CTkFont(size=11, weight="bold"), text_color=Theme.WARNING).pack(side="left")
        self.lbl_mic_val = ctk.CTkLabel(mic_header, text="0.0% (-60 dB)", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_MUTED)
        self.lbl_mic_val.pack(side="right")

        self.progress_mic = ctk.CTkProgressBar(mic_box, height=12, fg_color=Theme.CARD_BG, progress_color=Theme.WARNING)
        self.progress_mic.set(0.0)
        self.progress_mic.pack(fill="x", padx=10, pady=(2, 10))

        # 3. Mini Audio Spectrum Canvas (Output / Mic / Split)
        spec_box = ctk.CTkFrame(
            left_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        spec_box.pack(fill="x", padx=16, pady=6)

        spec_top = ctk.CTkFrame(spec_box, fg_color="transparent")
        spec_top.pack(fill="x", padx=10, pady=(8, 2))

        self.lbl_spec_title = ctk.CTkLabel(
            spec_top, text="Frequency Spectrum",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=Theme.TEXT_PRIMARY
        )
        self.lbl_spec_title.pack(side="left")

        self.spec_src_seg = ctk.CTkSegmentedButton(
            spec_top,
            values=["Output", "Mic", "Split"],
            font=ctk.CTkFont(size=10, weight="bold"),
            height=22,
            command=self._on_spec_src_toggle
        )
        # Match restored live spec source
        seg_init = "Output"
        if self._live_spec_source == "mic":
            seg_init = "Mic"
        elif self._live_spec_source == "split":
            seg_init = "Split"
        self.spec_src_seg.set(seg_init)
        self.spec_src_seg.pack(side="right")

        self.lbl_spec_sub = ctk.CTkLabel(
            spec_box, text="Source: Speaker Master Output (Music / System Audio)",
            font=ctk.CTkFont(size=10), text_color=Theme.CYAN_ACCENT
        )
        self.lbl_spec_sub.pack(anchor="w", padx=10, pady=(0, 4))
        if self._live_spec_source == "mic":
            self.lbl_spec_sub.configure(text="Source: Microphone Live Input (Voice & Speech)", text_color=Theme.WARNING)
        elif self._live_spec_source == "split":
            self.lbl_spec_sub.configure(text="Source: Dual Split (Left: Output | Right: Microphone)", text_color=Theme.ACCENT)

        canvas_bg = "#0b0f16" if Theme.is_dark() else "#ffffff"
        self.spec_canvas = tk.Canvas(spec_box, height=85, bg=canvas_bg, highlightthickness=0)
        self.spec_canvas.pack(fill="x", padx=10, pady=(0, 10))

        # ==========================================
        # RIGHT: Device Selectors & Physics Calibration
        # ==========================================
        right_col = ctk.CTkFrame(
            self,
            fg_color=Theme.CARD_BG,
            corner_radius=10,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=0)

        lbl_cfg_title = ctk.CTkLabel(
            right_col, text="Audio Devices & Spectrum EQ",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=Theme.TEXT_PRIMARY
        )
        lbl_cfg_title.pack(anchor="w", padx=16, pady=(14, 10))

        # Device Selection Group
        dev_frame = ctk.CTkFrame(
            right_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        dev_frame.pack(fill="x", padx=16, pady=4)

        ctk.CTkLabel(dev_frame, text="Microphone Source:", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY).pack(anchor="w", padx=10, pady=(6, 2))
        self.combo_mic = ctk.CTkComboBox(
            dev_frame, height=26, state="readonly",
            fg_color=Theme.INPUT_BG, border_color=Theme.INPUT_BORDER, text_color=Theme.TEXT_PRIMARY,
            dropdown_fg_color=Theme.CARD_BG, dropdown_text_color=Theme.TEXT_PRIMARY,
            command=self._on_mic_device_selected
        )
        self.combo_mic.pack(fill="x", padx=10, pady=(0, 4))

        ctk.CTkLabel(dev_frame, text="Speaker / Loopback Source:", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY).pack(anchor="w", padx=10, pady=(2, 2))
        self.combo_out = ctk.CTkComboBox(
            dev_frame, height=26, state="readonly",
            fg_color=Theme.INPUT_BG, border_color=Theme.INPUT_BORDER, text_color=Theme.TEXT_PRIMARY,
            dropdown_fg_color=Theme.CARD_BG, dropdown_text_color=Theme.TEXT_PRIMARY,
            command=self._on_out_device_selected
        )
        self.combo_out.pack(fill="x", padx=10, pady=(0, 6))

        btn_refresh_devs = ctk.CTkButton(
            dev_frame, text="Refresh Devices", height=22,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=4, font=ctk.CTkFont(size=10), command=self.refresh_devices
        )
        btn_refresh_devs.pack(padx=10, pady=(0, 8), anchor="e")

        # Spectrum EQ / Frequency Balance Calibration
        eq_frame = ctk.CTkFrame(
            right_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        eq_frame.pack(fill="x", padx=16, pady=4)

        ctk.CTkLabel(
            eq_frame, text="Spectrum Equalization & Frequency Algorithm",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=Theme.ACCENT
        ).pack(anchor="w", padx=10, pady=(6, 4))

        # Algorithm Selector
        eq_row0 = ctk.CTkFrame(eq_frame, fg_color="transparent")
        eq_row0.pack(fill="x", padx=10, pady=2)
        ctk.CTkLabel(eq_row0, text="Frequency Scale:", width=135, anchor="w", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY).pack(side="left")
        self.combo_algo = ctk.CTkComboBox(
            eq_row0,
            values=[
                "Pink-Noise Balanced (Equal Energy)",
                "Logarithmic (Musical / Octaves)",
                "Mel-Scale (Human Perceptual)",
                "Linear (Scientific / Equal Hz)",
                "Bark-Scale (Critical Bands)"
            ],
            height=26, state="readonly",
            fg_color=Theme.INPUT_BG, border_color=Theme.INPUT_BORDER, text_color=Theme.TEXT_PRIMARY,
            dropdown_fg_color=Theme.CARD_BG, dropdown_text_color=Theme.TEXT_PRIMARY,
            command=self._on_algo_changed
        )
        algo_display_map = {
            "pink_noise": "Pink-Noise Balanced (Equal Energy)",
            "logarithmic": "Logarithmic (Musical / Octaves)",
            "mel": "Mel-Scale (Human Perceptual)",
            "linear": "Linear (Scientific / Equal Hz)",
            "bark": "Bark-Scale (Critical Bands)"
        }
        self.combo_algo.set(algo_display_map.get(self.audio_engine.spectrum_algorithm, "Pink-Noise Balanced (Equal Energy)"))
        self.combo_algo.pack(side="right", fill="x", expand=True)

        # Treble Tilt
        eq_row1 = ctk.CTkFrame(eq_frame, fg_color="transparent")
        eq_row1.pack(fill="x", padx=10, pady=2)
        ctk.CTkLabel(eq_row1, text="Highs / Treble Boost:", width=135, anchor="w", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY).pack(side="left")
        self.slider_tilt = ctk.CTkSlider(
            eq_row1, from_=0.2, to=1.4, command=self._on_tilt_changed,
            button_color=Theme.ACCENT, progress_color=Theme.ACCENT
        )
        self.slider_tilt.set(self.audio_engine.treble_boost)
        self.slider_tilt.pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_tilt_val = ctk.CTkLabel(eq_row1, text=f"{self.audio_engine.treble_boost:.2f}", width=35, text_color=Theme.TEXT_MUTED)
        self.lbl_tilt_val.pack(side="right")

        # Spectrum Dynamic Range
        eq_row2 = ctk.CTkFrame(eq_frame, fg_color="transparent")
        eq_row2.pack(fill="x", padx=10, pady=2)
        ctk.CTkLabel(eq_row2, text="Dynamic Range (dB):", width=135, anchor="w", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY).pack(side="left")
        self.slider_dyn = ctk.CTkSlider(
            eq_row2, from_=24.0, to=56.0, command=self._on_dyn_changed,
            button_color=Theme.ACCENT, progress_color=Theme.ACCENT
        )
        self.slider_dyn.set(self.audio_engine.spectrum_dynamic_range)
        self.slider_dyn.pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_dyn_val = ctk.CTkLabel(eq_row2, text=f"{int(self.audio_engine.spectrum_dynamic_range)}dB", width=35, text_color=Theme.TEXT_MUTED)
        self.lbl_dyn_val.pack(side="right")

        # Sensitivity & Needle Ballistics
        calib_frame = ctk.CTkFrame(
            right_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        calib_frame.pack(fill="x", padx=16, pady=4)

        ctk.CTkLabel(
            calib_frame, text="VU Meter Gain & Ballistics",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=Theme.ACCENT
        ).pack(anchor="w", padx=10, pady=(6, 2))

        # Output Gain (Sensitivity up to 25x)
        g_row2 = ctk.CTkFrame(calib_frame, fg_color="transparent")
        g_row2.pack(fill="x", padx=10, pady=2)
        ctk.CTkLabel(g_row2, text="Output Sensitivity:", width=135, anchor="w", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY).pack(side="left")
        self.slider_out_gain = ctk.CTkSlider(
            g_row2, from_=0.5, to=25.0, command=self._on_out_gain_changed,
            button_color=Theme.ACCENT, progress_color=Theme.ACCENT
        )
        self.slider_out_gain.set(self.audio_engine.output_gain)
        self.slider_out_gain.pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_out_gain_val = ctk.CTkLabel(g_row2, text=f"{self.audio_engine.output_gain:.1f}x", width=50, text_color=Theme.TEXT_MUTED)
        self.lbl_out_gain_val.pack(side="right")

        # Mic Gain (Sensitivity up to 25x)
        g_row1 = ctk.CTkFrame(calib_frame, fg_color="transparent")
        g_row1.pack(fill="x", padx=10, pady=2)
        ctk.CTkLabel(g_row1, text="Mic Sensitivity:", width=135, anchor="w", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY).pack(side="left")
        self.slider_mic_gain = ctk.CTkSlider(
            g_row1, from_=0.5, to=25.0, command=self._on_mic_gain_changed,
            button_color=Theme.ACCENT, progress_color=Theme.ACCENT
        )
        self.slider_mic_gain.set(self.audio_engine.mic_gain)
        self.slider_mic_gain.pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_mic_gain_val = ctk.CTkLabel(g_row1, text=f"{self.audio_engine.mic_gain:.1f}x", width=50, text_color=Theme.TEXT_MUTED)
        self.lbl_mic_gain_val.pack(side="right")

        # Needle Damping
        g_row3 = ctk.CTkFrame(calib_frame, fg_color="transparent")
        g_row3.pack(fill="x", padx=10, pady=(2, 8))
        ctk.CTkLabel(g_row3, text="Needle Damping (Fall):", width=135, anchor="w", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY).pack(side="left")
        self.slider_decay = ctk.CTkSlider(
            g_row3, from_=0.05, to=0.35, command=self._on_decay_changed,
            button_color=Theme.ACCENT, progress_color=Theme.ACCENT
        )
        self.slider_decay.set(self.audio_engine.decay_speed)
        self.slider_decay.pack(side="left", fill="x", expand=True, padx=4)

    def refresh_devices(self):
        inputs = self.audio_engine.get_input_devices()
        input_names = [f"[{d['index']}] {d['name']}" for d in inputs]
        if input_names:
            self.combo_mic.configure(values=input_names)
            cur_idx = self.audio_engine.selected_mic_device
            for name in input_names:
                if name.startswith(f"[{cur_idx}]"):
                    self.combo_mic.set(name)
                    break
            else:
                self.combo_mic.set(input_names[0])

        outputs = self.audio_engine.get_output_devices()
        output_names = [f"[{d['index']}] {d['name']}" for d in outputs]
        if output_names:
            self.combo_out.configure(values=output_names)
            cur_out = self.audio_engine.selected_output_device
            for name in output_names:
                if name.startswith(f"[{cur_out}]"):
                    self.combo_out.set(name)
                    break
            else:
                self.combo_out.set(output_names[0])
                try:
                    def_idx = int(output_names[0].split("]")[0].replace("[", ""))
                    self.audio_engine.set_output_device(def_idx)
                    self.settings_mgr.set("audio_output_device", def_idx)
                except Exception:
                    pass

    def _on_mic_device_selected(self, choice: str):
        try:
            idx = int(choice.split("]")[0].replace("[", ""))
            self.audio_engine.set_mic_device(idx)
            self.settings_mgr.set("audio_mic_device", idx)
        except Exception:
            pass

    def _on_out_device_selected(self, choice: str):
        try:
            idx = int(choice.split("]")[0].replace("[", ""))
            self.audio_engine.set_output_device(idx)
            self.settings_mgr.set("audio_output_device", idx)
        except Exception:
            pass

    def _on_algo_changed(self, choice: str):
        algo_map = {
            "Pink-Noise Balanced (Equal Energy)": "pink_noise",
            "Logarithmic (Musical / Octaves)": "logarithmic",
            "Mel-Scale (Human Perceptual)": "mel",
            "Linear (Scientific / Equal Hz)": "linear",
            "Bark-Scale (Critical Bands)": "bark"
        }
        algo = algo_map.get(choice, "pink_noise")
        self.audio_engine.spectrum_algorithm = algo
        self.settings_mgr.set("spectrum_algorithm", algo)

    def _on_mic_gain_changed(self, val: float):
        self.audio_engine.mic_gain = float(val)
        self.lbl_mic_gain_val.configure(text=f"{val:.1f}x")
        self.settings_mgr.set("mic_gain", float(val))

    def _on_out_gain_changed(self, val: float):
        self.audio_engine.output_gain = float(val)
        self.lbl_out_gain_val.configure(text=f"{val:.1f}x")
        self.settings_mgr.set("output_gain", float(val))

    def _on_tilt_changed(self, val: float):
        self.audio_engine.treble_boost = float(val)
        self.lbl_tilt_val.configure(text=f"{val:.2f}")
        self.settings_mgr.set("treble_boost", float(val))

    def _on_dyn_changed(self, val: float):
        self.audio_engine.spectrum_dynamic_range = float(val)
        self.lbl_dyn_val.configure(text=f"{int(val)}dB")
        self.settings_mgr.set("spectrum_dynamic_range", float(val))

    def _on_decay_changed(self, val: float):
        self.audio_engine.decay_speed = float(val)
        self.settings_mgr.set("decay_speed", float(val))

    def _on_spec_src_toggle(self, choice: str):
        if "Mic" in choice:
            self._live_spec_source = "mic"
            self.lbl_spec_sub.configure(text="Source: Microphone Live Input (Voice & Speech)", text_color=Theme.WARNING)
        elif "Split" in choice:
            self._live_spec_source = "split"
            self.lbl_spec_sub.configure(text="Source: Dual Split (Left: Output | Right: Microphone)", text_color=Theme.ACCENT)
        else:
            self._live_spec_source = "output"
            self.lbl_spec_sub.configure(text="Source: Speaker Master Output (Music / System Audio)", text_color=Theme.CYAN_ACCENT)
        self.settings_mgr.set("audio_spec_source", self._live_spec_source)
        # Invalidate spectrum canvas items on source toggle
        if hasattr(self, "_bar_rects"):
            self._bar_rects.clear()
            self._last_spec_theme = None
            if hasattr(self, "spec_canvas"):
                self.spec_canvas.delete("all")

    def update_ui_meters(self):
        """Called by main update loop at 30 Hz when Audio tab is active with zero-allocation canvas updates"""
        out_rms, out_peak, out_needle, out_pk_hld, out_fft = self.audio_engine.get_output_metrics()
        mic_rms, mic_peak, mic_needle, mic_pk_hld, mic_fft = self.audio_engine.get_mic_metrics()

        try:
            if abs(self.progress_out.get() - out_needle) > 0.005:
                self.progress_out.set(out_needle)
        except Exception:
            self.progress_out.set(out_needle)

        out_str = f"{int(out_needle*100)}% ({self.audio_engine.output_state.db:.1f} dB)"
        if self.lbl_out_val.cget("text") != out_str:
            self.lbl_out_val.configure(text=out_str)

        try:
            if abs(self.progress_mic.get() - mic_needle) > 0.005:
                self.progress_mic.set(mic_needle)
        except Exception:
            self.progress_mic.set(mic_needle)

        mic_str = f"{int(mic_needle*100)}% ({self.audio_engine.mic_state.db:.1f} dB)"
        if self.lbl_mic_val.cget("text") != mic_str:
            self.lbl_mic_val.configure(text=mic_str)

        # Persistent Tkinter canvas spectrum items (replaces high-churn delete("all") with fast coords())
        cw = self.spec_canvas.winfo_width()
        ch = self.spec_canvas.winfo_height()
        if cw > 10 and ch > 10:
            import numpy as np

            if self._live_spec_source == "mic":
                fft_vals = mic_fft
                color_theme = "orange"
            elif self._live_spec_source == "split":
                half = len(out_fft) // 2
                fft_vals = np.concatenate([out_fft[:half], mic_fft[half:]]) if len(out_fft) > 0 and len(mic_fft) > 0 else out_fft
                color_theme = "split"
            else: # "output"
                fft_vals = out_fft
                color_theme = "blue"

            num_bars = len(fft_vals)
            if num_bars > 0:
                is_dark = Theme.is_dark()
                bar_blue = "#3b82f6" if is_dark else "#2563eb"
                bar_orange = "#f59e0b" if is_dark else "#d97706"

                if not hasattr(self, "_bar_rects"):
                    self._bar_rects = []
                    self._last_spec_theme = None
                    self._divider_line = None

                if len(self._bar_rects) != num_bars or self._last_spec_theme != (color_theme, is_dark):
                    self.spec_canvas.delete("all")
                    self._bar_rects = []
                    for i in range(num_bars):
                        if color_theme == "orange":
                            c = bar_orange
                        elif color_theme == "split":
                            c = bar_blue if i < (num_bars // 2) else bar_orange
                        else:
                            c = bar_blue
                        self._bar_rects.append(self.spec_canvas.create_rectangle(0, 0, 0, 0, fill=c, outline=""))

                    if color_theme == "split":
                        mid_x = cw // 2
                        divider_color = "#334155" if is_dark else "#cbd5e1"
                        self._divider_line = self.spec_canvas.create_line(mid_x, 2, mid_x, ch - 2, fill=divider_color, dash=(2, 2))
                    else:
                        self._divider_line = None

                    self._last_spec_theme = (color_theme, is_dark)

                # Update coordinates directly (in-place in C, 0 garbage collection)
                for i, val in enumerate(fft_vals):
                    x0 = int(i * cw / num_bars)
                    x1 = int((i + 1) * cw / num_bars)
                    slot_w = max(1, x1 - x0)
                    bar_w = max(1, slot_w - 1) if slot_w > 1 else slot_w
                    bh = int(val * (ch - 6))
                    y0 = ch - 2 - bh
                    y1 = ch - 2
                    self.spec_canvas.coords(self._bar_rects[i], x0, y0, x0 + bar_w, y1)

                if self._divider_line is not None:
                    mid_x = cw // 2
                    self.spec_canvas.coords(self._divider_line, mid_x, 2, mid_x, ch - 2)
