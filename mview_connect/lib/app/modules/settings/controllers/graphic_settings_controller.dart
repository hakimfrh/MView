import 'package:flutter/material.dart';
import 'package:get/get.dart';
import '../../../core/services/graphic_settings_service.dart';
import '../../../core/services/bluetooth_service.dart';

class GraphicSettingsController extends GetxController {
  final GraphicSettingsService service = Get.find<GraphicSettingsService>();
  final BluetoothService _bluetoothService = Get.find<BluetoothService>();

  // Shortcut getter observables
  RxString get fontEngine => service.fontEngine;
  RxInt get supersamplingScale => service.supersamplingScale;
  RxInt get threshold => service.threshold;
  RxString get fontThickness => service.fontThickness;
  RxBool get textAntiAlias => service.textAntiAlias;
  RxDouble get contrast => service.contrast;
  RxBool get enableDithering => service.enableDithering;
  RxInt get ditheringThreshold => service.ditheringThreshold;
  RxBool get invertDisplay => service.invertDisplay;
  RxInt get hardwareContrast => service.hardwareContrast;

  @override
  void onInit() {
    super.onInit();
    // Simpan otomatis ke SharedPreferences saat ada pengaturan yang diubah
    ever(fontEngine, (_) => service.saveSettings());
    ever(supersamplingScale, (_) => service.saveSettings());
    ever(threshold, (_) => service.saveSettings());
    ever(fontThickness, (_) => service.saveSettings());
    ever(textAntiAlias, (_) => service.saveSettings());
    ever(contrast, (_) => service.saveSettings());
    ever(enableDithering, (_) => service.saveSettings());
    ever(invertDisplay, (_) => service.saveSettings());
  }

  void setFontEngine(String engine) {
    service.fontEngine.value = engine;
  }

  void setSupersamplingScale(int scale) {
    service.supersamplingScale.value = scale;
  }

  void updateThreshold(double val) {
    service.threshold.value = val.round();
  }

  void updateContrast(double val) {
    service.contrast.value = double.parse(val.toStringAsFixed(2));
  }

  void updateHardwareContrast(double val) {
    final int intVal = val.round();
    service.hardwareContrast.value = intVal;
    service.saveSettings();
    // Kirim langsung perintah ke ESP32 jika terhubung
    if (_bluetoothService.isDeviceConnected.value) {
      _bluetoothService.sendText('CMD:CONTRAST:$intVal');
    }
  }

  void setFontThickness(String thickness) {
    service.fontThickness.value = thickness;
  }

  void toggleTextAntiAlias(bool val) {
    service.textAntiAlias.value = val;
  }

  void toggleEnableDithering(bool val) {
    service.enableDithering.value = val;
  }

  void toggleInvertDisplay(bool val) {
    service.invertDisplay.value = val;
  }

  void resetToDefaults() {
    service.resetToDefaults();
    Get.snackbar(
      'Pengaturan Direset',
      'Pengaturan grafik dikembalikan ke rekomendasi bebas bleeding.',
      snackPosition: SnackPosition.BOTTOM,
      backgroundColor: Colors.black87,
      colorText: Colors.white,
      duration: const Duration(seconds: 2),
    );
  }
}
