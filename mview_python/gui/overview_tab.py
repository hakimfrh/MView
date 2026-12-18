"""
Overview & System Dashboard Tab
Displays real-time hardware gauges (CPU, RAM, Disk, Network, Ping, Uptime),
now playing media info, and quick device status in a modern studio grid.
"""

import customtkinter as ctk
import time
from gui.theme import Theme
from core.hardware_monitor import HardwareMonitor, SystemState
from core.media_controller import MediaController, MediaState
from core.device_comm import DeviceComm, CommState


class OverviewTab(ctk.CTkScrollableFrame):
    def __init__(
        self,
        master,
        hw_monitor: HardwareMonitor,
        media_ctrl: MediaController,
        device_comm: DeviceComm,
        **kwargs
    ):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.hw_monitor = hw_monitor
        self.media_ctrl = media_ctrl
        self.device_comm = device_comm

        self._build_ui()

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # ==========================================
        # SECTION 1: Hardware Performance Cards
        # ==========================================
        # 1. CPU Card
        cpu_card = ctk.CTkFrame(
            self, fg_color=Theme.CARD_BG, corner_radius=10,
            border_width=1, border_color=Theme.CARD_BORDER
        )
        cpu_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=(0, 10))

        c_top = ctk.CTkFrame(cpu_card, fg_color="transparent")
        c_top.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(c_top, text="Processor (CPU)", font=ctk.CTkFont(size=12, weight="bold"), text_color=Theme.TEXT_PRIMARY).pack(side="left")
        self.lbl_cpu_pct = ctk.CTkLabel(c_top, text="0.0%", font=ctk.CTkFont(size=12, weight="bold"), text_color=Theme.ACCENT)
        self.lbl_cpu_pct.pack(side="right")

        self.prog_cpu = ctk.CTkProgressBar(cpu_card, height=10, fg_color=Theme.CARD_SUB_BG, progress_color=Theme.ACCENT)
        self.prog_cpu.set(0.0)
        self.prog_cpu.pack(fill="x", padx=14, pady=(2, 8))

        c_sub = ctk.CTkFrame(cpu_card, fg_color="transparent")
        c_sub.pack(fill="x", padx=14, pady=(0, 12))
        self.lbl_cpu_info = ctk.CTkLabel(c_sub, text="Clock: 0 MHz | Cores: --", font=ctk.CTkFont(size=10), text_color=Theme.TEXT_MUTED)
        self.lbl_cpu_info.pack(side="left")

        # 2. RAM Card
        ram_card = ctk.CTkFrame(
            self, fg_color=Theme.CARD_BG, corner_radius=10,
            border_width=1, border_color=Theme.CARD_BORDER
        )
        ram_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=(0, 10))

        r_top = ctk.CTkFrame(ram_card, fg_color="transparent")
        r_top.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(r_top, text="Memory (RAM)", font=ctk.CTkFont(size=12, weight="bold"), text_color=Theme.TEXT_PRIMARY).pack(side="left")
        self.lbl_ram_pct = ctk.CTkLabel(r_top, text="0.0%", font=ctk.CTkFont(size=12, weight="bold"), text_color=Theme.CYAN_ACCENT)
        self.lbl_ram_pct.pack(side="right")

        self.prog_ram = ctk.CTkProgressBar(ram_card, height=10, fg_color=Theme.CARD_SUB_BG, progress_color=Theme.CYAN_ACCENT)
        self.prog_ram.set(0.0)
        self.prog_ram.pack(fill="x", padx=14, pady=(2, 8))

        r_sub = ctk.CTkFrame(ram_card, fg_color="transparent")
        r_sub.pack(fill="x", padx=14, pady=(0, 12))
        self.lbl_ram_info = ctk.CTkLabel(r_sub, text="Used: 0.0 GB / 0.0 GB", font=ctk.CTkFont(size=10), text_color=Theme.TEXT_MUTED)
        self.lbl_ram_info.pack(side="left")

        # 3. Storage & Network Card
        net_card = ctk.CTkFrame(
            self, fg_color=Theme.CARD_BG, corner_radius=10,
            border_width=1, border_color=Theme.CARD_BORDER
        )
        net_card.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(0, 10))

        n_top = ctk.CTkFrame(net_card, fg_color="transparent")
        n_top.pack(fill="x", padx=14, pady=(12, 6))
        ctk.CTkLabel(n_top, text="Disk & Network Traffic", font=ctk.CTkFont(size=12, weight="bold"), text_color=Theme.TEXT_PRIMARY).pack(side="left")

        n_rows = ctk.CTkFrame(net_card, fg_color="transparent")
        n_rows.pack(fill="x", padx=14, pady=(0, 12))

        self.lbl_disk_info = ctk.CTkLabel(n_rows, text="Disk C: 0.0%", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY)
        self.lbl_disk_info.pack(anchor="w", pady=1)

        self.lbl_net_down = ctk.CTkLabel(n_rows, text="Download: 0.0 KB/s", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY)
        self.lbl_net_down.pack(anchor="w", pady=1)

        self.lbl_net_up = ctk.CTkLabel(n_rows, text="Upload: 0.0 KB/s", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY)
        self.lbl_net_up.pack(anchor="w", pady=1)

        # 4. System Latency & Uptime Card
        sys_card = ctk.CTkFrame(
            self, fg_color=Theme.CARD_BG, corner_radius=10,
            border_width=1, border_color=Theme.CARD_BORDER
        )
        sys_card.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(0, 10))

        s_top = ctk.CTkFrame(sys_card, fg_color="transparent")
        s_top.pack(fill="x", padx=14, pady=(12, 6))
        ctk.CTkLabel(s_top, text="System Health & Latency", font=ctk.CTkFont(size=12, weight="bold"), text_color=Theme.TEXT_PRIMARY).pack(side="left")

        s_rows = ctk.CTkFrame(sys_card, fg_color="transparent")
        s_rows.pack(fill="x", padx=14, pady=(0, 12))

        self.lbl_ping = ctk.CTkLabel(s_rows, text="Internet Ping: -- ms", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY)
        self.lbl_ping.pack(anchor="w", pady=1)

        self.lbl_uptime = ctk.CTkLabel(s_rows, text="System Uptime: 00:00:00", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY)
        self.lbl_uptime.pack(anchor="w", pady=1)

        self.lbl_bat_pc = ctk.CTkLabel(s_rows, text="PC Battery: 100% (Plugged)", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY)
        self.lbl_bat_pc.pack(anchor="w", pady=1)

        # ==========================================
        # SECTION 2: Media Player & Now Playing Card
        # ==========================================
        media_card = ctk.CTkFrame(
            self, fg_color=Theme.CARD_BG, corner_radius=10,
            border_width=1, border_color=Theme.CARD_BORDER
        )
        media_card.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=0, pady=(0, 10))

        m_top = ctk.CTkFrame(media_card, fg_color="transparent")
        m_top.pack(fill="x", padx=14, pady=(12, 4))

        ctk.CTkLabel(m_top, text="Media Player (Spotify / Windows Audio)", font=ctk.CTkFont(size=12, weight="bold"), text_color=Theme.TEXT_PRIMARY).pack(side="left")

        self.lbl_media_status = ctk.CTkLabel(
            m_top, text="Idle", width=65, height=20,
            fg_color=Theme.CARD_SUB_BG, corner_radius=4,
            font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.TEXT_MUTED
        )
        self.lbl_media_status.pack(side="right")

        self.lbl_media_title = ctk.CTkLabel(
            media_card, text="No Media Playing", font=ctk.CTkFont(size=13, weight="bold"),
            text_color=Theme.ACCENT
        )
        self.lbl_media_title.pack(anchor="w", padx=14, pady=(2, 0))

        self.lbl_media_artist = ctk.CTkLabel(
            media_card, text="--", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY
        )
        self.lbl_media_artist.pack(anchor="w", padx=14, pady=(0, 6))

        self.prog_media = ctk.CTkProgressBar(media_card, height=6, fg_color=Theme.CARD_SUB_BG, progress_color=Theme.ACCENT)
        self.prog_media.set(0.0)
        self.prog_media.pack(fill="x", padx=14, pady=(0, 12))

    @staticmethod
    def _set_lbl(lbl: ctk.CTkLabel, text: str):
        if lbl.cget("text") != text:
            lbl.configure(text=text)

    @staticmethod
    def _set_prog(prog: ctk.CTkProgressBar, val: float):
        try:
            if abs(prog.get() - val) > 0.005:
                prog.set(val)
        except Exception:
            prog.set(val)

    def update_metrics(self):
        """Called periodically by main GUI update loop with zero-redundancy diff checks"""
        hw = self.hw_monitor.get_snapshot()
        med = self.media_ctrl.get_snapshot()

        # CPU
        self._set_prog(self.prog_cpu, min(1.0, hw.cpu_percent / 100.0))
        self._set_lbl(self.lbl_cpu_pct, f"{hw.cpu_percent:.1f}%")
        self._set_lbl(self.lbl_cpu_info, f"Clock: {int(hw.cpu_freq_mhz)} MHz | Cores: {hw.cpu_count}")

        # RAM
        self._set_prog(self.prog_ram, min(1.0, hw.ram_percent / 100.0))
        self._set_lbl(self.lbl_ram_pct, f"{hw.ram_percent:.1f}%")
        self._set_lbl(self.lbl_ram_info, f"Used: {hw.ram_used_gb:.1f} GB / {hw.ram_total_gb:.1f} GB")

        # Storage & Net
        self._set_lbl(self.lbl_disk_info, f"Disk C: {hw.disk_percent:.1f}% used")
        self._set_lbl(self.lbl_net_down, f"Download: {hw.net_down_kbs:.1f} KB/s")
        self._set_lbl(self.lbl_net_up, f"Upload: {hw.net_up_kbs:.1f} KB/s")

        # System & Latency
        self._set_lbl(self.lbl_ping, f"Internet Latency: {hw.ping_ms} ms (8.8.8.8)")
        self._set_lbl(self.lbl_uptime, f"System Uptime: {hw.uptime_str}")
        plugged_str = "Plugged In" if hw.battery_pc_plugged else "On Battery"
        self._set_lbl(self.lbl_bat_pc, f"PC Battery: {hw.battery_pc_percent}% ({plugged_str})")

        # Media
        if med.is_playing:
            if self.lbl_media_status.cget("text") != "Playing":
                self.lbl_media_status.configure(text="Playing", fg_color=Theme.SUCCESS_BG, text_color=Theme.SUCCESS)
        elif med.title != "No Track Playing":
            if self.lbl_media_status.cget("text") != "Paused":
                self.lbl_media_status.configure(text="Paused", fg_color=Theme.WARNING_BG, text_color=Theme.WARNING)
        else:
            if self.lbl_media_status.cget("text") != "Idle":
                self.lbl_media_status.configure(text="Idle", fg_color=Theme.CARD_SUB_BG, text_color=Theme.TEXT_MUTED)

        self._set_lbl(self.lbl_media_title, med.title)
        artist_text = f"{med.artist} • {med.album}" if med.album else med.artist
        self._set_lbl(self.lbl_media_artist, artist_text or "--")
        self._set_prog(self.prog_media, min(1.0, med.progress_percent / 100.0))
