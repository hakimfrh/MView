# MView — ESP32 OLED HUD Ecosystem

**MView** adalah ekosistem perangkat lunak & firmware untuk menampilkan telemetry PC, audio visualizer, kontrol media, dan *screen mirror* secara real-time ke layar **OLED 128×64 (SH1106/SSD1306)** berbasis **ESP32** melalui Bluetooth Classic (SPP/RFCOMM) maupun kabel USB Serial.

---

## 📁 Struktur Repositori

| Direktori | Deskripsi | Teknologi |
|---|---|---|
| [`mview_rust/`](mview_rust/) | **Aplikasi Windows Utama (v3.0)** — Ringan, native, single `.exe` (~7 MB) dengan UI Windows 11 Fluent Dark | Rust (`eframe`/`egui`, `windows-rs`, `cpal`, `rustfft`) |
| [`mview_esp32/`](mview_esp32/) | **Firmware ESP32 OLED SH1106** — Dual-core FreeRTOS, parser biner RLE/Raw, 3 tombol interrupt, ADC baterai, Deep Sleep | Arduino / C++ (`Adafruit_SH110X`, `BluetoothSerial`) |
| [`mview_connect/`](mview_connect/) | **Aplikasi Mobile Android** — Companion app untuk kontrol dan streaming dari smartphone | Flutter / Dart + Kotlin |
| [`mview_python/`](mview_python/) | **Aplikasi Windows Legacy (v2.0)** — Versi Python sebelumnya (dipertahankan sebagai referensi) | Python (`CustomTkinter`, `PyCAW`, `WinSDK`) |

---

## ✨ Fitur Utama (`mview_rust` — MView Studio v3.0)

- **Dual-Mode Device Selector & Device Information:**
  - **Bluetooth Classic (RFCOMM Direct):** Scan & pilih perangkat Bluetooth yang sudah *paired* di Windows dan hubungkan langsung ke SPP UUID tanpa menebak COM port.
  - **Serial COM Port:** Daftar COM port lengkap dengan nama perangkat, USB VID:PID, Manufacturer, Serial Number, pilihan baud rate (`115200`–`921600`), serta mode **Virtual Simulator**.
- **Real-Time Audio Engine & 64-Band FFT Spectrum:**
  - Menangkap **WASAPI Loopback** (Output) dan **Microphone** secara bersamaan dengan dukungan *hot-swap* otomatis (saat mencolok/mencabut headset).
  - **Dual Auto Gain Control (AGC):** Toggle terpisah untuk **Auto Gain Output** dan **Auto Gain Mic** agar level VU meter & spektrum tetap optimal di headset maupun speaker.
  - **5 Algoritma FFT:** `pink_noise`, `logarithmic`, `mel`, `linear`, dan `bark` dengan mode sumber `output`, `mic`, `split`, dan `mix`.
- **System Telemetry & Windows SMTC Media:**
  - Memantau CPU %, MHz, RAM, Disk C:, Network Down/Up, TCP Ping, Uptime, Jam/Tanggal, Baterai PC, dan Baterai ESP32.
  - Membaca metadata *Now Playing* (Spotify, YouTube, VLC, dll.) serta kontrol Play/Pause, Next, Previous, dan Master Volume.
- **Interactive WYSIWYG Layout Studio (128×64):**
  - 10 template bawaan (kompatibel dengan `templates.json` & `settings.json`), editor kanvas interaktif (klik untuk memilih widget, drag untuk memindahkan), ekspor/impor JSON, dan *Cycle* scene.
- **Live Screen Mirror:**
  - Menangkap layar penuh, jendela aplikasi tertentu, atau area kustom dengan GDI `COLORONCOLOR` + **Otsu dynamic threshold** + **Bayer 4×4 ordered dithering**.
- **Floating Mini-OLED HUD & System Tray:**
  - Widget desktop *always-on-top* (skala 2×–5×, warna fosfor `Cyan`/`Amber`/`White`/`Green`) dan background streaming lewat Windows System Tray.

---

## 🚀 Cara Build & Menjalankan (`mview_rust`)

### Prasyarat
- **Rust** (`rustup` + `cargo`)
- **Visual Studio Build Tools** (*Desktop development with C++* / MSVC)

### Build Release
```powershell
cd mview_rust
cargo build --release
```
Hasil binary standalone akan berada di:
```text
mview_rust\target\release\mview_studio.exe
```

### Menjalankan
```powershell
# Mode normal (jendela utama + system tray)
.\target\release\mview_studio.exe

# Langsung membuka Floating Mini-OLED HUD
.\target\release\mview_studio.exe --floating
```

---

## ⚡ Protokol Komunikasi ESP32

Setiap frame 128×64 (1024 byte format page SSD1306/SH1106) dibungkus dalam paket biner:

```text
[0xAA, 0x55] [Type: 0x01 Raw | 0x02 PackBits RLE] [Len_Hi, Len_Lo] [Payload...] [XOR Checksum] [0x55, 0xAA]
```

Perintah teks dua arah (ASCII newline-terminated):
- ESP32 → PC: `CMD:NEXT`, `CMD:PREV`, `CMD:PLAYPAUSE`, `CMD:VOL_UP`, `CMD:VOL_DOWN`, `CMD:TEMPLATE_NEXT`, `CMD:TEMPLATE_PREV`, `BAT:<0-100>`, `PING`
- PC → ESP32: `PONG`, `RES:OK:<CMD>`, `CMD:CONTRAST:<10-255>`
