import 'dart:async';
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;
import 'package:flutter/material.dart';
import 'package:get/get.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../../../core/services/notification_service.dart';
import '../../../core/services/bluetooth_service.dart';
import '../../../core/services/oled_canvas_service.dart';
import '../../../core/services/graphic_settings_service.dart';
import '../../../core/services/oled_pixel_font.dart';
import '../../../data/models/oled_canvas_model.dart';

class PreviewController extends GetxController {
  final NotificationService _notificationService = Get.find<NotificationService>();

  final elements = <CanvasElement>[].obs;
  final selectedIndex = (-1).obs;
  final isLocked = true.obs; // Default terkunci agar aman dari sentuhan tidak sengaja
  final oledColor = 'white'.obs; // 'white' atau 'cyan'
  final currentTime = '12:00'.obs;
  final lastBuffer = Rx<Uint8List?>(null);

  // Mode Simulasi Data: true = Realtime Data, false = Data Dummy Mock
  final isRealtimeData = true.obs;

  // Manajemen Template
  final customTemplates = <OledTemplate>[].obs;
  final activeTemplateName = 'HUD Navigasi Motor'.obs;

  // Cached image bitmaps: id -> List<bool>
  final imageBitmaps = <String, List<bool>>{}.obs;

  Timer? _clockTimer;
  final marqueeTick = 0.obs;
  Timer? _marqueeTimer;

  CanvasElement? get selectedElement =>
      selectedIndex.value >= 0 && selectedIndex.value < elements.length
          ? elements[selectedIndex.value]
          : null;

  // Forwarded getters dari NotificationService
  RxString get mapsTitle => _notificationService.mapsTitle;
  RxString get mapsContent => _notificationService.mapsContent;
  Rx<Uint8List?> get mapsIcon => _notificationService.mapsIcon;
  RxBool get isMapsNavigating => _notificationService.isMapsNavigating;

  RxString get mediaTitle => _notificationService.mediaTitle;
  RxString get mediaArtist => _notificationService.mediaArtist;
  RxString get mediaAlbum => _notificationService.mediaAlbum;
  RxInt get mediaPositionMs => _notificationService.mediaPositionMs;
  RxInt get mediaDurationMs => _notificationService.mediaDurationMs;
  Rx<Uint8List?> get mediaLargeIcon => _notificationService.mediaLargeIcon;
  RxBool get isPlaying => _notificationService.isPlaying;
  RxInt get phoneBatteryPercentage => _notificationService.batteryPercentage;
  RxInt get espBatteryPercentage {
    if (Get.isRegistered<BluetoothService>()) {
      return Get.find<BluetoothService>().espBatteryPercentage;
    }
    return 100.obs;
  }
  RxInt get batteryPercentage => phoneBatteryPercentage;

  double get currentProgressRatio {
    if (isRealtimeData.value) {
      if (mediaDurationMs.value > 0) {
        return (mediaPositionMs.value / mediaDurationMs.value).clamp(0.0, 1.0);
      }
      return isPlaying.value ? 0.2 : 0.0;
    }
    return 0.38; // Mock progress
  }

  @override
  void onInit() {
    super.onInit();
    _startClock();
    _startMarqueeTimer();
    loadLayout();
    loadCustomTemplates();

    // Listen to changes in Maps/Media images to refresh image bitmaps
    ever(mapsIcon, (_) => refreshImageBitmaps());
    ever(mediaLargeIcon, (_) => refreshImageBitmaps());
    ever(elements, (_) => refreshImageBitmaps());
    ever(isRealtimeData, (_) => refreshImageBitmaps());
  }

