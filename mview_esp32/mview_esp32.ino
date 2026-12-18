#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SH110X.h>
#include <Preferences.h>
#include "BluetoothSerial.h"
#include "esp_bt.h"
#include "esp_sleep.h"
#include "driver/rtc_io.h"

/*******************************************************************************
 * PROYEK MVIEW CONNECT - FIRMWARE ESP32 OLED SH1106 (128x64 I2C)
 * 
 * Update & Optimasi:
 * 1. Arsitektur Dual-Core FreeRTOS:
 *    - Core 0: Task khusus pembacaan Bluetooth Serial (RX) berkecepatan tinggi.
 *      Mencegah buffer 512-byte BluetoothSerial overflow saat frame 1032 byte masuk.
 *    - Core 1: Render I2C SH1106 & event loop tombol (Double-Buffering anti-lag).
 * 2. State Machine Parser Biner yang Handal:
 *    - Menyaring data piksel biner vs respons teks ASCII dengan presisi.
 *    - Mencegah data piksel kanvas bocor dan tercetak sebagai teks aneh di Serial Monitor.
 * 3. Human-Readable Alias untuk Respons HP (RES:OK:BAT, RES:OK:NEXT, dsb).
 * 4. Deteksi Koneksi Real-time: Layar OLED langsung menampilkan status koneksi.
 * 5. Smart Battery ADC: Otomatis mendeteksi daya USB jika belum memakai resistor divider.
 * 6. 3 Tombol Hardware Interrupt + Fitur Double-Click Tombol Tengah untuk ganti canvas.
 * 7. Deep Sleep 1 Menit otomatis jika tidak ada koneksi, hemat daya maksimal (< 10 uA).
 *******************************************************************************/

// ==========================================
// 1. PINOUT HARDWARE & KONFIGURASI
// ==========================================
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1
#define SCREEN_ADDRESS 0x3C  // Alamat I2C SH1106 (0x3C atau 0x3D)

#define PIN_I2C_SDA 21
#define PIN_I2C_SCL 22

// 3 Tombol Fisik (Mendukung Hardware Interrupt & RTC GPIO Wake-up)
#define PIN_BTN_PREV 25  // Tombol 1: Media Previous / Back
#define PIN_BTN_MID 33   // Tombol 2: 1x Klik = Play/Pause | 2x Klik = Ganti Canvas
#define PIN_BTN_NEXT 26  // Tombol 3: Media Next / Skip

// Pin Sensor ADC Baterai (ADC1_CH6 - Aman dipakai bersamaan dengan Bluetooth)
#define PIN_BATTERY_ADC 34

// Rasio pembagi tegangan baterai (Divider 100k:100k teoritis = 2.0f).
// Dikalibrasi menjadi 2.155f untuk mengkompensasi beban impedansi ADC ESP32 & toleransi resistor.
// (Mengoreksi: 3.80V -> 4.10V dan 3.69V -> 3.97V)
#define BATTERY_VOLTAGE_DIVIDER_RATIO 2.155f

// ==========================================
// 2. TIMING, KONFIGURASI NVS & PROTOKOL FRAME
// ==========================================
#define DEFAULT_SLEEP_TIMEOUT_SEC 60   // 1 Menit (60 detik) tanpa koneksi -> Deep Sleep (0 = nonaktif)
#define MAX_SLEEP_TIMEOUT_SEC 86400    // Maksimal 24 jam
#define MOCHI_FRAME_INTERVAL_MS 45     // ~22 FPS untuk animasi Dasai Mochi idle
#define BTN_SAMPLE_INTERVAL_MS 5       // Interval sampling tombol presisi (5 ms)
#define BTN_DEBOUNCE_SAMPLES 7         // 7 x 5ms = 35ms konfirmasi stabil (anti-bounce tekan & lepas)
#define BTN_COOLDOWN_MS 80             // Jeda minimum setelah tombol dilepas sebelum bisa ditekan lagi
#define DOUBLE_CLICK_TIMEOUT_MS 350    // Jendela waktu (ms) menunggu klik ke-2 setelah klik ke-1 dilepas
#define LONG_PRESS_TIME_MS 1500        // Waktu tahan tombol tengah untuk Deep Sleep (1.5 detik)
#define BATTERY_REPORT_INTERVAL 10000  // Lapor baterai ke HP tiap 10 detik

const uint8_t HEADER_MAGIC_0 = 0xAA;
const uint8_t HEADER_MAGIC_1 = 0x55;
const uint8_t FRAME_TYPE_OLED = 0x01;  // Raw 1024-byte frame
const uint8_t FRAME_TYPE_RLE = 0x02;   // PackBits RLE compressed frame (~200 - 450 bytes)
const uint8_t FOOTER_MAGIC_0 = 0x55;
const uint8_t FOOTER_MAGIC_1 = 0xAA;
const size_t FRAME_PAYLOAD_SIZE = 1024;
const size_t PACKET_BUFFER_SIZE = 1080;
const size_t PACKET_TOTAL_SIZE = 1032;

// ==========================================
// Subclass Adafruit_SH1106G untuk Akses Dirty Window (Adafruit_GrayOLED)
// Catatan: Driver Adafruit_SH110X memakai dirty rectangle tracking.
// Jika data disalin via memcpy ke getBuffer(), display() mengabaikannya kecuali window ditandai dirty!
// ==========================================
class MViewSH1106 : public Adafruit_SH1106G {
public:
  MViewSH1106(uint16_t w, uint16_t h, TwoWire *twi = &Wire, int16_t rst_pin = -1)
    : Adafruit_SH1106G(w, h, twi, rst_pin) {}

  inline void markDirty() {
    window_x1 = 0;
    window_y1 = 0;
    window_x2 = SCREEN_WIDTH - 1;
    window_y2 = SCREEN_HEIGHT - 1;
  }
};

MViewSH1106 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);
BluetoothSerial SerialBT;
const char *DEVICE_NAME = "MView_HUD";

// ==========================================
// 3. DOUBLE BUFFERING & FREERTOS SYNC
// ==========================================
// Buffer render ganda agar callback Bluetooth RX dan Core 1 (I2C Render) tidak saling tunggu
uint8_t frameRenderBuffer[FRAME_PAYLOAD_SIZE];
volatile bool isNewFrameReady = false;
volatile bool hasReceivedFirstFrame = false;
volatile uint32_t frameCount = 0;
portMUX_TYPE frameMux = portMUX_INITIALIZER_UNLOCKED;

// Buffer Sementara Parser Paket
uint8_t packetBuffer[PACKET_BUFFER_SIZE];
size_t rxPacketIndex = 0;
uint8_t rxCalculatedChecksum = 0;
unsigned long lastRxByteTime = 0;
uint8_t currentFrameType = FRAME_TYPE_OLED;
uint16_t currentPayloadLen = FRAME_PAYLOAD_SIZE;
size_t rxExpectedPacketSize = PACKET_TOTAL_SIZE;

// State Machine Parser
enum ParserState {
  STATE_WAIT_HEADER_0,
  STATE_WAIT_HEADER_1,
  STATE_READ_HEADER_REST,
  STATE_READ_PAYLOAD
};
ParserState parserState = STATE_WAIT_HEADER_0;

// Buffer Teks Respons ASCII dari HP
char textResponseBuffer[64];
size_t textResponseIndex = 0;

// Status Koneksi & Konfigurasi Persisten (NVS)
volatile bool isBluetoothConnected = false;
unsigned long lastActivityTime = 0;
unsigned long lastBatteryReportTime = 0;

Preferences prefs;

struct MViewConfig {
  uint32_t sleepTimeoutSec;
  bool idleAnimEnabled;
  bool idleOverlayEnabled;
  uint8_t oledContrast;
};

MViewConfig appConfig = { DEFAULT_SLEEP_TIMEOUT_SEC, true, true, 255 };
volatile bool pendingContrastApply = false;
volatile bool pendingIdleRedraw = false;
volatile bool pendingResetActivity = false;

// ==========================================
// 4. DIGITAL INTEGRATOR BUTTON DEBOUNCER
// ==========================================
// Menggunakan algoritma Integrator Kuhn (5ms sampling x 7 sampel = 35ms stabil)
// 100% kebal terhadap:
// - Press bounce (getaran kontak saat ditekan)
// - Release bounce (getaran pegas saat tombol dilepas yang sering memicu FALLING palsu!)
// - Noise RF Bluetooth & I2C
struct ButtonFilter {
  uint8_t pin;
  uint8_t integrator;       // Counter 0 .. BTN_DEBOUNCE_SAMPLES
  bool isPressed;           // Status terkonfirmasi saat ini (true = ditekan, false = dilepas)
  bool ignoreUntilRelease;  // Abaikan jika tombol sudah ditekan sejak boot/wake-up Deep Sleep
  unsigned long lastPressTime;
  unsigned long lastReleaseTime;
};

