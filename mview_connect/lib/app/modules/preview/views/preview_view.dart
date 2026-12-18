import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:get/get.dart';
import '../controllers/preview_controller.dart';
import '../../../data/models/oled_canvas_model.dart';
import '../../../core/services/oled_canvas_service.dart';
import '../../../core/services/graphic_settings_service.dart';
import '../../../core/services/oled_pixel_font.dart';

class PreviewView extends GetView<PreviewController> {
  const PreviewView({super.key});

  static const double oledScale = 2.5; // 128 * 2.5 = 320 px, 64 * 2.5 = 160 px

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('OLED Canvas Studio'),
        actions: [
          // Tombol Kunci / Buka Kunci
          Obx(
            () => IconButton(
              tooltip: controller.isLocked.value ? 'Buka Kunci Kanvas' : 'Kunci Posisi Kanvas',
              icon: Icon(
                controller.isLocked.value ? Icons.lock_rounded : Icons.lock_open_rounded,
                color: controller.isLocked.value ? Colors.amber.shade700 : Colors.blue,
              ),
              onPressed: controller.toggleLock,
            ),
          ),
          // Tombol Kelola Template (Pilih, Simpan Baru, Hapus)
          IconButton(
            tooltip: 'Kelola Template',
            icon: const Icon(Icons.dashboard_customize_outlined, color: Colors.blue),
            onPressed: () => _showTemplateManagerDialog(context),
          ),
          // Tombol Simpan Layout Aktif
          IconButton(
            tooltip: 'Simpan Layout Aktif',
            icon: const Icon(Icons.save_rounded, color: Colors.blue),
            onPressed: () => controller.saveCurrentTemplate(),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
        children: [
          // 1. OLED Screen Simulation Bezel
          Center(child: _buildOledBezel(context)),
          const SizedBox(height: 14),

          // 2. Bar Status Template Aktif & Mode Realtime
          _buildStatusBar(context),
          const SizedBox(height: 16),

          // 3. Inspektor Elemen Terpilih (Hanya muncul jika dipilih & tidak dikunci)
          Obx(() {
            if (!controller.isLocked.value && controller.selectedElement != null) {
              return _buildElementInspector(context, controller.selectedElement!);
            }
            return const SizedBox.shrink();
          }),

          // 4. Daftar Lapisan Elemen (Layers Manager)
          _buildLayersManager(context),
          const SizedBox(height: 24),
        ],
      ),
      floatingActionButton: Obx(
        () => !controller.isLocked.value
            ? FloatingActionButton.extended(
                backgroundColor: Colors.blue,
                foregroundColor: Colors.white,
                icon: const Icon(Icons.add_rounded),
                label: const Text('Tambah Elemen'),
                onPressed: () => _showAddElementDialog(context),
              )
            : const SizedBox.shrink(),
      ),
    );
  }

  /// 1. Bezel Layar Fisik OLED 128x64
  Widget _buildOledBezel(BuildContext context) {
    return Container(
      width: (128 * oledScale) + 32,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF0F172A), // Dark slate chassis
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.25),
            blurRadius: 16,
            offset: const Offset(0, 8),
          ),
        ],
        border: Border.all(color: const Color(0xFF334155), width: 2),
      ),
      child: Column(
        children: [
          // Header Pin & Mode Indicator
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.memory, color: Color(0xFF64748B), size: 13),
                    SizedBox(width: 4),
                    Text(
                      'SSD1306 OLED',
                      style: TextStyle(
                        color: Color(0xFF94A3B8),
                        fontSize: 9.5,
                        fontWeight: FontWeight.bold,
                        letterSpacing: 0.5,
                      ),
                    ),
                  ],
                ),
                Obx(
                  () => Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      InkWell(
                        onTap: () {
                          controller.oledColor.value =
                              controller.oledColor.value == 'cyan' ? 'white' : 'cyan';
                        },
                        borderRadius: BorderRadius.circular(4),
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
                          decoration: BoxDecoration(
                            color: controller.oledColor.value == 'cyan'
                                ? Colors.cyan.withValues(alpha: 0.2)
                                : Colors.white.withValues(alpha: 0.1),
                            borderRadius: BorderRadius.circular(4),
                            border: Border.all(
                              color: controller.oledColor.value == 'cyan' ? Colors.cyan : Colors.white54,
                              width: 0.8,
                            ),
                          ),
                          child: Text(
                            controller.oledColor.value == 'cyan' ? 'CYAN' : 'PUTIH',
                            style: TextStyle(
                              fontSize: 8,
                              color: controller.oledColor.value == 'cyan' ? Colors.cyanAccent : Colors.white,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 4),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
                        decoration: BoxDecoration(
                          color: controller.isRealtimeData.value
                              ? const Color(0xFF0F766E).withValues(alpha: 0.2)
                              : Colors.grey.withValues(alpha: 0.2),
                          borderRadius: BorderRadius.circular(4),
                          border: Border.all(
                            color: controller.isRealtimeData.value
                                ? const Color(0xFF14B8A6)
                                : Colors.grey,
                            width: 0.8,
                          ),
                        ),
                        child: Text(
                          controller.isRealtimeData.value ? '● LIVE' : 'MOCK',
                          style: TextStyle(
                            fontSize: 8,
                            color: controller.isRealtimeData.value
                                ? const Color(0xFF2DD4BF)
                                : Colors.grey.shade400,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                      ),
                      const SizedBox(width: 4),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
                        decoration: BoxDecoration(
                          color: controller.isLocked.value
                              ? Colors.amber.withValues(alpha: 0.2)
                              : Colors.blue.withValues(alpha: 0.2),
                          borderRadius: BorderRadius.circular(4),
                        ),
                        child: Text(
                          controller.isLocked.value ? 'KUNCI' : 'EDIT',
                          style: TextStyle(
                            fontSize: 8,
                            color: controller.isLocked.value ? Colors.amber : Colors.blueAccent,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          // Area Screen Layar OLED 128x64
          GestureDetector(
            onTapDown: (details) {
              if (controller.isLocked.value) return;
              final tapX = (details.localPosition.dx / oledScale).floor();
              final tapY = (details.localPosition.dy / oledScale).floor();

              for (int i = controller.elements.length - 1; i >= 0; i--) {
                final el = controller.elements[i];
                if (!el.isVisible) continue;
                int w = el.width;
                int h = el.height;
                if (el.type == CanvasElementType.text) {
                  w = (el.width >= 16)
                      ? el.width
                      : (controller.resolveText(el).length * el.fontSize * 0.6).toInt().clamp(10, 128);
                  h = el.fontSize + 4;
                }
                if (tapX >= el.x && tapX <= el.x + w && tapY >= el.y && tapY <= el.y + h) {
                  controller.selectElement(i);
                  return;
                }
              }
              controller.selectElement(-1);
            },
            onPanUpdate: (details) {
              if (controller.isLocked.value || controller.selectedElement == null) return;
              final deltaX = (details.delta.dx / oledScale).round();
              final deltaY = (details.delta.dy / oledScale).round();
              if (deltaX != 0 || deltaY != 0) {
                controller.moveSelected(deltaX, deltaY);
              }
            },
            child: Container(
              width: 128 * oledScale,
              height: 64 * oledScale,
              decoration: BoxDecoration(
                color: Colors.black,
                borderRadius: BorderRadius.circular(6),
                border: Border.all(color: const Color(0xFF1E293B), width: 1.5),
              ),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(4),
                child: Obx(
                  () => CustomPaint(
                    painter: _OledCanvasPainter(
                      elements: controller.elements.toList(),
                      selectedElement: controller.selectedElement,
                      selectedIndex: controller.selectedIndex.value,
                      isLocked: controller.isLocked.value,
                      imageBitmaps: controller.imageBitmaps,
                      oledColor: controller.oledColor.value,
                      resolveText: controller.resolveText,
                      scale: oledScale,
                      progressRatio: controller.currentProgressRatio,
                      marqueeTick: controller.marqueeTick.value,
                      batteryPercentage: controller.phoneBatteryPercentage.value,
                      espBatteryPercentage: controller.espBatteryPercentage.value,
                      isRealtimeData: controller.isRealtimeData.value,
                    ),
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: 6),
          // Indikator Dimensi Native
          const Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text('(0,0)', style: TextStyle(color: Color(0xFF475569), fontSize: 9)),
              Flexible(
                child: Text(
                  'Resolusi: 128 × 64 px',
                  style: TextStyle(color: Color(0xFF475569), fontSize: 9),
                  textAlign: TextAlign.center,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              Text('(127,63)', style: TextStyle(color: Color(0xFF475569), fontSize: 9)),
            ],
          ),
        ],
      ),
    );
  }

  /// 2. Bar Status Template Aktif & Toggle Mode Realtime (Switch)
  Widget _buildStatusBar(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(14),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.02),
            blurRadius: 8,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          // Nama Template Aktif
          Expanded(
            child: Row(
              children: [
                const Icon(Icons.style_outlined, size: 16, color: Colors.blue),
                const SizedBox(width: 8),
                Expanded(
                  child: Obx(
                    () => Text(
                      'Template: ${controller.activeTemplateName.value}',
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.bold,
                        color: Color(0xFF1E293B),
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 6),
          // Toggle Realtime Data menggunakan Switch
          Obx(
            () => Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 7,
                      height: 7,
                      decoration: BoxDecoration(
                        color: controller.isRealtimeData.value ? Colors.green : Colors.grey,
                        shape: BoxShape.circle,
                      ),
                    ),
                    const SizedBox(width: 5),
                    Text(
                      controller.isRealtimeData.value ? 'Realtime' : 'Mock',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w600,
                        color: controller.isRealtimeData.value
                            ? const Color(0xFF0F766E)
                            : Colors.grey.shade600,
                      ),
                    ),
                  ],
                ),
                const SizedBox(width: 2),
                Transform.scale(
                  scale: 0.85,
                  child: Switch(
                    value: controller.isRealtimeData.value,
                    activeThumbColor: const Color(0xFF0F766E),
                    onChanged: (val) => controller.toggleRealtimeData(),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  /// 3. Inspektor Elemen Terpilih
  Widget _buildElementInspector(BuildContext context, CanvasElement el) {
    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.blue.withValues(alpha: 0.3), width: 1.5),
        boxShadow: [
          BoxShadow(
            color: Colors.blue.withValues(alpha: 0.06),
            blurRadius: 12,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Header Inspektor
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Row(
                  children: [
                    const Icon(Icons.tune_rounded, color: Colors.blue, size: 20),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        el.name,
                        style: const TextStyle(fontSize: 14, fontWeight: FontWeight.bold),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  IconButton(
                    tooltip: 'Duplikat Elemen',
                    visualDensity: VisualDensity.compact,
                    constraints: const BoxConstraints.tightFor(width: 32, height: 32),
                    padding: EdgeInsets.zero,
                    icon: const Icon(Icons.copy_rounded, color: Colors.indigo, size: 18),
                    onPressed: controller.duplicateSelected,
                  ),
                  const SizedBox(width: 2),
                  IconButton(
                    tooltip: 'Hapus Elemen',
                    visualDensity: VisualDensity.compact,
                    constraints: const BoxConstraints.tightFor(width: 32, height: 32),
                    padding: EdgeInsets.zero,
                    icon: const Icon(Icons.delete_outline_rounded, color: Colors.redAccent, size: 18),
                    onPressed: controller.deleteSelected,
                  ),
                  const SizedBox(width: 2),
                  IconButton(
                    tooltip: 'Tutup Inspektor',
                    visualDensity: VisualDensity.compact,
                    constraints: const BoxConstraints.tightFor(width: 32, height: 32),
                    padding: EdgeInsets.zero,
                    icon: const Icon(Icons.close_rounded, size: 18, color: Colors.grey),
                    onPressed: () => controller.selectElement(-1),
                  ),
                ],
              ),
            ],
          ),
          const Divider(height: 1),
          const SizedBox(height: 14),

          // Pengaturan Posisi X dan Y
          Row(
            children: [
              Expanded(
                child: _buildStepperControl(
                  label: 'Posisi X (0-127)',
                  value: el.x,
                  min: 0,
                  max: 127,
                  onChanged: (newVal) => controller.updatePosition(newVal, el.y),
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: _buildStepperControl(
                  label: 'Posisi Y (0-63)',
                  value: el.y,
                  min: 0,
                  max: 63,
                  onChanged: (newVal) => controller.updatePosition(el.x, newVal),
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),

          // Pengaturan Khusus Teks
          if (el.type == CanvasElementType.text) ...[
            Row(
              children: [
                Expanded(
                  child: _buildStepperControl(
                    label: 'Ukuran Font (px)',
                    value: el.fontSize,
                    min: 6,
                    max: 28,
                    onChanged: (newVal) => controller.updateFontSize(newVal),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text('Teks Bold', style: TextStyle(fontSize: 11, color: Colors.grey)),
                      Switch(
                        value: el.isBold,
                        onChanged: (val) => controller.toggleBold(),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            // Pengaturan Batas Jumlah Kata & Running Text (Marquee)
            Row(
              children: [
                Expanded(
                  child: _buildWordLimitControl(
                    label: 'Batas Kata',
                    value: el.maxWords,
                    onChanged: (newVal) => controller.updateMaxWords(newVal),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Running Text (Marquee)',
                        style: TextStyle(fontSize: 11, color: Colors.grey),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      const SizedBox(height: 6),
                      Row(
                        children: [
                          Transform.scale(
                            scale: 0.85,
                            child: Switch(
                              value: el.isMarquee,
                              activeThumbColor: Colors.blueAccent,
                              onChanged: (val) => controller.toggleMarquee(),
                            ),
                          ),
                          const SizedBox(width: 2),
                          Flexible(
                            child: Text(
                              el.isMarquee ? 'Aktif' : 'Mati',
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.bold,
                                color: el.isMarquee ? Colors.blue : Colors.grey,
                              ),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            _buildStepperControl(
              label: el.isMarquee ? 'Lebar Area Running Text (W)' : 'Batas Lebar Teks (W)',
              value: (el.width >= 16 ? el.width : (128 - el.x)).clamp(16, 128),
              min: 16,
              max: 128,
              onChanged: (newVal) => controller.updateSize(newVal, el.height),
            ),
            const SizedBox(height: 4),
            Text(
              el.isMarquee
                  ? '💡 Teks otomatis berjalan (scroll horizontal) mulus di layar.'
                  : '💡 Membatasi batas lebar teks agar rapi dan tidak menabrak elemen lain di kanvas.',
              style: const TextStyle(fontSize: 10, color: Colors.blueGrey),
            ),
            if (el.variableKey == 'static_text') ...[
              const SizedBox(height: 12),
              TextField(
                decoration: InputDecoration(
                  labelText: 'Isi Teks Statis',
                  contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(8)),
                ),
                controller: TextEditingController(text: el.customText),
                onSubmitted: (val) {
                  controller.updateSelectedElement(el.copyWith(customText: val));
                },
              ),
            ],
          ],

          // Pengaturan Khusus Gambar / Ikon (Resize, Grayscale Threshold, Invert)
          if (el.type == CanvasElementType.image) ...[
            Row(
              children: [
                Expanded(
                  child: _buildStepperControl(
                    label: 'Lebar Gambar (W)',
                    value: el.width,
                    min: 8,
                    max: 64,
                    onChanged: (newVal) => controller.updateSize(newVal, el.height),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: _buildStepperControl(
                    label: 'Tinggi Gambar (H)',
                    value: el.height,
                    min: 8,
                    max: 64,
                    onChanged: (newVal) => controller.updateSize(el.width, newVal),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 14),
            // Slider Grayscale Threshold (0 - 255)
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text('Threshold Grayscale -> Hitam-Putih:', style: TextStyle(fontSize: 11, color: Colors.grey)),
                    Text('${el.threshold}', style: const TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.blue)),
                  ],
                ),
                Slider(
                  value: el.threshold.toDouble(),
                  min: 0,
                  max: 255,
                  divisions: 255,
                  onChanged: (val) => controller.updateThreshold(val.toInt()),
                ),
              ],
            ),
            const SizedBox(height: 10),
            const Text(
              'Mode Warna / Binarisasi:',
              style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFF334155)),
            ),
            const SizedBox(height: 6),
            Container(
              decoration: BoxDecoration(
                color: const Color(0xFFF1F5F9),
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: Colors.grey.shade300),
              ),
              padding: const EdgeInsets.all(3),
              child: Row(
                children: [
                  Expanded(
                    child: _buildColorModeSegment(
                      title: 'Auto',
                      icon: Icons.auto_awesome,
                      isSelected: el.colorMode == 'auto',
                      badge: 'Rekomendasi',
                      onTap: () => controller.setColorMode('auto'),
                    ),
                  ),
                  Expanded(
                    child: _buildColorModeSegment(
                      title: 'Normal',
                      icon: Icons.light_mode_outlined,
                      isSelected: el.colorMode == 'normal',
                      onTap: () => controller.setColorMode('normal'),
                    ),
                  ),
                  Expanded(
                    child: _buildColorModeSegment(
                      title: 'Inverted',
                      icon: Icons.invert_colors,
                      isSelected: el.colorMode == 'inverted',
                      onTap: () => controller.setColorMode('inverted'),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 8),
            // Penjelasan cerdas mode warna
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
              decoration: BoxDecoration(
                color: el.colorMode == 'auto'
                    ? const Color(0xFFEFF6FF)
                    : el.colorMode == 'inverted'
                        ? const Color(0xFFFEF3C7)
                        : const Color(0xFFF8FAFC),
                borderRadius: BorderRadius.circular(8),
                border: Border.all(
                  color: el.colorMode == 'auto'
                      ? Colors.blue.shade200
                      : el.colorMode == 'inverted'
                          ? Colors.amber.shade300
                          : Colors.grey.shade300,
                ),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    el.colorMode == 'auto'
                        ? Icons.auto_awesome
                        : el.colorMode == 'inverted'
                            ? Icons.swap_horiz_rounded
                            : Icons.check_circle_outline,
                    size: 14,
                    color: el.colorMode == 'auto'
                        ? Colors.blue.shade700
                        : el.colorMode == 'inverted'
                            ? Colors.amber.shade900
                            : Colors.grey.shade700,
                  ),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(
                      el.colorMode == 'auto'
                          ? 'Auto (Cerdas): Otomatis mendeteksi ikon Maps yang berwarna hitam karena HP dalam Dark Mode, lalu membalikkan panahnya menjadi putih di OLED tanpa merusak transparansi latar.'
                          : el.colorMode == 'inverted'
                              ? 'Inverted: Membalikkan kecerahan (pixel gelap menjadi putih menyala, pixel terang menjadi hitam).'
                              : 'Normal: Binarisasi standar (pixel terang menjadi putih menyala, pixel gelap menjadi hitam).',
                      style: TextStyle(
                        fontSize: 10.5,
                        height: 1.35,
                        color: el.colorMode == 'auto'
                            ? Colors.blue.shade900
                            : el.colorMode == 'inverted'
                                ? Colors.amber.shade900
                                : Colors.grey.shade800,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],

          // Pengaturan Khusus Shape
          if (el.type == CanvasElementType.shape) ...[
            Row(
              children: [
                Expanded(
                  child: _buildStepperControl(
                    label: el.variableKey == 'line'
                        ? 'Panjang Garis'
                        : (el.variableKey == 'battery_icon' || el.variableKey == 'esp_battery_icon')
                            ? 'Lebar Ikon (W)'
                            : 'Panjang/Lebar (W)',
                    value: el.width,
                    min: (el.variableKey == 'battery_icon' || el.variableKey == 'esp_battery_icon') ? 12 : 2,
                    max: 128,
                    onChanged: (newVal) => controller.updateSize(newVal, el.height),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: _buildStepperControl(
                    label: el.variableKey == 'line'
                        ? 'Ketebalan Garis'
                        : (el.variableKey == 'battery_icon' || el.variableKey == 'esp_battery_icon')
                            ? 'Tinggi Ikon (H)'
                            : 'Tebal/Tinggi (H)',
                    value: el.height,
                    min: 1,
                    max: (el.variableKey == 'battery_icon' || el.variableKey == 'esp_battery_icon') ? 24 : 20,
                    onChanged: (newVal) => controller.updateSize(el.width, newVal),
                  ),
                ),
              ],
            ),
            if (el.variableKey == 'line') ...[
              const SizedBox(height: 14),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Rotasi / Orientasi Garis',
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.bold,
                      color: Color(0xFF1E293B),
                    ),
                  ),
                  Text(
                    '${el.rotation}°',
                    style: const TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.bold,
                      color: Colors.blue,
                      fontFamily: 'monospace',
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      style: OutlinedButton.styleFrom(
                        backgroundColor: el.rotation == 0 ? const Color(0xFFEFF6FF) : Colors.white,
                        side: BorderSide(color: el.rotation == 0 ? Colors.blue : Colors.grey.shade300),
                        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 8),
                        visualDensity: VisualDensity.compact,
                      ),
                      onPressed: () => controller.updateRotation(0),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(
                            Icons.horizontal_rule_rounded,
                            size: 16,
                            color: el.rotation == 0 ? Colors.blue : Colors.grey.shade700,
                          ),
                          const SizedBox(width: 4),
                          Flexible(
                            child: Text(
                              '0° Horiz',
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: el.rotation == 0 ? FontWeight.bold : FontWeight.normal,
                                color: el.rotation == 0 ? Colors.blue.shade800 : Colors.grey.shade800,
                              ),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: 6),
                  Expanded(
                    child: OutlinedButton(
                      style: OutlinedButton.styleFrom(
                        backgroundColor: el.rotation == 90 ? const Color(0xFFEFF6FF) : Colors.white,
                        side: BorderSide(color: el.rotation == 90 ? Colors.blue : Colors.grey.shade300),
                        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 8),
                        visualDensity: VisualDensity.compact,
                      ),
                      onPressed: () => controller.updateRotation(90),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(
                            Icons.more_vert_rounded,
                            size: 16,
                            color: el.rotation == 90 ? Colors.blue : Colors.grey.shade700,
                          ),
                          const SizedBox(width: 4),
                          Flexible(
                            child: Text(
                              '90° Vert',
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: el.rotation == 90 ? FontWeight.bold : FontWeight.normal,
                                color: el.rotation == 90 ? Colors.blue.shade800 : Colors.grey.shade800,
                              ),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: 6),
                  IconButton.filledTonal(
                    tooltip: 'Putar +45°',
                    visualDensity: VisualDensity.compact,
                    constraints: const BoxConstraints.tightFor(width: 36, height: 36),
                    padding: EdgeInsets.zero,
                    icon: const Icon(Icons.rotate_right_rounded, size: 18),
                    onPressed: () => controller.updateRotation((el.rotation + 45) % 360),
                  ),
                ],
              ),
            ],
            if (el.variableKey == 'battery_icon' || el.variableKey == 'esp_battery_icon') ...[
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: const Color(0xFFF0FDF4),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: Colors.green.shade200),
                ),
                child: Row(
                  children: [
                    const Icon(Icons.battery_charging_full_rounded, size: 16, color: Colors.green),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        el.variableKey == 'battery_icon'
                            ? 'Ikon baterai OLED dinamis (Smartphone): Level terisi proporsional mengikuti daya baterai HP.'
                            : 'Ikon baterai OLED dinamis (ESP32): Level terisi proporsional mengikuti data daya baterai dari modul ESP32.',
                        style: const TextStyle(fontSize: 10.5, color: Color(0xFF14532D)),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ],
        ],
      ),
    );
  }

  /// 5. Daftar Lapisan Elemen (Layers Manager)
  Widget _buildLayersManager(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.03),
            blurRadius: 10,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.all(16.0),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  'Elemen di Kanvas (Layers)',
                  style: TextStyle(fontSize: 14, fontWeight: FontWeight.bold),
                ),
                Obx(
                  () => Text(
                    '${controller.elements.length} Elemen',
                    style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                  ),
                ),
              ],
            ),
          ),
          const Divider(height: 1),
          Obx(
            () => ListView.separated(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: controller.elements.length,
              separatorBuilder: (_, __) => const Divider(height: 1),
              itemBuilder: (context, index) {
                final el = controller.elements[index];
                final isSelected = controller.selectedIndex.value == index;
                return ListTile(
                  selected: isSelected,
                  selectedTileColor: Colors.blue.withValues(alpha: 0.06),
                  leading: Icon(
                    el.type == CanvasElementType.image
                        ? Icons.image_outlined
                        : el.type == CanvasElementType.shape
                            ? Icons.line_weight
                            : Icons.text_fields_outlined,
                    color: isSelected ? Colors.blue : Colors.grey.shade700,
                  ),
                  title: Text(
                    el.name,
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: isSelected ? FontWeight.bold : FontWeight.w500,
                      color: isSelected ? Colors.blue : const Color(0xFF1E293B),
                    ),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  subtitle: Text(
                    'Posisi: (${el.x}, ${el.y}) • ${el.type == CanvasElementType.image ? "${el.type.name.toUpperCase()} (${el.colorMode.toUpperCase()})" : el.type == CanvasElementType.text ? "${el.type.name.toUpperCase()}${el.maxWords > 0 ? ' [${el.maxWords} KATA]' : ''}${el.isMarquee ? ' [RUNNING]' : ''}" : el.type == CanvasElementType.shape ? "${el.type.name.toUpperCase()}${el.variableKey == 'line' ? ' [${el.rotation}°]' : ''}" : el.type.name.toUpperCase()}',
                    style: TextStyle(fontSize: 10.5, color: Colors.grey.shade600),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  trailing: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      IconButton(
                        tooltip: 'Duplikat Elemen',
                        visualDensity: VisualDensity.compact,
                        constraints: const BoxConstraints.tightFor(width: 30, height: 30),
                        padding: EdgeInsets.zero,
                        icon: const Icon(Icons.copy_rounded, size: 16, color: Colors.indigo),
                        onPressed: () => controller.duplicateElement(index),
                      ),
                      const SizedBox(width: 2),
                      IconButton(
                        visualDensity: VisualDensity.compact,
                        constraints: const BoxConstraints.tightFor(width: 30, height: 30),
                        padding: EdgeInsets.zero,
                        icon: Icon(
                          el.isVisible ? Icons.visibility_outlined : Icons.visibility_off_outlined,
                          size: 16,
                          color: el.isVisible ? Colors.grey.shade700 : Colors.grey.shade400,
                        ),
                        onPressed: () {
                          controller.updateSelectedElement(el.copyWith(isVisible: !el.isVisible));
                        },
                      ),
                      const SizedBox(width: 2),
                      IconButton(
                        visualDensity: VisualDensity.compact,
                        constraints: const BoxConstraints.tightFor(width: 30, height: 30),
                        padding: EdgeInsets.zero,
                        icon: const Icon(Icons.delete_outline_rounded, size: 16, color: Colors.redAccent),
                        onPressed: () {
                          controller.elements.removeAt(index);
                          if (controller.selectedIndex.value == index) {
                            controller.selectedIndex.value = -1;
                          }
                          controller.saveLayout(showSnackbar: false);
                        },
                      ),
                    ],
                  ),
                  onTap: () {
                    if (!controller.isLocked.value) {
                      controller.selectElement(index);
                    }
                  },
                );
              },
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildStepperControl({
    required String label,
    required int value,
    required int min,
    required int max,
    required ValueChanged<int> onChanged,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: const TextStyle(fontSize: 11, color: Colors.grey),
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
        ),
        const SizedBox(height: 6),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 2, vertical: 2),
          decoration: BoxDecoration(
            color: const Color(0xFFF8FAFC),
            borderRadius: BorderRadius.circular(8),
            border: Border.all(color: const Color(0xFFE2E8F0)),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              IconButton(
                visualDensity: VisualDensity.compact,
                icon: const Icon(Icons.remove, size: 16),
                onPressed: value > min ? () => onChanged(value - 1) : null,
              ),
              Flexible(
                child: Text(
                  '$value',
                  style: const TextStyle(fontSize: 13, fontWeight: FontWeight.bold, fontFamily: 'monospace'),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              IconButton(
                visualDensity: VisualDensity.compact,
                icon: const Icon(Icons.add, size: 16),
                onPressed: value < max ? () => onChanged(value + 1) : null,
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildWordLimitControl({
    required String label,
    required int value,
    required ValueChanged<int> onChanged,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Flexible(
              child: Text(
                label,
                style: const TextStyle(fontSize: 11, color: Colors.grey),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
            ),
            const SizedBox(width: 4),
            Text(
              value == 0 ? 'Semua' : '$value Kata',
              style: TextStyle(
                fontSize: 10.5,
                fontWeight: FontWeight.bold,
                color: value == 0 ? Colors.blue : Colors.indigo,
              ),
            ),
          ],
        ),
        const SizedBox(height: 6),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 2, vertical: 2),
          decoration: BoxDecoration(
            color: const Color(0xFFF8FAFC),
            borderRadius: BorderRadius.circular(8),
            border: Border.all(color: const Color(0xFFE2E8F0)),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              IconButton(
                visualDensity: VisualDensity.compact,
                icon: const Icon(Icons.remove, size: 16),
                onPressed: value > 0 ? () => onChanged(value - 1) : null,
              ),
              Flexible(
                child: Text(
                  value == 0 ? '0 (Semua)' : '$value',
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold, fontFamily: 'monospace'),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              IconButton(
                visualDensity: VisualDensity.compact,
                icon: const Icon(Icons.add, size: 16),
                onPressed: value < 50 ? () => onChanged(value + 1) : null,
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildColorModeSegment({
    required String title,
    required IconData icon,
    required bool isSelected,
    String? badge,
    required VoidCallback onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 180),
        padding: const EdgeInsets.symmetric(vertical: 7),
        decoration: BoxDecoration(
          color: isSelected ? Colors.white : Colors.transparent,
          borderRadius: BorderRadius.circular(8),
          boxShadow: isSelected
              ? [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.08),
                    blurRadius: 4,
                    offset: const Offset(0, 2),
                  ),
                ]
              : [],
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(
                  icon,
                  size: 13,
                  color: isSelected ? Colors.blue : Colors.grey.shade600,
                ),
                const SizedBox(width: 4),
                Text(
                  title,
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: isSelected ? FontWeight.bold : FontWeight.w500,
                    color: isSelected ? Colors.blue.shade800 : Colors.grey.shade700,
                  ),
                ),
              ],
            ),
            if (badge != null && !isSelected)
              Padding(
                padding: const EdgeInsets.only(top: 2),
                child: Text(
                  badge,
                  style: TextStyle(fontSize: 8, color: Colors.blue.shade600, fontWeight: FontWeight.w600),
                ),
              ),
          ],
        ),
      ),
    );
  }

  /// Dialog Manajer Template (Pilih Template, Simpan Template Baru, Hapus Template)
  void _showTemplateManagerDialog(BuildContext context) {
    Get.bottomSheet(
      isScrollControlled: true,
      ConstrainedBox(
        constraints: BoxConstraints(maxHeight: MediaQuery.of(context).size.height * 0.85),
        child: Container(
          decoration: const BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
          ),
          child: SafeArea(
            top: false,
            bottom: true,
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: ListView(
            shrinkWrap: true,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Kelola Template Layout',
                    style: TextStyle(fontSize: 17, fontWeight: FontWeight.bold),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close_rounded),
                    onPressed: () => Get.back(),
                  ),
                ],
              ),
              const SizedBox(height: 12),

              // Tombol Simpan Sebagai Template Baru
              ElevatedButton.icon(
                style: ElevatedButton.styleFrom(
                  backgroundColor: Colors.blue,
                  foregroundColor: Colors.white,
                  padding: const EdgeInsets.symmetric(vertical: 12),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                ),
                icon: const Icon(Icons.bookmark_add_outlined),
                label: const Text('Simpan Desain Ini sebagai Template Baru'),
                onPressed: () {
                  Get.back();
                  _showSaveTemplateNameDialog(context);
                },
              ),
              const SizedBox(height: 18),

              // Bagian Template Bawaan
              const Text(
                'Template Bawaan Sistem',
                style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.grey),
              ),
              const SizedBox(height: 8),
              ...OledTemplate.defaultTemplates.map((template) {
                return Obx(() {
                  final bool isCycleActive = !controller.inactiveDefaultIds.contains(template.id);
                  final bool isCurrentlyLoaded = controller.activeTemplateName.value == template.name;
                  return Container(
                    margin: const EdgeInsets.only(bottom: 8),
                    decoration: BoxDecoration(
                      color: isCurrentlyLoaded ? const Color(0xFFEFF6FF) : Colors.grey.shade50,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(
                        color: isCurrentlyLoaded ? Colors.blue.shade300 : Colors.grey.shade200,
                      ),
                    ),
                    child: ListTile(
                      contentPadding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2),
                      leading: Icon(
                        Icons.dashboard_outlined,
                        color: isCurrentlyLoaded ? Colors.blue : Colors.grey,
                      ),
                      title: Text(
                        template.name,
                        style: TextStyle(
                          fontSize: 13.5,
                          fontWeight: FontWeight.w600,
                          color: isCurrentlyLoaded ? Colors.blue.shade900 : Colors.black87,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      subtitle: Text(
                        '${template.elements.length} Elemen • ${isCycleActive ? "Aktif di siklus tombol" : "Nonaktif di siklus"}',
                        style: TextStyle(fontSize: 10.5, color: isCycleActive ? Colors.green.shade700 : Colors.grey),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      trailing: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Text(
                                isCycleActive ? 'Siklus ON' : 'Siklus OFF',
                                style: TextStyle(
                                  fontSize: 8.5,
                                  fontWeight: FontWeight.bold,
                                  color: isCycleActive ? Colors.green.shade700 : Colors.grey,
                                ),
                              ),
                              SizedBox(
                                height: 28,
                                child: Switch(
                                  value: isCycleActive,
                                  onChanged: (val) => controller.toggleTemplateActive(template, val),
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(width: 4),
                          IconButton(
                            icon: Icon(
                              Icons.play_circle_fill_rounded,
                              color: isCurrentlyLoaded ? Colors.blue : Colors.grey.shade400,
                              size: 24,
                            ),
                            tooltip: 'Tampilkan ke Layar',
                            onPressed: () {
                              controller.applyTemplate(template);
                              Get.back();
                            },
                          ),
                        ],
                      ),
                      onTap: () {
                        controller.applyTemplate(template);
                        Get.back();
                      },
                    ),
                  );
                });
              }),

              const SizedBox(height: 16),
              // Bagian Template Kustom Pengguna
              const Text(
                'Template Kustom Anda',
                style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.grey),
              ),
              const SizedBox(height: 8),
              Obx(() {
                if (controller.customTemplates.isEmpty) {
                  return Padding(
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    child: Text(
                      'Belum ada template kustom yang disimpan. Tekan tombol di atas untuk menyimpan layout saat ini sebagai template baru!',
                      style: TextStyle(fontSize: 12, color: Colors.grey.shade500),
                    ),
                  );
                }
                return Column(
                  children: controller.customTemplates.map((custom) {
                    final bool isCycleActive = custom.isActive;
                    final bool isCurrentlyLoaded = controller.activeTemplateName.value == custom.name;
                    return Container(
                      margin: const EdgeInsets.only(bottom: 8),
                      decoration: BoxDecoration(
                        color: isCurrentlyLoaded ? const Color(0xFFEFF6FF) : Colors.grey.shade50,
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(
                          color: isCurrentlyLoaded ? Colors.blue.shade300 : Colors.grey.shade200,
                        ),
                      ),
                      child: ListTile(
                        contentPadding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2),
                        leading: Icon(
                          Icons.bookmark_outlined,
                          color: isCurrentlyLoaded ? Colors.indigo : Colors.grey,
                        ),
                        title: Text(
                          custom.name,
                          style: TextStyle(
                            fontSize: 13.5,
                            fontWeight: FontWeight.w600,
                            color: isCurrentlyLoaded ? Colors.indigo.shade900 : Colors.black87,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        subtitle: Text(
                          '${custom.elements.length} Elemen • ${isCycleActive ? "Aktif di siklus tombol" : "Nonaktif di siklus"}',
                          style: TextStyle(fontSize: 10.5, color: isCycleActive ? Colors.green.shade700 : Colors.grey),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        trailing: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Text(
                                  isCycleActive ? 'Siklus ON' : 'Siklus OFF',
                                  style: TextStyle(
                                    fontSize: 8.5,
                                    fontWeight: FontWeight.bold,
                                    color: isCycleActive ? Colors.green.shade700 : Colors.grey,
                                  ),
                                ),
                                SizedBox(
                                  height: 28,
                                  child: Switch(
                                    value: isCycleActive,
                                    onChanged: (val) => controller.toggleTemplateActive(custom, val),
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(width: 4),
                            IconButton(
                              icon: const Icon(Icons.delete_outline_rounded, color: Colors.redAccent, size: 20),
                              tooltip: 'Hapus Template',
                              onPressed: () {
                                Get.dialog(
                                  AlertDialog(
                                    title: const Text('Hapus Template?'),
                                    content: Text('Yakin ingin menghapus template "${custom.name}"?'),
                                    actions: [
                                      TextButton(onPressed: () => Get.back(), child: const Text('Batal')),
                                      TextButton(
                                        style: TextButton.styleFrom(foregroundColor: Colors.red),
                                        onPressed: () {
                                          Get.back();
                                          controller.deleteTemplate(custom.id);
                                        },
                                        child: const Text('Hapus'),
                                      ),
                                    ],
                                  ),
                                );
                              },
                            ),
                          ],
                        ),
                        onTap: () {
                          controller.applyTemplate(custom);
                          Get.back();
                        },
                      ),
                    );
                  }).toList(),
                );
              }),
            ],
          ),
        ),
      ),
    ),
  ),
);
  }

  void _showSaveTemplateNameDialog(BuildContext context) {
    final textController = TextEditingController();
    Get.dialog(
      AlertDialog(
        title: const Text('Simpan Sebagai Template'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Beri nama untuk template layout ini:', style: TextStyle(fontSize: 12, color: Colors.grey)),
            const SizedBox(height: 12),
            TextField(
              controller: textController,
              autofocus: true,
              decoration: InputDecoration(
                hintText: 'Misal: HUD Touring Malam',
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
                controller.saveAsNewTemplate(textController.text.trim());
              }
            },
            child: const Text('Simpan'),
          ),
        ],
      ),
    );
  }

  void _showAddElementDialog(BuildContext context) {
    Get.bottomSheet(
      isScrollControlled: true,
      ConstrainedBox(
        constraints: BoxConstraints(maxHeight: MediaQuery.of(context).size.height * 0.85),
        child: Container(
          decoration: const BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
          ),
          child: SafeArea(
            top: false,
            bottom: true,
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: SingleChildScrollView(
                child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Tambah Elemen ke Kanvas',
                  style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 16),
                ListTile(
                  leading: Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(color: Colors.blue.withValues(alpha: 0.1), borderRadius: BorderRadius.circular(8)),
                    child: const Icon(Icons.text_fields_outlined, color: Colors.blue),
                  ),
                  title: const Text('Teks / Variabel Data', maxLines: 1, overflow: TextOverflow.ellipsis),
                  subtitle: const Text('Maps distance, song title, jam, baterai, dll.', maxLines: 1, overflow: TextOverflow.ellipsis),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () {
                    Get.back();
                    _showVariablePicker(context);
                  },
                ),
                ListTile(
                  leading: Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(color: Colors.blue.withValues(alpha: 0.1), borderRadius: BorderRadius.circular(8)),
                    child: const Icon(Icons.image_outlined, color: Colors.blue),
                  ),
                  title: const Text('Gambar / Ikon Monokrom', maxLines: 1, overflow: TextOverflow.ellipsis),
                  subtitle: const Text('Panah belokan Maps atau Album Art musik (grayscale & hitam-putih).', maxLines: 1, overflow: TextOverflow.ellipsis),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () {
                    Get.back();
                    _showImagePicker(context);
                  },
                ),
                ListTile(
                  leading: Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(color: Colors.blue.withValues(alpha: 0.1), borderRadius: BorderRadius.circular(8)),
                    child: const Icon(Icons.line_weight, color: Colors.blue),
                  ),
                  title: const Text('Bentuk / Shape', maxLines: 1, overflow: TextOverflow.ellipsis),
                  subtitle: const Text('Garis pembatas (rotasi horizontal/vertikal), ikon baterai dinamis, atau progress bar musik.', maxLines: 1, overflow: TextOverflow.ellipsis),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () {
                    Get.back();
                    _showShapePicker(context);
                  },
                ),
              ],
            ),
          ),
        ),
      ),
    ),
  ),
);
  }

  void _showVariablePicker(BuildContext context) {
    final variables = [
      {'key': 'maps_title', 'name': 'Maps: Instruksi Belokan', 'x': 42, 'y': 16, 'size': 12},
      {'key': 'maps_content', 'name': 'Maps: Jarak & Nama Jalan', 'x': 42, 'y': 34, 'size': 9},
      {'key': 'maps_status', 'name': 'Maps: Status Navigasi', 'x': 4, 'y': 2, 'size': 8},
      {'key': 'media_title', 'name': 'Media: Judul Lagu', 'x': 4, 'y': 6, 'size': 11},
      {'key': 'media_artist', 'name': 'Media: Nama Artis', 'x': 4, 'y': 20, 'size': 9},
      {'key': 'media_album', 'name': 'Media: Nama Album', 'x': 4, 'y': 32, 'size': 9},
      {'key': 'media_time', 'name': 'Media: Timestamp Waktu Berjalan', 'x': 4, 'y': 52, 'size': 8},
      {'key': 'media_duration', 'name': 'Media: Total Durasi Lagu', 'x': 80, 'y': 52, 'size': 8},
      {'key': 'media_time_duration', 'name': 'Media: Posisi / Durasi', 'x': 4, 'y': 52, 'size': 8},
      {'key': 'media_package', 'name': 'Media: Aplikasi Pemutar Musik', 'x': 4, 'y': 2, 'size': 8},
      {'key': 'clock', 'name': 'Sistem: Jam Digital (HH:mm)', 'x': 88, 'y': 2, 'size': 9},
      {'key': 'battery_percent', 'name': 'Sistem: Baterai Smartphone (%)', 'x': 2, 'y': 2, 'size': 8},
      {'key': 'esp_battery_percent', 'name': 'Sistem: Baterai Modul ESP32 (%)', 'x': 2, 'y': 12, 'size': 8},
      {'key': 'battery_icon', 'name': 'Sistem: Ikon Baterai HP (Grafik %)', 'x': 106, 'y': 2, 'size': 9, 'isShape': true},
      {'key': 'esp_battery_icon', 'name': 'Sistem: Ikon Baterai ESP32 (Grafik %)', 'x': 106, 'y': 14, 'size': 9, 'isShape': true},
      {'key': 'connection_status', 'name': 'Sistem: Status Koneksi BLE', 'x': 2, 'y': 54, 'size': 8},
      {'key': 'service_status', 'name': 'Sistem: Status Background Service', 'x': 2, 'y': 2, 'size': 8},
      {'key': 'static_text', 'name': 'Teks Kustom Sendiri', 'x': 10, 'y': 10, 'size': 10},
    ];

    Get.bottomSheet(
      isScrollControlled: true,
      ConstrainedBox(
        constraints: BoxConstraints(maxHeight: MediaQuery.of(context).size.height * 0.85),
        child: Container(
          decoration: const BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
          ),
          child: SafeArea(
            top: false,
            bottom: true,
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: ListView(
            shrinkWrap: true,
            children: [
              const Text('Pilih Variabel Teks / Sistem', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
              const SizedBox(height: 6),
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: const Color(0xFFEFF6FF),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: Colors.blue.shade200),
                ),
                child: const Row(
                  children: [
                    Icon(Icons.all_inclusive_rounded, size: 16, color: Colors.blue),
                    SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Bebas kustom: Anda dapat menambahkan variabel apa pun lebih dari satu kali dan mengatur batas kata atau running text secara terpisah.',
                        style: TextStyle(fontSize: 10.5, color: Color(0xFF1E3A8A)),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 10),
              ...variables.map((v) => ListTile(
                    title: Text(
                      v['name'] as String,
                      style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w500),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  trailing: const Icon(Icons.add_circle_outline, color: Colors.blue),
                  onTap: () {
                    Get.back();
                    if (v['isShape'] == true) {
                      controller.addElement(CanvasElement(
                        id: 'bat_icon_${DateTime.now().millisecondsSinceEpoch}',
                        name: 'Ikon Baterai',
                        type: CanvasElementType.shape,
                        variableKey: 'battery_icon',
                        x: 106,
                        y: 2,
                        width: 18,
                        height: 9,
                      ));
                      return;
                    }
                    final int startX = v['x'] as int;
                    controller.addElement(CanvasElement(
                      id: 'text_${DateTime.now().microsecondsSinceEpoch}',
                      name: v['name'] as String,
                      type: CanvasElementType.text,
                      variableKey: v['key'] as String,
                      x: startX,
                      y: v['y'] as int,
                      width: (128 - startX).clamp(20, 128),
                      fontSize: v['size'] as int,
                      maxWords: 0,
                      isMarquee: false,
                      customText: v['key'] == 'static_text' ? 'TEKS BARU' : '',
                    ));
                  },
                )),
          ],
        ),
      ),
    ),
  ),
),
);
}

  void _showImagePicker(BuildContext context) {
    Get.bottomSheet(
      isScrollControlled: true,
      ConstrainedBox(
        constraints: BoxConstraints(maxHeight: MediaQuery.of(context).size.height * 0.85),
        child: Container(
          decoration: const BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
          ),
          child: SafeArea(
            top: false,
            bottom: true,
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: SingleChildScrollView(
                child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Pilih Sumber Gambar / Ikon', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
                const SizedBox(height: 12),
                ListTile(
                  leading: const Icon(Icons.turn_right_rounded, color: Colors.blue, size: 28),
                  title: const Text('Ikon Panah Google Maps', maxLines: 1, overflow: TextOverflow.ellipsis),
                  subtitle: const Text('Auto grayscale & binarisasi 1-bit', maxLines: 1, overflow: TextOverflow.ellipsis),
                  onTap: () {
                    Get.back();
                    controller.addElement(CanvasElement(
                      id: 'img_maps_${DateTime.now().millisecondsSinceEpoch}',
                      name: 'Ikon Panah Maps',
                      type: CanvasElementType.image,
                      variableKey: 'maps_icon',
                      x: 2,
                      y: 14,
                      width: 32,
                      height: 32,
                      threshold: 128,
                      colorMode: 'auto',
                    ));
                  },
                ),
                ListTile(
                  leading: const Icon(Icons.album_rounded, color: Colors.blue, size: 28),
                  title: const Text('Album Art Musik (Media)', maxLines: 1, overflow: TextOverflow.ellipsis),
                  subtitle: const Text('Auto grayscale & binarisasi 1-bit', maxLines: 1, overflow: TextOverflow.ellipsis),
                  onTap: () {
                    Get.back();
                    controller.addElement(CanvasElement(
                      id: 'img_media_${DateTime.now().millisecondsSinceEpoch}',
                      name: 'Album Art Media',
                      type: CanvasElementType.image,
                      variableKey: 'media_art',
                      x: 2,
                      y: 4,
                      width: 32,
                      height: 32,
                      threshold: 128,
                      colorMode: 'auto',
                    ));
                  },
                ),
              ],
            ),
          ),
        ),
      ),
    ),
  ),
);
  }

  void _showShapePicker(BuildContext context) {
    Get.bottomSheet(
      isScrollControlled: true,
      ConstrainedBox(
        constraints: BoxConstraints(maxHeight: MediaQuery.of(context).size.height * 0.85),
        child: Container(
          decoration: const BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
          ),
          child: SafeArea(
            top: false,
            bottom: true,
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: SingleChildScrollView(
                child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Pilih Bentuk / Garis / Ikon', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
                const SizedBox(height: 12),
                ListTile(
                  leading: const Icon(Icons.horizontal_rule_rounded, color: Colors.blue, size: 28),
                  title: const Text('Garis Pembatas (Rotasi 0° / 90°)', maxLines: 1, overflow: TextOverflow.ellipsis),
                  subtitle: const Text('Garis pembatas yang bisa diputar horizontal atau vertikal.', maxLines: 1, overflow: TextOverflow.ellipsis),
                  onTap: () {
                    Get.back();
                    controller.addElement(CanvasElement(
                      id: 'line_${DateTime.now().millisecondsSinceEpoch}',
                      name: 'Garis Pembatas',
                      type: CanvasElementType.shape,
                      variableKey: 'line',
                      x: 0,
                      y: 12,
                      width: 128,
                      height: 1,
                      rotation: 0,
                    ));
                  },
                ),
                ListTile(
                  leading: const Icon(Icons.battery_charging_full_rounded, color: Colors.blue, size: 28),
                  title: const Text('Ikon Baterai HP', maxLines: 1, overflow: TextOverflow.ellipsis),
                  subtitle: const Text('Grafik baterai proporsional mengikuti daya baterai HP realtime.', maxLines: 1, overflow: TextOverflow.ellipsis),
                  onTap: () {
                    Get.back();
                    controller.addElement(CanvasElement(
                      id: 'bat_icon_${DateTime.now().millisecondsSinceEpoch}',
                      name: 'Ikon Baterai HP',
                      type: CanvasElementType.shape,
                      variableKey: 'battery_icon',
                      x: 106,
                      y: 2,
                      width: 18,
                      height: 9,
                    ));
                  },
                ),
                ListTile(
                  leading: const Icon(Icons.battery_saver_rounded, color: Colors.teal, size: 28),
                  title: const Text('Ikon Baterai ESP32', maxLines: 1, overflow: TextOverflow.ellipsis),
                  subtitle: const Text('Grafik baterai proporsional mengikuti data baterai dari modul ESP32.', maxLines: 1, overflow: TextOverflow.ellipsis),
                  onTap: () {
                    Get.back();
                    controller.addElement(CanvasElement(
                      id: 'esp_bat_icon_${DateTime.now().millisecondsSinceEpoch}',
                      name: 'Ikon Baterai ESP32',
                      type: CanvasElementType.shape,
                      variableKey: 'esp_battery_icon',
                      x: 106,
                      y: 14,
                      width: 18,
                      height: 9,
                    ));
                  },
                ),
                ListTile(
                  leading: const Icon(Icons.linear_scale_rounded, color: Colors.blue, size: 28),
                  title: const Text('Progress Bar Musik', maxLines: 1, overflow: TextOverflow.ellipsis),
                  subtitle: const Text('Bar indikator posisi durasi lagu yang sedang diputar.', maxLines: 1, overflow: TextOverflow.ellipsis),
                  onTap: () {
                    Get.back();
                    controller.addElement(CanvasElement(
                      id: 'prog_${DateTime.now().millisecondsSinceEpoch}',
                      name: 'Progress Bar Lagu',
                      type: CanvasElementType.shape,
                      variableKey: 'progress_bar',
                      x: 4,
                      y: 44,
                      width: 120,
                      height: 3,
                    ));
                  },
                ),
              ],
            ),
          ),
        ),
      ),
    ),
  ),
);
  }
}