  void _startClock() {
    _updateClock();
    _clockTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      _updateClock();
    });
  }

  void _startMarqueeTimer() {
    _marqueeTimer?.cancel();
    _marqueeTimer = Timer.periodic(const Duration(milliseconds: 100), (_) {
      if (elements.any((e) => e.type == CanvasElementType.text && e.isMarquee && e.isVisible)) {
        marqueeTick.value = (marqueeTick.value + 1) % 100000;
      }
    });
  }

  @override
  void onClose() {
    _clockTimer?.cancel();
    _marqueeTimer?.cancel();
    super.onClose();
  }

  void _updateClock() {
    final now = DateTime.now();
    final hour = now.hour.toString().padLeft(2, '0');
    final minute = now.minute.toString().padLeft(2, '0');
    currentTime.value = '$hour:$minute';
  }

  // --- PERSISTENSI LAYOUT KANVAS ---
  Future<void> loadLayout() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final savedJson = prefs.getString('oled_canvas_elements');
      activeTemplateName.value = prefs.getString('oled_active_template_name') ?? 'HUD Navigasi Motor';
      if (savedJson != null && savedJson.isNotEmpty) {
        final loaded = CanvasElement.decodeList(savedJson);
        if (loaded.isNotEmpty) {
          elements.assignAll(loaded);
          refreshImageBitmaps();
          return;
        }
      }
    } catch (_) {}

    // Default jika belum pernah disimpan
    elements.assignAll(CanvasElement.presetNavHUD);
    refreshImageBitmaps();
  }

  Future<void> saveLayout({bool showSnackbar = true}) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final jsonStr = CanvasElement.encodeList(elements);
      await prefs.setString('oled_canvas_elements', jsonStr);
      await prefs.setString('oled_active_template_name', activeTemplateName.value);

      // Sinkronkan ke daftar template kustom jika template aktif adalah kustom
      final customIndex = customTemplates.indexWhere((t) => t.name == activeTemplateName.value);
      if (customIndex >= 0) {
        customTemplates[customIndex] = OledTemplate(
          id: customTemplates[customIndex].id,
          name: customTemplates[customIndex].name,
          isCustom: true,
          elements: elements.map((e) => e.copyWith()).toList(),
          createdAt: customTemplates[customIndex].createdAt,
        );
        await saveCustomTemplates();
      }

      if (showSnackbar) {
        Get.snackbar(
          'Tersimpan',
          'Layout & template "${activeTemplateName.value}" berhasil disimpan!',
          snackPosition: SnackPosition.TOP,
          margin: const EdgeInsets.all(16),
          borderRadius: 12,
          backgroundColor: Colors.blue.withValues(alpha: 0.95),
          colorText: Colors.white,
          duration: const Duration(seconds: 2),
        );
      }
    } catch (e) {
      if (showSnackbar) {
        Get.snackbar(
          'Gagal',
          'Gagal menyimpan: $e',
          snackPosition: SnackPosition.TOP,
          margin: const EdgeInsets.all(16),
          borderRadius: 12,
          backgroundColor: Colors.redAccent.withValues(alpha: 0.95),
          colorText: Colors.white,
          duration: const Duration(seconds: 2),
        );
      }
    }
  }

  void saveCurrentTemplate() {
    final customIndex = customTemplates.indexWhere((t) => t.name == activeTemplateName.value);
    if (customIndex >= 0) {
      saveLayout(showSnackbar: true);
    } else {
      _showSaveDefaultAsCustomDialog();
    }
  }

  void _showSaveDefaultAsCustomDialog() {
    final textController = TextEditingController(text: '${activeTemplateName.value} (Kustom)');
    Get.dialog(
      AlertDialog(
        title: const Text('Simpan Perubahan Template'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Layout saat ini berasal dari template bawaan "${activeTemplateName.value}". Simpan sebagai template kustom Anda agar perubahan tersimpan permanen:',
              style: const TextStyle(fontSize: 12, color: Colors.grey),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: textController,
              autofocus: true,
              decoration: InputDecoration(
                hintText: 'Nama template',
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(10)),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Get.back(), child: const Text('Batal')),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: Colors.blue, foregroundColor: Colors.white),
            onPressed: () {
              if (textController.text.trim().isNotEmpty) {
                Get.back();
                saveAsNewTemplate(textController.text.trim());
              }
            },
            child: const Text('Simpan Template'),
          ),
        ],
      ),
    );
  }

  // Inactive default template IDs
  final inactiveDefaultIds = <String>{}.obs;

  List<OledTemplate> get allTemplates {
    final defaults = OledTemplate.defaultTemplates.map((dt) {
      return dt.copyWith(
        isActive: !inactiveDefaultIds.contains(dt.id),
      );
    }).toList();
    return [...defaults, ...customTemplates];
  }

  List<OledTemplate> get activeTemplates => allTemplates.where((t) => t.isActive).toList();

  Future<void> toggleTemplateActive(OledTemplate template, bool active) async {
    if (template.isCustom) {
      final idx = customTemplates.indexWhere((t) => t.id == template.id);
      if (idx >= 0) {
        customTemplates[idx].isActive = active;
        customTemplates.refresh();
        await saveCustomTemplates();
      }
    } else {
      if (active) {
        inactiveDefaultIds.remove(template.id);
      } else {
        inactiveDefaultIds.add(template.id);
      }
      inactiveDefaultIds.refresh();
      try {
        final prefs = await SharedPreferences.getInstance();
        await prefs.setStringList('oled_inactive_default_template_ids', inactiveDefaultIds.toList());
      } catch (_) {}
    }
  }

  void cycleToNextActiveTemplate() {
    final activeList = activeTemplates;
    if (activeList.isEmpty) return;

    final currentIndex = activeList.indexWhere((t) => t.name == activeTemplateName.value);
    final nextIndex = (currentIndex + 1) % activeList.length;
    applyTemplate(activeList[nextIndex]);
  }

  void cycleToPreviousActiveTemplate() {
    final activeList = activeTemplates;
    if (activeList.isEmpty) return;

    final currentIndex = activeList.indexWhere((t) => t.name == activeTemplateName.value);
    final prevIndex = (currentIndex - 1 + activeList.length) % activeList.length;
    applyTemplate(activeList[prevIndex]);
  }

  // --- MANAJEMEN TEMPLATE (SIMPAN TEMPLATE BARU & HAPUS TEMPLATE) ---
  Future<void> loadCustomTemplates() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final inactiveList = prefs.getStringList('oled_inactive_default_template_ids');
      if (inactiveList != null) {
        inactiveDefaultIds.assignAll(inactiveList);
      }
      final jsonStr = prefs.getString('oled_custom_templates');
      if (jsonStr != null && jsonStr.isNotEmpty) {
        final list = OledTemplate.decodeTemplates(jsonStr);
        customTemplates.assignAll(list);
      }
    } catch (_) {}
  }

  Future<void> saveCustomTemplates() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final jsonStr = OledTemplate.encodeTemplates(customTemplates);
      await prefs.setString('oled_custom_templates', jsonStr);
    } catch (_) {}
  }

  Future<void> saveAsNewTemplate(String templateName) async {
    final name = templateName.trim();
    if (name.isEmpty) return;
    
    final existingIndex = customTemplates.indexWhere((t) => t.name.toLowerCase() == name.toLowerCase());
    if (existingIndex >= 0) {
      customTemplates[existingIndex] = OledTemplate(
        id: customTemplates[existingIndex].id,
        name: name,
        isCustom: true,
        elements: elements.map((e) => e.copyWith()).toList(),
        createdAt: customTemplates[existingIndex].createdAt,
      );
    } else {
      final newTemplate = OledTemplate(
        id: 'custom_${DateTime.now().millisecondsSinceEpoch}',
        name: name,
        isCustom: true,
        elements: elements.map((e) => e.copyWith()).toList(),
      );
      customTemplates.add(newTemplate);
    }
    
    activeTemplateName.value = name;
    await saveCustomTemplates();
    await saveLayout(showSnackbar: false);

    Get.snackbar(
      'Template Tersimpan',
      'Template "$name" berhasil disimpan ke daftar template Anda!',
      snackPosition: SnackPosition.TOP,
      margin: const EdgeInsets.all(16),
      borderRadius: 12,
      backgroundColor: Colors.blue.withValues(alpha: 0.95),
      colorText: Colors.white,
      duration: const Duration(seconds: 2),
    );
  }

  Future<void> deleteTemplate(String templateId) async {
    final index = customTemplates.indexWhere((t) => t.id == templateId);
    if (index >= 0) {
      final deleted = customTemplates.removeAt(index);
      await saveCustomTemplates();
      Get.snackbar(
        'Template Dihapus',
        'Template "${deleted.name}" telah dihapus.',
        snackPosition: SnackPosition.TOP,
        margin: const EdgeInsets.all(16),
        borderRadius: 12,
        backgroundColor: Colors.redAccent.withValues(alpha: 0.95),
        colorText: Colors.white,
        duration: const Duration(seconds: 2),
      );
    }
  }

  void applyTemplate(OledTemplate template) {
    elements.assignAll(template.elements.map((e) => e.copyWith()).toList());
    activeTemplateName.value = template.name;
    selectedIndex.value = -1;
    refreshImageBitmaps();
    saveLayout(showSnackbar: true);
  }

  // --- TOGGLE REALTIME SIMULATION MODE ---
  void toggleRealtimeData() {
    isRealtimeData.value = !isRealtimeData.value;
    refreshImageBitmaps();
    Get.snackbar(
      isRealtimeData.value ? '● Mode Realtime Aktif' : 'Mode Simulasi Mock',
      isRealtimeData.value
          ? 'Kanvas membaca data langsung dari Google Maps, Musik, & Baterai HP.'
          : 'Kanvas menampilkan data contoh simulasi untuk memudahkan desain.',
      snackPosition: SnackPosition.TOP,
      margin: const EdgeInsets.all(16),
      borderRadius: 12,
      backgroundColor: isRealtimeData.value ? const Color(0xFF0F766E) : const Color(0xFF334155),
      colorText: Colors.white,
      duration: const Duration(milliseconds: 1800),
    );
  }

  // --- KONTROL EDIT KANVAS ---
  void toggleLock() {
    isLocked.value = !isLocked.value;
    if (isLocked.value) {
      selectedIndex.value = -1;
    }
    Get.snackbar(
      isLocked.value ? 'Kanvas Dikunci' : 'Mode Edit Aktif',
      isLocked.value
          ? 'Posisi dan elemen kanvas terkunci dari pergeseran tidak sengaja.'
          : 'Elemen kanvas dapat digeser, dipilih, dan diubah ukurannya.',
      snackPosition: SnackPosition.TOP,
      margin: const EdgeInsets.all(16),
      borderRadius: 12,
      backgroundColor: isLocked.value ? const Color(0xFF1E293B) : Colors.blue,
      colorText: Colors.white,
      duration: const Duration(milliseconds: 1500),
    );
  }

  void selectElement(int index) {
    if (isLocked.value) return;
    if (index >= 0 && index < elements.length) {
      selectedIndex.value = index;
    } else {
      selectedIndex.value = -1;
    }
  }

  void updateSelectedElement(CanvasElement updated) {
    if (selectedIndex.value >= 0 && selectedIndex.value < elements.length) {
      elements[selectedIndex.value] = updated;
      elements.refresh();
      refreshImageBitmaps();
      saveLayout(showSnackbar: false);
    }
  }

  void moveSelected(int dx, int dy) {
    if (selectedElement == null || isLocked.value) return;
    final current = selectedElement!;
    int newX = (current.x + dx).clamp(0, 127);
    int newY = (current.y + dy).clamp(0, 63);
    updateSelectedElement(current.copyWith(x: newX, y: newY));
  }

  void updatePosition(int newX, int newY) {
    if (selectedElement == null || isLocked.value) return;
    updateSelectedElement(selectedElement!.copyWith(
      x: newX.clamp(0, 127),
      y: newY.clamp(0, 63),
    ));
  }

  void updateSize(int newWidth, int newHeight) {
    if (selectedElement == null || isLocked.value) return;
    updateSelectedElement(selectedElement!.copyWith(
      width: newWidth.clamp(4, 128),
      height: newHeight.clamp(2, 64),
    ));
  }

  void updateFontSize(int newSize) {
    if (selectedElement == null || isLocked.value) return;
    updateSelectedElement(selectedElement!.copyWith(
      fontSize: newSize.clamp(6, 28),
    ));
  }

  void updateMaxWords(int maxWords) {
    if (selectedElement == null || isLocked.value) return;
    updateSelectedElement(selectedElement!.copyWith(
      maxWords: maxWords.clamp(0, 50),
    ));
  }

  void toggleMarquee() {
    if (selectedElement == null || isLocked.value) return;
    final current = selectedElement!;
    final newMarquee = !current.isMarquee;
    final defaultWidth = (128 - current.x).clamp(20, 128);
    updateSelectedElement(current.copyWith(
      isMarquee: newMarquee,
      width: current.width < 16 ? defaultWidth : current.width,
    ));
  }

  void updateVariableKey(String newKey, String newName) {
    if (selectedElement == null || isLocked.value) return;
    updateSelectedElement(selectedElement!.copyWith(
      variableKey: newKey,
      name: newName,
    ));
  }

  void duplicateSelected() {
    if (selectedIndex.value < 0 || selectedIndex.value >= elements.length) return;
    duplicateElement(selectedIndex.value);
  }

  void duplicateElement(int index) {
    if (index < 0 || index >= elements.length) return;
    final source = elements[index];
    final newId = '${source.type.name}_${DateTime.now().microsecondsSinceEpoch}';
    final cloned = source.copyWith(
      id: newId,
      name: '${source.name} (Salinan)',
      x: (source.x + 3).clamp(0, 120),
      y: (source.y + 3).clamp(0, 58),
    );
    elements.add(cloned);
    selectedIndex.value = elements.length - 1;
    refreshImageBitmaps();
    saveLayout(showSnackbar: false);
    Get.snackbar(
      'Elemen Diduplikat',
      'Berhasil menambahkan salinan "${source.name}". Anda dapat menambahkan elemen variabel ini sebanyak yang diinginkan!',
      snackPosition: SnackPosition.TOP,
      margin: const EdgeInsets.all(16),
      borderRadius: 12,
      backgroundColor: Colors.indigo.withValues(alpha: 0.95),
      colorText: Colors.white,
      duration: const Duration(seconds: 2),
    );
  }

  void updateThreshold(int threshold) {
    if (selectedElement == null || isLocked.value) return;
    updateSelectedElement(selectedElement!.copyWith(
      threshold: threshold.clamp(0, 255),
    ));
  }

  void updateRotation(int degrees) {
    if (selectedElement == null || isLocked.value) return;
    updateSelectedElement(selectedElement!.copyWith(
      rotation: degrees % 360,
    ));
  }

  void setColorMode(String mode) {
    if (selectedElement == null || isLocked.value) return;
    updateSelectedElement(selectedElement!.copyWith(
      colorMode: mode,
      invert: mode == 'inverted',
    ));
  }

  void toggleInvert() {
    if (selectedElement == null || isLocked.value) return;
    final newMode = selectedElement!.colorMode == 'inverted' ? 'normal' : 'inverted';
    setColorMode(newMode);
  }

  void toggleBold() {
    if (selectedElement == null || isLocked.value) return;
    updateSelectedElement(selectedElement!.copyWith(
      isBold: !selectedElement!.isBold,
    ));
  }

  void deleteSelected() {
    if (selectedIndex.value >= 0 && selectedIndex.value < elements.length) {
      elements.removeAt(selectedIndex.value);
      selectedIndex.value = -1;
      saveLayout(showSnackbar: false);
    }
  }

  void addElement(CanvasElement element) {
    elements.add(element);
    selectedIndex.value = elements.length - 1;
    refreshImageBitmaps();
    saveLayout(showSnackbar: false);
  }

  Future<void> refreshImageBitmaps() async {
    for (final el in elements) {
      if (el.type == CanvasElementType.image) {
        if (el.variableKey == 'maps_icon') {
          if (isRealtimeData.value && mapsIcon.value != null && mapsIcon.value!.isNotEmpty) {
            final bitmap = await OledCanvasService.processToMonochromeBitmap(
              mapsIcon.value!,
              targetWidth: el.width,
              targetHeight: el.height,
              threshold: el.threshold,
              colorMode: el.colorMode,
              invert: el.invert,
            );
            imageBitmaps[el.id] = bitmap;
          } else {
            imageBitmaps[el.id] = OledCanvasService.getSampleTurnArrow(
              el.width,
              el.height,
              invert: el.colorMode == 'inverted',
            );
          }
        } else if (el.variableKey == 'media_art') {
          if (isRealtimeData.value && mediaLargeIcon.value != null && mediaLargeIcon.value!.isNotEmpty) {
            final graphicSettings = Get.isRegistered<GraphicSettingsService>()
                ? Get.find<GraphicSettingsService>()
                : null;
            final bitmap = await OledCanvasService.processToMonochromeBitmap(
              mediaLargeIcon.value!,
              targetWidth: el.width,
              targetHeight: el.height,
              threshold: el.threshold,
              colorMode: el.colorMode,
              invert: el.invert,
              enableDithering: graphicSettings?.enableDithering.value ?? true,
            );
            imageBitmaps[el.id] = bitmap;
          } else {
            imageBitmaps[el.id] = OledCanvasService.getSampleMusicNote(
              el.width,
              el.height,
              invert: el.colorMode == 'inverted',
            );
          }
        }
      }
    }
  }

  String resolveText(CanvasElement element) {
    String text = _resolveRawText(element);
    if (element.maxWords > 0) {
      final words = text.trim().split(RegExp(r'\s+'));
      if (words.length > element.maxWords) {
        text = words.take(element.maxWords).join(' ');
      }
    }
    return text;
  }

  String _resolveRawText(CanvasElement element) {
    if (element.variableKey == 'static_text') {
      return element.customText.isNotEmpty ? element.customText : element.name;
    }

    if (isRealtimeData.value) {
      // 1. Data Realtime dari Sensor & Notification Service
      switch (element.variableKey) {
        case 'maps_title':
          return mapsTitle.value.isNotEmpty
              ? mapsTitle.value
              : (isMapsNavigating.value ? 'Navigasi Aktif' : 'Maps Standby');
        case 'maps_content':
          return mapsContent.value.isNotEmpty
              ? mapsContent.value
              : (isMapsNavigating.value ? '' : 'Buka Google Maps');
        case 'maps_status':
          return _notificationService.mapsStatus.value;
        case 'maps_package':
          return _notificationService.mapsPackageName.value.isNotEmpty
              ? _notificationService.mapsPackageName.value
              : 'com.google.android.apps.maps';
        case 'media_title':
          return mediaTitle.value.isNotEmpty
              ? mediaTitle.value
              : (isPlaying.value ? 'Playing Audio' : 'Tidak Ada Media');
        case 'media_artist':
          return mediaArtist.value.isNotEmpty ? mediaArtist.value : '';
        case 'media_album':
          return mediaAlbum.value.isNotEmpty ? mediaAlbum.value : '';
        case 'media_time':
          return _notificationService.formatDuration(mediaPositionMs.value);
        case 'media_duration':
          return _notificationService.formatDuration(mediaDurationMs.value);
        case 'media_time_duration':
          final pos = _notificationService.formatDuration(mediaPositionMs.value);
          final dur = _notificationService.formatDuration(mediaDurationMs.value);
          return '$pos / $dur';
        case 'media_package':
          return _notificationService.mediaPackageName.value.isNotEmpty
              ? _notificationService.mediaPackageName.value
              : 'com.spotify.music';
        case 'clock':
          return currentTime.value;
        case 'battery_percent':
          return '${phoneBatteryPercentage.value}%';
        case 'esp_battery_percent':
          return '${espBatteryPercentage.value}%';
        case 'connection_status':
          return 'Connected';
        case 'service_status':
          return _notificationService.serviceStatusMsg.value;
        default:
          return element.customText.isNotEmpty ? element.customText : element.name;
      }
    } else {
      // 2. Data Mock / Simulasi Contoh untuk kemudahan Desain
      switch (element.variableKey) {
        case 'maps_title':
          return 'Belok Kanan (200m)';
        case 'maps_content':
          return 'Jl. Jenderal Sudirman Kav. 52-53 Jakarta Pusat';
        case 'maps_status':
          return 'Navigasi Sedang Berjalan';
        case 'maps_package':
          return 'com.google.android.apps.maps';
        case 'media_title':
          return 'Bohemian Rhapsody - 2011 Remaster';
        case 'media_artist':
          return 'Queen ft. Freddie Mercury';
        case 'media_album':
          return 'A Night at the Opera (Deluxe Edition)';
        case 'media_time':
          return '02:15';
        case 'media_duration':
          return '05:55';
        case 'media_time_duration':
          return '02:15 / 05:55';
        case 'media_package':
          return 'com.spotify.music';
        case 'clock':
          return currentTime.value.isNotEmpty ? currentTime.value : '10:45';
        case 'battery_percent':
          return '85%';
        case 'esp_battery_percent':
          return '72%';
        case 'connection_status':
          return 'Connected';
        case 'service_status':
          return 'Service Running';
        default:
          return element.customText.isNotEmpty ? element.customText : element.name;
      }
    }
  }

  Future<Uint8List> generateSsd1306Buffer() async {
    final graphicSettings = Get.isRegistered<GraphicSettingsService>()
        ? Get.find<GraphicSettingsService>()
        : null;

    final String fontEngine = graphicSettings?.fontEngine.value ?? 'pixel';
    final int scaleFactor = (fontEngine == 'supersampling')
        ? (graphicSettings?.supersamplingScale.value ?? 2).clamp(2, 4)
        : 1;

    final recorder = ui.PictureRecorder();
    final canvas = Canvas(
      recorder,
      Rect.fromLTWH(0, 0, (128 * scaleFactor).toDouble(), (64 * scaleFactor).toDouble()),
    );

    if (scaleFactor > 1) {
      canvas.scale(scaleFactor.toDouble(), scaleFactor.toDouble());
    }

    // Latar hitam murni
    canvas.drawRect(
      const Rect.fromLTWH(0, 0, 128, 64),
      Paint()..color = const Color(0xFF000000),
    );

    final bool enableAntiAlias = graphicSettings?.textAntiAlias.value ?? false;
    final whitePaint = Paint()
      ..color = const Color(0xFFFFFFFF)
      ..isAntiAlias = enableAntiAlias;

    final String smallFontThickness = graphicSettings?.fontThickness.value ?? 'normal';

    for (final el in elements) {
      if (!el.isVisible) continue;

      if (el.type == CanvasElementType.text) {
        final text = resolveText(el);
        final double clipWidth = (el.width >= 16 ? el.width : (128 - el.x)).toDouble();

        if (fontEngine == 'pixel') {
          // ==========================================
          // TEKNIK 1: BITMAP PIXEL-PERFECT FONT (5x7)
          // 1-bit native, persis seperti icon & album art!
          // Bebas bleeding 100%!
          // ==========================================
          final double pScale = (el.fontSize >= 13) ? 2.0 : 1.0;
          final double textPixelWidth = OledPixelFont.measureTextWidth(text, scale: pScale);

          if (el.isMarquee && textPixelWidth > clipWidth) {
            final double gap = 16.0;
            final double totalDistance = textPixelWidth + gap;
            final double scrollOffset = (marqueeTick.value * 1.5) % totalDistance;

            canvas.save();
            canvas.clipRect(Rect.fromLTWH(
              el.x.toDouble(),
              el.y.toDouble(),
              clipWidth,
              OledPixelFont.measureTextHeight(scale: pScale) + 2.0,
            ));
            OledPixelFont.drawText(
              canvas,
              text,
              el.x.toDouble() - scrollOffset,
              el.y.toDouble(),
              whitePaint,
              scale: pScale,
            );
            OledPixelFont.drawText(
              canvas,
              text,
              el.x.toDouble() - scrollOffset + totalDistance,
              el.y.toDouble(),
              whitePaint,
              scale: pScale,
            );
            canvas.restore();
          } else {
            OledPixelFont.drawText(
              canvas,
              text,
              el.x.toDouble(),
              el.y.toDouble(),
              whitePaint,
              scale: pScale,
              maxPixelWidth: clipWidth,
            );
          }
        } else {
          // ==========================================
          // TEKNIK 2: HD VECTOR SUPERSAMPLING (2x / 4x)
          // ==========================================
          FontWeight weight;
          if (el.isBold) {
            weight = FontWeight.bold;
          } else if (el.fontSize <= 9) {
            if (smallFontThickness == 'bold') {
              weight = FontWeight.bold;
            } else if (smallFontThickness == 'medium') {
              weight = FontWeight.w500;
            } else {
              weight = FontWeight.normal; // Normal w400: razor-sharp, zero bleeding!
            }
          } else {
            weight = FontWeight.normal;
          }

          final textSpan = TextSpan(
            text: text,
            style: TextStyle(
              color: const Color(0xFFFFFFFF),
              fontSize: el.fontSize.toDouble(),
              fontWeight: weight,
              fontFamily: 'monospace',
            ),
          );
          final tp = TextPainter(
            text: textSpan,
            textDirection: TextDirection.ltr,
            maxLines: 1,
          );
          tp.layout();

          final double textWidth = tp.width;

          if (el.isMarquee && textWidth > clipWidth) {
            final double gap = 16.0;
            final double totalDistance = textWidth + gap;
            final double scrollOffset = (marqueeTick.value * 1.5) % totalDistance;

            canvas.save();
            canvas.clipRect(Rect.fromLTWH(
              el.x.toDouble(),
              el.y.toDouble(),
              clipWidth,
              tp.height + 2,
            ));
            tp.paint(canvas, Offset(el.x.toDouble() - scrollOffset, el.y.toDouble()));
            tp.paint(canvas, Offset(el.x.toDouble() - scrollOffset + totalDistance, el.y.toDouble()));
            canvas.restore();
          } else {
            if (el.width >= 16) {
              canvas.save();
              canvas.clipRect(Rect.fromLTWH(
                el.x.toDouble(),
                el.y.toDouble(),
                clipWidth,
                tp.height + 2,
              ));
              tp.paint(canvas, Offset(el.x.toDouble(), el.y.toDouble()));
              canvas.restore();
            } else {
              tp.paint(canvas, Offset(el.x.toDouble(), el.y.toDouble()));
            }
          }
        }
      } else if (el.type == CanvasElementType.image) {
        final bitmap = imageBitmaps[el.id] ??
            OledCanvasService.getSampleTurnArrow(el.width, el.height);
        for (int py = 0; py < el.height; py++) {
          for (int px = 0; px < el.width; px++) {
            final idx = py * el.width + px;
            if (idx < bitmap.length && bitmap[idx]) {
              canvas.drawRect(
                Rect.fromLTWH((el.x + px).toDouble(), (el.y + py).toDouble(), 1, 1),
                whitePaint,
              );
            }
          }
        }
      } else if (el.type == CanvasElementType.shape) {
        if (el.variableKey == 'line') {
          final double lw = el.width.toDouble();
          final double lh = el.height.toDouble().clamp(1.0, 6.0);
          if (el.rotation != 0) {
            canvas.save();
            canvas.translate(el.x.toDouble() + lw / 2, el.y.toDouble() + lh / 2);
            canvas.rotate(el.rotation * math.pi / 180);
            canvas.drawRect(Rect.fromCenter(center: Offset.zero, width: lw, height: lh), whitePaint);
            canvas.restore();
          } else {
            canvas.drawRect(
              Rect.fromLTWH(el.x.toDouble(), el.y.toDouble(), lw, lh),
              whitePaint,
            );
          }
        } else if (el.variableKey == 'battery_icon' || el.variableKey == 'esp_battery_icon') {
          final int batteryLevel = el.variableKey == 'battery_icon'
              ? (isRealtimeData.value ? phoneBatteryPercentage.value : 85)
              : (isRealtimeData.value ? espBatteryPercentage.value : 72);
          final double bw = el.width.toDouble().clamp(10.0, 36.0);
          final double bh = el.height.toDouble().clamp(6.0, 20.0);
          final double capW = 2.0;
          final double bodyW = bw - capW;

          canvas.save();
          if (el.rotation != 0) {
            canvas.translate(el.x.toDouble() + bw / 2, el.y.toDouble() + bh / 2);
            canvas.rotate(el.rotation * math.pi / 180);
            canvas.translate(-bw / 2, -bh / 2);
          } else {
            canvas.translate(el.x.toDouble(), el.y.toDouble());
          }

          // Bodi baterai pixel-aligned
          canvas.drawRect(Rect.fromLTWH(0, 0, bodyW, 1.0), whitePaint);
          canvas.drawRect(Rect.fromLTWH(0, bh - 1.0, bodyW, 1.0), whitePaint);
          canvas.drawRect(Rect.fromLTWH(0, 0, 1.0, bh), whitePaint);
          canvas.drawRect(Rect.fromLTWH(bodyW - 1.0, 0, 1.0, bh), whitePaint);

          // Kepala kutub baterai
          final double capH = (bh * 0.4).clamp(2.0, bh - 2);
          final double capY = ((bh - capH) / 2).floorToDouble();
          canvas.drawRect(Rect.fromLTWH(bodyW, capY, capW, capH), whitePaint);

          // Isi persentase baterai
          final double maxFillW = (bodyW - 4.0).clamp(1.0, bodyW);
          final double fillFraction = (batteryLevel / 100.0).clamp(0.0, 1.0);
          final double currentFillW = (maxFillW * fillFraction).floorToDouble();
          if (currentFillW > 0 && bh > 4.0) {
            canvas.drawRect(
              Rect.fromLTWH(2.0, 2.0, currentFillW, bh - 4.0),
              whitePaint,
            );
          }
          canvas.restore();
        } else if (el.variableKey == 'progress_bar') {
          final double px = el.x.toDouble();
          final double py = el.y.toDouble();
          final double pw = el.width.toDouble();
          final double ph = el.height.toDouble();

          if (ph <= 3) {
            // Garis batas atas
            canvas.drawRect(Rect.fromLTWH(px, py, pw, 1.0), whitePaint);
            // Garis batas bawah jika tinggi >= 2
            if (ph >= 2) {
              canvas.drawRect(Rect.fromLTWH(px, py + ph - 1.0, pw, 1.0), whitePaint);
            }
            // Isi progress
            final double fillW = ((pw - 2.0) * currentProgressRatio).clamp(0.0, pw - 2.0);
            if (fillW > 0 && ph >= 3) {
              canvas.drawRect(Rect.fromLTWH(px + 1.0, py + 1.0, fillW, 1.0), whitePaint);
            }
          } else {
            // Kotak outline pixel-aligned (tanpa subpixel blur)
            canvas.drawRect(Rect.fromLTWH(px, py, pw, 1.0), whitePaint);          // Garis atas
            canvas.drawRect(Rect.fromLTWH(px, py + ph - 1.0, pw, 1.0), whitePaint); // Garis bawah
            canvas.drawRect(Rect.fromLTWH(px, py, 1.0, ph), whitePaint);          // Garis kiri
            canvas.drawRect(Rect.fromLTWH(px + pw - 1.0, py, 1.0, ph), whitePaint); // Garis kanan

            // Isi progress
            final double fillW = ((pw - 2.0) * currentProgressRatio).clamp(0.0, pw - 2.0);
            if (fillW > 0) {
              canvas.drawRect(
                Rect.fromLTWH(px + 1.0, py + 1.0, fillW, ph - 2.0),
                whitePaint,
              );
            }
          }
        }
      }
    }

    final picture = recorder.endRecording();
    final image = await picture.toImage(128 * scaleFactor, 64 * scaleFactor);
    final byteData = await image.toByteData(format: ui.ImageByteFormat.rawRgba);
    picture.dispose();
    image.dispose();
    if (byteData == null) return Uint8List(1024);

    final buffer = OledCanvasService.convertRgbaToSsd1306Buffer(
      byteData,
      128 * scaleFactor,
      64 * scaleFactor,
      threshold: graphicSettings?.threshold.value ?? 110,
      contrast: graphicSettings?.contrast.value ?? 1.0,
      invert: graphicSettings?.invertDisplay.value ?? false,
      scaleFactor: scaleFactor,
    );
    lastBuffer.value = buffer;
    return buffer;
  }
}
