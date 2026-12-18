import 'dart:async';
import 'dart:typed_data';
import 'package:get/get.dart';
import '../../../core/services/notification_service.dart';
import '../../../core/services/bluetooth_service.dart';
import '../../preview/controllers/preview_controller.dart';

class DashboardController extends GetxController {
  final NotificationService _notificationService = Get.find<NotificationService>();
  final BluetoothService _bluetoothService = Get.find<BluetoothService>();

  RxBool get isDeviceConnected => _bluetoothService.isDeviceConnected;
  RxBool get isConnecting => _bluetoothService.isConnecting;
  RxString get connectedDeviceName => _bluetoothService.connectedDeviceName;
  RxString get connectedDeviceAddress => _bluetoothService.connectedDeviceAddress;
  RxString get connectionError => _bluetoothService.connectionError;

  // Persentase baterai milik ESP32 (yang tampil di Device Status)
  RxInt get espBatteryPercentage => _bluetoothService.espBatteryPercentage;
  RxInt get batteryPercentage => _notificationService.batteryPercentage;

  // Stream FPS & Debug Switches
  RxInt get streamFps => _bluetoothService.streamFps;
  RxBool get showCanvasData => _bluetoothService.showCanvasData;
  RxBool get showLastCommand => _bluetoothService.showLastCommand;

  // Data Paket Frame & Command History
  Rx<Uint8List?> get lastSentPacket => _bluetoothService.lastSentPacket;
  Rx<DateTime?> get lastSentTimestamp => _bluetoothService.lastSentTimestamp;
  RxInt get sentFrameCount => _bluetoothService.sentFrameCount;
  RxString get lastReceivedCommand => _bluetoothService.lastReceivedCommand;
  Rx<DateTime?> get lastCommandTimestamp => _bluetoothService.lastCommandTimestamp;
  RxList<String> get commandHistory => _bluetoothService.commandHistory;

  // Data Byte Kanvas langsung dari Preview (tanpa harus konek ESP32)
  final canvasBytes = Rx<Uint8List?>(null);
  final canvasHexData = ''.obs;
  Timer? _canvasSyncTimer;

  void setStreamFps(int val) => _bluetoothService.setStreamFps(val);
  void clearCommandHistory() => _bluetoothService.clearCommandHistory();

  // Bluetooth actions
  Future<List<BluetoothDeviceInfo>> getPairedDevices() => _bluetoothService.getPairedDevices();
  Future<bool> connectDevice(String address, String name) => _bluetoothService.connectDevice(address, name);
  Future<void> disconnectDevice() => _bluetoothService.disconnectDevice();
  Future<void> openBluetoothSettings() => _bluetoothService.openBluetoothSettings();
  Future<bool> sendCurrentFrameToEsp32({bool force = true}) =>
      _bluetoothService.sendCurrentFrameToEsp32(force: force);

  @override
  void onInit() {
    super.onInit();
    _notificationService.syncServiceStatus();
    _setupCanvasSync();
  }

  @override
  void onClose() {
    _canvasSyncTimer?.cancel();
    super.onClose();
  }

  void _setupCanvasSync() {
    ever(showCanvasData, (bool show) {
      if (show) {
        refreshCanvasDataFromPreview();
        _canvasSyncTimer?.cancel();
        _canvasSyncTimer = Timer.periodic(const Duration(milliseconds: 500), (_) {
          if (showCanvasData.value) {
            refreshCanvasDataFromPreview();
          }
        });
      } else {
        _canvasSyncTimer?.cancel();
      }
    });

    if (showCanvasData.value) {
      refreshCanvasDataFromPreview();
      _canvasSyncTimer = Timer.periodic(const Duration(milliseconds: 500), (_) {
        if (showCanvasData.value) {
          refreshCanvasDataFromPreview();
        }
      });
    }
  }

  /// Mengambil data byte kanvas langsung dari PreviewController
  Future<void> refreshCanvasDataFromPreview() async {
    try {
      if (!Get.isRegistered<PreviewController>()) {
        Get.put(PreviewController());
      }
      final previewCtrl = Get.find<PreviewController>();
      final Uint8List buffer = await previewCtrl.generateSsd1306Buffer();
      canvasBytes.value = buffer;

      // Format murni data byte dalam baris hex (16 byte per baris)
      final sb = StringBuffer();
      for (int i = 0; i < buffer.length; i++) {
        sb.write(buffer[i].toRadixString(16).padLeft(2, '0').toUpperCase());
        if ((i + 1) % 16 == 0) {
          if (i + 1 < buffer.length) sb.write('\n');
        } else {
          sb.write(' ');
        }
      }
      canvasHexData.value = sb.toString();
    } catch (_) {}
  }

  // View Mode
  RxBool get isDetailedViewMode => _notificationService.isDetailedViewMode;

  // Expose status to View (Simple Mode)
  RxBool get isServiceRunning => _notificationService.isListening;
  RxString get serviceStatusMsg => _notificationService.serviceStatusMsg;
  RxString get mapsStatus => _notificationService.mapsStatus;
  RxString get mapsTitle => _notificationService.mapsTitle;
  RxString get mapsContent => _notificationService.mapsContent;
  Rx<Uint8List?> get mapsIcon => _notificationService.mapsIcon;
  Rx<DateTime?> get mapsTimestamp => _notificationService.mapsTimestamp;
  RxBool get isMapsNavigating => _notificationService.isMapsNavigating;

  // Detailed Maps variables
  RxString get mapsPackageName => _notificationService.mapsPackageName;
  RxInt get mapsId => _notificationService.mapsId;
  RxBool get mapsIsOngoing => _notificationService.mapsIsOngoing;
  RxBool get mapsCanReply => _notificationService.mapsCanReply;
  RxBool get mapsHasRemoved => _notificationService.mapsHasRemoved;
  Rx<Uint8List?> get mapsAppIcon => _notificationService.mapsAppIcon;
  Rx<Uint8List?> get mapsExtrasPicture => _notificationService.mapsExtrasPicture;

  // Media variables (Simple & Detailed)
  RxString get mediaStatus => _notificationService.mediaStatus;
  RxString get mediaTitle => _notificationService.mediaTitle;
  RxString get mediaArtist => _notificationService.mediaArtist;
  RxString get mediaAlbum => _notificationService.mediaAlbum;
  RxInt get mediaPositionMs => _notificationService.mediaPositionMs;
  RxInt get mediaDurationMs => _notificationService.mediaDurationMs;
  RxDouble get mediaPlaybackSpeed => _notificationService.mediaPlaybackSpeed;
  RxString get mediaPackageName => _notificationService.mediaPackageName;
  Rx<Uint8List?> get mediaLargeIcon => _notificationService.mediaLargeIcon;
  Rx<Uint8List?> get mediaAppIcon => _notificationService.mediaAppIcon;
  RxBool get mediaIsOngoing => _notificationService.mediaIsOngoing;
  Rx<DateTime?> get mediaLastChecked => _notificationService.mediaLastChecked;
  RxBool get isPlaying => _notificationService.isPlaying;

  void toggleService(bool value) {
    if (value) {
      _notificationService.startService();
    } else {
      _notificationService.stopService();
    }
  }

  // Media Controls Forwarded
  void playPauseMedia() => _notificationService.playPauseMedia();
  void nextMedia() => _notificationService.nextMedia();
  void previousMedia() => _notificationService.previousMedia();
  void seekMedia(int positionMs) => _notificationService.seekMedia(positionMs);
  String formatDuration(int ms) => _notificationService.formatDuration(ms);
}
