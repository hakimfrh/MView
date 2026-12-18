import 'package:flutter/material.dart';
import 'package:get/get.dart';
import '../../../routes/app_pages.dart';
import '../controllers/settings_controller.dart';

class SettingsView extends GetView<SettingsController> {
  const SettingsView({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Settings'),
      ),
      body: ListView(
        padding: const EdgeInsets.all(24.0),
        children: [
          const Text(
            'Features',
            style: TextStyle(fontSize: 14, color: Colors.grey, fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: 16),
          Container(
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
              children: [
                Obx(
                  () => SwitchListTile(
                    title: const Text('Navigation Notifications', style: TextStyle(fontSize: 16)),
                    subtitle: const Text('Read maps notification to display on HUD', style: TextStyle(fontSize: 12, color: Colors.grey)),
                    value: controller.enableNavigation.value,
                    onChanged: controller.toggleNavigation,
                  ),
                ),
                const Divider(height: 1),
                Obx(
                  () => SwitchListTile(
                    title: const Text('Media Controller', style: TextStyle(fontSize: 16)),
                    subtitle: const Text('Control Spotify or other media', style: TextStyle(fontSize: 12, color: Colors.grey)),
                    value: controller.enableMediaController.value,
                    onChanged: controller.toggleMediaController,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 32),
          const Text(
            'Display & Graphics',
            style: TextStyle(fontSize: 14, color: Colors.grey, fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: 16),
          Container(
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
              children: [
                ListTile(
                  leading: Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: Colors.blue.withValues(alpha: 0.1),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.tune_rounded, color: Colors.blue),
                  ),
                  title: const Text(
                    'Graphic Settings',
                    style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
                  ),
                  subtitle: const Text(
                    'Atur threshold, contrast, anti-aliasing & ketebalan teks (Anti-Bleeding)',
                    style: TextStyle(fontSize: 12, color: Colors.grey),
                  ),
                  trailing: const Icon(Icons.chevron_right, color: Colors.grey),
                  onTap: () => Get.toNamed(Routes.graphicSettings),
                ),
                const Divider(height: 1),
                Obx(
                  () => SwitchListTile(
                    secondary: const Icon(
                      Icons.developer_mode,
                      color: Colors.blue,
                    ),
                    title: const Text(
                      'Detailed View Mode',
                      style: TextStyle(fontSize: 16, fontWeight: FontWeight.w500),
                    ),
                    subtitle: const Text(
                      'Menampilkan seluruh variabel teknis dari Notification Listener & Media pada dashboard',
                      style: TextStyle(fontSize: 12, color: Colors.grey),
                    ),
                    value: controller.isDetailedViewMode.value,
                    onChanged: controller.toggleDetailedViewMode,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 32),
          const Text(
            'Service Notification',
            style: TextStyle(fontSize: 14, color: Colors.grey, fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: 16),
          Container(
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
            child: Obx(
              () => SwitchListTile(
                secondary: const Icon(
                  Icons.notifications_off_outlined,
                  color: Colors.blue,
                ),
                title: const Text(
                  'Silent Notification',
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.w500),
                ),
                subtitle: const Text(
                  'Gunakan notifikasi kategori senyap agar tidak mengganggu bilah status utama',
                  style: TextStyle(fontSize: 12, color: Colors.grey),
                ),
                value: controller.isSilentNotification.value,
                onChanged: controller.toggleSilentNotification,
              ),
            ),
          ),
          const SizedBox(height: 32),
          const Text(
            'ESP32 & HUD Stream',
            style: TextStyle(fontSize: 14, color: Colors.grey, fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: 16),
          Container(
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
              children: [
                // FPS Control (1 - 30 FPS, default 10 FPS)
                Obx(
                  () => ListTile(
                    leading: const Icon(Icons.speed_rounded, color: Colors.blue),
                    title: const Text('Refresh Rate OLED', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w500)),
                    subtitle: Text('${controller.streamFps.value} FPS (Aktif)', style: const TextStyle(fontSize: 12, color: Colors.grey)),
                    trailing: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        IconButton(
                          icon: const Icon(Icons.remove, size: 20),
                          onPressed: controller.streamFps.value > 1
                              ? () => controller.setStreamFps(controller.streamFps.value - 1)
                              : null,
                        ),
                        Text(
                          '${controller.streamFps.value}',
                          style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
                        ),
                        IconButton(
                          icon: const Icon(Icons.add, size: 20),
                          onPressed: controller.streamFps.value < 30
                              ? () => controller.setStreamFps(controller.streamFps.value + 1)
                              : null,
                        ),
                      ],
                    ),
                  ),
                ),
                const Divider(height: 1),
                // Background FPS Control (1 - 30 FPS, default 10 FPS)
                Obx(
                  () => ListTile(
                    leading: const Icon(Icons.av_timer_rounded, color: Colors.blue),
                    title: const Text('Background FPS', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w500)),
                    subtitle: Text('${controller.backgroundFps.value} FPS (Layar Mati)', style: const TextStyle(fontSize: 12, color: Colors.grey)),
                    trailing: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        IconButton(
                          icon: const Icon(Icons.remove, size: 20),
                          onPressed: controller.backgroundFps.value > 1
                              ? () => controller.setBackgroundFps(controller.backgroundFps.value - 1)
                              : null,
                        ),
                        Text(
                          '${controller.backgroundFps.value}',
                          style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
                        ),
                        IconButton(
                          icon: const Icon(Icons.add, size: 20),
                          onPressed: controller.backgroundFps.value < 30
                              ? () => controller.setBackgroundFps(controller.backgroundFps.value + 1)
                              : null,
                        ),
                      ],
                    ),
                  ),
                ),
                const Divider(height: 1),
                // Switch: Show Canvas Data
                Obx(
                  () => SwitchListTile(
                    secondary: const Icon(Icons.data_object_rounded, color: Colors.blue),
                    title: const Text('Show Canvas Data', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w500)),
                    subtitle: const Text('Tampilkan data byte kanvas pada dashboard', style: TextStyle(fontSize: 12, color: Colors.grey)),
                    value: controller.showCanvasData.value,
                    onChanged: controller.toggleShowCanvasData,
                  ),
                ),
                const Divider(height: 1),
                // Switch: Show Last Command
                Obx(
                  () => SwitchListTile(
                    secondary: const Icon(Icons.terminal_rounded, color: Colors.blue),
                    title: const Text('Show Last Command', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w500)),
                    subtitle: const Text('Tampilkan perintah terakhir dari ESP32 pada dashboard', style: TextStyle(fontSize: 12, color: Colors.grey)),
                    value: controller.showLastCommand.value,
                    onChanged: controller.toggleShowLastCommand,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 32),
          const Text(
            'About',
            style: TextStyle(fontSize: 14, color: Colors.grey, fontWeight: FontWeight.w600),
          ),

          const SizedBox(height: 16),
          Container(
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
            child: ListTile(
              leading: const Icon(Icons.info_outline, color: Colors.black),
              title: const Text('About App'),
              trailing: const Icon(Icons.chevron_right, color: Colors.grey),
              onTap: () {
                Get.dialog(
                  AlertDialog(
                    title: const Text('MView Connect'),
                    content: const Text('Mini HUD Display for Motorcycle.\nVersion 1.0.0'),
                    actions: [
                      TextButton(
                        onPressed: () => Get.back(),
                        child: const Text('Close', style: TextStyle(color: Colors.black)),
                      ),
                    ],
                  ),
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}