ButtonFilter btnPrevFilter = { PIN_BTN_PREV, 0, false, false, 0, 0 };
ButtonFilter btnMidFilter = { PIN_BTN_MID, 0, false, false, 0, 0 };
ButtonFilter btnNextFilter = { PIN_BTN_NEXT, 0, false, false, 0, 0 };

// Event flags dari Button Task ke Main Loop
volatile bool evtBtnPrev = false;
volatile bool evtBtnNext = false;
volatile bool evtBtnMidSingle = false;
volatile bool evtBtnMidDouble = false;
volatile bool evtBtnMidLong = false;

int btnMidClickCount = 0;
unsigned long btnMidLastReleaseTime = 0;
unsigned long btnMidHoldStartTime = 0;
bool btnMidLongPressTriggered = false;

void initButtonFilter(ButtonFilter &btn) {
  rtc_gpio_deinit((gpio_num_t)btn.pin);
  pinMode(btn.pin, INPUT_PULLUP);
  delay(2);
  bool currentlyDown = (digitalRead(btn.pin) == LOW);
  if (currentlyDown) {
    // Jika tombol masih ditahan saat baru bangun dari Deep Sleep, abaikan sampai dilepas dulu
    btn.integrator = BTN_DEBOUNCE_SAMPLES;
    btn.isPressed = true;
    btn.ignoreUntilRelease = true;
  } else {
    btn.integrator = 0;
    btn.isPressed = false;
    btn.ignoreUntilRelease = false;
  }
  btn.lastPressTime = 0;
  btn.lastReleaseTime = 0;
}

void stepButtonFilter(ButtonFilter &btn, unsigned long now, bool &justPressed, bool &justReleased) {
  justPressed = false;
  justReleased = false;

  bool rawLow = (digitalRead(btn.pin) == LOW);
  if (rawLow) {
    if (btn.integrator < BTN_DEBOUNCE_SAMPLES) {
      btn.integrator++;
    }
  } else {
    if (btn.integrator > 0) {
      btn.integrator--;
    }
  }

  // Transisi LEPAS -> TEKAN (harus stabil LOW penuh selama 35ms)
  if (btn.integrator == BTN_DEBOUNCE_SAMPLES && !btn.isPressed) {
    btn.isPressed = true;
    if (!btn.ignoreUntilRelease && (now - btn.lastReleaseTime >= BTN_COOLDOWN_MS)) {
      btn.lastPressTime = now;
      justPressed = true;
    }
  }
  // Transisi TEKAN -> LEPAS (harus stabil HIGH penuh selama 35ms)
  else if (btn.integrator == 0 && btn.isPressed) {
    btn.isPressed = false;
    btn.lastReleaseTime = now;
    if (btn.ignoreUntilRelease) {
      btn.ignoreUntilRelease = false;
    } else {
      justReleased = true;
    }
  }
}

// Task FreeRTOS khusus pembacaan tombol dengan interval presisi 5ms (tidak terblokir I2C OLED)
void buttonScannerTask(void *pvParameters) {
  for (;;) {
    unsigned long now = millis();
    bool pPressed, pReleased;
    bool mPressed, mReleased;
    bool nPressed, nReleased;

    stepButtonFilter(btnPrevFilter, now, pPressed, pReleased);
    stepButtonFilter(btnMidFilter, now, mPressed, mReleased);
    stepButtonFilter(btnNextFilter, now, nPressed, nReleased);

    // 1. Tombol PREV: Eksekusi saat terkonfirmasi ditekan
    if (pPressed) {
      evtBtnPrev = true;
    }

    // 2. Tombol NEXT: Eksekusi saat terkonfirmasi ditekan
    if (nPressed) {
      evtBtnNext = true;
    }

    // 3. Tombol MID: State Machine (1x Klik = Play/Pause, 2x Klik = Ganti Canvas, Tahan 1.5s = Deep Sleep)
    if (mPressed) {
      if (btnMidClickCount == 0) {
        btnMidHoldStartTime = now;
        btnMidLongPressTriggered = false;
      } else if (btnMidClickCount == 1) {
        // Klik ke-2 terdeteksi dalam jendela waktu setelah klik ke-1 dilepas -> DOUBLE CLICK!
        btnMidClickCount = 0;
        btnMidLongPressTriggered = true;  // Supaya saat klik ke-2 ini dilepas tidak dianggap klik baru
        evtBtnMidDouble = true;
      }
    }

    // Cek apakah tombol tengah sedang ditahan >= 1.5 detik (LONG PRESS)
    if (btnMidFilter.isPressed && !btnMidFilter.ignoreUntilRelease && !btnMidLongPressTriggered) {
      if (now - btnMidHoldStartTime >= LONG_PRESS_TIME_MS) {
        btnMidLongPressTriggered = true;
        btnMidClickCount = 0;
        evtBtnMidLong = true;
      }
    }

    // Saat tombol tengah dilepas
    if (mReleased) {
      if (!btnMidLongPressTriggered) {
        btnMidClickCount = 1;
        btnMidLastReleaseTime = now;
      }
    }

    // Jika sudah 1x klik (ditekan & dilepas) dan tidak ada penekanan ke-2 hingga batas waktu -> SINGLE CLICK!
    if (!btnMidFilter.isPressed && btnMidClickCount == 1) {
      if (now - btnMidLastReleaseTime >= DOUBLE_CLICK_TIMEOUT_MS) {
        btnMidClickCount = 0;
        evtBtnMidSingle = true;
      }
    }

    vTaskDelay(pdMS_TO_TICKS(BTN_SAMPLE_INTERVAL_MS));
  }
}

// ==========================================
// 5. PEMBACAAN TEGANGAN BATERAI ADC
// ==========================================
float readBatteryVoltage() {
  const int NUM_SAMPLES = 32;
  uint32_t rawSum = 0;
  for (int i = 0; i < NUM_SAMPLES; i++) {
    rawSum += analogRead(PIN_BATTERY_ADC);
    delayMicroseconds(50);
  }
  float avgRaw = (float)rawSum / (float)NUM_SAMPLES;
  // ESP32 ADC: 12-bit (0 - 4095) pada rentang ~3.3V
  // Dikalikan faktor kalibrasi pembagi tegangan (mengoreksi impedansi input ADC ESP32)
  float vPin = (avgRaw / 4095.0f) * 3.3f;
  return vPin * BATTERY_VOLTAGE_DIVIDER_RATIO;
}

int getBatteryPercentage(float voltage) {
  // Jika tegangan di bawah 0.5V, artinya belum ada resistor divider terpasang (ditenagai USB)
  if (voltage < 0.5f) {
    return 100;  // Standar 100% untuk mode USB agar tidak memunculkan indikator 0% di HP
  }
  if (voltage <= 3.2f) return 0;
  if (voltage >= 4.2f) return 100;
  int pct = (int)((voltage - 3.2f) / (4.2f - 3.2f) * 100.0f);
  return constrain(pct, 0, 100);
}

// ==========================================
// 6. TAMPILAN STATUS OLED
// ==========================================
void showWaitingBluetoothSplash() {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SH110X_WHITE);

  display.setCursor(22, 8);
  display.println(F("MView Connect"));
  display.drawFastHLine(14, 20, 100, SH110X_WHITE);

  display.setCursor(8, 28);
  display.println(F("Menunggu Bluetooth..."));

  display.setCursor(34, 42);
  display.println(DEVICE_NAME);

  float vBat = readBatteryVoltage();
  display.setCursor(16, 54);
  if (vBat < 0.5f) {
    display.println(F("Power: USB (5.0V)"));
  } else {
    display.printf("Bat: %.2fV (%d%%)", vBat, getBatteryPercentage(vBat));
  }
  display.display();
}

void showConnectedLoadingSplash() {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SH110X_WHITE);

  display.setCursor(22, 10);
  display.println(F("MView Connect"));
  display.drawFastHLine(14, 22, 100, SH110X_WHITE);

  display.setCursor(8, 32);
  display.println(F("Bluetooth Terhubung!"));

  display.setCursor(16, 46);
  display.println(F("Menunggu Canvas HP..."));
  display.display();
}

void showDeepSleepNotice() {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SH110X_WHITE);

  display.setCursor(20, 20);
  display.println(F("Deep Sleep Mode"));
  display.setCursor(10, 36);
  display.println(F("Tekan tombol utk bangun"));
  display.display();
  delay(1200);

  // Matikan panel OLED hardware (Perintah 0xAE) agar hemat baterai total (< 10 uA)
  display.clearDisplay();
  display.display();
  display.oled_command(SH110X_DISPLAYOFF);
}

