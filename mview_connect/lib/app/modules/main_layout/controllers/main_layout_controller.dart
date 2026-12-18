import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:get/get.dart';
import '../../preview/controllers/preview_controller.dart';

class MainLayoutController extends GetxController {
  final currentIndex = 0.obs;
  final List<int> _navigationHistory = [0];
  DateTime? _lastBackPressTime;

  void changePage(int index) {
    if (currentIndex.value != index) {
      currentIndex.value = index;
      _navigationHistory.remove(index);
      _navigationHistory.add(index);
    }
  }

  Future<void> handleBackPress(BuildContext context) async {
    // 1. Jika ada modal dialog, bottom sheet, atau sub-route yang aktif di atas Navigator
    if (Navigator.of(context).canPop()) {
      Navigator.of(context).pop();
      return;
    }

    // 2. Jika sedang di tab Canvas OLED (index 1) dan ada elemen kanvas yang sedang diedit/terseleksi
    if (currentIndex.value == 1 && Get.isRegistered<PreviewController>()) {
      final previewCtrl = Get.find<PreviewController>();
      if (previewCtrl.selectedIndex.value != -1) {
        previewCtrl.selectedIndex.value = -1;
        return;
      }
    }

    // 3. Jika bukan di tab Dashboard (index != 0), kembali ke tab sebelumnya di history atau ke Dashboard
    if (_navigationHistory.length > 1) {
      _navigationHistory.removeLast();
      currentIndex.value = _navigationHistory.last;
      return;
    } else if (currentIndex.value != 0) {
      currentIndex.value = 0;
      _navigationHistory.clear();
      _navigationHistory.add(0);
      return;
    }

    // 4. Jika sudah di Dashboard (index == 0), konfirmasi dengan double-tap back (tekan 2 kali dalam 2 detik)
    final now = DateTime.now();
    if (_lastBackPressTime == null || now.difference(_lastBackPressTime!) > const Duration(seconds: 2)) {
      _lastBackPressTime = now;
      Get.rawSnackbar(
        message: 'Tekan sekali lagi untuk keluar dari aplikasi',
        duration: const Duration(seconds: 2),
        snackPosition: SnackPosition.TOP,
        backgroundColor: const Color(0xFF1E293B).withValues(alpha: 0.95),
        borderRadius: 12,
        margin: const EdgeInsets.symmetric(horizontal: 20, vertical: 20),
        animationDuration: const Duration(milliseconds: 250),
      );
      return;
    }

    // 5. Tekanan kedua dalam rentang 2 detik -> keluar dari aplikasi
    await SystemNavigator.pop();
  }
}
