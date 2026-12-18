import 'package:flutter/foundation.dart';
import 'package:get/get.dart';
import 'package:shared_preferences/shared_preferences.dart';

class GraphicSettingsService extends GetxService {
  // 1. Ambang Kecerahan Binarisasi (Threshold)
  // Rentang: 20 - 230. Default: 110 (bebas bleeding, bersih dan tajam).
  final RxInt threshold = 110.obs;

  // 2. Ketebalan Font Kecil (<= 9 pt) saat mode vektor
  // 'normal' (w400 - tajam), 'medium' (w500), 'bold' (w700)
  final RxString fontThickness = 'normal'.obs;

  // 3. Anti-Aliasing Teks pada Kanvas Skia
  final RxBool textAntiAlias = false.obs;

  // 4. Kontras Gambar / Gamma (0.5x - 2.0x, default 1.0)
  final RxDouble contrast = 1.0.obs;

  // 5. Dithering Floyd-Steinberg untuk Album Art / Foto Solid
  final RxBool enableDithering = true.obs;

  // 6. Ambang Dithering untuk Gambar (20 - 230, default 128)
  final RxInt ditheringThreshold = 128.obs;

  // 7. Balik Warna Layar (Invert Screen: Hitam di atas Putih)
  final RxBool invertDisplay = false.obs;

  // 8. Hardware Contrast OLED ESP32 (0 - 255, default 200)
  final RxInt hardwareContrast = 200.obs;

  // 9. Mesin Render Teks (Text Engine)
  // 'pixel'        : OLED Pixel-Perfect 5x7 (1-bit native, 100% bebas bleeding, karakter retro grid)
  // 'vector'       : Vektor Asli 1x (Direct Skia - bawaan awal, font alami & tidak kaku)
  // 'supersampling': HD Vector Supersampling (2x HD / 4x Ultra dengan box-downsampling)
  final RxString fontEngine = 'pixel'.obs;

  // 10. Skala Supersampling Kanvas (1x = 128x64, 2x = 256x128 HD, 4x = 512x256 Ultra HD)
  final RxInt supersamplingScale = 2.obs;

  Future<GraphicSettingsService> init() async {
    await loadSettings();
    return this;
  }

  Future<void> loadSettings() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      threshold.value = prefs.getInt('graphic_threshold') ?? 110;
      fontThickness.value = prefs.getString('graphic_font_thickness') ?? 'normal';
      textAntiAlias.value = prefs.getBool('graphic_text_anti_alias') ?? false;
      contrast.value = prefs.getDouble('graphic_contrast') ?? 1.0;
      enableDithering.value = prefs.getBool('graphic_enable_dithering') ?? true;
      ditheringThreshold.value = prefs.getInt('graphic_dithering_threshold') ?? 128;
      invertDisplay.value = prefs.getBool('graphic_invert_display') ?? false;
      hardwareContrast.value = prefs.getInt('graphic_hardware_contrast') ?? 200;
      fontEngine.value = prefs.getString('graphic_font_engine') ?? 'pixel';
      supersamplingScale.value = prefs.getInt('graphic_supersampling_scale') ?? 2;
    } catch (e) {
      debugPrint('Error loading graphic settings: $e');
    }
  }

  Future<void> saveSettings() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setInt('graphic_threshold', threshold.value);
      await prefs.setString('graphic_font_thickness', fontThickness.value);
      await prefs.setBool('graphic_text_anti_alias', textAntiAlias.value);
      await prefs.setDouble('graphic_contrast', contrast.value);
      await prefs.setBool('graphic_enable_dithering', enableDithering.value);
      await prefs.setInt('graphic_dithering_threshold', ditheringThreshold.value);
      await prefs.setBool('graphic_invert_display', invertDisplay.value);
      await prefs.setInt('graphic_hardware_contrast', hardwareContrast.value);
      await prefs.setString('graphic_font_engine', fontEngine.value);
      await prefs.setInt('graphic_supersampling_scale', supersamplingScale.value);
    } catch (e) {
      debugPrint('Error saving graphic settings: $e');
    }
  }

  void resetToDefaults() {
    threshold.value = 110;
    fontThickness.value = 'normal';
    textAntiAlias.value = false;
    contrast.value = 1.0;
    enableDithering.value = true;
    ditheringThreshold.value = 128;
    invertDisplay.value = false;
    hardwareContrast.value = 200;
    fontEngine.value = 'pixel';
    supersamplingScale.value = 2;
    saveSettings();
  }
}