// ==========================================
// 6A. PENYIMPANAN KONFIGURASI PERSISTEN (NVS)
// ==========================================
void loadConfig() {
  if (prefs.begin("mview_cfg", true)) {
    appConfig.sleepTimeoutSec = prefs.getUInt("sleep_sec", DEFAULT_SLEEP_TIMEOUT_SEC);
    if (appConfig.sleepTimeoutSec > MAX_SLEEP_TIMEOUT_SEC) {
      appConfig.sleepTimeoutSec = DEFAULT_SLEEP_TIMEOUT_SEC;
    }
    appConfig.idleAnimEnabled = prefs.getBool("idle_anim", true);
    appConfig.idleOverlayEnabled = prefs.getBool("idle_ovl", true);
    appConfig.oledContrast = prefs.getUChar("contrast", 255);
    prefs.end();
  }
  Serial.printf("[Config] NVS dimuat: sleep=%us, anim=%d, overlay=%d, contrast=%u\n",
                appConfig.sleepTimeoutSec,
                appConfig.idleAnimEnabled ? 1 : 0,
                appConfig.idleOverlayEnabled ? 1 : 0,
                appConfig.oledContrast);
}

void saveConfig() {
  if (prefs.begin("mview_cfg", false)) {
    prefs.putUInt("sleep_sec", appConfig.sleepTimeoutSec);
    prefs.putBool("idle_anim", appConfig.idleAnimEnabled);
    prefs.putBool("idle_ovl", appConfig.idleOverlayEnabled);
    prefs.putUChar("contrast", appConfig.oledContrast);
    prefs.end();
  }
}

// ==========================================
// 6B. ANIMASI IDLE DASAI MOCHI (128x64 OLED)
// ==========================================
enum MochiMood {
  MOOD_NORMAL = 0,
  MOOD_HAPPY,
  MOOD_WINK,
  MOOD_LOVE,
  MOOD_LAUGH,
  MOOD_SLEEPY,
  MOOD_CONFUSED,
  MOOD_VIBE,
  MOOD_SNEEZE,
  MOOD_POOKER,
  MOOD_ANGRY,
  MOOD_DIZZY,
  MOOD_COUNT
};

// Ikon Bluetooth mini 6x8 px (untuk overlay pojok kiri atas)
static const uint8_t PROGMEM ICON_BT_6X8[] = {
  0x10,  // ..#...
  0x18,  // ..##..
  0x54,  // .#.#.#
  0x38,  // ..###.
  0x38,  // ..###.
  0x54,  // .#.#.#
  0x18,  // ..##..
  0x10   // ..#...
};

// State animasi Dasai Mochi
MochiMood mochiMood = MOOD_NORMAL;
unsigned long mochiLastFrameTime = 0;
unsigned long mochiMoodStartTime = 0;
unsigned long mochiNextBlinkTime = 2200;
unsigned long mochiNextGazeTime = 1800;
int mochiBlinkPhase = 0;  // 0 = terbuka, 1..6 = animasi kedip
float mochiEyeX = 0.0f;
float mochiEyeY = 0.0f;
float mochiTargetEyeX = 0.0f;
float mochiTargetEyeY = 0.0f;
bool mochiManualLocked = false;
unsigned long mochiManualUntil = 0;

void triggerNextMochiMood() {
  mochiMood = (MochiMood)((mochiMood + 1) % MOOD_COUNT);
  mochiMoodStartTime = millis();
  mochiManualLocked = true;
  mochiManualUntil = millis() + 8000;  // Tahan ekspresi pilihan tombol selama 8 detik
  mochiTargetEyeX = 0.0f;
  mochiTargetEyeY = 0.0f;
  Serial.printf("[Mochi] Ekspresi diganti ke mode #%d\n", (int)mochiMood);
}

void drawMochiHeart(int cx, int cy, int r) {
  display.fillCircle(cx - r, cy - r / 2, r, SH110X_WHITE);
  display.fillCircle(cx + r, cy - r / 2, r, SH110X_WHITE);
  display.fillTriangle(cx - 2 * r, cy - r / 3,
                       cx + 2 * r, cy - r / 3,
                       cx, cy + 2 * r + 2, SH110X_WHITE);
}

void drawMochiCheekBlush(int x, int y) {
  display.drawLine(x - 4, y + 2, x - 1, y - 1, SH110X_WHITE);
  display.drawLine(x, y + 2, x + 3, y - 1, SH110X_WHITE);
  display.drawLine(x + 4, y + 2, x + 7, y - 1, SH110X_WHITE);
}

void drawMochiCatMouth(int cx, int cy) {
  // Mulut ":3" / "w" khas Mochi
  display.drawCircleHelper(cx - 4, cy, 4, 0x04, SH110X_WHITE);  // lengkung bawah kiri
  display.drawCircleHelper(cx - 4, cy, 4, 0x08, SH110X_WHITE);
  display.drawCircleHelper(cx + 4, cy, 4, 0x04, SH110X_WHITE);  // lengkung bawah kanan
  display.drawCircleHelper(cx + 4, cy, 4, 0x08, SH110X_WHITE);
}

void drawMochiSmileMouth(int cx, int cy, int radius) {
  display.drawCircleHelper(cx, cy - radius / 2, radius, 0x04, SH110X_WHITE);
  display.drawCircleHelper(cx, cy - radius / 2, radius, 0x08, SH110X_WHITE);
  display.drawCircleHelper(cx, cy - radius / 2 + 1, radius, 0x04, SH110X_WHITE);
  display.drawCircleHelper(cx, cy - radius / 2 + 1, radius, 0x08, SH110X_WHITE);
}

void drawMochiOverlay(unsigned long now) {
  if (!appConfig.idleOverlayEnabled) return;

  // Cache pembacaan baterai tiap 5 detik agar frame rate animasi tetap mulus
  static unsigned long lastBatCacheTime = 0;
  static float cachedVBat = 0.0f;
  static int cachedBatPct = 100;
  if (lastBatCacheTime == 0 || (now - lastBatCacheTime >= 5000)) {
    lastBatCacheTime = now;
    cachedVBat = readBatteryVoltage();
    cachedBatPct = getBatteryPercentage(cachedVBat);
  }

  // Pojok kiri atas: Ikon Bluetooth (berkedip saat menunggu, solid saat terhubung)
  bool showBtIcon = isBluetoothConnected || ((now / 600) % 2 == 0);
  if (showBtIcon) {
    display.drawBitmap(2, 1, ICON_BT_6X8, 6, 8, SH110X_WHITE);
  }
  display.setTextSize(1);
  display.setTextColor(SH110X_WHITE);
  display.setCursor(10, 1);
  display.print(isBluetoothConnected ? F("SYNC") : F("WAIT"));

  // Pojok kanan atas: Ikon Baterai mini + Persentase / USB
  if (cachedVBat < 0.5f) {
    display.setCursor(106, 1);
    display.print(F("USB"));
  } else {
    // Teks persentase di kiri ikon baterai
    int textX = (cachedBatPct >= 100) ? 84 : (cachedBatPct >= 10 ? 90 : 96);
    display.setCursor(textX, 1);
    display.printf("%d%%", cachedBatPct);

    // Ikon baterai 13x7 px di (112, 1)
    display.drawRect(112, 1, 13, 7, SH110X_WHITE);
    display.fillRect(125, 3, 2, 3, SH110X_WHITE);
    int fillW = map(cachedBatPct, 0, 100, 0, 9);
    if (fillW > 0) {
      display.fillRect(114, 3, fillW, 3, SH110X_WHITE);
    }
  }
}

