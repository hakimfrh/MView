# 🌟 MView Windows Studio (v2.0)

Aplikasi Windows companion super customizable berbasis **Python** untuk **MView ESP32 OLED HUD (128x64)** dan **Desktop Mini-OLED Widget**.

Dilengkapi dengan pemantau performa komputer real-time, visualizer audio canggih (**VU Meter Output Master & Microphone**, **FFT Spectrum Analyzer**), integrasi media Windows (Spotify, YouTube, Chrome, VLC), editor layout visual WYSIWYG, dan dukungan transmisi biner kecepatan tinggi ke modul ESP32 via Bluetooth Serial (SPP) maupun kabel USB.

---

## ✨ Fitur Utama

### 1. 🎛 Real-Time Audio Engine & Dual VU Meter
- **Twin Analog Needle VU Meters**: Meniru pergerakan jarum analog klasik dengan kurva busur, skala dB (-20, -10, -7, -5, 0, +3 dB), dan **fisika balistik** (*attack rise*, *damping decay*, dan *peak hold*).
- **Dual-Channel Monitoring**: Memantau volume audio keluar (Speaker / Headphone Master) dan suara masuk (Microphone) secara bersamaan!
- **Multi-Source FFT Audio Spectrum Analyzer (Output / Microphone / Dual Split / Mix)**:
  - Analisis spektrum frekuensi audio real-time beresolusi tinggi (bebas diatur dari 4 hingga 64 band) dengan indikator *floating peak dots*.
  - **Dukungan Penuh Microphone**: Menganalisis spektrum suara vokal/mic secara langsung dengan kalibrasi *Mic Gain Sensitivity*.
  - **Mode Sumber Fleksibel**:
    - `🔊 Output`: Spektrum musik / audio speaker komputer.
    - `🎙 Microphone`: Spektrum suara microphone secara real-time.
    - `🔀 Split (Both)`: Layar dibagi dua (sisi kiri untuk Speaker, sisi kanan untuk Microphone).
    - `🎛 Mix`: Menggabungkan kedua saluran audio secara cerdas berdasarkan energi frekuensi tertinggi.
- **5 Algoritma Pembagian Frekuensi (Configurable)**:
  1. **Pink-Noise Balanced**: Mengimbangi energi musik alami ($1/f$) dengan kemiringan spektrum ISO (*tilt compensation*) agar visualizer memantul merata dari sub-bass hingga treble tanpa menumpuk di bass.
  2. **Logarithmic (Musical / Octaves)**: Pembagian oktaf musikal (35 Hz s/d 14 kHz) layaknya spectrum analyzer studio profesional.
  3. **Mel-Scale**: Skala psikoakustik mel yang meniru sensitivitas pendengaran telinga manusia terhadap nada.
  4. **Linear (Scientific / Equal Hz)**: Pembagian rentang Hz yang sama rata untuk pengukuran teknis.
  5. **Bark-Scale**: Skala pita kritis pendengaran (*critical bands*).
- **Zero-Overhead Core Audio**: Memanfaatkan Windows Core Audio API (PyCAW) & SoundDevice untuk respon instan tanpa lag.
- **Kalibrasi Sensitivitas & Treble Boost**: Pengaturan Gain sensitivitas, Dynamic Range (dB), dan Treble Tilt slider langsung di tab Audio.

### 2. 💻 Pemantauan Hardware & Performa PC Lengkap
- **CPU**: Persentase penggunaan total & per-core, frekuensi clock (MHz), jumlah core.
- **RAM**: Persentase pemakaian, RAM terpakai (GB), RAM total (GB), sisa RAM.
- **GPU**: Utilisasi GPU Engine Windows & VRAM.
- **Disk Storage**: Persentase kapasitas disk C:, kecepatan baca (Read MB/s) & tulis (Write MB/s).
- **Network Traffic**: Kecepatan download (KB/s atau MB/s) & upload, total kuota terkirim/diterima.
- **Battery & Power**: Status baterai laptop Windows (persentase, charging bolt) + **Baterai modul ESP32** (dilaporkan via ADC `BAT:xx`).
- **Ping & Latency**: Pengecekan latency TCP real-time ke gateway internet (ms).
- **Windows Uptime & Clock**: Durasi sistem aktif, jam digital, tanggal, dan nama jendela/aplikasi aktif.

### 3. 🎵 Integrasi Windows Media Controls
- Membaca metadata lagu aktif via **Windows System Media Transport Controls (WinSDK SMTC)** dari Spotify, YouTube di Chrome/Edge, VLC, Apple Music, dll.
- Menampilkan judul lagu (**Title**), artis (**Artist**), status play/pause, durasi/progress bar lagu.
- Marquee auto-scrolling horizontal jika judul lagu terlalu panjang untuk layar 128x64.
- Kontrol penuh: Play/Pause, Next Track, Previous Track, dan Master Volume slider.

