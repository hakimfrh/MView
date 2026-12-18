"""
Hardware & Connection Settings Tab
Manages COM port selection, Bluetooth RFCOMM, baud rate, FPS slider,
hardware contrast adjustment, and button action mappings.
"""

import customtkinter as ctk
import tkinter as tk
import re
from typing import Callable, Optional, Dict, Any

from core.device_comm import DeviceComm, CommState
from gui.theme import Theme
from core.settings_manager import SettingsManager


class SettingsTab(ctk.CTkScrollableFrame):
    def __init__(
        self,
        master,
        device_comm: DeviceComm,
        on_connect_toggle: Callable[[], None],
        on_contrast_change: Callable[[int], None],
        **kwargs
    ):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.device_comm = device_comm
        self.settings_mgr = SettingsManager()
        self.on_connect_toggle = on_connect_toggle
        self.on_contrast_change = on_contrast_change

        self._build_ui()
        self.refresh_ports()

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # ==========================================
        # LEFT: Connection & Port Settings
        # ==========================================
        left_col = ctk.CTkFrame(
            self,
            fg_color=Theme.CARD_BG,
            corner_radius=10,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=0)

        lbl_conn_title = ctk.CTkLabel(
            left_col, text="Device Connection (Serial / Bluetooth)",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=Theme.TEXT_PRIMARY
        )
        lbl_conn_title.pack(anchor="w", padx=16, pady=(14, 10))

        # Port Selection Group
        port_group = ctk.CTkFrame(
            left_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        port_group.pack(fill="x", padx=16, pady=6)

        ctk.CTkLabel(port_group, text="Serial COM Port:", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY).pack(anchor="w", padx=10, pady=(8, 2))

        p_row = ctk.CTkFrame(port_group, fg_color="transparent")
        p_row.pack(fill="x", padx=10, pady=(0, 6))

        self.combo_ports = ctk.CTkComboBox(
            p_row, height=28, state="readonly",
            fg_color=Theme.INPUT_BG, border_color=Theme.INPUT_BORDER, text_color=Theme.TEXT_PRIMARY,
            dropdown_fg_color=Theme.CARD_BG, dropdown_text_color=Theme.TEXT_PRIMARY,
            command=self._on_port_changed
        )
        self.combo_ports.pack(side="left", fill="x", expand=True, padx=(0, 6))

        btn_refresh = ctk.CTkButton(
            p_row, text="Refresh", width=65, height=28,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=6, font=ctk.CTkFont(size=11), command=self.refresh_ports
        )
        btn_refresh.pack(side="right")

        # Baud Rate & Target FPS
        cfg_row = ctk.CTkFrame(port_group, fg_color="transparent")
        cfg_row.pack(fill="x", padx=10, pady=4)

        b_sub = ctk.CTkFrame(cfg_row, fg_color="transparent")
        b_sub.pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkLabel(b_sub, text="Baud Rate:", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_MUTED).pack(anchor="w")
        self.combo_baud = ctk.CTkComboBox(
            b_sub, values=["115200", "230400", "460800", "921600"], height=28, state="readonly",
            fg_color=Theme.INPUT_BG, border_color=Theme.INPUT_BORDER, text_color=Theme.TEXT_PRIMARY,
            dropdown_fg_color=Theme.CARD_BG, dropdown_text_color=Theme.TEXT_PRIMARY,
            command=self._on_baud_changed
        )
        saved_baud = str(self.settings_mgr.get("baud_rate", 115200))
        self.combo_baud.set(saved_baud)
        self.combo_baud.pack(fill="x")

        fps_sub = ctk.CTkFrame(cfg_row, fg_color="transparent")
        fps_sub.pack(side="right", fill="x", expand=True, padx=(4, 0))
        ctk.CTkLabel(fps_sub, text="Target FPS:", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_MUTED).pack(anchor="w")
        self.combo_fps = ctk.CTkComboBox(
            fps_sub, values=["5", "10", "15", "20", "25", "30"], height=28, state="readonly",
            fg_color=Theme.INPUT_BG, border_color=Theme.INPUT_BORDER, text_color=Theme.TEXT_PRIMARY,
            dropdown_fg_color=Theme.CARD_BG, dropdown_text_color=Theme.TEXT_PRIMARY,
            command=self._on_fps_changed
        )
        saved_fps = str(self.settings_mgr.get("target_fps", self.device_comm.target_fps))
        self.combo_fps.set(saved_fps)
        self.combo_fps.pack(fill="x")

        # Auto-Connect Quick Button
        self.btn_auto_connect = ctk.CTkButton(
            port_group, text="Auto-Connect MView_HUD", height=30,
            fg_color=Theme.ACCENT, hover_color=Theme.ACCENT_HOVER, text_color=Theme.ACCENT_TEXT,
            corner_radius=6, font=ctk.CTkFont(size=11, weight="bold"),
            command=self._on_auto_connect
        )
        self.btn_auto_connect.pack(fill="x", padx=10, pady=(6, 6))

        # Connection Action Buttons
        act_row = ctk.CTkFrame(port_group, fg_color="transparent")
        act_row.pack(fill="x", padx=10, pady=(2, 12))

        self.btn_connect = ctk.CTkButton(
            act_row, text="Connect Selected Port", height=30,
            fg_color=Theme.SUCCESS, hover_color=Theme.SUCCESS_BG, text_color="#ffffff",
            corner_radius=6, font=ctk.CTkFont(size=11, weight="bold"),
            command=self.on_connect_toggle
        )
        self.btn_connect.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.btn_simulate = ctk.CTkButton(
            act_row, text="Run Simulator", height=30,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=6, font=ctk.CTkFont(size=11, weight="bold"),
            command=self._on_toggle_simulator
        )
        self.btn_simulate.pack(side="right", fill="x", expand=True, padx=(4, 0))

        # Hardware Contrast Slider
        contrast_group = ctk.CTkFrame(
            left_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        contrast_group.pack(fill="x", padx=16, pady=6)

        ctk.CTkLabel(
            contrast_group, text="OLED Hardware Contrast (0 - 255)",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=Theme.ACCENT
        ).pack(anchor="w", padx=10, pady=(8, 2))

        cont_row = ctk.CTkFrame(contrast_group, fg_color="transparent")
        cont_row.pack(fill="x", padx=10, pady=(0, 8))

        self.slider_contrast = ctk.CTkSlider(
            cont_row, from_=0, to=255, command=self._on_slider_contrast,
            button_color=Theme.ACCENT, progress_color=Theme.ACCENT
        )
        self.slider_contrast.set(200)
        self.slider_contrast.pack(side="left", fill="x", expand=True)

        self.lbl_contrast_val = ctk.CTkLabel(cont_row, text="200", width=35, text_color=Theme.TEXT_SECONDARY)
        self.lbl_contrast_val.pack(side="right")

        # Bluetooth Troubleshooting & Connection Guide Card
        guide_card = ctk.CTkFrame(
            left_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        guide_card.pack(fill="x", padx=16, pady=(6, 16))

        ctk.CTkLabel(
            guide_card, text="Bluetooth Connection Tips (Windows)",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=Theme.WARNING
        ).pack(anchor="w", padx=10, pady=(8, 2))

        tips = [
            ("1. Putus Bluetooth HP:", "ESP32 hanya bisa 1 koneksi sekaligus. Matikan Bluetooth HP Anda."),
            ("2. ESP32 Deep Sleep:", "Jika layar mati (auto-sleep 60d), tekan Tombol 2 (Pin 33) untuk bangun."),
            ("3. Windows Pairing:", "Pair 'MView_HUD' di Windows Settings > Bluetooth (terpetakan ke COM4).")
        ]
        for t_title, t_desc in tips:
            r = ctk.CTkFrame(guide_card, fg_color="transparent")
            r.pack(fill="x", padx=10, pady=2)
            ctk.CTkLabel(r, text=t_title, font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.TEXT_PRIMARY).pack(anchor="w")
            ctk.CTkLabel(r, text=t_desc, font=ctk.CTkFont(size=10), text_color=Theme.TEXT_MUTED, wraplength=380, justify="left").pack(anchor="w", padx=(6, 0))

        # ==========================================
        # RIGHT: Real-Time Telemetry & Hardware Buttons
        # ==========================================
        right_col = ctk.CTkFrame(
            self,
            fg_color=Theme.CARD_BG,
            corner_radius=10,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=0)

        lbl_diag_title = ctk.CTkLabel(
            right_col, text="Device Telemetry & Buttons",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=Theme.TEXT_PRIMARY
        )
        lbl_diag_title.pack(anchor="w", padx=16, pady=(14, 10))

        # Telemetry Card
        diag_card = ctk.CTkFrame(
            right_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        diag_card.pack(fill="x", padx=16, pady=6)

        self.lbl_tele_status = self._create_diag_row(diag_card, "Status:", "Disconnected", Theme.TEXT_MUTED)
        self.lbl_tele_fps = self._create_diag_row(diag_card, "Actual Stream FPS:", "0.0 FPS", Theme.ACCENT)
        self.lbl_tele_frames = self._create_diag_row(diag_card, "Frames Transmitted:", "0", Theme.TEXT_PRIMARY)
        self.lbl_tele_dropped = self._create_diag_row(diag_card, "Dropped Frames:", "0", Theme.TEXT_MUTED)
        self.lbl_tele_battery = self._create_diag_row(diag_card, "ESP32 Battery:", "100%", Theme.SUCCESS)

        # ESP32 Button Actions Mapping Card
        btn_map_card = ctk.CTkFrame(
            right_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        btn_map_card.pack(fill="x", padx=16, pady=6)

        ctk.CTkLabel(
            btn_map_card, text="ESP32 Physical Button Actions",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=Theme.ACCENT
        ).pack(anchor="w", padx=10, pady=(8, 4))

        self._create_info_row(btn_map_card, "Button 1 (Pin 25):", "Media Previous Track (CMD:PREV)")
        self._create_info_row(btn_map_card, "Button 2 (Pin 33):", "1x = Play/Pause | 2x = Next Layout")
        self._create_info_row(btn_map_card, "Button 3 (Pin 26):", "Media Next Track (CMD:NEXT)")
        self._create_info_row(btn_map_card, "Hold Button 2 (1.5s):", "ESP32 Deep Sleep (< 10 uA)")

    def _create_diag_row(self, parent, label: str, val: str, val_color) -> ctk.CTkLabel:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=3)
        ctk.CTkLabel(row, text=label, font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY).pack(side="left")
        lbl_v = ctk.CTkLabel(row, text=val, font=ctk.CTkFont(size=11, weight="bold"), text_color=val_color)
        lbl_v.pack(side="right")
        return lbl_v

    def _create_info_row(self, parent, label: str, val: str):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=2)
        ctk.CTkLabel(row, text=label, font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.TEXT_PRIMARY).pack(side="left")
        ctk.CTkLabel(row, text=val, font=ctk.CTkFont(size=10), text_color=Theme.TEXT_MUTED).pack(side="right")

    def refresh_ports(self):
        ports = self.device_comm.list_serial_ports()
        port_strings = []
        default_port = None
        saved_port = self.settings_mgr.get("selected_port", "")

        for p in ports:
            port_strings.append(p["description"])
            if saved_port and saved_port in p["description"] and default_port is None:
                default_port = p["description"]
            elif (p.get("is_mview", False) or p.get("is_likely_esp", False)) and default_port is None:
                default_port = p["description"]

        if not port_strings:
            port_strings = ["No COM ports found"]
            default_port = "No COM ports found"
        elif default_port is None:
            default_port = port_strings[0]

        self.combo_ports.configure(values=port_strings)
        self.combo_ports.set(default_port)

    def get_selected_port(self) -> str:
        raw = self.combo_ports.get()
        m = re.search(r'(COM\d+)', raw)
        if m:
            return m.group(1)
        return raw.split(" - ")[0].strip()

    def _on_port_changed(self, choice: str):
        self.settings_mgr.set("selected_port", self.get_selected_port())

    def _on_baud_changed(self, choice: str):
        bval = int(choice)
        self.device_comm.baud_rate = bval
        self.settings_mgr.set("baud_rate", bval)

    def _on_auto_connect(self):
        """Auto-detects MView_HUD port and attempts immediate connection"""
        self.refresh_ports()
        mview_port = self.device_comm.find_mview_port()
        if mview_port:
            for val in self.combo_ports.cget("values"):
                if mview_port in val:
                    self.combo_ports.set(val)
                    self._on_port_changed(val)
                    break
        self.on_connect_toggle()

    def get_selected_baud(self) -> int:
        return int(self.combo_baud.get())

    def _on_fps_changed(self, choice: str):
        fps_val = int(choice)
        self.device_comm.set_fps(fps_val)
        self.settings_mgr.set("target_fps", fps_val)

    def _on_toggle_simulator(self):
        if self.device_comm.state == CommState.SIMULATING:
            self.device_comm.disconnect()
        else:
            self.device_comm.start_simulation()

    def _on_slider_contrast(self, val: float):
        ival = int(val)
        self.lbl_contrast_val.configure(text=str(ival))
        self.on_contrast_change(ival)

    @staticmethod
    def _set_lbl(lbl: ctk.CTkLabel, text: str):
        if lbl.cget("text") != text:
            lbl.configure(text=text)

    def update_telemetry(self, esp_battery: int):
        state = self.device_comm.state
        self._set_lbl(self.lbl_tele_status, state.value)
        if state == CommState.CONNECTED:
            self.lbl_tele_status.configure(text_color=Theme.SUCCESS)
            self._set_lbl(self.btn_connect, "Disconnect")
            self.btn_connect.configure(fg_color=Theme.DANGER, hover_color=Theme.DANGER_BG)
        elif state == CommState.SIMULATING:
            self.lbl_tele_status.configure(text_color=Theme.ACCENT)
            self._set_lbl(self.btn_connect, "Connect to ESP32")
            self.btn_connect.configure(fg_color=Theme.ACCENT, hover_color=Theme.ACCENT_HOVER)
            self._set_lbl(self.btn_simulate, "Stop Simulator")
        else:
            self.lbl_tele_status.configure(text_color=Theme.TEXT_MUTED)
            self._set_lbl(self.btn_connect, "Connect to ESP32")
            self.btn_connect.configure(fg_color=Theme.ACCENT, hover_color=Theme.ACCENT_HOVER)
            self._set_lbl(self.btn_simulate, "Run Simulator")

        self._set_lbl(self.lbl_tele_fps, f"{self.device_comm.fps_actual:.1f} FPS")
        self._set_lbl(self.lbl_tele_frames, f"{self.device_comm.total_frames_sent:,}")
        self._set_lbl(self.lbl_tele_dropped, f"{self.device_comm.dropped_frames:,}")
        self._set_lbl(self.lbl_tele_battery, f"{esp_battery}%")