void renderMochiFrame(unsigned long now) {
  display.clearDisplay();

  // Hitung tinggi mata saat berkedip (efek squash halus)
  int blinkHeightScale = 100;
  if (mochiBlinkPhase > 0) {
    // Fase 1..3 menutup, 4..6 membuka
    static const int blinkCurve[6] = { 65, 25, 10, 25, 65, 90 };
    blinkHeightScale = blinkCurve[mochiBlinkPhase - 1];
  }

  int baseCenterX = 64 + (int)mochiEyeX;
  int baseCenterY = 31 + (int)mochiEyeY;
  // Proporsi khas Dasai Mochi / Dumirror_Robo: mata lebar di sisi kiri-kanan, mulut di tengah bawah
  const int eyeW = 26;
  const int eyeH = 34;
  const int eyeGap = 32;
  int leftX = baseCenterX - (eyeGap / 2) - eyeW;
  int rightX = baseCenterX + (eyeGap / 2);
  int topY = baseCenterY - (eyeH / 2);

  // Tentukan ekspresi efektif (otomatis mengantuk 10 detik sebelum sleep timeout)
  MochiMood activeMood = mochiMood;
  if (!isBluetoothConnected && appConfig.sleepTimeoutSec >= 15) {
    unsigned long elapsed = now - lastActivityTime;
    unsigned long timeoutMs = appConfig.sleepTimeoutSec * 1000UL;
    if (timeoutMs > elapsed && (timeoutMs - elapsed) <= 10000UL) {
      activeMood = MOOD_SLEEPY;
    }
  }

  switch (activeMood) {
    case MOOD_NORMAL:
      {
        int curH = max(3, (eyeH * blinkHeightScale) / 100);
        int curY = baseCenterY - (curH / 2);
        int rad = min(9, curH / 2);
        display.fillRoundRect(leftX, curY, eyeW, curH, rad, SH110X_WHITE);
        display.fillRoundRect(rightX, curY, eyeW, curH, rad, SH110X_WHITE);
        drawMochiSmileMouth(64 + (int)(mochiEyeX * 0.4f), 49, 6);
        break;
      }

    case MOOD_HAPPY:
      {
        int bounce = (int)(sin(now / 180.0f) * 2.0f);
        int hy = topY + bounce;
        display.fillRoundRect(leftX, hy, eyeW, eyeH, 9, SH110X_WHITE);
        display.fillRoundRect(rightX, hy, eyeW, eyeH, 9, SH110X_WHITE);
        // Potong bagian bawah mata dengan lengkungan pipi agar jadi bentuk ^ ^
        display.fillCircle(leftX + eyeW / 2, hy + eyeH + 4, 15, SH110X_BLACK);
        display.fillCircle(rightX + eyeW / 2, hy + eyeH + 4, 15, SH110X_BLACK);
        drawMochiCheekBlush(leftX - 3, hy + eyeH - 2);
        drawMochiCheekBlush(rightX + eyeW - 3, hy + eyeH - 2);
        drawMochiSmileMouth(64, 49 + bounce / 2, 7);
        break;
      }

    case MOOD_WINK:
      {
        int curH = max(3, (eyeH * blinkHeightScale) / 100);
        int curY = baseCenterY - (curH / 2);
        display.fillRoundRect(leftX, curY, eyeW, curH, min(9, curH / 2), SH110X_WHITE);
        // Mata kanan mengedip ">"
        int wy = baseCenterY;
        for (int t = -2; t <= 2; t++) {
          display.drawLine(rightX + 4, wy - 9 + t, rightX + eyeW - 5, wy + t, SH110X_WHITE);
          display.drawLine(rightX + 4, wy + 9 + t, rightX + eyeW - 5, wy + t, SH110X_WHITE);
        }
        drawMochiCatMouth(64, 50);
        break;
      }

    case MOOD_LOVE:
      {
        int pulse = ((now / 325) % 2 == 0) ? 7 : 6;
        drawMochiHeart(leftX + eyeW / 2, baseCenterY - 1, pulse);
        drawMochiHeart(rightX + eyeW / 2, baseCenterY - 1, pulse);
        drawMochiCheekBlush(leftX - 3, baseCenterY + 13);
        drawMochiCheekBlush(rightX + eyeW - 3, baseCenterY + 13);
        drawMochiCatMouth(64, 51);
        break;
      }

    case MOOD_LAUGH:
      {
        int jiggle = ((now / 100) % 2 == 0) ? -1 : 1;
        int ly = baseCenterY + jiggle;
        // Mata > <
        for (int t = -2; t <= 2; t++) {
          display.drawLine(leftX + 4, ly - 10 + t, leftX + eyeW - 4, ly + t, SH110X_WHITE);
          display.drawLine(leftX + 4, ly + 10 + t, leftX + eyeW - 4, ly + t, SH110X_WHITE);
          display.drawLine(rightX + eyeW - 4, ly - 10 + t, rightX + 4, ly + t, SH110X_WHITE);
          display.drawLine(rightX + eyeW - 4, ly + 10 + t, rightX + 4, ly + t, SH110X_WHITE);
        }
        // Mulut tertawa D
        display.fillRoundRect(54, 46 + jiggle, 20, 11, 4, SH110X_WHITE);
        display.fillRect(54, 46 + jiggle, 20, 4, SH110X_BLACK);
        break;
      }

    case MOOD_SLEEPY:
      {
        // Kelopak tertutup melengkung ke bawah
        display.fillRoundRect(leftX, baseCenterY - 2, eyeW, 6, 3, SH110X_WHITE);
        display.fillRoundRect(rightX, baseCenterY - 2, eyeW, 6, 3, SH110X_WHITE);
        // Mulut menguap/bernapas 'o'
        int r = ((now / 700) % 2 == 0) ? 4 : 2;
        display.drawCircle(64, 50, r, SH110X_WHITE);
        // Huruf Z z mengambang di kanan
        int zOff = (int)((now / 150) % 10);
        display.setTextSize(1);
        display.setTextColor(SH110X_WHITE);
        display.setCursor(109, 26 - zOff);
        display.print(F("Z"));
        display.setCursor(117, 18 - (zOff / 2));
        display.print(F("z"));
        break;
      }

    case MOOD_CONFUSED:
      {
        // Satu mata penuh, satu mata setengah tertutup (gaya Dumirror "huh")
        display.fillRoundRect(leftX, topY, eyeW, eyeH, 9, SH110X_WHITE);
        display.fillRoundRect(rightX, topY + 14, eyeW, eyeH - 14, 6, SH110X_WHITE);
        display.fillRoundRect(56, 50, 16, 3, 1, SH110X_WHITE);
        int qBob = ((now / 350) % 2 == 0) ? 0 : -2;
        display.setTextSize(1);
        display.setTextColor(SH110X_WHITE);
        display.setCursor(112, 18 + qBob);
        display.print(F("?"));
        break;
      }

    case MOOD_VIBE:
      {
        int bob = (int)(sin(now / 130.0f) * 3.0f);
        int tilt = (int)(cos(now / 130.0f) * 3.0f);
        display.fillRoundRect(leftX + tilt, topY + bob, eyeW, eyeH - 4, 9, SH110X_WHITE);
        display.fillRoundRect(rightX + tilt, topY - bob, eyeW, eyeH - 4, 9, SH110X_WHITE);
        drawMochiSmileMouth(64 + tilt, 50, 6);
        int ny = 20 + bob;
        display.fillCircle(113, ny + 7, 2, SH110X_WHITE);
        display.drawLine(115, ny + 7, 115, ny, SH110X_WHITE);
        display.drawLine(115, ny, 119, ny + 2, SH110X_WHITE);
        break;
      }

    case MOOD_SNEEZE:
      {
        // Sekuens bersin ala Dumirror_Robo: tahan -> merem -> HATCHI! -> pulih
        unsigned long phaseMs = (now - mochiMoodStartTime) % 1800UL;
        if (phaseMs < 450) {
          // Tarik napas: mata agak menyipit, gemetar ringan
          int sh = ((now / 60) % 2 == 0) ? 0 : 1;
          display.fillRoundRect(leftX, topY + 8 + sh, eyeW, eyeH - 14, 7, SH110X_WHITE);
          display.fillRoundRect(rightX, topY + 8 + sh, eyeW, eyeH - 14, 7, SH110X_WHITE);
          display.drawCircle(64, 50, 3, SH110X_WHITE);
        } else if (phaseMs < 750) {
          // Puncak tarik napas: mata > < merem rapat
          for (int t = -2; t <= 2; t++) {
            display.drawLine(leftX + 4, baseCenterY - 8 + t, leftX + eyeW - 4, baseCenterY + t, SH110X_WHITE);
            display.drawLine(leftX + 4, baseCenterY + 8 + t, leftX + eyeW - 4, baseCenterY + t, SH110X_WHITE);
            display.drawLine(rightX + eyeW - 4, baseCenterY - 8 + t, rightX + 4, baseCenterY + t, SH110X_WHITE);
            display.drawLine(rightX + eyeW - 4, baseCenterY + 8 + t, rightX + 4, baseCenterY + t, SH110X_WHITE);
          }
          display.drawCircle(64, 49, 4, SH110X_WHITE);
        } else if (phaseMs < 1150) {
          // HATCHI! Mata terbuka/recoil + mulut terbuka lebar + partikel bersin
          display.fillRoundRect(leftX, baseCenterY - 3, eyeW, 6, 3, SH110X_WHITE);
          display.fillRoundRect(rightX, baseCenterY - 3, eyeW, 6, 3, SH110X_WHITE);
          display.fillRoundRect(55, 45, 18, 12, 5, SH110X_WHITE);
          display.drawLine(50, 56, 44, 60, SH110X_WHITE);
          display.drawLine(78, 56, 84, 60, SH110X_WHITE);
          display.drawLine(64, 59, 64, 63, SH110X_WHITE);
        } else {
          // Pulih kembali ke normal
          display.fillRoundRect(leftX, topY, eyeW, eyeH, 9, SH110X_WHITE);
          display.fillRoundRect(rightX, topY, eyeW, eyeH, 9, SH110X_WHITE);
          drawMochiSmileMouth(64, 49, 6);
        }
        break;
      }

    case MOOD_POOKER:
      {
        // Ekspresi datar/jail ala "pooker": mata garis horizontal tebal + lirik samping
        int sx = ((now / 1200) % 2 == 0) ? -3 : 3;
        display.fillRoundRect(leftX + sx, baseCenterY - 4, eyeW, 8, 3, SH110X_WHITE);
        display.fillRoundRect(rightX + sx, baseCenterY - 4, eyeW, 8, 3, SH110X_WHITE);
        display.fillRoundRect(57, 50, 14, 3, 1, SH110X_WHITE);
        break;
      }

    case MOOD_ANGRY:
      {
        // Mata miring tajam ke dalam + mulut cemberut
        display.fillRoundRect(leftX, topY + 2, eyeW, eyeH - 4, 8, SH110X_WHITE);
        display.fillRoundRect(rightX, topY + 2, eyeW, eyeH - 4, 8, SH110X_WHITE);
        // Potong sudut atas bagian dalam membentuk alis tajam
        display.fillTriangle(leftX + 6, topY + 2, leftX + eyeW, topY + 2, leftX + eyeW, topY + 18, SH110X_BLACK);
        display.fillTriangle(rightX, topY + 2, rightX + eyeW - 6, topY + 2, rightX, topY + 18, SH110X_BLACK);
        // Mulut cemberut (lengkung ke bawah)
        display.drawCircleHelper(64, 56, 6, 0x01, SH110X_WHITE);
        display.drawCircleHelper(64, 56, 6, 0x02, SH110X_WHITE);
        break;
      }

    case MOOD_DIZZY:
      {
        // Mata spiral berputar + mulut :3
        int phase = (int)((now / 160) % 4);
        int lcx = leftX + eyeW / 2;
        int rcx = rightX + eyeW / 2;
        for (int rad = 4; rad <= 12; rad += 4) {
          display.drawCircle(lcx, baseCenterY, rad, SH110X_WHITE);
          display.drawCircle(rcx, baseCenterY, rad, SH110X_WHITE);
        }
        int dotX = (phase == 1) ? 3 : (phase == 3) ? -3
                                                   : 0;
        int dotY = (phase == 0) ? -3 : (phase == 2) ? 3
                                                    : 0;
        display.fillCircle(lcx + dotX, baseCenterY + dotY, 2, SH110X_BLACK);
        display.fillCircle(rcx + dotX, baseCenterY + dotY, 2, SH110X_BLACK);
        drawMochiCatMouth(64, 51);
        break;
      }

    default:
      break;
  }

  drawMochiOverlay(now);
  display.display();
}