### 4. 🎨 Studio Desain Layar Visual (Sangat Sangat Customisable!)
- **9 Template Siap Pakai Langsung**:
  1. *Hi-Fi Twin VU Meters*: Jarum kembar analog Output & Mic dengan skala dB vintage.
  2. *Audio Spectrum & Media*: 16-bar spektrum FFT + running text judul lagu + volume.
  3. *System Performance Master*: CPU/RAM bar, grafik riwayat CPU sparkline, Net DL/UL.
  4. *Streamer Dual Audio HUD*: Segmented LED ladder bar untuk Output & Mic + mini spectrum.
  5. *Now Playing Studio HUD*: Judul lagu besar, artis, timeline progress bar, elapsed time.
  6. *Gamer Overclock HUD*: CPU %, CPU MHz, GPU %, RAM GB, Ping ms, Uptime.
  7. *Network Bandwidth Waterfall*: Grafik scrolling kecepatan download & upload.
  8. *Cyberpunk Clock & Battery*: Jam digital besar, tanggal, indikator baterai ganda (PC & ESP32).
  9. *Live Screen Mirror*: Streaming cermin layar / jendela aplikasi Windows real-time ke layar OLED dengan binarisasi dinamis.
- **Modular Widgets**:
  - `ScreenMirrorWidget`: Streaming cermin layar Windows langsung ke OLED 128x64 dengan akselerasi hardware GPU (DWM `StretchBlt`), Otsu dynamic auto-contrast, Bayer 4x4 dithering, dan 3 mode tangkapan: *Entire Screen*, *Specific App*, dan *Specific Area*.
  - `TextWidget`: Mendukung format ekspresi variabel dinamis (misal: `{cpu}%`, `{media_title}`, `{net_down}`), ukuran font, perataan, marquee scroll, mode warna terbalik (*inverted*).
  - `VUMeterWidget`: Model *Analog Needle*, *Segmented LED Ladder*, atau *Solid Bar* dengan *Peak-Hold*.
  - `SpectrumWidget`: Visualizer spektrum FFT 4 s/d 32 bar.
  - `ProgressBarWidget`: Bar horizontal/vertikal untuk metrik apapun (CPU, RAM, Volume, Baterai, Disk).
  - `GraphWidget`: Grafik garis riwayat bergulir (*scrolling sparkline*).
  - `BatteryWidget`: Ikon baterai dinamis dengan level bar & petir pengisian daya.
  - `IconWidget`: Koleksi bitmap ikon monokrom (CPU, RAM, GPU, Speaker, Mic, Wifi, Disk, Play, Pause, dll).
  - `ShapeWidget`: Garis horizontal/vertikal, kotak bingkai, kotak isi, dan masker inversi piksel.
- **Cycle Layar Pintar**: Setiap template memiliki switch toggle **"Siklus"**. Tombol ganti layar pada ESP32 hanya akan berputar di template-template yang diaktifkan!
- **Ekspor / Impor JSON**: Simpan dan bagikan rancangan layout kustom dengan mudah.

### 5. 🗗 Floating Mini-OLED Desktop Widget
- Dapat dijalankan sebagai **widget desktop transparan / floating HUD** yang melayang di atas semua jendela (Always-on-Top).
- Dapat digeser (*draggable*) ke layar kedua, sudut taskbar, atau area game.
- Pilihan warna fosfor OLED retro: **Cyan / Cool Blue**, **Amber / Orange**, **Pure White**, dan **Matrix Green**.
- Pilihan ukuran skala: 2x, 3x, 4x, hingga 5x resolusi.

### 6. ⚡ Komunikasi Protokol ESP32 MView (1032 Bytes)
- Mengirim paket biner 1032-byte dengan **Magic Header [0xAA, 0x55]**, **Type 0x01**, **Payload 1024 Bytes**, **XOR Checksum**, dan **Magic Footer [0x55, 0xAA]**.
- 100% kompatibel dengan firmware ESP32 `mview_esp32.ino` (SH1106 / SSD1306).
- Menerima dan merespons perintah tombol fisik ESP32 secara instan:
  - `CMD:NEXT` -> Next Track Windows
  - `CMD:PREV` -> Previous Track Windows
  - `CMD:PLAYPAUSE` -> Play / Pause Windows
  - `CMD:VOL_UP` / `CMD:VOL_DOWN` -> Atur Volume Windows
  - `CMD:TEMPLATE_NEXT` / `CMD:TEMPLATE_PREV` -> Beralih layout kanvas aktif
  - `BAT:<val>` -> Menerima laporan daya baterai ESP32
  - `PING` -> Handshake `PONG`
  - Kontrol hardware contrast OLED via slider.

