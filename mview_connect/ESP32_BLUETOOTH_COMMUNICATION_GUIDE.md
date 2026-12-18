# Panduan Komunikasi Bluetooth Serial & Payload ESP32 (MView Connect)

Dokumen ini menjelaskan spesifikasi protokol komunikasi Bluetooth Serial (Classic SPP), format payload binary frame kanvas OLED, format perintah tombol fisik dari ESP32 ke smartphone, pelaporan baterai ESP32, respons balik smartphone, serta contoh kode lengkap firmware ESP32 Arduino/PlatformIO yang siap di-upload.

---

## 1. Arsitektur Komunikasi Sistem

```mermaid
sequenceDiagram
    autonumber
    participant ESP as ESP32 (Display & Buttons)
    participant HP as Smartphone (MView Connect)
    participant OS as Android System (Maps & Media)

    Note over ESP,HP: Pairing & Koneksi Bluetooth Serial (SPP)
    HP->>ESP: Terhubung ke Bluetooth Serial ("MView_HUD")
    HP-->>ESP: Handshake / Ping ("PING\n")
    ESP-->>HP: Handshake Response ("PONG\n")

    Note over HP: Render Canvas 128x64 -> SSD1306 1024 Bytes
    loop Setiap 800ms / Perubahan Tampilan
        HP->>ESP: Paket Binary Frame (1032 Bytes)
        Note over ESP: Validasi Header, Checksum, & Render ke OLED
    end

    Note over ESP: User Menekan Tombol Fisik (Next Song / Ganti Layar)
    ESP->>HP: "CMD:NEXT\n"
    HP->>OS: Skip Next Track (MediaController)
    HP-->>ESP: "RES:OK:NEXT\n"

    ESP->>HP: "CMD:TEMPLATE_NEXT\n"
    Note over HP: Beralih ke Template Berikutnya (Hanya yang Aktif!)
    HP-->>ESP: "RES:OK:TEMPLATE:Music Player HUD\n"
    HP->>ESP: Kirim Frame Baru Seketika

    Note over ESP: ESP32 Membaca Sensor ADC Baterai
    ESP->>HP: "BAT:82\n"
    Note over HP: Update Status Baterai ESP32 di Dashboard & Indikator Kanvas
    HP-->>ESP: "RES:OK:BAT:82\n"
```

---

## 2. Parameter Koneksi Bluetooth & Refresh Rate (FPS)

- **Mode Bluetooth**: Bluetooth Classic (BR/EDR) Serial Port Profile (SPP / RFCOMM).
- **Standar UUID SPP**: `00001101-0000-1000-8000-00805F9B34FB`
- **Nama Perangkat ESP32 Disarankan**: `MView_HUD` (atau nama kustom yang mudah dikenali).
- **Baud Rate**: Virtual serial (ESP32 BluetoothSerial bekerja pada kecepatan native buffer ~115200 hingga 921600 baud equivalent).
- **Kecepatan Refresh Layar (FPS)**:
  - **Default**: `10 FPS` (interval pengiriman setiap `100 ms`)
  - **Maksimal**: `30 FPS` (interval pengiriman setiap `33 ms`)
  - **Minimal**: `1 FPS` (interval pengiriman setiap `1000 ms`)
  - Dapat diatur secara dinamis melalui menu **Settings > ESP32 & HUD Stream > OLED Refresh Rate (FPS)**.
  - Nilai tersimpan secara otomatis di memori lokal aplikasi (`SharedPreferences`).

---

## 3. Format Payload Frame Kanvas OLED (Smartphone ke ESP32)

Smartphone merender seluruh elemen (Ikon Google Maps, nama jalan, jarak belokan, judul lagu Spotify, status baterai HP, status baterai ESP32, progress bar, jam) ke kanvas monokrom 128×64 piksel dan mengemasnya ke dalam **1032 Byte Binary Packet**.

### Struktur Paket Binary (Dukungan Raw & PackBits RLE):