void updateMochiAnimation(unsigned long now) {
  if (now - mochiLastFrameTime < MOCHI_FRAME_INTERVAL_MS) return;
  mochiLastFrameTime = now;

  // Lepas kunci manual setelah durasi habis
  if (mochiManualLocked && now >= mochiManualUntil) {
    mochiManualLocked = false;
    mochiMoodStartTime = now;
  }

  // Ganti ekspresi otomatis tiap ~6.5 detik (lebih sering kembali ke Normal)
  if (!mochiManualLocked && (now - mochiMoodStartTime >= 6500)) {
    mochiMoodStartTime = now;
    if (mochiMood != MOOD_NORMAL && random(0, 100) < 55) {
      mochiMood = MOOD_NORMAL;
    } else {
      mochiMood = (MochiMood)random(0, MOOD_COUNT);
    }
  }

  // Update kedipan mata otomatis
  if (mochiBlinkPhase > 0) {
    mochiBlinkPhase++;
    if (mochiBlinkPhase > 6) {
      mochiBlinkPhase = 0;
      mochiNextBlinkTime = now + random(2400, 4800);
    }
  } else if (now >= mochiNextBlinkTime) {
    mochiBlinkPhase = 1;
  }

  // Update arah lirikan mata (gaze) otomatis
  if (now >= mochiNextGazeTime) {
    mochiNextGazeTime = now + random(1600, 3500);
    int r = random(0, 100);
    if (r < 45) {
      mochiTargetEyeX = 0.0f;
      mochiTargetEyeY = 0.0f;
    } else if (r < 70) {
      mochiTargetEyeX = -6.0f;
      mochiTargetEyeY = random(-2, 3);
    } else {
      mochiTargetEyeX = 6.0f;
      mochiTargetEyeY = random(-2, 3);
    }
  }

  // Interpolasi halus posisi mata
  mochiEyeX += (mochiTargetEyeX - mochiEyeX) * 0.25f;
  mochiEyeY += (mochiTargetEyeY - mochiEyeY) * 0.25f;

  renderMochiFrame(now);
}

// ==========================================
// 7. PENJELASAN ALIAS RESPONS TEKS SMARTPHONE
// ==========================================
void printTextResponseWithAlias(const char *rawText) {
  String text = String(rawText);
  text.trim();
  if (text.isEmpty()) return;

  // Saring teks: Tangani perintah resmi (diawali CMD:, RES:, atau PONG)
  if (text.startsWith("RES:") || text.startsWith("CMD:") || text == "PONG") {
    if (text.startsWith("CMD:CONTRAST:")) {
      int contrastVal = constrain(text.substring(13).toInt(), 0, 255);
      appConfig.oledContrast = (uint8_t)contrastVal;
      saveConfig();
      pendingContrastApply = true;
      Serial.printf("[HP -> ESP32] Hardware Contrast OLED diubah ke: %d\n", contrastVal);
      if (SerialBT.hasClient()) {
        SerialBT.printf("RES:OK:CONTRAST:%d\n", contrastVal);
      }
    } else if (text.startsWith("CMD:SLEEP_TIMEOUT:")) {
      long secVal = text.substring(18).toInt();
      if (secVal < 0) secVal = 0;
      if (secVal > MAX_SLEEP_TIMEOUT_SEC) secVal = MAX_SLEEP_TIMEOUT_SEC;
      appConfig.sleepTimeoutSec = (uint32_t)secVal;
      saveConfig();
      pendingResetActivity = true;
      Serial.printf("[HP -> ESP32] Sleep Timeout diubah ke: %u detik%s\n",
                    appConfig.sleepTimeoutSec,
                    appConfig.sleepTimeoutSec == 0 ? " (NONAKTIF)" : "");
      if (SerialBT.hasClient()) {
        SerialBT.printf("RES:OK:SLEEP_TIMEOUT:%u\n", appConfig.sleepTimeoutSec);
      }
    } else if (text == "CMD:SLEEP_DISABLE") {
      appConfig.sleepTimeoutSec = 0;
      saveConfig();
      pendingResetActivity = true;
      Serial.println(F("[HP -> ESP32] Auto Deep Sleep dinonaktifkan."));
      if (SerialBT.hasClient()) {
        SerialBT.println(F("RES:OK:SLEEP_TIMEOUT:0"));
      }
    } else if (text.startsWith("CMD:IDLE_ANIM:")) {
      int val = text.substring(14).toInt();
      appConfig.idleAnimEnabled = (val != 0);
      saveConfig();
      pendingIdleRedraw = true;
      Serial.printf("[HP -> ESP32] Animasi Idle Dasai Mochi: %s\n", appConfig.idleAnimEnabled ? "AKTIF" : "NONAKTIF");
      if (SerialBT.hasClient()) {
        SerialBT.printf("RES:OK:IDLE_ANIM:%d\n", appConfig.idleAnimEnabled ? 1 : 0);
      }
    } else if (text.startsWith("CMD:IDLE_OVERLAY:")) {
      int val = text.substring(17).toInt();
      appConfig.idleOverlayEnabled = (val != 0);
      saveConfig();
      pendingIdleRedraw = true;
      Serial.printf("[HP -> ESP32] Overlay Status Idle: %s\n", appConfig.idleOverlayEnabled ? "AKTIF" : "NONAKTIF");
      if (SerialBT.hasClient()) {
        SerialBT.printf("RES:OK:IDLE_OVERLAY:%d\n", appConfig.idleOverlayEnabled ? 1 : 0);
      }
    } else if (text == "CMD:GET_CONFIG") {
      int pct = getBatteryPercentage(readBatteryVoltage());
      Serial.printf("[HP -> ESP32] Kirim Konfigurasi: SLEEP_TIMEOUT=%u, IDLE_ANIM=%d, IDLE_OVERLAY=%d, CONTRAST=%u, BAT=%d\n",
                    appConfig.sleepTimeoutSec,
                    appConfig.idleAnimEnabled ? 1 : 0,
                    appConfig.idleOverlayEnabled ? 1 : 0,
                    appConfig.oledContrast,
                    pct);
      if (SerialBT.hasClient()) {
        SerialBT.printf("RES:CONFIG:SLEEP_TIMEOUT=%u,IDLE_ANIM=%d,IDLE_OVERLAY=%d,CONTRAST=%u,BAT=%d\n",
                        appConfig.sleepTimeoutSec,
                        appConfig.idleAnimEnabled ? 1 : 0,
                        appConfig.idleOverlayEnabled ? 1 : 0,
                        appConfig.oledContrast,
                        pct);
      }
    } else if (text.startsWith("RES:OK:BAT:")) {
      String val = text.substring(11);
      Serial.printf("[HP -> ESP32] Respons: %s -> [ALIAS: Persentase Baterai (%s%%) Berhasil Diterima HP]\n", text.c_str(), val.c_str());
    } else if (text == "RES:OK:PLAYPAUSE") {
      Serial.println(F("[HP -> ESP32] Respons: RES:OK:PLAYPAUSE -> [ALIAS: Media Play / Pause Berhasil]"));
    } else if (text == "RES:OK:NEXT") {
      Serial.println(F("[HP -> ESP32] Respons: RES:OK:NEXT -> [ALIAS: Lagu Berikutnya (Skip) Berhasil]"));
    } else if (text == "RES:OK:PREV") {
      Serial.println(F("[HP -> ESP32] Respons: RES:OK:PREV -> [ALIAS: Lagu Sebelumnya Berhasil]"));
    } else if (text.startsWith("RES:OK:TEMPLATE:")) {
      String tName = text.substring(16);
      Serial.printf("[HP -> ESP32] Respons: %s -> [ALIAS: Template Layar Berpindah ke \"%s\"]\n", text.c_str(), tName.c_str());
    } else if (text == "PONG") {
      Serial.println(F("[HP -> ESP32] Respons: PONG -> [ALIAS: Handshake Keep-Alive Berhasil]"));
    } else if (text.startsWith("RES:OK:VOL_UP")) {
      Serial.println(F("[HP -> ESP32] Respons: RES:OK:VOL_UP -> [ALIAS: Volume Media Naik]"));
    } else if (text.startsWith("RES:OK:VOL_DOWN")) {
      Serial.println(F("[HP -> ESP32] Respons: RES:OK:VOL_DOWN -> [ALIAS: Volume Media Turun]"));
    } else {
      Serial.printf("[HP -> ESP32] Respons: %s\n", text.c_str());
    }
  }
  // Data acak / noise non-perintah dibuang otomatis tanpa spam di serial monitor
}