### 7. 🛡️ Background Mode & Windows System Tray (Minimize to Tray on X)
- **Berjalan di Background**: Saat tombol **X** (tutup jendela) diklik, aplikasi tidak akan mati melainkan otomatis bersembunyi ke **System Tray** (ikon di pojok kanan bawah taskbar Windows). Streaming data performa dan audio ke ESP32 tetap berjalan tanpa gangguan!
- **Klik Kanan Ikon Tray**:
  - `Open MView Studio`: Membuka kembali jendela aplikasi ke layar depan (bisa juga dengan double-click ikon).
  - `Switch Scene / Layout`: Submenu interaktif yang menampilkan daftar semua scene layout dengan indikator radio aktif untuk berganti template secara instan.
  - `Next Scene` & `Previous Scene`: Navigasi cepat layout berikutnya atau sebelumnya.
  - `Connect ESP32 / Disconnect ESP32`: Memulai atau memutuskan koneksi serial/Bluetooth.
  - `Exit MView Studio`: Menutup aplikasi sepenuhnya dan mematikan seluruh proses latar belakang secara aman.

---

## 🚀 Cara Menjalankan

### Cara 1: Menggunakan File Batch (Paling Praktis)
Cukup klik dua kali:
- `run_mview_windows.bat` -> Membuka MView Studio lengkap (menggunakan Python)
- `run_floating_hud.bat` -> Langsung membuka widget Mini-OLED di desktop

### Cara 2: Menjalankan Sebagai Standalone Program (.EXE)
Aplikasi dapat dijalankan langsung tanpa perlu install Python di komputer tujuan:
- Buka folder `dist\` dan jalankan **`MView_Studio.exe`**.
- Untuk mengkompilasi ulang kapan saja, klik dua kali **`compile.bat`**.
- File `templates.json` dan `settings.json` akan otomatis tersimpan di samping `MView_Studio.exe`.

### Cara 3: Lewat Command Line (Terminal / PowerShell)
```powershell
cd c:\Users\hakimfrh\Documents\KULIAHHH\windows\mview
python main.py
```

Opsi argumen CLI tambahan:
```powershell
# Langsung menghubungkan ke COM port tertentu saat boot:
python main.py --port COM4 --baud 115200

# Langsung membuka floating widget mini:
python main.py --floating
```

---

## 📋 Daftar Variabel Teks Dinamis (Text Expressions)

Gunakan variabel berikut di dalam `TextWidget` untuk menampilkan informasi secara otomatis:

| Variabel | Keterangan | Contoh Nilai |
|---|---|---|
| `{cpu}` | Beban prosesor komputer (%) | `24` |
| `{cpu_freq}` | Frekuensi clock prosesor (MHz) | `2300` |
| `{ram}` | Penggunaan memori RAM (%) | `58` |
| `{ram_used_gb}` | RAM terpakai dalam Gigabyte | `9.3` |
| `{ram_total_gb}` | Total RAM komputer dalam GB | `16.0` |
| `{gpu}` | Penggunaan GPU Engine (%) | `45` |
| `{disk}` | Penggunaan kapasitas drive C: (%) | `71` |
| `{net_down}` | Kecepatan download internet | `1.4M` atau `250K` |
| `{net_up}` | Kecepatan upload internet | `45K` |
| `{ping}` | Latency internet (ms) | `18` |
| `{uptime}` | Lama waktu Windows menyala | `02:45:10` |
| `{media_title}` | Judul lagu yang sedang berputar | `iqro'` |
| `{media_artist}` | Nama penyanyi / artis lagu | `Raim Laode` |
| `{media_status}` | Status pemutar musik | `PLAY` / `PAUSE` |
| `{vol}` | Level volume master Windows (%) | `65` |
| `{out_peak}` | Level puncak audio speaker/headphone | `72%` |
| `{mic_peak}` | Level puncak audio microphone | `35%` |
| `{time}` | Jam digital lengkap detik | `13:45:20` |
| `{time_hm}` | Jam digital menit | `13:45` |
| `{date}` | Tanggal sekarang | `24/10/2026` |
| `{day}` | Nama hari singkat | `SAT` |
| `{bat_pc}` | Persentase baterai laptop | `95` |
| `{bat_esp}` | Persentase baterai ESP32 | `82` |

---

