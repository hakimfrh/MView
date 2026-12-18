import 'package:flutter/material.dart';
import 'package:get/get.dart';
import '../controllers/graphic_settings_controller.dart';

class GraphicSettingsView extends GetView<GraphicSettingsController> {
  const GraphicSettingsView({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Graphic Settings'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh_rounded),
            tooltip: 'Reset ke Rekomendasi',
            onPressed: () => controller.resetToDefaults(),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
        children: [
          // 1. MESIN RENDER TEKS (TEXT ENGINE)
          _buildSectionHeader('Mesin Render Teks (Text Engine)'),
          const SizedBox(height: 12),
          _buildTextEngineCard(context),
          const SizedBox(height: 24),

          // 2. PENGATURAN TEKS & BINARISASI (ANTI-BLEEDING)
          _buildSectionHeader('Teks & Ambang Kecerahan (Anti-Bleeding)'),
          const SizedBox(height: 12),
          _buildTextAndThresholdCard(context),
          const SizedBox(height: 24),

          // 3. PENGATURAN GAMBAR & KONTRAS
          _buildSectionHeader('Gambar & Kontras'),
          const SizedBox(height: 12),
          _buildImageAndContrastCard(context),
          const SizedBox(height: 24),

          // 4. HARDWARE CONTRAST ESP32 (BLUETOOTH)
          _buildSectionHeader('Hardware OLED ESP32'),
          const SizedBox(height: 12),
          _buildHardwareCard(context),
          const SizedBox(height: 32),

          // TOMBOL RESET
          OutlinedButton.icon(
            style: OutlinedButton.styleFrom(
              padding: const EdgeInsets.symmetric(vertical: 14),
              side: const BorderSide(color: Colors.blue),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
            ),
            icon: const Icon(Icons.restore_rounded),
            label: const Text('Reset ke Rekomendasi Bebas Bleeding'),
            onPressed: () => controller.resetToDefaults(),
          ),
          const SizedBox(height: 32),
        ],
      ),
    );
  }

  Widget _buildSectionHeader(String title) {
    return Text(
      title,
      style: const TextStyle(
        fontSize: 14,
        fontWeight: FontWeight.w700,
        color: Colors.blueGrey,
        letterSpacing: 0.2,
      ),
    );
  }

  /// 1. Kartu Mesin Render Teks
  Widget _buildTextEngineCard(BuildContext context) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.grey.withValues(alpha: 0.15)),
      ),
      color: Colors.white,
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Pilihan Mesin Tipografi OLED',
              style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 4),
            const Text(
              'Pilih metode pembentukan karakter teks pada layar 128x64.',
              style: TextStyle(fontSize: 12, color: Colors.grey),
            ),
            const SizedBox(height: 14),
            Obx(
              () => SegmentedButton<String>(
                showSelectedIcon: false,
                segments: const [
                  ButtonSegment<String>(
                    value: 'pixel',
                    label: Text('Pixel (5x7)', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold)),
                    icon: Icon(Icons.grid_on_rounded, size: 15),
                  ),
                  ButtonSegment<String>(
                    value: 'vector',
                    label: Text('Vektor Asli', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold)),
                    icon: Icon(Icons.text_fields_rounded, size: 15),
                  ),
                  ButtonSegment<String>(
                    value: 'supersampling',
                    label: Text('HD SSAA', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold)),
                    icon: Icon(Icons.hd_rounded, size: 15),
                  ),
                ],
                selected: {controller.fontEngine.value},
                onSelectionChanged: (set) {
                  if (set.isNotEmpty) controller.setFontEngine(set.first);
                },
              ),
            ),
            const SizedBox(height: 14),
            Obx(() {
              final engine = controller.fontEngine.value;
              Color bannerColor;
              IconData bannerIcon;
              String bannerTitle;
              String bannerDesc;

              if (engine == 'pixel') {
                bannerColor = Colors.green.shade700;
                bannerIcon = Icons.grid_on_rounded;
                bannerTitle = 'Pixel-Perfect (5x7 Bitmap Engine)';
                bannerDesc =
                    'Font 1-bit native retro (grid 5x7). Karakter murni bernilai 0 atau 255 persis seperti cover art & ikon. 100% bebas bleeding dan tajam maksimal, namun berkarakter kotak/kaku.';
              } else if (engine == 'vector') {
                bannerColor = Colors.teal.shade700;
                bannerIcon = Icons.text_fields_rounded;
                bannerTitle = 'Vektor Asli (1x Direct Skia - Bawaan Awal)';
                bannerDesc =
                    'Font vektor bawaan sistem dirender langsung 1x di kanvas 128x64. Tipografi luwes, melengkung alami, dan tidak kaku. Anda dapat menyesuaikan threshold dan ketebalan font di bawah untuk menyeimbangkan ketajaman.';
              } else {
                bannerColor = Colors.blue.shade700;
                bannerIcon = Icons.hd_rounded;
                bannerTitle = 'HD Supersampling (SSAA 2x / 4x)';
                bannerDesc =
                    'Font vektor dirender pada kanvas resolusi tinggi (2x / 4x) lalu di-downsample dengan filter kotak. Tetap luwes dan tidak kaku, dengan garis tepi yang lebih halus dan rongga huruf tetap terbuka.';
              }

              return Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: bannerColor.withValues(alpha: 0.08),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(
                    color: bannerColor.withValues(alpha: 0.3),
                  ),
                ),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(
                      bannerIcon,
                      size: 18,
                      color: bannerColor,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            bannerTitle,
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.bold,
                              color: bannerColor,
                            ),
                          ),
                          const SizedBox(height: 3),
                          Text(
                            bannerDesc,
                            style: TextStyle(
                              fontSize: 11.5,
                              color: bannerColor.withValues(alpha: 0.95),
                              height: 1.35,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              );
            }),
            Obx(() {
              if (controller.fontEngine.value != 'supersampling') return const SizedBox.shrink();
              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Divider(height: 24),
                  const Text(
                    'Skala Resolusi Offscreen (Supersampling)',
                    style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                  ),
                  const SizedBox(height: 8),
                  SegmentedButton<int>(
                    segments: const [
                      ButtonSegment<int>(value: 2, label: Text('2x HD (256x128) ⭐', style: TextStyle(fontSize: 11))),
                      ButtonSegment<int>(value: 4, label: Text('4x Ultra (512x256)', style: TextStyle(fontSize: 11))),
                    ],
                    selected: {controller.supersamplingScale.value},
                    onSelectionChanged: (set) {
                      if (set.isNotEmpty) controller.setSupersamplingScale(set.first);
                    },
                  ),
                ],
              );
            }),
          ],
        ),
      ),
    );
  }

  /// 2. Kartu Teks & Ambang Kecerahan
  Widget _buildTextAndThresholdCard(BuildContext context) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.grey.withValues(alpha: 0.15)),
      ),
      color: Colors.white,
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Slider Threshold
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  'Binarization Threshold',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
                ),
                Obx(
                  () => Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: Colors.blue.withValues(alpha: 0.1),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      '${controller.threshold.value}',
                      style: const TextStyle(fontWeight: FontWeight.w700, color: Colors.blue, fontSize: 14),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 4),
            const Text(
              'Nilai lebih tinggi = teks lebih ramping & bebas bleeding. Nilai lebih rendah = teks lebih tebal.',
              style: TextStyle(fontSize: 12, color: Colors.grey),
            ),
            Obx(
              () => Slider(
                value: controller.threshold.value.toDouble().clamp(20.0, 220.0),
                min: 20.0,
                max: 220.0,
                divisions: 40,
                label: '${controller.threshold.value}',
                activeColor: Colors.blue,
                onChanged: controller.updateThreshold,
              ),
            ),
            const Divider(height: 24),

            // Pilihan Ketebalan Font Kecil
            const Text(
              'Ketebalan Font Teks Kecil (<= 9 pt)',
              style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 4),
            const Text(
              'Pilih "Normal" untuk menghilangkan karakter yang bertumpuk atau mekar (bleeding).',
              style: TextStyle(fontSize: 12, color: Colors.grey),
            ),
            const SizedBox(height: 12),
            Obx(
              () => SegmentedButton<String>(
                segments: const [
                  ButtonSegment<String>(
                    value: 'normal',
                    label: Text('Normal (Tipis)', style: TextStyle(fontSize: 12)),
                    icon: Icon(Icons.check_circle_outline, size: 16),
                  ),
                  ButtonSegment<String>(
                    value: 'medium',
                    label: Text('Medium', style: TextStyle(fontSize: 12)),
                  ),
                  ButtonSegment<String>(
                    value: 'bold',
                    label: Text('Tebal (Bold)', style: TextStyle(fontSize: 12)),
                  ),
                ],
                selected: {controller.fontThickness.value},
                onSelectionChanged: (set) {
                  if (set.isNotEmpty) controller.setFontThickness(set.first);
                },
              ),
            ),
            const Divider(height: 24),

            // Switch Anti-Aliasing Teks
            Obx(
              () => SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Text Anti-Aliasing', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w500)),
                subtitle: const Text(
                  'Nonaktifkan agar guratan teks menjadi pixel-perfect tanpa blur sub-pixel pada tepi huruf.',
                  style: TextStyle(fontSize: 12, color: Colors.grey),
                ),
                value: controller.textAntiAlias.value,
                onChanged: controller.toggleTextAntiAlias,
              ),
            ),
          ],
        ),
      ),
    );
  }

  /// 3. Kartu Gambar & Kontras
  Widget _buildImageAndContrastCard(BuildContext context) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.grey.withValues(alpha: 0.15)),
      ),
      color: Colors.white,
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Kontras Gambar Slider
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  'Contrast Multiplier',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
                ),
                Obx(
                  () => Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: Colors.blue.withValues(alpha: 0.1),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      '${controller.contrast.value}x',
                      style: const TextStyle(fontWeight: FontWeight.w700, color: Colors.blue, fontSize: 14),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 4),
            const Text(
              'Mengatur kurva kecerahan piksel sebelum binarisasi (1.0x = standar).',
              style: TextStyle(fontSize: 12, color: Colors.grey),
            ),
            Obx(
              () => Slider(
                value: controller.contrast.value.clamp(0.5, 2.0),
                min: 0.5,
                max: 2.0,
                divisions: 30,
                label: '${controller.contrast.value}x',
                activeColor: Colors.blue,
                onChanged: controller.updateContrast,
              ),
            ),
            const Divider(height: 24),

            // Floyd-Steinberg Dithering Switch
            Obx(
              () => SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Floyd-Steinberg Dithering', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w500)),
                subtitle: const Text(
                  'Aktifkan untuk menghasilkan bayangan gradasi pada cover lagu / album art solid.',
                  style: TextStyle(fontSize: 12, color: Colors.grey),
                ),
                value: controller.enableDithering.value,
                onChanged: controller.toggleEnableDithering,
              ),
            ),
            const Divider(height: 24),

            // Invert Display Switch
            Obx(
              () => SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Invert Layar OLED (Negatif)', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w500)),
                subtitle: const Text(
                  'Membalikkan tampilan: Teks hitam di atas latar belakang putih.',
                  style: TextStyle(fontSize: 12, color: Colors.grey),
                ),
                value: controller.invertDisplay.value,
                onChanged: controller.toggleInvertDisplay,
              ),
            ),
          ],
        ),
      ),
    );
  }

  /// 4. Kartu Hardware OLED ESP32
  Widget _buildHardwareCard(BuildContext context) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: Colors.grey.withValues(alpha: 0.15)),
      ),
      color: Colors.white,
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  'OLED Hardware Brightness / Contrast',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
                ),
                Obx(
                  () => Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: Colors.blue.withValues(alpha: 0.1),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      '${controller.hardwareContrast.value}',
                      style: const TextStyle(fontWeight: FontWeight.w700, color: Colors.blue, fontSize: 14),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 4),
            const Text(
              'Mengatur intensitas cahaya diode panel SH1106 via Bluetooth (CMD:CONTRAST) untuk mengurangi pendaran cahaya (blooming) di malam hari.',
              style: TextStyle(fontSize: 12, color: Colors.grey),
            ),
            Obx(
              () => Slider(
                value: controller.hardwareContrast.value.toDouble().clamp(0.0, 255.0),
                min: 0.0,
                max: 255.0,
                divisions: 51,
                label: '${controller.hardwareContrast.value}',
                activeColor: Colors.blue,
                onChanged: controller.updateHardwareContrast,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