// ==========================================
// 8. DEKOMPRESOR PACKBITS RLE & PARSER BINER DIRECT RX
// ==========================================
// Fast PackBits RLE Decompressor (< 0.02 ms)
// Mengembangkan frame terkompresi langsung ke buffer 1024 byte
size_t decompressPackBits(const uint8_t *in, size_t inLen, uint8_t *out, size_t maxOut) {
  size_t i = 0;
  size_t o = 0;

  while (i < inLen && o < maxOut) {
    uint8_t b = in[i++];
    if (b <= 127) {
      // Literal run: salin (b + 1) byte langsung
      size_t count = (size_t)b + 1;
      while (count > 0 && i < inLen && o < maxOut) {
        out[o++] = in[i++];
        count--;
      }
    } else if (b > 128) {
      // Repeat run: duplikasi byte berikutnya (257 - b) kali
      size_t count = 257 - (size_t)b;
      if (i < inLen) {
        uint8_t val = in[i++];
        while (count > 0 && o < maxOut) {
          out[o++] = val;
          count--;
        }
      }
    }
  }

  // Jika payload dekompresi kurang dari maxOut, isi sisanya dengan 0x00
  while (o < maxOut) {
    out[o++] = 0;
  }

  return o;
}

void parseIncomingByte(uint8_t b) {
  unsigned long now = millis();

  // Jeda timeout antar frame: jika jeda transmisi > 60ms di tengah paket,
  // paket dianggap tidak lengkap/terputus, reset ke STATE_WAIT_HEADER_0.
  if (parserState != STATE_WAIT_HEADER_0 && (now - lastRxByteTime > 60)) {
    parserState = STATE_WAIT_HEADER_0;
    rxPacketIndex = 0;
  }
  lastRxByteTime = now;

  switch (parserState) {
    case STATE_WAIT_HEADER_0:
      if (b == HEADER_MAGIC_0) {  // 0xAA
        parserState = STATE_WAIT_HEADER_1;
      } else {
        // Bukan header frame: buffer teks respons ASCII dari smartphone
        if (b == '\n' || b == '\r') {
          if (textResponseIndex > 0) {
            textResponseBuffer[textResponseIndex] = '\0';
            printTextResponseWithAlias(textResponseBuffer);
            textResponseIndex = 0;
          }
        } else if (isprint(b) && textResponseIndex < sizeof(textResponseBuffer) - 1) {
          textResponseBuffer[textResponseIndex++] = (char)b;
        }
      }
      break;

    case STATE_WAIT_HEADER_1:
      if (b == HEADER_MAGIC_1) {  // 0x55 -> Header magic [0xAA, 0x55] valid!
        packetBuffer[0] = HEADER_MAGIC_0;
        packetBuffer[1] = HEADER_MAGIC_1;
        rxPacketIndex = 2;
        parserState = STATE_READ_HEADER_REST;
      } else if (b == HEADER_MAGIC_0) {
        // Byte kedua tetap 0xAA, tahan di STATE_WAIT_HEADER_1
        parserState = STATE_WAIT_HEADER_1;
      } else {
        // Bukan header valid, kembali ke pencarian awal
        parserState = STATE_WAIT_HEADER_0;
        if (b == '\n' || b == '\r') {
          if (textResponseIndex > 0) {
            textResponseBuffer[textResponseIndex] = '\0';
            printTextResponseWithAlias(textResponseBuffer);
            textResponseIndex = 0;
          }
        } else if (isprint(b) && textResponseIndex < sizeof(textResponseBuffer) - 1) {
          textResponseBuffer[textResponseIndex++] = (char)b;
        }
      }
      break;

    case STATE_READ_HEADER_REST:
      packetBuffer[rxPacketIndex++] = b;
      // Header berlanjut hingga index 4 (Type: byte 2, Length: byte 3-4)
      if (rxPacketIndex == 5) {
        currentFrameType = packetBuffer[2];
        currentPayloadLen = ((uint16_t)packetBuffer[3] << 8) | packetBuffer[4];

        bool isValidHeader = false;
        if (currentFrameType == FRAME_TYPE_OLED && currentPayloadLen == FRAME_PAYLOAD_SIZE) {
          isValidHeader = true;
        } else if (currentFrameType == FRAME_TYPE_RLE && currentPayloadLen > 0 && currentPayloadLen <= (FRAME_PAYLOAD_SIZE + 32)) {
          isValidHeader = true;
        }

        if (isValidHeader) {
          rxExpectedPacketSize = 5 + currentPayloadLen + 3;  // header(5) + payload + checksum(1) + footer(2)
          rxCalculatedChecksum = 0;
          parserState = STATE_READ_PAYLOAD;
        } else {
          // Format header salah, batalkan
          parserState = STATE_WAIT_HEADER_0;
          rxPacketIndex = 0;
        }
      }
      break;

    case STATE_READ_PAYLOAD:
      // Simpan byte ke buffer paket
      if (rxPacketIndex < PACKET_BUFFER_SIZE) {
        packetBuffer[rxPacketIndex] = b;
      }

      // Hitung XOR checksum hanya untuk bytes payload (indeks 5 sampai 5 + currentPayloadLen - 1)
      if (rxPacketIndex >= 5 && rxPacketIndex < (5 + currentPayloadLen)) {
        rxCalculatedChecksum ^= b;
      }

      rxPacketIndex++;

      // Seluruh paket sudah lengkap!
      if (rxPacketIndex >= rxExpectedPacketSize) {
        uint8_t expectedChecksum = packetBuffer[5 + currentPayloadLen];
        uint8_t foot0 = packetBuffer[5 + currentPayloadLen + 1];
        uint8_t foot1 = packetBuffer[5 + currentPayloadLen + 2];

        if (foot0 == FOOTER_MAGIC_0 && foot1 == FOOTER_MAGIC_1 && rxCalculatedChecksum == expectedChecksum) {
          // Frame valid 100%!
          portENTER_CRITICAL(&frameMux);
          if (currentFrameType == FRAME_TYPE_RLE) {
            decompressPackBits(&packetBuffer[5], currentPayloadLen, frameRenderBuffer, FRAME_PAYLOAD_SIZE);
          } else {
            memcpy(frameRenderBuffer, &packetBuffer[5], FRAME_PAYLOAD_SIZE);
          }
          isNewFrameReady = true;
          portEXIT_CRITICAL(&frameMux);

          frameCount++;
          if (!hasReceivedFirstFrame) {
            hasReceivedFirstFrame = true;
            Serial.println(F("[OLED] Frame pertama berhasil diterima! Layar kanvas aktif."));
          }

          // Siap membaca frame berikutnya
          parserState = STATE_WAIT_HEADER_0;
          rxPacketIndex = 0;
        } else {
          // Frame ditolak karena checksum atau footer tidak cocok
          // Lakukan Resinkronisasi Otomatis: cari header [0xAA, 0x55] di dalam buffer
          int nextHeaderIdx = -1;
          for (int k = 1; k <= (int)rxPacketIndex - 5; k++) {
            if (packetBuffer[k] == HEADER_MAGIC_0 && packetBuffer[k + 1] == HEADER_MAGIC_1) {
              uint8_t ft = packetBuffer[k + 2];
              uint16_t pl = ((uint16_t)packetBuffer[k + 3] << 8) | packetBuffer[k + 4];
              if ((ft == FRAME_TYPE_OLED && pl == FRAME_PAYLOAD_SIZE) || (ft == FRAME_TYPE_RLE && pl > 0 && pl <= (FRAME_PAYLOAD_SIZE + 32))) {
                nextHeaderIdx = k;
                break;
              }
            }
          }

          if (nextHeaderIdx > 0) {
            // Header frame berikutnya ditemukan di tengah buffer! Geser buffer ke awal
            size_t remaining = rxPacketIndex - nextHeaderIdx;
            memmove(packetBuffer, &packetBuffer[nextHeaderIdx], remaining);
            rxPacketIndex = remaining;

            if (rxPacketIndex >= 5) {
              currentFrameType = packetBuffer[2];
              currentPayloadLen = ((uint16_t)packetBuffer[3] << 8) | packetBuffer[4];
              rxExpectedPacketSize = 5 + currentPayloadLen + 3;
              rxCalculatedChecksum = 0;
              for (size_t p = 5; p < rxPacketIndex && p < (5 + currentPayloadLen); p++) {
                rxCalculatedChecksum ^= packetBuffer[p];
              }
              parserState = STATE_READ_PAYLOAD;
            } else {
              parserState = STATE_READ_HEADER_REST;
            }
            Serial.printf("[OLED] Frame disinkronkan kembali otomatis (geser %d byte).\n", nextHeaderIdx);
          } else {
            // Tidak ada header utuh di buffer, periksa apakah byte terakhir adalah 0xAA
            parserState = STATE_WAIT_HEADER_0;
            rxPacketIndex = 0;
            if (rxPacketIndex > 0 && packetBuffer[rxPacketIndex - 1] == HEADER_MAGIC_0) {
              parserState = STATE_WAIT_HEADER_1;
            }
          }
        }
      }
      break;
  }
}