/// CustomPainter untuk menggambar piksel OLED 128x64 dengan skalasi dan bounding box
class _OledCanvasPainter extends CustomPainter {
  final List<CanvasElement> elements;
  final CanvasElement? selectedElement;
  final int selectedIndex;
  final bool isLocked;
  final Map<String, List<bool>> imageBitmaps;
  final String oledColor;
  final String Function(CanvasElement) resolveText;
  final double scale;
  final double progressRatio;
  final int marqueeTick;
  final int batteryPercentage;
  final int espBatteryPercentage;
  final bool isRealtimeData;

  _OledCanvasPainter({
    required this.elements,
    required this.selectedElement,
    required this.selectedIndex,
    required this.isLocked,
    required this.imageBitmaps,
    required this.oledColor,
    required this.resolveText,
    required this.scale,
    required this.progressRatio,
    this.marqueeTick = 0,
    this.batteryPercentage = 80,
    this.espBatteryPercentage = 100,
    this.isRealtimeData = false,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final onColor = oledColor == 'cyan' ? const Color(0xFF00E5FF) : const Color(0xFFFFFFFF);
    final onPaint = Paint()..color = onColor;

    for (int i = 0; i < elements.length; i++) {
      final el = elements[i];
      if (!el.isVisible) continue;

      final isSelected = !isLocked && selectedIndex == i;

      if (el.type == CanvasElementType.text) {
        final text = resolveText(el);
        final graphicSettings = Get.isRegistered<GraphicSettingsService>()
            ? Get.find<GraphicSettingsService>()
            : null;
        final bool isPixelFont = (graphicSettings?.fontEngine.value ?? 'pixel') == 'pixel';
        final double clipWidth = (el.width >= 16 ? el.width : (128 - el.x)).toDouble() * scale;

        double textWidth;
        double textHeight;

        if (isPixelFont) {
          final double pScale = (el.fontSize >= 13) ? 2.0 : 1.0;
          final double drawScale = pScale * scale;
          textWidth = OledPixelFont.measureTextWidth(text, scale: pScale) * scale;
          textHeight = OledPixelFont.measureTextHeight(scale: pScale) * scale;

          final fontPaint = Paint()
            ..color = onColor
            ..isAntiAlias = false;

          if (el.isMarquee && textWidth > clipWidth) {
            final double gap = 16.0 * scale;
            final double totalDistance = textWidth + gap;
            final double scrollOffset = ((marqueeTick * 1.5 * scale) % totalDistance);

            canvas.save();
            canvas.clipRect(Rect.fromLTWH(
              el.x * scale,
              el.y * scale,
              clipWidth,
              textHeight + 2,
            ));
            OledPixelFont.drawText(
              canvas,
              text,
              el.x * scale - scrollOffset,
              el.y * scale,
              fontPaint,
              scale: drawScale,
            );
            OledPixelFont.drawText(
              canvas,
              text,
              el.x * scale - scrollOffset + totalDistance,
              el.y * scale,
              fontPaint,
              scale: drawScale,
            );
            canvas.restore();
          } else {
            OledPixelFont.drawText(
              canvas,
              text,
              el.x * scale,
              el.y * scale,
              fontPaint,
              scale: drawScale,
              maxPixelWidth: clipWidth,
            );
          }
        } else {
          FontWeight weight;
          final String smallFontThickness = graphicSettings?.fontThickness.value ?? 'normal';
          if (el.isBold) {
            weight = FontWeight.bold;
          } else if (el.fontSize <= 9) {
            if (smallFontThickness == 'bold') {
              weight = FontWeight.bold;
            } else if (smallFontThickness == 'medium') {
              weight = FontWeight.w500;
            } else {
              weight = FontWeight.normal;
            }
          } else {
            weight = FontWeight.normal;
          }

          final textSpan = TextSpan(
            text: text,
            style: TextStyle(
              color: onColor,
              fontSize: el.fontSize * scale,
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

          textWidth = tp.width;
          textHeight = tp.height;

          if (el.isMarquee && textWidth > clipWidth) {
            final double gap = 16.0 * scale;
            final double totalDistance = textWidth + gap;
            final double scrollOffset = ((marqueeTick * 1.5 * scale) % totalDistance);

            canvas.save();
            canvas.clipRect(Rect.fromLTWH(
              el.x * scale,
              el.y * scale,
              clipWidth,
              textHeight + 2,
            ));
            tp.paint(canvas, Offset(el.x * scale - scrollOffset, el.y * scale));
            tp.paint(canvas, Offset(el.x * scale - scrollOffset + totalDistance, el.y * scale));
            canvas.restore();
          } else {
            if (el.width >= 16) {
              canvas.save();
              canvas.clipRect(Rect.fromLTWH(
                el.x * scale,
                el.y * scale,
                clipWidth,
                textHeight + 2,
              ));
              tp.paint(canvas, Offset(el.x * scale, el.y * scale));
              canvas.restore();
            } else {
              tp.paint(canvas, Offset(el.x * scale, el.y * scale));
            }
          }
        }

        if (isSelected) {
          final double boxWidth = (el.width >= 16)
              ? el.width.toDouble() * scale
              : (textWidth + 4).clamp(16.0, 128.0 * scale);
          _drawSelectionBox(
            canvas,
            Rect.fromLTWH(
              el.x * scale - 2,
              el.y * scale - 2,
              boxWidth + 4,
              textHeight + 4,
            ),
            el.name,
            el.x,
            el.y,
          );
        }
      } else if (el.type == CanvasElementType.image) {
        final bitmap = imageBitmaps[el.id] ??
            OledCanvasService.getSampleTurnArrow(el.width, el.height);

        for (int py = 0; py < el.height; py++) {
          for (int px = 0; px < el.width; px++) {
            final idx = py * el.width + px;
            if (idx < bitmap.length && bitmap[idx]) {
              canvas.drawRect(
                Rect.fromLTWH(
                  (el.x + px) * scale,
                  (el.y + py) * scale,
                  scale,
                  scale,
                ),
                onPaint,
              );
            }
          }
        }

        if (isSelected) {
          _drawSelectionBox(
            canvas,
            Rect.fromLTWH(
              el.x * scale - 2,
              el.y * scale - 2,
              el.width * scale + 4,
              el.height * scale + 4,
            ),
            el.name,
            el.x,
            el.y,
          );
        }
      } else if (el.type == CanvasElementType.shape) {
        if (el.variableKey == 'line') {
          if (el.rotation != 0) {
            canvas.save();
            final cx = (el.x + el.width / 2.0) * scale;
            final cy = (el.y + el.height / 2.0) * scale;
            canvas.translate(cx, cy);
            canvas.rotate(el.rotation * math.pi / 180.0);
            canvas.drawRect(
              Rect.fromCenter(
                center: Offset.zero,
                width: el.width * scale,
                height: el.height * scale,
              ),
              onPaint,
            );
            canvas.restore();
          } else {
            canvas.drawRect(
              Rect.fromLTWH(
                el.x * scale,
                el.y * scale,
                el.width * scale,
                el.height * scale,
              ),
              onPaint,
            );
          }
        } else if (el.variableKey == 'battery_icon' || el.variableKey == 'esp_battery_icon') {
          final double w = el.width.clamp(12, 40).toDouble() * scale;
          final double h = el.height.clamp(6, 20).toDouble() * scale;
          final double x = el.x * scale;
          final double y = el.y * scale;

          // Badan luar baterai (outline)
          final bodyW = w - (2 * scale);
          final strokePaint = Paint()
            ..color = onColor
            ..style = PaintingStyle.stroke
            ..strokeWidth = 1.0 * scale;
          canvas.drawRect(
            Rect.fromLTWH(x, y, bodyW, h),
            strokePaint,
          );

          // Kutub positif terminal kanan (+ pole)
          final capH = ((h / 2).clamp(2.0 * scale, h)).toDouble();
          final capY = y + (h - capH) / 2.0;
          canvas.drawRect(
            Rect.fromLTWH(x + bodyW, capY, 2.0 * scale, capH),
            onPaint,
          );

          // Bar pengisi di dalam baterai proporsional terhadap %
          final innerW = bodyW - (2.0 * scale);
          final innerH = h - (2.0 * scale);
          final int rawPct = el.variableKey == 'battery_icon'
              ? (isRealtimeData ? batteryPercentage : 85)
              : (isRealtimeData ? espBatteryPercentage : 72);
          final pct = rawPct.clamp(0, 100);
          final fillW = innerW * (pct / 100.0);
          if (fillW > 0) {
            canvas.drawRect(
              Rect.fromLTWH(x + scale, y + scale, fillW, innerH),
              onPaint,
            );
          }
        } else if (el.variableKey == 'progress_bar') {
          final strokePaint = Paint()
            ..color = onColor
            ..style = PaintingStyle.stroke
            ..strokeWidth = 1.0 * scale;
          canvas.drawRect(
            Rect.fromLTWH(
              el.x * scale,
              el.y * scale,
              el.width * scale,
              el.height * scale,
            ),
            strokePaint,
          );
          final fillW = (el.width * scale - (2 * scale)) * progressRatio.clamp(0.0, 1.0);
          if (fillW > 0) {
            canvas.drawRect(
              Rect.fromLTWH(
                el.x * scale + scale,
                el.y * scale + scale,
                fillW,
                (el.height * scale - (2 * scale)).clamp(1.0, 50.0),
              ),
              onPaint,
            );
          }
        }

        if (isSelected) {
          if (el.variableKey == 'line' && (el.rotation == 90 || el.rotation == 270)) {
            _drawSelectionBox(
              canvas,
              Rect.fromCenter(
                center: Offset(
                  (el.x + el.width / 2.0) * scale,
                  (el.y + el.height / 2.0) * scale,
                ),
                width: el.height * scale + 4,
                height: el.width * scale + 4,
              ),
              '${el.name} [${el.rotation}°]',
              el.x,
              el.y,
            );
          } else {
            _drawSelectionBox(
              canvas,
              Rect.fromLTWH(
                el.x * scale - 2,
                el.y * scale - 2,
                el.width * scale + 4,
                el.height * scale + 4,
              ),
              el.name,
              el.x,
              el.y,
            );
          }
        }
      }
    }
  }

  void _drawSelectionBox(Canvas canvas, Rect rect, String name, int x, int y) {
    final boxPaint = Paint()
      ..color = Colors.cyanAccent
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5;
    canvas.drawRect(rect, boxPaint);

    final badgeSpan = TextSpan(
      text: '$name ($x,$y)',
      style: const TextStyle(
        color: Colors.cyanAccent,
        fontSize: 8,
        fontWeight: FontWeight.bold,
      ),
    );
    final tp = TextPainter(text: badgeSpan, textDirection: TextDirection.ltr);
    tp.layout();
    final badgeY = (rect.top - 12) < 0 ? rect.bottom + 2 : rect.top - 12;
    tp.paint(canvas, Offset(rect.left, badgeY));
  }

  @override
  bool shouldRepaint(covariant _OledCanvasPainter oldDelegate) {
    return true;
  }
}
