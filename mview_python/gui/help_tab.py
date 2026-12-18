"""
Help & Documentation Tab
Built-in user manual, hardware wiring diagrams, variable reference cheat sheet,
and Bluetooth pairing instructions for Windows 11.
"""

import customtkinter as ctk
from gui.theme import Theme


class HelpTab(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self._build_ui()

    def _build_ui(self):
        scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=Theme.CARD_BG,
            corner_radius=10,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        scroll.pack(fill="both", expand=True)

        # Title
        ctk.CTkLabel(
            scroll, text="MView Windows Documentation & Guide",
            font=ctk.CTkFont(size=15, weight="bold"), text_color=Theme.TEXT_PRIMARY
        ).pack(anchor="w", padx=16, pady=(16, 8))

        # Section 1: Template Variables Reference
        self._add_card(scroll, "Dynamic Text Variables Reference", [
            ("Hardware & Performance:", ""),
            ("  {cpu}", "CPU usage percentage (e.g. 34)"),
            ("  {cpu_temp}", "CPU temperature in degrees C (e.g. 52)"),
            ("  {cpu_freq}", "CPU clock frequency in MHz (e.g. 3420)"),
            ("  {cpu_freq_ghz}", "CPU clock frequency in GHz (e.g. 3.42)"),
            ("  {ram}", "RAM usage percentage (e.g. 58)"),
            ("  {ram_used_gb}", "RAM used in Gigabytes (e.g. 9.4)"),
            ("  {ram_total_gb}", "Total system RAM in GB (e.g. 16.0)"),
            ("  {gpu}", "GPU engine utilization percentage (e.g. 42)"),
            ("  {gpu_temp}", "GPU temperature in degrees C (e.g. 55)"),
            ("  {gpu_name}", "GPU hardware model name (e.g. Radeon Graphics)"),
            ("  {vram}", "VRAM usage percentage (e.g. 38)"),
            ("  {disk}", "C: drive used percentage (e.g. 71)"),
            ("  {net_down}", "Download traffic speed in KB/s or MB/s"),
            ("  {net_up}", "Upload traffic speed in KB/s or MB/s"),
            ("  {ping}", "Internet latency in milliseconds to 8.8.8.8"),
            ("  {uptime}", "Windows system uptime formatted (HH:MM:SS)"),
            ("", ""),
            ("Media & Audio:", ""),
            ("  {media_title}", "Now playing track title (Spotify, Chrome, YouTube, VLC)"),
            ("  {media_artist}", "Current track artist name"),
            ("  {media_status}", "'PLAY' or 'PAUSE'"),
            ("  {vol}", "Windows Master Volume level (0 - 100)"),
            ("  {out_peak}", "Master Output Audio Peak percentage"),
            ("  {mic_peak}", "Microphone Input Audio Peak percentage"),
            ("", ""),
            ("Time & Battery:", ""),
            ("  {time}", "Digital clock with seconds (HH:MM:SS)"),
            ("  {time_hm}", "Digital clock without seconds (HH:MM)"),
            ("  {date}", "Current date (DD/MM/YYYY)"),
            ("  {day}", "Current day of week (MON, TUE, WED, ...)"),
            ("  {bat_pc}", "Windows laptop battery percentage (0 - 100)"),
            ("  {bat_esp}", "ESP32 battery reported via ADC divider (0 - 100)"),
        ])

        # Section 2: Audio VU Meter Setup
        self._add_card(scroll, "Real-Time Audio & VU Meter Configuration", [
            ("Master Output VU Meter:", "Uses Windows Core Audio API (PyCAW) to measure live master output peak with 0% CPU overhead."),
            ("Microphone VU Meter:", "Uses SoundDevice to capture real-time microphone stream with ballistic needle damping."),
            ("Stereo Mix FFT Spectrum:", "To enable the full 16/32-band audio spectrum analyzer on your output audio:"),
            ("  1.", "Open Windows Settings > Sound > More sound settings (Control Panel)."),
            ("  2.", "Go to the 'Recording' tab, right-click, and enable 'Show Disabled Devices'."),
            ("  3.", "Right-click 'Stereo Mix' and click 'Enable'."),
            ("  4.", "In MView Studio > Audio Tab, select 'Stereo Mix' as your output loopback source."),
        ])

        # Section 3: ESP32 Hardware Wiring
        self._add_card(scroll, "ESP32 Hardware Wiring (SH1106 / SSD1306)", [
            ("OLED 128x64 I2C Display:", ""),
            ("  VCC", "-> 3.3V or 5V (depending on OLED module)"),
            ("  GND", "-> GND"),
            ("  SDA", "-> GPIO 21"),
            ("  SCL", "-> GPIO 22"),
            ("", ""),
            ("Physical Buttons (INPUT_PULLUP, connect to GND when pressed):", ""),
            ("  Previous Button", "-> GPIO 25 (Single click: Previous track)"),
            ("  Middle Button", "-> GPIO 33 (1x click: Play/Pause, 2x click: Cycle template, Hold 1.5s: Sleep)"),
            ("  Next Button", "-> GPIO 26 (Single click: Next track)"),
            ("", ""),
            ("Battery Voltage Sensor ADC (Optional):", ""),
            ("  Battery ADC Pin", "-> GPIO 34 (Divider 100k:100k calibrated to 2.155 ratio)"),
        ])

        # Section 4: Bluetooth Pairing on Windows 11
        self._add_card(scroll, "Bluetooth Pairing on Windows 11 (Panduan Koneksi)", [
            ("1. Putus Bluetooth Smartphone:", "PENTING! ESP32 Classic Bluetooth hanya mendukung 1 koneksi. Matikan Bluetooth HP saat memakai Windows."),
            ("2. Bangunkan ESP32:", "Jika layar mati (Deep Sleep 60 detik), tekan Tombol 2 (Pin 33) sampai OLED menyala."),
            ("3. Buka Windows Settings:", "Buka Settings Windows > Bluetooth & devices > Add device > Bluetooth."),
            ("4. Pair 'MView_HUD':", "Klik Connect/Pair (tanpa PIN atau 0000 / 1234). Windows akan membuat Virtual COM Port (misal COM4)."),
            ("5. Connect di MView Windows:", "Klik tombol 'Connect ESP32' di pojok kanan atas atau tombol 'Auto-Connect MView_HUD' di tab Connection."),
        ])

    def _add_card(self, parent, title: str, lines: list):
        card = ctk.CTkFrame(
            parent,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        card.pack(fill="x", padx=16, pady=8)

        ctk.CTkLabel(
            card, text=title, font=ctk.CTkFont(size=12, weight="bold"), text_color=Theme.ACCENT
        ).pack(anchor="w", padx=12, pady=(10, 6))

        for k, v in lines:
            if not k and not v:
                ctk.CTkLabel(card, text="", height=4).pack()
                continue
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=1)
            ctk.CTkLabel(row, text=k, font=ctk.CTkFont(size=11, weight="bold"), text_color=Theme.TEXT_PRIMARY).pack(side="left")
            if v:
                ctk.CTkLabel(row, text=f"  {v}", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_MUTED).pack(side="left")

        ctk.CTkLabel(card, text="", height=4).pack()
