import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:get/get.dart';
import '../controllers/dashboard_controller.dart';

class DashboardView extends GetView<DashboardController> {
  const DashboardView({super.key});

  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, result) {
        if (!didPop) {
          const MethodChannel('com.mview.connect/media').invokeMethod('moveToBackground');
        }
      },
      child: Scaffold(
        appBar: AppBar(
        title: const Text('Dashboard'),
        actions: [
          Obx(
            () => controller.isDetailedViewMode.value
                ? Container(
                    margin: const EdgeInsets.only(right: 16),
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: Colors.blue.withValues(alpha: 0.1),
                      borderRadius: BorderRadius.circular(20),
                      border: Border.all(color: Colors.blue.withValues(alpha: 0.3)),
                    ),
                    child: const Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.developer_mode, size: 14, color: Colors.blue),
                        SizedBox(width: 4),
                        Text(
                          'Detailed',
                          style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Colors.blue),
                        ),
                      ],
                    ),
                  )
                : const SizedBox.shrink(),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(24.0),
        children: [
          _buildStatusCard(
            title: 'Master Service',
            child: Obx(
              () => Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        controller.isServiceRunning.value ? 'Running' : 'Stopped',
                        style: TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w600,
                          color: controller.isServiceRunning.value ? Colors.blue : Colors.grey,
                        ),
                      ),
                      Switch(
                        value: controller.isServiceRunning.value,
                        onChanged: controller.toggleService,
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    controller.serviceStatusMsg.value,
                    style: const TextStyle(fontSize: 12, color: Colors.grey),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 24),
          _buildStatusCard(
            title: 'Device Status',
            child: Obx(
              () => Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text('Connection', style: TextStyle(fontSize: 14)),
                      Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(
                            controller.isDeviceConnected.value
                                ? Icons.bluetooth_connected_rounded
                                : Icons.bluetooth_disabled_rounded,
                            size: 16,
                            color: controller.isDeviceConnected.value ? Colors.blue : Colors.redAccent,
                          ),
                          const SizedBox(width: 4),
                          Text(
                            controller.isDeviceConnected.value
                                ? (controller.connectedDeviceName.value.isNotEmpty
                                    ? 'Connected (${controller.connectedDeviceName.value})'
                                    : 'Connected')
                                : 'Disconnected',
                            style: TextStyle(
                              fontSize: 14,
                              fontWeight: FontWeight.w600,
                              color: controller.isDeviceConnected.value ? Colors.blue : Colors.redAccent,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text('ESP32 Battery', style: TextStyle(fontSize: 14)),
                      Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(
                            controller.isDeviceConnected.value
                                ? (controller.espBatteryPercentage.value > 20
                                    ? Icons.battery_charging_full_rounded
                                    : Icons.battery_alert_rounded)
                                : Icons.battery_unknown_rounded,
                            size: 18,
                            color: controller.isDeviceConnected.value
                                ? (controller.espBatteryPercentage.value > 20
                                    ? Colors.green
                                    : Colors.redAccent)
                                : Colors.grey,
                          ),
                          const SizedBox(width: 4),
                          Text(
                            controller.isDeviceConnected.value
                                ? '${controller.espBatteryPercentage.value}%'
                                : '${controller.espBatteryPercentage.value}% (Terakhir)',
                            style: const TextStyle(
                              fontSize: 14,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  // Tombol Aksi Koneksi
                  if (!controller.isDeviceConnected.value) ...[
                    SizedBox(
                      width: double.infinity,
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(
                          backgroundColor: Colors.blue,
                          foregroundColor: Colors.white,
                          padding: const EdgeInsets.symmetric(vertical: 12),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                        ),
                        icon: const Icon(Icons.bluetooth_searching_rounded),
                        label: const Text('Connect Device (ESP32)'),
                        onPressed: () => _showBluetoothConnectBottomSheet(context),
                      ),
                    ),
                  ] else ...[
                    Row(
                      children: [
                        Expanded(
                          child: OutlinedButton.icon(
                            style: OutlinedButton.styleFrom(
                              foregroundColor: Colors.redAccent,
                              side: const BorderSide(color: Colors.redAccent),
                              padding: const EdgeInsets.symmetric(vertical: 10),
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                            ),
                            icon: const Icon(Icons.close_rounded, size: 16),
                            label: const Text('Disconnect'),
                            onPressed: () => controller.disconnectDevice(),
                          ),
                        ),
                        const SizedBox(width: 10),
                        ElevatedButton.icon(
                          style: ElevatedButton.styleFrom(
                            backgroundColor: Colors.blue,
                            foregroundColor: Colors.white,
                            padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 16),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                          ),
                          icon: const Icon(Icons.sync_rounded, size: 16),
                          label: const Text('Sync OLED'),
                          onPressed: () async {
                            final success = await controller.sendCurrentFrameToEsp32();
                            Get.snackbar(
                              'Sync Frame OLED',
                              success
                                  ? 'Frame kanvas berhasil dikirim ke layar ESP32!'
                                  : 'Gagal mengirim frame. Pastikan ESP32 siap menerima.',
                              snackPosition: SnackPosition.TOP,
                              margin: const EdgeInsets.all(16),
                              borderRadius: 12,
                              backgroundColor: success ? Colors.blue.withValues(alpha: 0.95) : Colors.redAccent.withValues(alpha: 0.95),
                              colorText: Colors.white,
                              duration: const Duration(seconds: 2),
                            );
                          },
                        ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
          ),
          const SizedBox(height: 24),
          // 2. Widget: Canvas Data (hanya tampil jika switch Show Canvas Data enable)
          Obx(() {
            if (controller.showCanvasData.value) {
              return Column(
                children: [
                  _buildCanvasDataCard(context),
                  const SizedBox(height: 24),
                ],
              );
            }
            return const SizedBox.shrink();
          }),

          // 3. Widget: Last Command (hanya tampil jika switch Show Last Command enable)
          Obx(() {
            if (controller.showLastCommand.value) {
              return Column(
                children: [
                  _buildLastCommandCard(context),
                  const SizedBox(height: 24),
                ],
              );
            }
            return const SizedBox.shrink();
          }),

          _buildStatusCard(
            title: 'Google Maps Navigation',
            child: Obx(() {
              final isNavigating = controller.isMapsNavigating.value;
              final iconBytes = controller.mapsIcon.value;
              final title = controller.mapsTitle.value;
              final content = controller.mapsContent.value;
              final isDetailed = controller.isDetailedViewMode.value;

              Widget simpleContent;
              if (!isNavigating || (title.isEmpty && content.isEmpty)) {
                simpleContent = Row(
                  children: [
                    Container(
                      width: 44,
                      height: 44,
                      decoration: BoxDecoration(
                        color: Colors.blue.withValues(alpha: 0.08),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: const Icon(Icons.navigation_outlined, color: Colors.blue, size: 24),
                    ),
                    const SizedBox(width: 16),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            controller.mapsStatus.value,
                            style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            controller.isServiceRunning.value
                                ? 'Mulai rute navigasi di Google Maps'
                                : 'Aktifkan Master Service untuk membaca Maps',
                            style: TextStyle(fontSize: 12, color: Colors.grey.shade500),
                          ),
                        ],
                      ),
                    ),
                  ],
                );
              } else {
                simpleContent = Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.center,
                      children: [
                        // Kotak Ikon Panah (Gambar Asli Maps atau Icon fallback)
                        Container(
                          width: 52,
                          height: 52,
                          padding: const EdgeInsets.all(6),
                          decoration: BoxDecoration(
                            color: const Color(0xFF1B73E8), // Warna biru Google Maps
                            borderRadius: BorderRadius.circular(14),
                            boxShadow: [
                              BoxShadow(
                                color: const Color(0xFF1B73E8).withValues(alpha: 0.3),
                                blurRadius: 8,
                                offset: const Offset(0, 3),
                              ),
                            ],
                          ),
                          child: Center(
                            child: iconBytes != null && iconBytes.isNotEmpty
                                ? ClipRRect(
                                    borderRadius: BorderRadius.circular(8),
                                    child: Image.memory(
                                      iconBytes,
                                      width: 38,
                                      height: 38,
                                      fit: BoxFit.contain,
                                      errorBuilder: (_, __, ___) => _getFallbackTurnIcon(title),
                                    ),
                                  )
                                : _getFallbackTurnIcon(title),
                          ),
                        ),
                        const SizedBox(width: 16),
                        // Teks Instruksi & Nama Jalan
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                title.isNotEmpty ? title : 'Lanjutkan rute',
                                style: const TextStyle(
                                  fontSize: 16,
                                  fontWeight: FontWeight.bold,
                                  color: Color(0xFF1E293B),
                                ),
                                maxLines: 2,
                                overflow: TextOverflow.ellipsis,
                              ),
                              if (content.isNotEmpty) ...[
                                const SizedBox(height: 4),
                                Text(
                                  content,
                                  style: TextStyle(
                                    fontSize: 13,
                                    color: Colors.grey.shade700,
                                    fontWeight: FontWeight.w500,
                                  ),
                                  maxLines: 2,
                                  overflow: TextOverflow.ellipsis,
                                ),
                              ],
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    const Divider(height: 1),
                    const SizedBox(height: 10),
                    // Indikator Status & Waktu Update
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Row(
                          children: [
                            Container(
                              width: 8,
                              height: 8,
                              decoration: const BoxDecoration(
                                color: Colors.green,
                                shape: BoxShape.circle,
                              ),
                            ),
                            const SizedBox(width: 6),
                            const Text(
                              'Navigasi Aktif',
                              style: TextStyle(
                                fontSize: 11,
                                color: Colors.green,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ],
                        ),
                        if (controller.mapsTimestamp.value != null)
                          Text(
                            'Update: ${_formatTime(controller.mapsTimestamp.value!)}',
                            style: TextStyle(fontSize: 11, color: Colors.grey.shade500),
                          ),
                      ],
                    ),
                  ],
                );
              }

              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  simpleContent,
                  if (isDetailed) ...[
                    const SizedBox(height: 16),
                    _buildDetailedSection(
                      title: 'Notification Listener Raw Data',
                      items: [
                        _DetailRow('packageName', controller.mapsPackageName.value.isEmpty ? '(none)' : controller.mapsPackageName.value),
                        _DetailRow('id', '${controller.mapsId.value}'),
                        _DetailRow('title', controller.mapsTitle.value.isEmpty ? '(empty)' : controller.mapsTitle.value),
                        _DetailRow('content', controller.mapsContent.value.isEmpty ? '(empty)' : controller.mapsContent.value),
                        _DetailRow('onGoing', '${controller.mapsIsOngoing.value}'),
                        _DetailRow('canReply', '${controller.mapsCanReply.value}'),
                        _DetailRow('hasRemoved', '${controller.mapsHasRemoved.value}'),
                        _DetailRow(
                          'timestamp',
                          controller.mapsTimestamp.value != null
                              ? '${controller.mapsTimestamp.value!.millisecondsSinceEpoch} (${_formatTime(controller.mapsTimestamp.value!)})'
                              : '(none)',
                        ),
                        _DetailRow(
                          'largeIcon',
                          controller.mapsIcon.value != null
                              ? '${controller.mapsIcon.value!.lengthInBytes} bytes'
                              : '(null)',
                          previewBytes: controller.mapsIcon.value,
                        ),
                        _DetailRow(
                          'appIcon',
                          controller.mapsAppIcon.value != null
                              ? '${controller.mapsAppIcon.value!.lengthInBytes} bytes'
                              : '(null)',
                          previewBytes: controller.mapsAppIcon.value,
                        ),
                        _DetailRow(
                          'extrasPicture',
                          controller.mapsExtrasPicture.value != null
                              ? '${controller.mapsExtrasPicture.value!.lengthInBytes} bytes'
                              : '(null)',
                          previewBytes: controller.mapsExtrasPicture.value,
                        ),
                      ],
                    ),
                  ],
                ],
              );
            }),
          ),
          const SizedBox(height: 24),
          _buildStatusCard(
            title: 'Media Controller Status',
            child: Obx(() {
              final isDetailed = controller.isDetailedViewMode.value;
              final hasLargeIcon = controller.mediaLargeIcon.value != null &&
                  controller.mediaLargeIcon.value!.isNotEmpty;
              final isPlaying = controller.isPlaying.value;
              final title = controller.mediaTitle.value;
              final artist = controller.mediaArtist.value;
              final durationMs = controller.mediaDurationMs.value;
              final positionMs = controller.mediaPositionMs.value;

              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Container(
                        width: 52,
                        height: 52,
                        decoration: BoxDecoration(
                          color: Colors.blue.withValues(alpha: 0.08),
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(color: Colors.blue.withValues(alpha: 0.1)),
                        ),
                        child: Center(
                          child: hasLargeIcon
                              ? ClipRRect(
                                  borderRadius: BorderRadius.circular(12),
                                  child: Image.memory(
                                    controller.mediaLargeIcon.value!,
                                    width: 50,
                                    height: 50,
                                    fit: BoxFit.cover,
                                  ),
                                )
                              : const Icon(Icons.music_note_rounded, color: Colors.blue, size: 28),
                        ),
                      ),
                      const SizedBox(width: 16),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              title.isNotEmpty
                                  ? title
                                  : (isPlaying ? 'Playing Audio' : 'Tidak ada media yang diputar'),
                              style: const TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.bold,
                                color: Color(0xFF1E293B),
                              ),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                            const SizedBox(height: 3),
                            Text(
                              artist.isNotEmpty
                                  ? artist
                                  : (controller.mediaPackageName.value.isNotEmpty
                                      ? controller.mediaPackageName.value
                                      : 'Buka Spotify / Music Player'),
                              style: TextStyle(
                                fontSize: 12,
                                color: Colors.grey.shade600,
                                fontWeight: FontWeight.w500,
                              ),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  if (durationMs > 0) ...[
                    const SizedBox(height: 12),
                    SliderTheme(
                      data: SliderTheme.of(context).copyWith(
                        trackHeight: 3,
                        thumbShape: const RoundSliderThumbShape(enabledThumbRadius: 6),
                        overlayShape: const RoundSliderOverlayShape(overlayRadius: 12),
                        activeTrackColor: Colors.blue,
                        inactiveTrackColor: Colors.blue.withValues(alpha: 0.15),
                        thumbColor: Colors.blue,
                      ),
                      child: Slider(
                        value: positionMs.clamp(0, durationMs).toDouble(),
                        min: 0.0,
                        max: durationMs.toDouble(),
                        onChanged: (val) {
                          controller.seekMedia(val.toInt());
                        },
                      ),
                    ),
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 10),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(
                            controller.formatDuration(positionMs),
                            style: TextStyle(
                              fontSize: 11,
                              color: Colors.grey.shade600,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                          Text(
                            controller.formatDuration(durationMs),
                            style: TextStyle(
                              fontSize: 11,
                              color: Colors.grey.shade600,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ] else if (isPlaying) ...[
                    const SizedBox(height: 12),
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 10),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(
                            controller.formatDuration(positionMs),
                            style: TextStyle(
                              fontSize: 11,
                              color: Colors.grey.shade600,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                          Text(
                            'Streaming / Unknown Duration',
                            style: TextStyle(fontSize: 11, color: Colors.grey.shade500),
                          ),
                        ],
                      ),
                    ),
                  ],
                  const SizedBox(height: 8),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                    children: [
                      IconButton(
                        iconSize: 32,
                        onPressed: controller.previousMedia,
                        icon: const Icon(Icons.skip_previous_rounded, color: Colors.blue),
                      ),
                      IconButton(
                        iconSize: 52,
                        onPressed: controller.playPauseMedia,
                        icon: Icon(
                          isPlaying
                              ? Icons.pause_circle_filled_rounded
                              : Icons.play_circle_fill_rounded,
                          color: Colors.blue,
                        ),
                      ),
                      IconButton(
                        iconSize: 32,
                        onPressed: controller.nextMedia,
                        icon: const Icon(Icons.skip_next_rounded, color: Colors.blue),
                      ),
                    ],
                  ),
                  if (isDetailed) ...[
                    const SizedBox(height: 16),
                    _buildDetailedSection(
                      title: 'Media Playback Raw Data',
                      items: [
                        _DetailRow(
                          'packageName',
                          controller.mediaPackageName.value.isEmpty
                              ? '(none / system)'
                              : controller.mediaPackageName.value,
                        ),
                        _DetailRow(
                          'track (title)',
                          title.isEmpty ? '(none)' : title,
                        ),
                        _DetailRow(
                          'artist',
                          artist.isEmpty ? '(none)' : artist,
                        ),
                        _DetailRow(
                          'album',
                          controller.mediaAlbum.value.isEmpty
                              ? '(none)'
                              : controller.mediaAlbum.value,
                        ),
                        _DetailRow('isPlaying', '$isPlaying'),
                        _DetailRow(
                          'positionMs',
                          '$positionMs ms (${controller.formatDuration(positionMs)})',
                        ),
                        _DetailRow(
                          'durationMs',
                          '$durationMs ms (${controller.formatDuration(durationMs)})',
                        ),
                        _DetailRow(
                          'progress',
                          durationMs > 0
                              ? '${((positionMs / durationMs) * 100).toStringAsFixed(1)}%'
                              : '0%',
                        ),
                        _DetailRow('onGoing', '${controller.mediaIsOngoing.value}'),
                        _DetailRow(
                          'lastChecked',
                          controller.mediaLastChecked.value != null
                              ? _formatTime(controller.mediaLastChecked.value!)
                              : '(never)',
                        ),
                        _DetailRow(
                          'largeIcon (Album Art)',
                          controller.mediaLargeIcon.value != null
                              ? '${controller.mediaLargeIcon.value!.lengthInBytes} bytes'
                              : '(null)',
                          previewBytes: controller.mediaLargeIcon.value,
                        ),
                        _DetailRow(
                          'appIcon',
                          controller.mediaAppIcon.value != null
                              ? '${controller.mediaAppIcon.value!.lengthInBytes} bytes'
                              : '(null)',
                          previewBytes: controller.mediaAppIcon.value,
                        ),
                      ],
                    ),
                  ],
                ],
              );
            }),
          ),
        ],
      ),
    ),
    );
  }

  Widget _buildDetailedSection({required String title, required List<_DetailRow> items}) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: const Color(0xFFF8FAFC), // Slate 50 clean light background
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: const Color(0xFFE2E8F0)), // Slate 200 light border
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  const Icon(Icons.data_object_rounded, color: Colors.blue, size: 16),
                  const SizedBox(width: 8),
                  Text(
                    title,
                    style: const TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.bold,
                      color: Color(0xFF1E293B),
                      letterSpacing: 0.2,
                    ),
                  ),
                ],
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                decoration: BoxDecoration(
                  color: Colors.blue.withValues(alpha: 0.1),
                  borderRadius: BorderRadius.circular(4),
                ),
                child: const Text(
                  'DETAILED',
                  style: TextStyle(
                    fontSize: 9,
                    color: Colors.blue,
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          const Divider(height: 1, color: Color(0xFFE2E8F0)),
          const SizedBox(height: 8),
          ...items.map((item) => Padding(
                padding: const EdgeInsets.symmetric(vertical: 3.0),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    SizedBox(
                      width: 110,
                      child: Text(
                        item.key,
                        style: const TextStyle(
                          fontSize: 11,
                          fontFamily: 'monospace',
                          color: Color(0xFF64748B), // Slate 500
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                    const Text(': ', style: TextStyle(color: Color(0xFF94A3B8), fontSize: 11)),
                    Expanded(
                      child: Row(
                        children: [
                          if (item.previewBytes != null && item.previewBytes!.isNotEmpty) ...[
                            Container(
                              width: 22,
                              height: 22,
                              margin: const EdgeInsets.only(right: 6),
                              decoration: BoxDecoration(
                                border: Border.all(color: Colors.blue.withValues(alpha: 0.3)),
                                borderRadius: BorderRadius.circular(4),
                              ),
                              child: ClipRRect(
                                borderRadius: BorderRadius.circular(3),
                                child: Image.memory(item.previewBytes!, fit: BoxFit.cover),
                              ),
                            ),
                          ],
                          Expanded(
                            child: Text(
                              item.value,
                              style: const TextStyle(
                                fontSize: 11,
                                fontFamily: 'monospace',
                                color: Color(0xFF0F172A), // Slate 900
                                fontWeight: FontWeight.w500,
                              ),
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              )),
        ],
      ),
    );
  }

  Widget _buildStatusCard({required String title, required Widget child}) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(20),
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
          Text(
            title,
            style: const TextStyle(
              fontSize: 12,
              color: Colors.grey,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 16),
          child,
        ],
      ),
    );
  }

  Widget _getFallbackTurnIcon(String text) {
    final lower = text.toLowerCase();
    IconData iconData = Icons.navigation;
    if (lower.contains('kanan') || lower.contains('right')) {
      iconData = Icons.turn_right;
    } else if (lower.contains('kiri') || lower.contains('left')) {
      iconData = Icons.turn_left;
    } else if (lower.contains('putar') || lower.contains('u-turn')) {
      iconData = Icons.u_turn_left;
    } else if (lower.contains('lurus') || lower.contains('straight')) {
      iconData = Icons.straight;
    } else if (lower.contains('bundaran') || lower.contains('roundabout')) {
      iconData = Icons.roundabout_left;
    }
    return Icon(iconData, color: Colors.white, size: 28);
  }

  String _formatTime(DateTime time) {
    final hour = time.hour.toString().padLeft(2, '0');
    final minute = time.minute.toString().padLeft(2, '0');
    final second = time.second.toString().padLeft(2, '0');
    return '$hour:$minute:$second';
  }

  /// Bottom Sheet untuk memilih dan menghubungkan ke perangkat Bluetooth Serial (ESP32)
  void _showBluetoothConnectBottomSheet(BuildContext context) {
    controller.getPairedDevices();
    Get.bottomSheet(
      isScrollControlled: true,
      ConstrainedBox(
        constraints: BoxConstraints(maxHeight: MediaQuery.of(context).size.height * 0.8),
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
              child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Row(
                    children: [
                      Icon(Icons.bluetooth_rounded, color: Colors.blue),
                      SizedBox(width: 8),
                      Text(
                        'Pilih Perangkat ESP32',
                        style: TextStyle(fontSize: 17, fontWeight: FontWeight.bold),
                      ),
                    ],
                  ),
                  IconButton(
                    icon: const Icon(Icons.close_rounded),
                    onPressed: () => Get.back(),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              const Text(
                'Pilih modul ESP32 Bluetooth Classic yang telah dipasangkan (paired) dengan smartphone Anda:',
                style: TextStyle(fontSize: 12, color: Colors.grey),
              ),
              const SizedBox(height: 12),

              // Status Error jika ada
              Obx(() {
                if (controller.connectionError.value.isNotEmpty) {
                  return Container(
                    margin: const EdgeInsets.only(bottom: 12),
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: Colors.red.shade50,
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: Colors.red.shade200),
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.error_outline, color: Colors.red, size: 18),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            controller.connectionError.value,
                            style: const TextStyle(fontSize: 12, color: Colors.red),
                          ),
                        ),
                      ],
                    ),
                  );
                }
                return const SizedBox.shrink();
              }),

              // List Perangkat
              Expanded(
                child: Obx(() {
                  if (controller.isConnecting.value) {
                    return const Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          CircularProgressIndicator(),
                          SizedBox(height: 16),
                          Text('Menghubungkan ke ESP32...', style: TextStyle(fontSize: 13, color: Colors.grey)),
                        ],
                      ),
                    );
                  }

                  final list = controller.getPairedDevices();
                  return FutureBuilder(
                    future: list,
                    builder: (context, snapshot) {
                      final devices = snapshot.data ?? [];
                      if (devices.isEmpty) {
                        return Center(
                          child: Padding(
                            padding: const EdgeInsets.symmetric(vertical: 24),
                            child: Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Icon(Icons.bluetooth_searching, size: 48, color: Colors.grey.shade400),
                                const SizedBox(height: 12),
                                const Text(
                                  'Belum ada perangkat Bluetooth yang dipasangkan (paired).',
                                  textAlign: TextAlign.center,
                                  style: TextStyle(fontSize: 13, color: Colors.grey),
                                ),
                                const SizedBox(height: 6),
                                const Text(
                                  'Silakan pairing ESP32 terlebih dahulu melalui Pengaturan Bluetooth Android.',
                                  textAlign: TextAlign.center,
                                  style: TextStyle(fontSize: 11, color: Colors.grey),
                                ),
                              ],
                            ),
                          ),
                        );
                      }

                      return ListView.separated(
                        shrinkWrap: true,
                        itemCount: devices.length,
                        separatorBuilder: (_, __) => const Divider(height: 1),
                        itemBuilder: (context, index) {
                          final dev = devices[index];
                          final isThisConnected = controller.isDeviceConnected.value &&
                              controller.connectedDeviceAddress.value == dev.address;
                          return ListTile(
                            contentPadding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
                            leading: Container(
                              width: 40,
                              height: 40,
                              decoration: BoxDecoration(
                                color: isThisConnected ? Colors.blue.shade50 : Colors.grey.shade100,
                                borderRadius: BorderRadius.circular(10),
                              ),
                              child: Icon(
                                isThisConnected ? Icons.bluetooth_connected : Icons.memory,
                                color: isThisConnected ? Colors.blue : Colors.grey.shade700,
                              ),
                            ),
                            title: Text(
                              dev.name,
                              style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
                            ),
                            subtitle: Text(
                              dev.address,
                              style: const TextStyle(fontSize: 11, color: Colors.grey),
                            ),
                            trailing: isThisConnected
                                ? const Chip(
                                    label: Text('Terkoneksi', style: TextStyle(fontSize: 11, color: Colors.blue)),
                                    backgroundColor: Color(0xFFEFF6FF),
                                  )
                                : ElevatedButton(
                                    style: ElevatedButton.styleFrom(
                                      backgroundColor: Colors.blue,
                                      foregroundColor: Colors.white,
                                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
                                      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                                    ),
                                    child: const Text('Connect', style: TextStyle(fontSize: 12)),
                                    onPressed: () async {
                                      final ok = await controller.connectDevice(dev.address, dev.name);
                                      if (ok) {
                                        Get.back();
                                        Get.snackbar(
                                          'ESP32 Terhubung',
                                          'Terkoneksi ke ${dev.name} (${dev.address})',
                                          snackPosition: SnackPosition.TOP,
                                          margin: const EdgeInsets.all(16),
                                          borderRadius: 12,
                                          backgroundColor: Colors.blue.withValues(alpha: 0.95),
                                          colorText: Colors.white,
                                          duration: const Duration(seconds: 2),
                                        );
                                      }
                                    },
                                  ),
                          );
                        },
                      );
                    },
                  );
                }),
              ),
              const SizedBox(height: 12),

              // Tombol Buka Pengaturan Bluetooth Smartphone
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      style: OutlinedButton.styleFrom(
                        padding: const EdgeInsets.symmetric(vertical: 12),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                      ),
                      icon: const Icon(Icons.settings_bluetooth_rounded, size: 18),
                      label: const Text('Buka Pengaturan Bluetooth HP'),
                      onPressed: () => controller.openBluetoothSettings(),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton(
                    tooltip: 'Segarkan Daftar',
                    icon: const Icon(Icons.refresh_rounded, color: Colors.blue),
                    onPressed: () => controller.getPairedDevices(),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    ),
  ),
);
  }

  /// Widget: Menampilkan data byte kanvas murni dari Preview
  Widget _buildCanvasDataCard(BuildContext context) {
    return _buildStatusCard(
      title: 'Canvas Data',
      child: Obx(() {
        final hexData = controller.canvasHexData.value;
        if (hexData.isEmpty) {
          return const Padding(
            padding: EdgeInsets.symmetric(vertical: 8.0),
            child: Text(
              'Memuat data canvas...',
              style: TextStyle(fontSize: 13, color: Colors.grey),
            ),
          );
        }
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Container(
              height: 140,
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: const Color(0xFFF8FAFC),
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: const Color(0xFFE2E8F0)),
              ),
              child: SingleChildScrollView(
                child: SelectableText(
                  hexData,
                  style: const TextStyle(
                    fontFamily: 'monospace',
                    fontSize: 11,
                    color: Color(0xFF334155),
                    height: 1.4,
                  ),
                ),
              ),
            ),
            const SizedBox(height: 6),
            Align(
              alignment: Alignment.centerRight,
              child: TextButton.icon(
                style: TextButton.styleFrom(
                  foregroundColor: Colors.blue,
                  visualDensity: VisualDensity.compact,
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                ),
                icon: const Icon(Icons.copy_rounded, size: 14),
                label: const Text('Salin Data', style: TextStyle(fontSize: 12)),
                onPressed: () {
                  Clipboard.setData(ClipboardData(text: hexData));
                  Get.snackbar(
                    'Tersalin',
                    'Data byte kanvas berhasil disalin ke clipboard',
                    snackPosition: SnackPosition.TOP,
                    margin: const EdgeInsets.all(16),
                    borderRadius: 12,
                    backgroundColor: Colors.blue.withValues(alpha: 0.95),
                    colorText: Colors.white,
                    duration: const Duration(seconds: 1),
                  );
                },
              ),
            ),
          ],
        );
      }),
    );
  }

  /// Widget: Menampilkan perintah terakhir yang diterima dari ESP32
  Widget _buildLastCommandCard(BuildContext context) {
    return _buildStatusCard(
      title: 'Last Command',
      child: Obx(() {
        final lastCmd = controller.lastReceivedCommand.value;
        final history = controller.commandHistory;

        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('Command', style: TextStyle(fontSize: 14)),
                Text(
                  lastCmd.isNotEmpty ? lastCmd : '(Belum ada)',
                  style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    fontFamily: 'monospace',
                    color: lastCmd.isNotEmpty ? Colors.blue : Colors.grey,
                  ),
                ),
              ],
            ),
            if (history.isNotEmpty) ...[
              const SizedBox(height: 12),
              Container(
                height: 110,
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: const Color(0xFFF8FAFC),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: const Color(0xFFE2E8F0)),
                ),
                child: ListView.builder(
                  shrinkWrap: true,
                  itemCount: history.length,
                  itemBuilder: (context, index) {
                    return Padding(
                      padding: const EdgeInsets.symmetric(vertical: 2.0),
                      child: Text(
                        history[index],
                        style: const TextStyle(
                          fontFamily: 'monospace',
                          fontSize: 11,
                          color: Color(0xFF475569),
                        ),
                      ),
                    );
                  },
                ),
              ),
              const SizedBox(height: 6),
              Align(
                alignment: Alignment.centerRight,
                child: TextButton.icon(
                  style: TextButton.styleFrom(
                    foregroundColor: Colors.redAccent,
                    visualDensity: VisualDensity.compact,
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  ),
                  icon: const Icon(Icons.delete_outline_rounded, size: 14),
                  label: const Text('Clear Log', style: TextStyle(fontSize: 12)),
                  onPressed: () => controller.clearCommandHistory(),
                ),
              ),
            ],
          ],
        );
      }),
    );
  }
}

class _DetailRow {
  final String key;
  final String value;
  final Uint8List? previewBytes;

  _DetailRow(this.key, this.value, {this.previewBytes});
}