## 📶 Panduan Menghubungkan ESP32 via Bluetooth di Windows 11

### Perbedaan Windows vs Aplikasi Mobile (Android):
- **Di Aplikasi Mobile (mview_connect):** Ponsel Android terhubung langsung ke soket RFCOMM Bluetooth internal melalui Bluetooth API ponsel.
- **Di Windows:** Windows memperlakukan perangkat Bluetooth SPP (Serial Port Profile) sebagai **Virtual COM Port** (di komputer Anda terpetakan ke **`COM4`**).
- **⚠️ PENTING - Bluetooth ESP32 Hanya 1-ke-1:** Modul ESP32 Bluetooth Classic (`BluetoothSerial`) **hanya bisa terhubung ke 1 perangkat dalam satu waktu**. Jika Bluetooth HP Anda masih terhubung ke ESP32, Windows akan gagal terhubung (*semaphore timeout*).

### Langkah-langkah Menghubungkan:
1. **Putuskan Koneksi Bluetooth di Smartphone:** Matikan Bluetooth di HP Anda atau tutup aplikasi `mview_connect`.
2. **Bangunkan ESP32 jika Layar Mati (Deep Sleep):** Firmware ESP32 memiliki fitur auto-sleep jika tidak ada koneksi selama 60 detik. Jika layar OLED mati, **tekan Tombol 2 (Pin 33)** di ESP32 agar menyala dan menampilkan status siap koneksi.
3. **Pastikan ESP32 Sudah Terpasang (Paired) di Windows:**
   - Buka **Windows Settings** > **Bluetooth & devices**.
   - Pastikan **`MView_HUD`** sudah berstatus *Paired*. (Jika belum, klik *Add device* > *Bluetooth* > pilih *MView_HUD*).
4. **Klik Sambungkan di MView Windows:**
   - Anda cukup mengklik tombol **`⚡ Connect ESP32`** di pojok kanan atas jendela aplikasi, atau:
   - Masuk ke tab **⚡ Connection & Hardware**, klik **`⚡ Auto-Connect MView_HUD`** (port `COM4` akan otomatis dipilih).
5. Layar OLED pada ESP32 akan langsung menampilkan kanvas MView Studio secara real-time dengan streaming ~15-30 FPS!

---

## 📁 Struktur Direktori Proyek

```
mview_windows/
├── core/
│   ├── protocol.py           # Protokol paket biner 1032-byte & parser ASCII
│   ├── hardware_monitor.py   # Pemantau performa PC (CPU, RAM, GPU, Net, Disk, Ping)
│   ├── audio_engine.py       # Engine VU meter (Mic & Speaker) + FFT 16-band
│   ├── media_controller.py   # Integrasi Windows SMTC (Spotify, YouTube, VLC)
│   └── device_comm.py        # Pengelola transmisi Serial COM & Bluetooth
├── engine/
│   ├── canvas.py             # Kanvas 128x64 & konverter paket SSD1306 NumPy
│   ├── icons.py              # Perpustakaan bitmap 1-bit ikon
│   ├── widget_base.py        # Abstraksi kelas dasar widget
│   ├── widgets.py            # Implementasi Text, VU Meter, Spectrum, Graph, Bar, dll.
│   └── template_manager.py   # Pengelola layout & preset bawaan
├── gui/
│   ├── app_window.py         # Jendela utama CustomTkinter & loop render
│   ├── preview_panel.py      # Simulator layar OLED interaktif
│   ├── studio_tab.py         # Visual WYSIWYG editor & inspector
│   ├── audio_tab.py          # Tab pengaturan & visualisasi VU meter
│   ├── settings_tab.py       # Tab koneksi COM port & remapping tombol
│   ├── help_tab.py           # Tab dokumentasi terintegrasi
│   └── floating_oled.py      # Widget Mini-OLED melayang di desktop
├── assets/
│   └── icon.ico              # Ikon aplikasi resolusi tinggi (256x256)
├── dist/
│   ├── MView_Studio.exe      # Program standalone .EXE (portabel, tanpa perlu Python)
│   ├── templates.json        # Template dan layout tersimpan otomatis
│   └── settings.json         # Pengaturan dan preferensi tersimpan otomatis
├── compile.bat               # Script satu klik kompilasi ke Standalone .EXE
├── run_mview_windows.bat     # Launcher satu klik Studio (mode source Python)
├── run_floating_hud.bat      # Launcher satu klik Floating HUD
├── requirements.txt          # Daftar dependensi Python
├── templates.json            # Berkas penyimpanan layout kustom (terbuat otomatis)
├── settings.json             # Berkas preferensi & autosave sistem
└── README.md
```