| Offset (Byte) | Panjang (Byte) | Tipe Data | Nilai Hex / Contoh | Deskripsi |
|---|---|---|---|---|
| `0 - 1` | 2 | `uint8_t[2]` | `0xAA 0x55` | **Magic Header** (Penanda awal paket frame) |
| `2` | 1 | `uint8_t` | `0x01` / `0x02` | **Frame Type** (`0x01` = Raw SSD1306 Bitmap, `0x02` = PackBits RLE Compressed) |
| `3 - 4` | 2 | `uint16_t` (Big Endian) | `PayloadLen` | **Payload Length** (1024 untuk Raw, atau ~200-450 byte untuk RLE) |
| `5 s/d 5+Len-1` | `PayloadLen` | `uint8_t[]` | Data piksel | **SSD1306 Page Buffer** (Raw atau PackBits RLE Compressed) |
| `5 + Len` | 1 | `uint8_t` | `Checksum` | **1-Byte XOR Checksum** dari seluruh byte payload |
| `5 + Len + 1..2` | 2 | `uint8_t[2]` | `0x55 0xAA` | **Magic Footer** (Penanda akhir paket) |

### Format SSD1306 Page Buffer (1024 Bytes):
- Display dipecah menjadi **8 Page vertikal** (Page 0 s/d Page 7), masing-masing setinggi 8 piksel ($8 \times 8 = 64$ piksel).
- Tiap byte mewakili **1 kolom vertikal 8-bit** pada Page tersebut:
  - Bit 0 ($LSB$): Piksel teratas ($Y = \text{page} \times 8 + 0$)
  - Bit 7 ($MSB$): Piksel terbawah ($Y = \text{page} \times 8 + 7$)
- Format ini **100% kompatibel langsung** dengan memori internal driver SSD1306 dan library seperti `Adafruit_SSD1306` (`display.getBuffer()`) atau `U8g2` (`u8g2.getBufferPtr()`).

---

## 4. Daftar Perintah dari Tombol ESP32 ke Smartphone

Semua perintah tombol atau sensor dari ESP32 dikirim dalam bentuk **string ASCII** berakhiran newline (`\n` atau `\r\n`).

| Perintah ESP32 | Deskripsi Aksi di Smartphone | Respons Balik dari HP |
|---|---|---|
| `CMD:PLAYPAUSE\n` *(atau `CMD:MEDIA_PLAY_PAUSE\n`)* | Menjalankan Play / Pause pada pemutar musik aktif (Spotify, YT Music, dll) | `RES:OK:PLAYPAUSE\n` |
| `CMD:NEXT\n` *(atau `CMD:MEDIA_NEXT\n`)* | Melewati ke lagu berikutnya (Next Track) | `RES:OK:NEXT\n` |
| `CMD:PREV\n` *(atau `CMD:MEDIA_PREV\n`)* | Mengulang atau kembali ke lagu sebelumnya (Prev Track) | `RES:OK:PREV\n` |
| `CMD:VOL_UP\n` | Menaikkan volume media smartphone | `RES:OK:VOL_UP\n` |
| `CMD:VOL_DOWN\n` | Menurunkan volume media smartphone | `RES:OK:VOL_DOWN\n` |
| `CMD:TEMPLATE_NEXT\n` *(atau `CMD:NEXT_TEMPLATE\n`)* | Beralih ke template berikutnya **hanya pada template yang di-set Aktif** pada Switch Siklus Layar | `RES:OK:TEMPLATE:<NamaTemplate>\n` *(contoh: `RES:OK:TEMPLATE:Music Player HUD\n`)* |
| `CMD:TEMPLATE_PREV\n` *(atau `CMD:PREV_TEMPLATE\n`)* | Beralih ke template sebelumnya pada daftar template aktif | `RES:OK:TEMPLATE:<NamaTemplate>\n` |
| `BAT:<0-100>\n` *(contoh: `BAT:85\n`)* | Mengirimkan persentase daya baterai modul ESP32 | `RES:OK:BAT:<nilai>\n` *(contoh: `RES:OK:BAT:85\n`)* |
| `PING\n` | Mengecek apakah smartphone masih terhubung | `PONG\n` |

> **Catatan Fitur Siklus Template (Active / Deactive)**:
> Pada studio aplikasi MView Connect, setiap template memiliki switch **"Siklus"**. Jika sebuah template dinonaktifkan switchnya, maka saat ESP32 mengirim `CMD:TEMPLATE_NEXT` atau `CMD:TEMPLATE_PREV`, aplikasi akan secara cerdas melompati template tersebut dan hanya berputar di template-template yang aktif.

