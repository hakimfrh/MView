"""
Master Application Window - Studio Sidebar & Device Stage Layout
Professional desktop studio architecture:
- Left: Navigation Sidebar (Dashboard, Studio, Audio Lab, Connection, Documentation)
- Center: Expansive Main Content Workspace
- Right: Live Persistent OLED Hardware Device Stage
"""

import os
import sys
import time
import tkinter as tk
import customtkinter as ctk
from typing import Optional, Dict

from core.hardware_monitor import HardwareMonitor
from core.audio_engine import AudioEngine
from core.media_controller import MediaController
from core.device_comm import DeviceComm, CommState
from core.settings_manager import SettingsManager, get_resource_path
from engine.canvas import Canvas128x64
from engine.widget_base import WidgetContext
from engine.template_manager import TemplateManager

from gui.theme import Theme
from gui.preview_panel import PreviewPanel
from gui.floating_oled import FloatingOledWindow
from gui.overview_tab import OverviewTab
from gui.studio_tab import StudioTab
from gui.audio_tab import AudioTab
from gui.settings_tab import SettingsTab
from gui.help_tab import HelpTab
from gui.tray_icon import MViewTrayIcon


def _patch_customtkinter_scrollable_frames():
    """
    Patches CTkScrollableFrame to enable universal, smooth mousewheel scrolling
    even when the mouse cursor is hovering over CTkSliders, buttons, entries, cards, etc.
    """
    import sys

    def improved_check_if_valid_scroll(self, widget):
        if widget == self._parent_canvas:
            return True
        elif isinstance(widget, (ctk.CTkScrollbar, ctk.CTkTextbox)):
            return False
        elif isinstance(widget, ctk.CTkScrollableFrame):
            return widget._parent_canvas == self._parent_canvas
        elif widget is not None and hasattr(widget, 'master') and widget.master is not None:
            return improved_check_if_valid_scroll(self, widget.master)
        return False

    def universal_mouse_wheel(self, event):
        is_valid = self._check_if_valid_scroll(event.widget)
        if not is_valid:
            try:
                rx = self._parent_canvas.winfo_rootx()
                ry = self._parent_canvas.winfo_rooty()
                rw = self._parent_canvas.winfo_width()
                rh = self._parent_canvas.winfo_height()
                if rx <= event.x_root <= rx + rw and ry <= event.y_root <= ry + rh:
                    is_valid = True
            except Exception:
                pass

        if is_valid:
            if sys.platform.startswith("win"):
                if getattr(self, "_shift_pressed", False):
                    if self._parent_canvas.xview() != (0.0, 1.0):
                        self._parent_canvas.xview("scroll", -int(event.delta / 6), "units")
                else:
                    if self._parent_canvas.yview() != (0.0, 1.0):
                        self._parent_canvas.yview("scroll", -int(event.delta / 6), "units")
            elif sys.platform == "darwin":
                if getattr(self, "_shift_pressed", False):
                    if self._parent_canvas.xview() != (0.0, 1.0):
                        self._parent_canvas.xview("scroll", -event.delta, "units")
                else:
                    if self._parent_canvas.yview() != (0.0, 1.0):
                        self._parent_canvas.yview("scroll", -event.delta, "units")
            else:
                if getattr(self, "_shift_pressed", False):
                    if self._parent_canvas.xview() != (0.0, 1.0):
                        self._parent_canvas.xview_scroll(-1 if event.num == 4 else 1, "units")
                else:
                    if self._parent_canvas.yview() != (0.0, 1.0):
                        self._parent_canvas.yview_scroll(-1 if event.num == 4 else 1, "units")

    ctk.CTkScrollableFrame._check_if_valid_scroll = improved_check_if_valid_scroll
    ctk.CTkScrollableFrame._mouse_wheel_all = universal_mouse_wheel


_patch_customtkinter_scrollable_frames()