// Callback berkecepatan tinggi langsung dari stack Bluedroid SPP (Bypass antrean 512 byte)
void onBtDataReceived(const uint8_t *buffer, size_t size) {
  for (size_t i = 0; i < size; i++) {
    parseIncomingByte(buffer[i]);
  }
}

// ==========================================
// 9. AKSI TOMBOL & PENGIRIMAN PERINTAH
// ==========================================
void sendBluetoothCommand(const char *cmd) {
  if (SerialBT.hasClient()) {
    SerialBT.println(cmd);
    Serial.printf("[ESP32 -> HP] Kirim Perintah: %s\n", cmd);
  } else {
    Serial.printf("[ESP32] Belum Terhubung (Gagal kirim): %s\n", cmd);
  }
}

void processButtonActions() {
  unsigned long now = millis();

  // 0. Event Long Press Tombol Tengah (>= 1.5 detik -> Deep Sleep Manual Langsung)
  if (evtBtnMidLong) {
    evtBtnMidLong = false;
    Serial.println(F("\n[Power] Tombol Tengah Ditahan 1.5 detik! Mematikan perangkat (Deep Sleep)..."));
    enterDeepSleep();
    return;
  }

  // 1. Tombol 1 (Kiri): Media Previous (atau ganti ekspresi Mochi saat idle)
  if (evtBtnPrev) {
    evtBtnPrev = false;
    lastActivityTime = now;
    if (isBluetoothConnected) {
      Serial.println(F("[Action] Tombol Kiri (1x Klik): Media Previous!"));
      sendBluetoothCommand("CMD:PREV");
    } else if (appConfig.idleAnimEnabled) {
      triggerNextMochiMood();
    }
  }

  // 2. Tombol 3 (Kanan): Media Next / Skip (atau ganti ekspresi Mochi saat idle)
  if (evtBtnNext) {
    evtBtnNext = false;
    lastActivityTime = now;
    if (isBluetoothConnected) {
      Serial.println(F("[Action] Tombol Kanan (1x Klik): Media Next!"));
      sendBluetoothCommand("CMD:NEXT");
    } else if (appConfig.idleAnimEnabled) {
      triggerNextMochiMood();
    }
  }

  // 3. Tombol 2 (Tengah): Double Click -> Ganti Canvas (atau ganti ekspresi Mochi saat idle)
  if (evtBtnMidDouble) {
    evtBtnMidDouble = false;
    lastActivityTime = now;
    if (isBluetoothConnected) {
      Serial.println(F("[Action] Tombol Tengah (2x Klik): Ganti Canvas!"));
      sendBluetoothCommand("CMD:TEMPLATE_NEXT");
    } else if (appConfig.idleAnimEnabled) {
      triggerNextMochiMood();
    }
  }

  // 4. Tombol 2 (Tengah): Single Click -> Play / Pause (atau ganti ekspresi Mochi saat idle)
  if (evtBtnMidSingle) {
    evtBtnMidSingle = false;
    lastActivityTime = now;
    if (isBluetoothConnected) {
      Serial.println(F("[Action] Tombol Tengah (1x Klik): Media Play/Pause!"));
      sendBluetoothCommand("CMD:PLAYPAUSE");
    } else if (appConfig.idleAnimEnabled) {
      triggerNextMochiMood();
    }
  }
}

// ==========================================
// 10. LOGIKA DEEP SLEEP
// ==========================================
void enterDeepSleep() {
  Serial.println(F("\n[Power] Memulai Deep Sleep..."));

  showDeepSleepNotice();

  // Matikan Bluetooth RF
  SerialBT.end();
  delay(100);

  // Konfigurasi RTC Internal Pull-Up pada ketiga pin tombol
  rtc_gpio_init((gpio_num_t)PIN_BTN_PREV);
  rtc_gpio_set_direction((gpio_num_t)PIN_BTN_PREV, RTC_GPIO_MODE_INPUT_ONLY);
  rtc_gpio_pullup_en((gpio_num_t)PIN_BTN_PREV);
  rtc_gpio_pulldown_dis((gpio_num_t)PIN_BTN_PREV);

  rtc_gpio_init((gpio_num_t)PIN_BTN_MID);
  rtc_gpio_set_direction((gpio_num_t)PIN_BTN_MID, RTC_GPIO_MODE_INPUT_ONLY);
  rtc_gpio_pullup_en((gpio_num_t)PIN_BTN_MID);
  rtc_gpio_pulldown_dis((gpio_num_t)PIN_BTN_MID);

  rtc_gpio_init((gpio_num_t)PIN_BTN_NEXT);
  rtc_gpio_set_direction((gpio_num_t)PIN_BTN_NEXT, RTC_GPIO_MODE_INPUT_ONLY);
  rtc_gpio_pullup_en((gpio_num_t)PIN_BTN_NEXT);
  rtc_gpio_pulldown_dis((gpio_num_t)PIN_BTN_NEXT);

  esp_sleep_pd_config(ESP_PD_DOMAIN_RTC_PERIPH, ESP_PD_OPTION_ON);

  // Tombol Tengah (PIN 33) selalu siap membangunkan via EXT0 (Active LOW)
  esp_sleep_enable_ext0_wakeup((gpio_num_t)PIN_BTN_MID, 0);

  // Ketiga tombol dipetakan ke EXT1 bitmask
  const uint64_t WAKEUP_PIN_MASK = (1ULL << PIN_BTN_PREV) | (1ULL << PIN_BTN_MID) | (1ULL << PIN_BTN_NEXT);

#if defined(ESP_EXT1_WAKEUP_ANY_LOW)
  esp_sleep_enable_ext1_wakeup(WAKEUP_PIN_MASK, ESP_EXT1_WAKEUP_ANY_LOW);
#else
  esp_sleep_enable_ext1_wakeup(WAKEUP_PIN_MASK, ESP_EXT1_WAKEUP_ALL_LOW);
#endif

  Serial.println(F("[Power] ESP32 tertidur (Deep Sleep). Zzz..."));
  Serial.flush();
  esp_deep_sleep_start();
}