---

## 5. Indikator Baterai Ganda di Layar OLED

Aplikasi kini mendukung 2 jenis indikator baterai yang dapat dipasang bersamaan pada kanvas:

1. **Baterai Smartphone**:
   - Teks: `battery_percent` (Contoh: `85%`)
   - Grafik Ikon: `battery_icon` (Terisi proporsional berdasarkan persentase baterai HP)
2. **Baterai Modul ESP32**:
   - Teks: `esp_battery_percent` (Contoh: `78%`, diperbarui lewat perintah `BAT:<nilai>`)
   - Grafik Ikon: `esp_battery_icon` (Terisi proporsional berdasarkan persentase baterai ESP32)

---

## 6. Contoh Lengkap Firmware ESP32 (Arduino / PlatformIO)

Salin kode di bawah ini ke Arduino IDE atau `main.cpp` PlatformIO:

```cpp
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "BluetoothSerial.h"

// Konfigurasi Layar OLED 128x64 I2C
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1
#define SCREEN_ADDRESS 0x3C
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);

// Konfigurasi Bluetooth Serial
BluetoothSerial SerialBT;
const char* DEVICE_NAME = "MView_HUD";

// Konfigurasi Pin Tombol Fisik (Gunakan internal pullup)
#define BTN_TEMPLATE_NEXT 32  // Tombol Ganti Template (Cycle)
#define BTN_PLAY_PAUSE    33  // Tombol Play / Pause Media
#define BTN_NEXT_TRACK    25  // Tombol Next Song
#define BTN_PREV_TRACK    26  // Tombol Prev Song
#define PIN_BATTERY_ADC   34  // Pin ADC pembaca tegangan baterai (Divider 100k:100k)

// Konstanta Protokol Frame Binary
const uint8_t HEADER_MAGIC_0 = 0xAA;
const uint8_t HEADER_MAGIC_1 = 0x55;
const uint8_t FRAME_TYPE_OLED = 0x01;
const uint8_t FOOTER_MAGIC_0 = 0x55;
const uint8_t FOOTER_MAGIC_1 = 0xAA;
const size_t FRAME_PAYLOAD_SIZE = 1024;
const size_t PACKET_TOTAL_SIZE = 1032;

// Buffer Sementara Paket Masuk
uint8_t packetBuffer[PACKET_TOTAL_SIZE];
size_t rxIndex = 0;

// Timer Debounce Tombol
unsigned long lastButtonPress = 0;
const unsigned long DEBOUNCE_DELAY_MS = 250;

// Timer Laporan Baterai ESP32
unsigned long lastBatteryReport = 0;
const unsigned long BATTERY_REPORT_INTERVAL_MS = 10000; // Tiap 10 detik

int readEspBatteryPercentage() {
  // Pembacaan ADC ESP32 (0 - 4095)
  // Asumsi voltage divider 2x untuk baterai Li-Ion 1S (3.0V s/d 4.2V)
  int rawAdc = analogRead(PIN_BATTERY_ADC);
  float voltage = (rawAdc / 4095.0) * 3.3 * 2.0; 
  int pct = (int)((voltage - 3.2) / (4.2 - 3.2) * 100.0);
  return constrain(pct, 0, 100);
}

void showConnectingSplash() {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(20, 15);
  display.println(F("MView Connect"));
  display.setCursor(14, 35);
  display.println(F("Menunggu Bluetooth"));
  display.setCursor(35, 48);
  display.println(DEVICE_NAME);
  display.display();
}

void setup() {
  Serial.begin(115200);

  // Inisialisasi Tombol dengan Internal Pull-Up
  pinMode(BTN_TEMPLATE_NEXT, INPUT_PULLUP);
  pinMode(BTN_PLAY_PAUSE, INPUT_PULLUP);
  pinMode(BTN_NEXT_TRACK, INPUT_PULLUP);
  pinMode(BTN_PREV_TRACK, INPUT_PULLUP);

  // Inisialisasi Layar OLED
  if (!display.begin(SSD1306_SWITCHCAPVCC, SCREEN_ADDRESS)) {
    Serial.println(F("Gagal menginisialisasi SSD1306 OLED!"));
    for (;;);
  }

  showConnectingSplash();

  // Inisialisasi Bluetooth Serial
  SerialBT.begin(DEVICE_NAME);
  Serial.printf("Bluetooth Serial dimulai dengan nama: %s\n", DEVICE_NAME);
}

void processIncomingPacket() {
  // Validasi Header Magic
  if (packetBuffer[0] != HEADER_MAGIC_0 || packetBuffer[1] != HEADER_MAGIC_1) {
    return;
  }
  // Validasi Tipe Frame
  if (packetBuffer[2] != FRAME_TYPE_OLED) {
    return;
  }
  // Validasi Panjang (1024 Bytes)
  uint16_t length = (packetBuffer[3] << 8) | packetBuffer[4];
  if (length != FRAME_PAYLOAD_SIZE) {
    return;
  }
  // Validasi Footer Magic
  if (packetBuffer[5 + FRAME_PAYLOAD_SIZE + 1] != FOOTER_MAGIC_0 ||
      packetBuffer[5 + FRAME_PAYLOAD_SIZE + 2] != FOOTER_MAGIC_1) {
    return;
  }

  // Validasi 1-Byte XOR Checksum
  uint8_t expectedChecksum = packetBuffer[5 + FRAME_PAYLOAD_SIZE];
  uint8_t calculatedChecksum = 0;
  for (size_t i = 0; i < FRAME_PAYLOAD_SIZE; i++) {
    calculatedChecksum ^= packetBuffer[5 + i];
  }

  if (calculatedChecksum == expectedChecksum) {
    // Checksum Cocok! Salin 1024 byte bitmap langsung ke buffer internal display
    uint8_t* displayBuf = display.getBuffer();
    memcpy(displayBuf, &packetBuffer[5], FRAME_PAYLOAD_SIZE);
    display.display();
  } else {
    Serial.println(F("Peringatan: Checksum paket frame korup!"));
  }
}

void handleButtons() {
  unsigned long now = millis();
  if (now - lastButtonPress < DEBOUNCE_DELAY_MS) return;

  if (digitalRead(BTN_TEMPLATE_NEXT) == LOW) {
    lastButtonPress = now;
    SerialBT.println("CMD:TEMPLATE_NEXT");
    Serial.println("Kirim: CMD:TEMPLATE_NEXT");
  } else if (digitalRead(BTN_PLAY_PAUSE) == LOW) {
    lastButtonPress = now;
    SerialBT.println("CMD:PLAYPAUSE");
    Serial.println("Kirim: CMD:PLAYPAUSE");
  } else if (digitalRead(BTN_NEXT_TRACK) == LOW) {
    lastButtonPress = now;
    SerialBT.println("CMD:NEXT");
    Serial.println("Kirim: CMD:NEXT");
  } else if (digitalRead(BTN_PREV_TRACK) == LOW) {
    lastButtonPress = now;
    SerialBT.println("CMD:PREV");
    Serial.println("Kirim: CMD:PREV");
  }
}

void handleBatteryReport() {
  unsigned long now = millis();
  if (now - lastBatteryReport >= BATTERY_REPORT_INTERVAL_MS) {
    lastBatteryReport = now;
    if (SerialBT.hasClient()) {
      int bat = readEspBatteryPercentage();
      SerialBT.printf("BAT:%d\n", bat);
      Serial.printf("Lapor Baterai ESP32: %d%%\n", bat);
    }
  }
}

void loop() {
  handleButtons();
  handleBatteryReport();

  // Membaca Data Serial dari Smartphone
  while (SerialBT.available()) {
    uint8_t b = SerialBT.read();

    // Mode sinkronisasi header (mencari 0xAA 0x55)
    if (rxIndex == 0) {
      if (b == HEADER_MAGIC_0) {
        packetBuffer[rxIndex++] = b;
      }
    } else if (rxIndex == 1) {
      if (b == HEADER_MAGIC_1) {
        packetBuffer[rxIndex++] = b;
      } else {
        rxIndex = 0; // Bukan header valid, reset
      }
    } else {
      packetBuffer[rxIndex++] = b;
      if (rxIndex >= PACKET_TOTAL_SIZE) {
        processIncomingPacket();
        rxIndex = 0; // Selesai 1 frame, reset untuk frame selanjutnya
      }
    }
  }
}
```