class MViewAppWindow(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Enable high-resolution 1ms multimedia timer on Windows
        if sys.platform.startswith("win"):
            try:
                import ctypes
                ctypes.windll.winmm.timeBeginPeriod(1)
            except Exception:
                pass

        # Settings & Preference Manager
        self.settings_mgr = SettingsManager()
        saved_theme = self.settings_mgr.get("theme_mode", "dark")
        Theme.set_mode(saved_theme)
        ctk.set_default_color_theme("blue")

        # Window Setup
        self.title("MView Studio - Hardware OLED Companion")
        self.geometry("1240x820")
        self.minsize(1050, 680)
        self.configure(fg_color=Theme.BG_WINDOW)

        # Set Window Icon
        try:
            icon_file = get_resource_path("assets/icon.ico")
            if os.path.exists(icon_file):
                self.iconbitmap(icon_file)
        except Exception:
            pass

        # Initialize Core Subsystems
        self.hw_monitor = HardwareMonitor(interval_seconds=0.3)
        self.audio_engine = AudioEngine()
        self.media_ctrl = MediaController(poll_interval=0.4)
        saved_fps = int(self.settings_mgr.get("target_fps", 30))
        self.device_comm = DeviceComm(target_fps=saved_fps)
        self.canvas_engine = Canvas128x64()
        self.template_mgr = TemplateManager()

        # Restore template index if saved
        saved_tpl_idx = self.settings_mgr.get("current_template_index", None)
        if saved_tpl_idx is not None and 0 <= int(saved_tpl_idx) < len(self.template_mgr.templates):
            self.template_mgr.set_current_index(int(saved_tpl_idx))

        # Connect callbacks
        self.device_comm.on_command_received = self._on_esp32_command
        self.device_comm.on_battery_received = self._on_esp32_battery
        self.device_comm.on_state_changed = self._on_comm_state_changed

        # Floating Mini-OLED window instance
        self.floating_oled = FloatingOledWindow(
            canvas_engine=self.canvas_engine,
            scale=3,
            theme="Cyan",
            on_next_template=self._cycle_next_template,
            on_prev_template=self._cycle_prev_template
        )

        # Active navigation tracking
        self._active_nav: str = self.settings_mgr.get("active_nav", "Dashboard")
        self._nav_buttons: Dict[str, ctk.CTkButton] = {}
        self._view_frames: Dict[str, ctk.CTkFrame] = {}

        # Frame loop counter & timers
        self._frame_index = 0
        self._last_rendered_page_buf: Optional[bytes] = None
        self._preview_initialized: bool = False
        self._floating_initialized: bool = False
        self._last_ui_update = time.time()
        self._last_overview_update = 0.0
        self._last_audio_tab_update = 0.0

        # Build Studio Architecture
        self._build_ui()

        # Start background hardware engines
        self.hw_monitor.start()
        self.audio_engine.start()
        self.media_ctrl.start()

        # Auto-start simulator so OLED display works out-of-the-box!
        self.device_comm.start_simulation()

        # Initialize System Tray Companion
        self.tray_icon = MViewTrayIcon(
            template_mgr=self.template_mgr,
            device_comm=self.device_comm,
            on_open=lambda: self.after(0, self._restore_from_tray),
            on_next_scene=lambda: self.after(0, self._cycle_next_template),
            on_prev_scene=lambda: self.after(0, self._cycle_prev_template),
            on_select_scene=lambda idx: self.after(0, lambda: self._switch_to_template_from_tray(idx)),
            on_toggle_connect=lambda: self.after(0, self._on_connect_toggle),
            on_exit=lambda: self.after(0, self._quit_completely),
        )
        self.tray_icon.start()

        # Register close to system tray (Hide on X)
        self.protocol("WM_DELETE_WINDOW", self._on_window_close)

        # Ensure window is visible and displayed on launch
        self.deiconify()
        self.after(100, self.deiconify)
        self.after(150, self.lift)

        # Start master render loop (~30 FPS = 33ms)
        self.after(33, self._app_tick)

    def _build_ui(self):
        # 1. Top Header Bar
        self._build_header_bar()

        # 2. Studio Body (Sidebar + Central Workspace + Right Device Stage)
        body_container = ctk.CTkFrame(self, fg_color="transparent")
        body_container.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        # Column 1: Left Navigation Sidebar
        self._build_sidebar(body_container)

        # Column 2: Center Main Content Workspace
        self.center_workspace = ctk.CTkFrame(
            body_container,
            fg_color=Theme.BG_WINDOW,
            corner_radius=0
        )
        self.center_workspace.pack(side="left", fill="both", expand=True, padx=(8, 8))

        # Column 3: Right Persistent OLED Device Stage Rack
        cur_tpl = self.template_mgr.get_current_template()
        cur_name = cur_tpl.name if cur_tpl else "Default"

        self.preview_panel = PreviewPanel(
            body_container,
            canvas_engine=self.canvas_engine,
            on_next_template=self._cycle_next_template,
            on_prev_template=self._cycle_prev_template,
            on_media_playpause=self.media_ctrl.play_pause,
            on_media_next=self.media_ctrl.next_track,
            on_media_prev=self.media_ctrl.prev_track,
            on_detach_floating=self._toggle_floating_oled,
            on_contrast_change=self._send_contrast_command,
            on_connect_toggle=self._on_connect_toggle,
            scale=3,
            width=305
        )
        self.preview_panel.pack(side="right", fill="y", padx=(0, 0))
        self.preview_panel.set_template_name(cur_name)

        # Initial dry render into canvas so screen is instantly visible on app launch
        if cur_tpl:
            ctx = WidgetContext(
                system=self.hw_monitor.get_snapshot(),
                media=self.media_ctrl.get_snapshot(),
                audio_mic={"rms": 0.0, "peak": 0.0, "needle": 0.0, "peak_hold": 0.0, "db": -60.0, "fft": []},
                audio_output={"rms": 0.0, "peak": 0.0, "needle": 0.0, "peak_hold": 0.0, "db": -60.0, "fft": []},
                timestamp=time.time(),
                frame_index=0
            )
            self.canvas_engine.clear()
            cur_tpl.render(self.canvas_engine, ctx)
            self.preview_panel.update_frame()
            self._preview_initialized = True

        # Build Workspace Views
        self._build_workspace_views()

        # Activate initial view
        self._set_active_view(self._active_nav)

    def _build_header_bar(self):
        header = ctk.CTkFrame(
            self,
            fg_color=Theme.HEADER_BG,
            height=48,
            corner_radius=0,
            border_width=1,
            border_color=Theme.HEADER_BORDER
        )
        header.pack(fill="x", side="top", padx=0, pady=(0, 8))

        # Brand / Logo
        brand_frame = ctk.CTkFrame(header, fg_color="transparent")
        brand_frame.pack(side="left", padx=16, pady=8)

        lbl_logo = ctk.CTkLabel(brand_frame, text="MVIEW", font=ctk.CTkFont(size=15, weight="bold"), text_color=Theme.ACCENT)
        lbl_logo.pack(side="left")

        lbl_sub = ctk.CTkLabel(brand_frame, text=" STUDIO", font=ctk.CTkFont(size=14, weight="bold"), text_color=Theme.TEXT_PRIMARY)
        lbl_sub.pack(side="left")

        lbl_ver = ctk.CTkLabel(brand_frame, text=" PRO v2.5", font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.TEXT_MUTED)
        lbl_ver.pack(side="left", padx=(4, 0))

        # Center Active Title
        self.lbl_view_title = ctk.CTkLabel(
            header, text="System Dashboard", font=ctk.CTkFont(size=13, weight="bold"),
            text_color=Theme.TEXT_SECONDARY
        )
        self.lbl_view_title.pack(side="left", padx=32)

        # Right Telemetry & Badges
        right_frame = ctk.CTkFrame(header, fg_color="transparent")
        right_frame.pack(side="right", padx=16, pady=8)

        # Light / Dark Mode Toggle
        saved_theme = self.settings_mgr.get("theme_mode", "dark")
        self.seg_theme = ctk.CTkSegmentedButton(
            right_frame,
            values=["Dark", "Light"],
            height=24,
            font=ctk.CTkFont(size=10, weight="bold"),
            command=self._on_theme_toggle
        )
        self.seg_theme.set(saved_theme.capitalize())
        self.seg_theme.pack(side="left", padx=(0, 10))

        # ESP32 Battery
        self.lbl_esp_bat = ctk.CTkLabel(
            right_frame, text="ESP32: 100%", width=88, height=24,
            fg_color=Theme.CARD_SUB_BG, corner_radius=6, font=ctk.CTkFont(size=11),
            text_color=Theme.TEXT_SECONDARY
        )
        self.lbl_esp_bat.pack(side="left", padx=4)

        # FPS Pill
        self.lbl_fps_badge = ctk.CTkLabel(
            right_frame, text="0.0 FPS", width=70, height=24,
            fg_color=Theme.CARD_SUB_BG, corner_radius=6, font=ctk.CTkFont(size=11),
            text_color=Theme.TEXT_SECONDARY
        )
        self.lbl_fps_badge.pack(side="left", padx=4)

        # Interactive Quick Connect Button (Replaces static Simulating badge)
        self.btn_conn_header = ctk.CTkButton(
            right_frame, text="Connect", width=85, height=24,
            fg_color=Theme.ACCENT, hover_color=Theme.ACCENT_HOVER, corner_radius=6,
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=Theme.ACCENT_TEXT,
            command=self._on_connect_toggle
        )
        self.btn_conn_header.pack(side="left", padx=4)

    def _build_sidebar(self, parent):
        sidebar = ctk.CTkFrame(
            parent,
            fg_color=Theme.SIDEBAR_BG,
            width=180,
            corner_radius=10,
            border_width=1,
            border_color=Theme.SIDEBAR_BORDER
        )
        sidebar.pack(side="left", fill="y", padx=(0, 0))
        sidebar.pack_propagate(False)

        ctk.CTkLabel(
            sidebar, text="WORKSPACE", font=ctk.CTkFont(size=10, weight="bold"),
            text_color=Theme.TEXT_MUTED
        ).pack(anchor="w", padx=16, pady=(16, 8))

        nav_items = [
            ("Dashboard", "System Dashboard"),
            ("Scene Studio", "Layout & Widget Designer"),
            ("Audio Lab", "VU Meters & Spectrum EQ"),
            ("Connection", "ESP32 Serial & Bluetooth"),
            ("Documentation", "Guide & Wiring Reference")
        ]

        for nav_key, _ in nav_items:
            btn = ctk.CTkButton(
                sidebar,
                text=nav_key,
                anchor="w",
                height=34,
                corner_radius=6,
                font=ctk.CTkFont(size=12, weight="bold"),
                command=lambda k=nav_key: self._set_active_view(k)
            )
            btn.pack(fill="x", padx=10, pady=3)
            self._nav_buttons[nav_key] = btn

        # Sidebar footer
        foot_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        foot_frame.pack(side="bottom", fill="x", padx=14, pady=16)

        ctk.CTkLabel(
            foot_frame, text="MView Windows", font=ctk.CTkFont(size=11, weight="bold"),
            text_color=Theme.TEXT_PRIMARY
        ).pack(anchor="w")

        ctk.CTkLabel(
            foot_frame, text="High-Speed Streamer", font=ctk.CTkFont(size=10),
            text_color=Theme.TEXT_MUTED
        ).pack(anchor="w")

    def _build_workspace_views(self):
        # View 1: Dashboard / Overview
        self.overview_tab = OverviewTab(
            self.center_workspace,
            hw_monitor=self.hw_monitor,
            media_ctrl=self.media_ctrl,
            device_comm=self.device_comm
        )
        self._view_frames["Dashboard"] = self.overview_tab

        # View 2: Scene Studio
        self.studio_tab = StudioTab(
            self.center_workspace,
            template_mgr=self.template_mgr,
            on_template_selected=self._on_template_selected_in_studio,
            on_layout_modified=self._on_layout_modified
        )
        self._view_frames["Scene Studio"] = self.studio_tab

        # View 3: Audio Lab
        self.audio_tab = AudioTab(self.center_workspace, audio_engine=self.audio_engine)
        self._view_frames["Audio Lab"] = self.audio_tab

        # View 4: Connection & Hardware Settings
        self.settings_tab = SettingsTab(
            self.center_workspace,
            device_comm=self.device_comm,
            on_connect_toggle=self._on_connect_toggle,
            on_contrast_change=self._send_contrast_command
        )
        self._view_frames["Connection"] = self.settings_tab

        # View 5: Documentation
        self.help_tab = HelpTab(self.center_workspace)
        self._view_frames["Documentation"] = self.help_tab

    def _set_active_view(self, view_key: str):
        self._active_nav = view_key
        self.settings_mgr.set("active_nav", view_key)
        self.lbl_view_title.configure(text=view_key)

        # Update button highlights
        for k, btn in self._nav_buttons.items():
            if k == view_key:
                btn.configure(
                    fg_color=Theme.NAV_ACTIVE_BG,
                    text_color=Theme.NAV_ACTIVE_TEXT,
                    hover_color=Theme.NAV_ACTIVE_BG
                )
            else:
                btn.configure(
                    fg_color=Theme.NAV_INACTIVE_BG,
                    text_color=Theme.NAV_INACTIVE_TEXT,
                    hover_color=Theme.NAV_INACTIVE_HOVER
                )

        # Hide all views and show active one
        for k, view in self._view_frames.items():
            if k == view_key:
                view.pack(fill="both", expand=True)
            else:
                view.pack_forget()

    def _on_theme_toggle(self, choice: str):
        Theme.set_mode(choice.lower())
        self.settings_mgr.set("theme_mode", choice.lower())
        # Reapply active nav styling
        self._set_active_view(self._active_nav)

    # ==========================================
    # Main Render & Streaming Tick Loop
    # ==========================================
    def _app_tick(self):
        t_tick_start = time.perf_counter()
        try:
            self._frame_index += 1
            now = time.time()
            is_visible = (self.state() not in ("withdrawn", "iconic"))

            # 1. Gather Snapshots
            hw_state = self.hw_monitor.get_snapshot()
            media_state = self.media_ctrl.get_snapshot()

            mic_rms, mic_peak, mic_needle, mic_pk_hld, mic_fft = self.audio_engine.get_mic_metrics()
            out_rms, out_peak, out_needle, out_pk_hld, out_fft = self.audio_engine.get_output_metrics()

            audio_mic_dict = {
                "rms": mic_rms, "peak": mic_peak, "needle": mic_needle,
                "peak_hold": mic_pk_hld, "db": self.audio_engine.mic_state.db, "fft": mic_fft
            }
            audio_out_dict = {
                "rms": out_rms, "peak": out_peak, "needle": out_needle,
                "peak_hold": out_pk_hld, "db": self.audio_engine.output_state.db, "fft": out_fft
            }

            # 2. Build Widget Context
            ctx = WidgetContext(
                system=hw_state,
                media=media_state,
                audio_mic=audio_mic_dict,
                audio_output=audio_out_dict,
                timestamp=now,
                frame_index=self._frame_index
            )

            # 3. Render Canvas
            self.canvas_engine.clear()
            cur_tpl = self.template_mgr.get_current_template()
            if cur_tpl:
                cur_tpl.render(self.canvas_engine, ctx)

            # 4. Pack and Stream Frame to ESP32
            page_buf = self.canvas_engine.to_ssd1306_buffer()
            self.device_comm.send_frame(page_buf)

            # 5. Update UI Previews (ensures preview is immediately rendered even before ESP32 connects)
            buf_changed = (page_buf != self._last_rendered_page_buf)
            if is_visible:
                if buf_changed or not self._preview_initialized:
                    self._last_rendered_page_buf = page_buf
                    self.preview_panel.update_frame()
                    self._preview_initialized = True
                if self.floating_oled.is_open() and (buf_changed or not self._floating_initialized):
                    self.floating_oled.update_frame()
                    self._floating_initialized = True

            # 6. Update Center Workspace Active Meters (throttled)
            if is_visible:
                if self._active_nav == "Audio Lab":
                    if now - self._last_audio_tab_update >= 0.04:  # ~25 Hz
                        self._last_audio_tab_update = now
                        self.audio_tab.update_ui_meters()
                elif self._active_nav == "Dashboard":
                    if now - self._last_overview_update >= 0.25:  # ~4 Hz (saves 25ms on 26 of 30 frames!)
                        self._last_overview_update = now
                        self.overview_tab.update_metrics()

                # 7. Update Header badges (throttled to ~4 Hz with diff caching)
                if now - self._last_ui_update >= 0.25:
                    self._last_ui_update = now
                    fps_str = f"{self.device_comm.fps_actual:.1f} FPS"
                    if self.lbl_fps_badge.cget("text") != fps_str:
                        self.lbl_fps_badge.configure(text=fps_str)
                    bat_str = f"ESP32: {hw_state.battery_esp_percent}%"
                    if self.lbl_esp_bat.cget("text") != bat_str:
                        self.lbl_esp_bat.configure(text=bat_str)
                    self.settings_tab.update_telemetry(hw_state.battery_esp_percent)

        except Exception:
            pass

        # Precise dynamic tick scheduling with millisecond compensation to achieve true 30+ FPS
        target_fps = max(5, self.device_comm.target_fps)
        target_interval_ms = 1000.0 / target_fps
        work_elapsed_ms = (time.perf_counter() - t_tick_start) * 1000.0
        delay_ms = max(1, int(round(target_interval_ms - work_elapsed_ms)))
        self.after(delay_ms, self._app_tick)

    # ==========================================
    # Template Navigation & Events
    # ==========================================
    def _cycle_next_template(self):
        new_name = self.template_mgr.cycle_next()
        self.settings_mgr.set("current_template_index", self.template_mgr.current_index)
        self.preview_panel.set_template_name(new_name)
        self.studio_tab.refresh_templates_list()
        self.device_comm.send_response("TEMPLATE", new_name)
        self._last_rendered_page_buf = None
        self._preview_initialized = False
        if hasattr(self, 'tray_icon') and self.tray_icon:
            self.tray_icon.update_menu()

    def _cycle_prev_template(self):
        new_name = self.template_mgr.cycle_prev()
        self.settings_mgr.set("current_template_index", self.template_mgr.current_index)
        self.preview_panel.set_template_name(new_name)
        self.studio_tab.refresh_templates_list()
        self.device_comm.send_response("TEMPLATE", new_name)
        self._last_rendered_page_buf = None
        self._preview_initialized = False
        if hasattr(self, 'tray_icon') and self.tray_icon:
            self.tray_icon.update_menu()

    def _on_template_selected_in_studio(self, index: int):
        cur_tpl = self.template_mgr.get_current_template()
        self.settings_mgr.set("current_template_index", index)
        self._last_rendered_page_buf = None
        self._preview_initialized = False
        if cur_tpl:
            self.preview_panel.set_template_name(cur_tpl.name)
            self.device_comm.send_response("TEMPLATE", cur_tpl.name)
        if hasattr(self, 'tray_icon') and self.tray_icon:
            self.tray_icon.update_menu()

    def _switch_to_template_from_tray(self, idx: int):
        if 0 <= idx < len(self.template_mgr.templates):
            self.template_mgr.set_current_index(idx)
            self.settings_mgr.set("current_template_index", idx)
            self._last_rendered_page_buf = None
            self._preview_initialized = False
            cur_tpl = self.template_mgr.get_current_template()
            if cur_tpl:
                self.preview_panel.set_template_name(cur_tpl.name)
                self.device_comm.send_response("TEMPLATE", cur_tpl.name)
            self.studio_tab.refresh_templates_list()
            if hasattr(self, 'tray_icon') and self.tray_icon:
                self.tray_icon.update_menu()

    def _on_layout_modified(self):
        cur_tpl = self.template_mgr.get_current_template()
        self._last_rendered_page_buf = None
        self._preview_initialized = False
        if cur_tpl:
            self.preview_panel.set_template_name(cur_tpl.name)
        if hasattr(self, 'tray_icon') and self.tray_icon:
            self.tray_icon.update_menu()

    # ==========================================
    # Floating OLED Popout
    # ==========================================
    def _toggle_floating_oled(self):
        if self.floating_oled.is_open():
            self.floating_oled.close()
        else:
            self.floating_oled.show(self)

    # ==========================================
    # ESP32 Communication & Commands
    # ==========================================
    def _on_connect_toggle(self):
        if self.device_comm.state == CommState.CONNECTED:
            self.device_comm.disconnect()
            self.device_comm.start_simulation()
        elif self.device_comm.state == CommState.CONNECTING:
            self.device_comm.disconnect()
            self.device_comm.start_simulation()
        else:
            port = self.settings_tab.get_selected_port()
            baud = self.settings_tab.get_selected_baud()

            # If no valid port selected, auto-detect MView or available ports
            if not port or port.startswith("No COM"):
                mview_port = self.device_comm.find_mview_port()
                if mview_port:
                    port = mview_port
                else:
                    self.settings_tab.refresh_ports()
                    port = self.settings_tab.get_selected_port()

            if not port or port.startswith("No COM"):
                self._set_active_view("Connection")
                tk.messagebox.showwarning(
                    "Pilih Port ESP32",
                    "Tidak ada COM Port ESP32 yang terdeteksi secara otomatis.\n\n"
                    "1. Pastikan Bluetooth ESP32 sudah Paired di Windows Settings > Bluetooth.\n"
                    "2. Atau sambungkan kabel USB ESP32 ke laptop.\n"
                    "3. Pilih nomor port pada tab Connection."
                )
                return

            self.btn_conn_header.configure(text="Connecting...", fg_color=Theme.WARNING_BG, text_color=Theme.WARNING)
            self.preview_panel.update_connection_state("Connecting...", is_connected=False)

            # Asynchronous connection to prevent any UI freezing on Bluetooth SPP handshake
            def _async_connect_worker():
                import threading
                success = self.device_comm.connect_serial(port, baud)
                if not success:
                    err_detail = self.device_comm.last_error or "Timeout / Port tidak merespons"
                    msg = (
                        f"Tidak dapat terhubung ke port {port}.\n\n"
                        f"Panduan Koneksi Bluetooth ESP32 di Windows:\n"
                        f"1. Putuskan Bluetooth di HP Anda:\n"
                        f"   Bluetooth ESP32 hanya bisa 1 koneksi sekaligus. Jika HP masih connect, Windows akan ditolak/timeout.\n\n"
                        f"2. Bangunkan ESP32 dari Deep Sleep:\n"
                        f"   Jika layar OLED mati (auto-sleep 60 detik), tekan Tombol 2 (Pin 33) di ESP32 agar menyala kembali.\n\n"
                        f"3. Pastikan Pairing di Windows:\n"
                        f"   Buka Settings Windows > Bluetooth & devices. Pastikan 'MView_HUD' sudah Paired.\n\n"
                        f"Error detail: {err_detail}"
                    )
                    self.after(0, lambda: tk.messagebox.showerror("Gagal Konek ke ESP32", msg))

            import threading
            threading.Thread(target=_async_connect_worker, daemon=True, name="AsyncConnectWorker").start()

    def _send_contrast_command(self, val: int):
        self.device_comm.send_response("CONTRAST", str(val))

    def _on_comm_state_changed(self, new_state: CommState):
        self.after(0, lambda: self._apply_comm_state(new_state))

    def _apply_comm_state(self, new_state: CommState):
        if new_state == CommState.CONNECTED:
            self.btn_conn_header.configure(
                text="Connected", fg_color=Theme.SUCCESS_BG, text_color=Theme.SUCCESS,
                hover_color=Theme.DANGER_BG
            )
            self.preview_panel.update_connection_state("Connected", is_connected=True)
        elif new_state == CommState.CONNECTING:
            self.btn_conn_header.configure(
                text="Connecting...", fg_color=Theme.WARNING_BG, text_color=Theme.WARNING,
                hover_color=Theme.WARNING_BG
            )
            self.preview_panel.update_connection_state("Connecting...", is_connected=False)
        else:
            self.btn_conn_header.configure(
                text="Connect", fg_color=Theme.ACCENT, text_color=Theme.ACCENT_TEXT,
                hover_color=Theme.ACCENT_HOVER
            )
            self.preview_panel.update_connection_state("Disconnected", is_connected=False)
        if hasattr(self, 'tray_icon') and self.tray_icon:
            self.tray_icon.update_menu()

    def _on_esp32_battery(self, pct: int):
        self.hw_monitor.set_esp_battery(pct)

    def _on_esp32_command(self, cmd: str, val: Optional[str]):
        """Dispatches physical button commands from the ESP32"""
        if cmd == "NEXT":
            self.media_ctrl.next_track()
            self.device_comm.send_response("NEXT")

        elif cmd == "PREV":
            self.media_ctrl.prev_track()
            self.device_comm.send_response("PREV")

        elif cmd == "PLAYPAUSE":
            self.media_ctrl.play_pause()
            self.device_comm.send_response("PLAYPAUSE")

        elif cmd == "VOL_UP":
            self.media_ctrl.volume_up()
            self.device_comm.send_response("VOL_UP")

        elif cmd == "VOL_DOWN":
            self.media_ctrl.volume_down()
            self.device_comm.send_response("VOL_DOWN")

        elif cmd in ("TEMPLATE_NEXT", "NEXT_TEMPLATE"):
            self._cycle_next_template()

        elif cmd in ("TEMPLATE_PREV", "PREV_TEMPLATE"):
            self._cycle_prev_template()

    # ==========================================
    # System Tray & Background Management
    # ==========================================
    def _restore_from_tray(self):
        """Restores window from system tray to normal view"""
        self.deiconify()
        self.state("normal")
        self.lift()
        self.focus_force()
        self._last_rendered_page_buf = None
        self._preview_initialized = False
        self.preview_panel.update_frame()

    def _on_window_close(self):
        """Hides window to system tray when user clicks X (Close)"""
        self.withdraw()
        if hasattr(self, 'tray_icon') and self.tray_icon:
            self.tray_icon.notify_minimized_once()

    def _quit_completely(self):
        """Completely exits application and stops all background threads"""
        try:
            self.settings_mgr.set("current_template_index", self.template_mgr.current_index)
            self.settings_mgr.flush()
            self.template_mgr.save_to_file()
        except Exception:
            pass
        if hasattr(self, 'tray_icon') and self.tray_icon:
            self.tray_icon.stop()
        self.floating_oled.close()
        self.device_comm.disconnect()
        self.audio_engine.stop()
        self.hw_monitor.stop()
        self.media_ctrl.stop()
        try:
            from core.screen_mirror_engine import get_screen_mirror_engine
            get_screen_mirror_engine().stop()
        except Exception:
            pass
        if sys.platform.startswith("win"):
            try:
                import ctypes
                ctypes.windll.winmm.timeEndPeriod(1)
            except Exception:
                pass
        self.destroy()