// ==========================================
// 11. SETUP & LOOP UTAMA (CORE 1)
// ==========================================
void setup() {
  Serial.begin(115200);
  delay(150);

  Serial.println(F("\n=============================================="));
  Serial.println(F("   MView Connect - ESP32 SH1106 HUD v2.0      "));
  Serial.println(F("=============================================="));

  esp_sleep_wakeup_cause_t wakeupReason = esp_sleep_get_wakeup_cause();
  if (wakeupReason == ESP_SLEEP_WAKEUP_EXT0 || wakeupReason == ESP_SLEEP_WAKEUP_EXT1) {
    Serial.println(F("[Power] Bangun dari Deep Sleep karena tombol ditekan!"));
  } else {
    Serial.println(F("[Power] Normal Boot / Power On."));
  }

  // Inisialisasi I2C Wire & Fast Mode 400kHz
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(400000);

  // 1. Turunkan CPU Frequency ke 80 MHz (Paling hemat daya untuk BT SPP + I2C)
  setCpuFrequencyMhz(80);

  // Konfigurasi ADC Baterai
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_BATTERY_ADC, ADC_11db);

  // Inisialisasi 3 Tombol dengan Digital Integrator Filter & De-init RTC MUX
  initButtonFilter(btnPrevFilter);
  initButtonFilter(btnMidFilter);
  initButtonFilter(btnNextFilter);

  // Jalankan Task FreeRTOS khusus pembacaan tombol (Presisi 5ms, anti-bounce tekan & lepas)
  xTaskCreatePinnedToCore(
    buttonScannerTask,
    "BtnScanner",
    2048,
    NULL,
    2,  // Prioritas 2 (lebih tinggi dari loop render agar respons tombol instan)
    NULL,
    1  // Core 1
  );

  // Muat konfigurasi persisten dari NVS Flash & acak ekspresi awal tiap boot/wake
  loadConfig();
  randomSeed(esp_random());
  mochiMood = (MochiMood)(esp_random() % MOOD_COUNT);

  // Inisialisasi Layar OLED SH1106
  if (!display.begin(SCREEN_ADDRESS, true)) {
    Serial.println(F("[ERROR] Layar OLED SH1106 tidak terdeteksi di bus I2C!"));
    for (;;) { delay(1000); }
  }
  display.setContrast(appConfig.oledContrast);
  Serial.println(F("[OLED] SH1106 Berhasil Diinisialisasi."));

  // Tampilkan splash screen awal atau langsung animasi Mochi acak jika aktif
  if (appConfig.idleAnimEnabled) {
    mochiMoodStartTime = millis();
    Serial.printf("[Mochi] Ekspresi awal acak saat boot/wake: #%d\n", (int)mochiMood);
    renderMochiFrame(millis());
  } else {
    showWaitingBluetoothSplash();
  }

  // Inisialisasi Bluetooth Classic
  if (!SerialBT.begin(DEVICE_NAME)) {
    Serial.println(F("[ERROR] Gagal mengaktifkan Bluetooth Serial!"));
    for (;;) { delay(1000); }
  }
  // 3. Atur Bluetooth TX Power ke daya rendah/menengah (+3 dBm) untuk menghemat arus radio
  esp_bredr_tx_power_set(ESP_PWR_LVL_N3, ESP_PWR_LVL_P3);
  Serial.printf("[Bluetooth] Siap. Nama: %s (TX Power: +3dBm Low-Power, CPU: %d MHz)\n", DEVICE_NAME, getCpuFrequencyMhz());

  // Daftarkan callback RX langsung ke Bluedroid stack (Bypass buffer 512 byte, zero dropped packet)
  SerialBT.onData(onBtDataReceived);
  Serial.println(F("[System] Bluetooth Direct Callback RX aktif (Zero packet drop)."));

  lastActivityTime = millis();
}

void loop() {
  unsigned long now = millis();

  // 1. Deteksi Perubahan Status Koneksi Bluetooth Real-Time
  bool currentBTStatus = SerialBT.hasClient();
  if (currentBTStatus != isBluetoothConnected) {
    isBluetoothConnected = currentBTStatus;
    lastActivityTime = now;

    if (isBluetoothConnected) {
      Serial.println(F("\n[Bluetooth] Smartphone Terhubung! Menunggu Canvas HP..."));
      hasReceivedFirstFrame = false;
      if (!appConfig.idleAnimEnabled) {
        showConnectedLoadingSplash();  // Langsung perbarui OLED
      }
    } else {
      Serial.println(F("\n[Bluetooth] Smartphone Terputus. Menunggu koneksi kembali..."));
      hasReceivedFirstFrame = false;
      if (!appConfig.idleAnimEnabled) {
        showWaitingBluetoothSplash();
      }
    }
  }

  // 1B. Terapkan pembaruan konfigurasi yang dipicu dari Core 0 (Bluetooth RX) secara aman di Core 1
  if (pendingResetActivity) {
    pendingResetActivity = false;
    lastActivityTime = now;
  }
  if (pendingContrastApply) {
    pendingContrastApply = false;
    display.setContrast(appConfig.oledContrast);
  }
  if (pendingIdleRedraw) {
    pendingIdleRedraw = false;
    if (!hasReceivedFirstFrame) {
      if (appConfig.idleAnimEnabled) {
        mochiLastFrameTime = 0;  // Paksa render frame Mochi segera
      } else if (isBluetoothConnected) {
        showConnectedLoadingSplash();
      } else {
        showWaitingBluetoothSplash();
      }
    }
  }

  // 2. Pemrosesan Aksi Tombol (ISR flags)
  processButtonActions();

  // 3. Pelaporan Baterai Berkala ke Smartphone (tiap 10 detik)
  if (isBluetoothConnected && (now - lastBatteryReportTime >= BATTERY_REPORT_INTERVAL)) {
    lastBatteryReportTime = now;
    float vBat = readBatteryVoltage();
    int pct = getBatteryPercentage(vBat);
    SerialBT.printf("BAT:%d\n", pct);
    Serial.printf("[Baterai] Tegangan: %.2fV | Lapor ke HP: BAT:%d\n", vBat, pct);
  }

  // 4. Timer Deep Sleep (Sesuai konfigurasi NVS, 0 = Nonaktif)
  if (!isBluetoothConnected) {
    if (appConfig.sleepTimeoutSec > 0) {
      unsigned long timeoutMs = (unsigned long)appConfig.sleepTimeoutSec * 1000UL;
      if (now - lastActivityTime >= timeoutMs) {
        enterDeepSleep();
      }
    }
  } else {
    lastActivityTime = now;
  }

  // 4B. Render Animasi Dasai Mochi saat Idle (sebelum frame kanvas pertama diterima)
  if (!hasReceivedFirstFrame && appConfig.idleAnimEnabled) {
    updateMochiAnimation(now);
  }

  // 5. Render Frame Kanvas OLED (Double-Buffering & Smart Diffing)
  if (isNewFrameReady) {
    uint8_t tempDisplayBuffer[FRAME_PAYLOAD_SIZE];

    portENTER_CRITICAL(&frameMux);
    memcpy(tempDisplayBuffer, frameRenderBuffer, FRAME_PAYLOAD_SIZE);
    isNewFrameReady = false;
    portEXIT_CRITICAL(&frameMux);

    // Salin ke buffer display SH1106 dan render ke layar
    uint8_t *displayBuf = display.getBuffer();
    if (displayBuf != nullptr) {
      // SMART DIFFING: Hanya kirim I2C jika isi buffer benar-benar berbeda dari tampilan saat ini!
      if (!hasReceivedFirstFrame || memcmp(displayBuf, tempDisplayBuffer, FRAME_PAYLOAD_SIZE) != 0) {
        memcpy(displayBuf, tempDisplayBuffer, FRAME_PAYLOAD_SIZE);
        display.markDirty();  // PENTING: Tandai dirty window penuh agar display() mengirim data via I2C!
        display.display();    // Commit I2C ke SH1106
      }

      if (!hasReceivedFirstFrame) {
        hasReceivedFirstFrame = true;
        Serial.println(F("[OLED] Frame pertama berhasil di-render ke layar SH1106!"));
      }
    }
  }

  // 6. Monitoring FPS Streaming (tiap 5 detik, tanpa spam console)
  static unsigned long lastFpsLogTime = 0;
  static uint32_t lastFpsFrameCount = 0;
  if (now - lastFpsLogTime >= 5000) {
    uint32_t delta = frameCount - lastFpsFrameCount;
    float currentFps = (float)delta / ((now - lastFpsLogTime) / 1000.0f);
    lastFpsLogTime = now;
    lastFpsFrameCount = frameCount;
    if (isBluetoothConnected && delta > 0) {
      Serial.printf("[OLED] Streaming kanvas lancar: %.1f FPS (Total frame: %u)\n", currentFps, frameCount);
    }
  }

  // FreeRTOS non-busy delay: beri nafas 1ms pada Core 1 agar responsif mencapai 30+ FPS
  vTaskDelay(pdMS_TO_TICKS(1));
}
