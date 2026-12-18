import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:get/get.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'notification_service.dart';
import 'oled_canvas_service.dart';
import '../../modules/preview/controllers/preview_controller.dart';

class BluetoothDeviceInfo {
  final String name;
  final String address;

  const BluetoothDeviceInfo({required this.name, required this.address});

  factory BluetoothDeviceInfo.fromMap(Map<dynamic, dynamic> map) {
    return BluetoothDeviceInfo(
      name: (map['name'] as String?)?.isNotEmpty == true
          ? (map['name'] as String)
          : 'Perangkat Tanpa Nama',
      address: (map['address'] as String?) ?? '',
    );
  }
}

class BluetoothService extends GetxService with WidgetsBindingObserver {
  static const MethodChannel _channel = MethodChannel('com.mview.connect/bluetooth');

  final isDeviceConnected = false.obs;
  final isConnecting = false.obs;
  final connectedDeviceName = ''.obs;
  final connectedDeviceAddress = ''.obs;
  final connectionError = ''.obs;

  // Status background & auto-reconnect
  final isAppInBackground = false.obs;
  final isAutoReconnectActive = false.obs;
  final lastConnectedDeviceAddress = ''.obs;
  final lastConnectedDeviceName = ''.obs;
  Timer? _autoReconnectTimer;
  bool _isUserInitiatedDisconnect = false;

  // Persentase baterai milik ESP32 yang dikirim lewat Serial (BAT:<0-100>)
  final espBatteryPercentage = 100.obs;

  // Daftar perangkat paired Bluetooth
  final pairedDevices = <BluetoothDeviceInfo>[].obs;

  // Konfigurasi FPS & Debugger
  final streamFps = 10.obs; // Default: 10 FPS, Max: 30 FPS, Min: 1 FPS
  final backgroundFps = 10.obs; // Default: 10 FPS, Max: 30 FPS, Min: 1 FPS
  final showCanvasData = false.obs;
  final showLastCommand = false.obs;

  // Data Paket Frame Terakhir
  final lastSentPacket = Rx<Uint8List?>(null);
  final lastSentTimestamp = Rx<DateTime?>(null);
  final sentFrameCount = 0.obs;
  final lastPacketSize = 0.obs;
  final isLastPacketCompressed = false.obs;
  final compressionRatio = 0.0.obs;

  // Perintah Terakhir dari ESP32
  final lastReceivedCommand = ''.obs;
  final lastCommandTimestamp = Rx<DateTime?>(null);
  final commandHistory = <String>[].obs;

  // Timer auto frame sync ke ESP32
  Timer? _autoSyncTimer;
  final isAutoSync = true.obs;
  bool _isSendingFrame = false;
  Uint8List? _lastBufferSent;
  DateTime? _lastBufferSentTime;

  Future<BluetoothService> init() async {
    WidgetsBinding.instance.addObserver(this);
    _channel.setMethodCallHandler(_handleNativeMethodCall);
    try {
      final prefs = await SharedPreferences.getInstance();
      streamFps.value = (prefs.getInt('oled_stream_fps') ?? 10).clamp(1, 30);
      backgroundFps.value = (prefs.getInt('oled_background_fps') ?? 10).clamp(1, 30);
      showCanvasData.value = prefs.getBool('show_canvas_data') ?? false;
      showLastCommand.value = prefs.getBool('show_last_command') ?? false;
      lastConnectedDeviceAddress.value = prefs.getString('last_bt_device_address') ?? '';
      lastConnectedDeviceName.value = prefs.getString('last_bt_device_name') ?? '';
    } catch (_) {}
    return this;
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    super.didChangeAppLifecycleState(state);
    if (state == AppLifecycleState.paused || state == AppLifecycleState.hidden) {
      isAppInBackground.value = true;
      if (isDeviceConnected.value && isAutoSync.value) {
        _startAutoSync(); // Beralih ke background FPS yang ditentukan di Settings
      }
    } else if (state == AppLifecycleState.resumed) {
      isAppInBackground.value = false;
      if (isDeviceConnected.value && isAutoSync.value) {
        _startAutoSync(); // Kembalikan ke normal stream FPS
      }
    }
  }

  Future<void> _saveConnectedDevice(String address, String name) async {
    lastConnectedDeviceAddress.value = address;
    lastConnectedDeviceName.value = name;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString('last_bt_device_address', address);
      await prefs.setString('last_bt_device_name', name);
    } catch (_) {}
  }

  void _startAutoReconnect() {
    if (_autoReconnectTimer != null || isDeviceConnected.value) return;
    if (lastConnectedDeviceAddress.value.isEmpty) return;

    isAutoReconnectActive.value = true;
    debugPrint('[Bluetooth] Memulai background auto-reconnect ke ${lastConnectedDeviceAddress.value}...');
    _autoReconnectTimer = Timer.periodic(const Duration(seconds: 4), (_) async {
      if (isDeviceConnected.value) {
        _stopAutoReconnect();
        return;
      }
      if (isConnecting.value) return;

      debugPrint('[Bluetooth] Auto-reconnecting ke ${lastConnectedDeviceName.value}...');
      connectionError.value = 'Menyambung kembali ke ESP32...';
      final success = await connectDevice(
        lastConnectedDeviceAddress.value,
        lastConnectedDeviceName.value,
      );
      if (success) {
        _stopAutoReconnect();
      }
    });
  }

  void _stopAutoReconnect() {
    _autoReconnectTimer?.cancel();
    _autoReconnectTimer = null;
    isAutoReconnectActive.value = false;
  }

  Future<void> setStreamFps(int value) async {
    final clamped = value.clamp(1, 30);
    streamFps.value = clamped;
    if (isDeviceConnected.value && isAutoSync.value && !isAppInBackground.value) {
      _startAutoSync();
    }
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setInt('oled_stream_fps', clamped);
    } catch (_) {}
  }

  Future<void> setBackgroundFps(int value) async {
    final clamped = value.clamp(1, 30);
    backgroundFps.value = clamped;
    if (isDeviceConnected.value && isAutoSync.value && isAppInBackground.value) {
      _startAutoSync();
    }
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setInt('oled_background_fps', clamped);
    } catch (_) {}
  }

  Future<void> setShowCanvasData(bool value) async {
    showCanvasData.value = value;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setBool('show_canvas_data', value);
    } catch (_) {}
  }

  Future<void> setShowLastCommand(bool value) async {
    showLastCommand.value = value;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setBool('show_last_command', value);
    } catch (_) {}
  }

  void clearCommandHistory() {
    commandHistory.clear();
  }

  Future<dynamic> _handleNativeMethodCall(MethodCall call) async {
    switch (call.method) {
      case 'onConnectionChanged':
        final Map<dynamic, dynamic> args = call.arguments as Map<dynamic, dynamic>? ?? {};
        final bool connected = args['connected'] as bool? ?? false;
        isDeviceConnected.value = connected;
        if (connected) {
          isConnecting.value = false;
          connectedDeviceName.value = (args['name'] as String?) ?? '';
          connectedDeviceAddress.value = (args['address'] as String?) ?? '';
          connectionError.value = '';
          _saveConnectedDevice(connectedDeviceAddress.value, connectedDeviceName.value);
          _stopAutoReconnect();
          _startAutoSync();
        } else {
          isConnecting.value = false;
          connectedDeviceName.value = '';
          connectedDeviceAddress.value = '';
          if (args.containsKey('error')) {
            connectionError.value = (args['error'] as String?) ?? 'Koneksi terputus';
          }
          _stopAutoSync();
          // Jika disconnect terjadi bukan atas inisiatif pengguna, jalankan auto-reconnect
          if (!_isUserInitiatedDisconnect && lastConnectedDeviceAddress.value.isNotEmpty) {
            _startAutoReconnect();
          }
        }
        break;

      case 'onDataReceived':
        final String line = (call.arguments as String?) ?? '';
        _processIncomingData(line);
        break;

      default:
        break;
    }
  }

  /// Memproses baris data/perintah yang dikirim oleh tombol/sensor ESP32
  void _processIncomingData(String rawLine) {
    final line = rawLine.trim();
    if (line.isEmpty) return;

    debugPrint('[ESP32 BT RX] $line');
    final upper = line.toUpperCase();
    final now = DateTime.now();

    lastReceivedCommand.value = line;
    lastCommandTimestamp.value = now;
    final timeStr =
        "${now.hour.toString().padLeft(2, '0')}:${now.minute.toString().padLeft(2, '0')}:${now.second.toString().padLeft(2, '0')}";

    String actionDesc = 'CMD';

    // 1. Perintah Media Control
    if (upper == 'CMD:PLAYPAUSE' || upper == 'CMD:MEDIA_PLAY_PAUSE') {
      actionDesc = 'Media Play/Pause';
      try {
        final notifService = Get.find<NotificationService>();
        notifService.playPauseMedia();
        sendText('RES:OK:PLAYPAUSE');
      } catch (_) {}
    } else if (upper == 'CMD:NEXT' || upper == 'CMD:MEDIA_NEXT') {
      actionDesc = 'Media Next Track';
      try {
        final notifService = Get.find<NotificationService>();
        notifService.nextMedia();
        sendText('RES:OK:NEXT');
      } catch (_) {}
    } else if (upper == 'CMD:PREV' || upper == 'CMD:MEDIA_PREV') {
      actionDesc = 'Media Prev Track';
      try {
        final notifService = Get.find<NotificationService>();
        notifService.previousMedia();
        sendText('RES:OK:PREV');
      } catch (_) {}
    } else if (upper == 'CMD:VOL_UP') {
      actionDesc = 'Volume Audio +';
      try {
        const MethodChannel('com.mview.connect/media').invokeMethod('volumeUp');
        sendText('RES:OK:VOL_UP');
      } catch (_) {}
    } else if (upper == 'CMD:VOL_DOWN') {
      actionDesc = 'Volume Audio -';
      try {
        const MethodChannel('com.mview.connect/media').invokeMethod('volumeDown');
        sendText('RES:OK:VOL_DOWN');
      } catch (_) {}
    }

    // 2. Perintah Ganti Template Layar
    else if (upper == 'CMD:TEMPLATE_NEXT' || upper == 'CMD:NEXT_TEMPLATE') {
      actionDesc = 'Next Active Template';
      if (Get.isRegistered<PreviewController>()) {
        final previewCtrl = Get.find<PreviewController>();
        previewCtrl.cycleToNextActiveTemplate();
        sendText('RES:OK:TEMPLATE:${previewCtrl.activeTemplateName.value}');
        sendCurrentFrameToEsp32(force: true);
      }
    } else if (upper == 'CMD:TEMPLATE_PREV' || upper == 'CMD:PREV_TEMPLATE') {
      actionDesc = 'Prev Active Template';
      if (Get.isRegistered<PreviewController>()) {
        final previewCtrl = Get.find<PreviewController>();
        previewCtrl.cycleToPreviousActiveTemplate();
        sendText('RES:OK:TEMPLATE:${previewCtrl.activeTemplateName.value}');
        sendCurrentFrameToEsp32(force: true);
      }
    }

    // 3. Laporan Persentase Baterai dari ESP32 (Format: "BAT:85" atau "BATTERY:85")
    else if (upper.startsWith('BAT:') || upper.startsWith('BATTERY:')) {
      final parts = upper.split(':');
      if (parts.length >= 2) {
        final intVal = int.tryParse(parts[1].trim());
        if (intVal != null) {
          espBatteryPercentage.value = intVal.clamp(0, 100);
          actionDesc = 'Lapor Baterai ESP32 (${espBatteryPercentage.value}%)';
          sendText('RES:OK:BAT:${espBatteryPercentage.value}');
        }
      }
    }

    // 4. Ping / Keepalive
    else if (upper == 'PING') {
      actionDesc = 'Ping / Keepalive';
      sendText('PONG');
    }

    // Catat ke riwayat command terminal log
    commandHistory.insert(0, "[$timeStr] $line -> $actionDesc");
    if (commandHistory.length > 30) {
      commandHistory.removeLast();
    }
  }

  /// Mengambil daftar perangkat Bluetooth yang sudah dipair di smartphone
  Future<List<BluetoothDeviceInfo>> getPairedDevices() async {
    try {
      if (await Permission.bluetoothConnect.isDenied) {
        await Permission.bluetoothConnect.request();
      }

      final List<dynamic>? rawList =
          await _channel.invokeMethod<List<dynamic>>('getPairedDevices');
      if (rawList != null) {
        final list = rawList
            .map((item) => BluetoothDeviceInfo.fromMap(item as Map<dynamic, dynamic>))
            .toList();
        pairedDevices.assignAll(list);
        return list;
      }
    } catch (e) {
      debugPrint('Gagal mengambil daftar paired devices: $e');
    }
    return [];
  }

  /// Menghubungkan RFCOMM Bluetooth Serial ke ESP32
  Future<bool> connectDevice(String address, String name) async {
    isConnecting.value = true;
    connectionError.value = '';
    _isUserInitiatedDisconnect = false;
    try {
      if (await Permission.bluetoothConnect.isDenied) {
        await Permission.bluetoothConnect.request();
      }
      if (await Permission.ignoreBatteryOptimizations.isDenied) {
        await Permission.ignoreBatteryOptimizations.request();
      }

      final bool? success = await _channel.invokeMethod<bool>('connect', {'address': address});
      if (success == true) {
        connectedDeviceName.value = name;
        connectedDeviceAddress.value = address;
        isDeviceConnected.value = true;
        isConnecting.value = false;
        _lastBufferSent = null;
        _lastBufferSentTime = null;
        _saveConnectedDevice(address, name);
        _stopAutoReconnect();
        _startAutoSync();
        return true;
      }
    } catch (e) {
      connectionError.value = e.toString();
      debugPrint('Error connectDevice: $e');
    }
    isConnecting.value = false;
    return false;
  }

  /// Memutuskan koneksi Bluetooth
  Future<void> disconnectDevice() async {
    _isUserInitiatedDisconnect = true;
    _stopAutoReconnect();
    _stopAutoSync();
    _lastBufferSent = null;
    _lastBufferSentTime = null;
    try {
      await _channel.invokeMethod('disconnect');
    } catch (_) {}
    isDeviceConnected.value = false;
    connectedDeviceName.value = '';
    connectedDeviceAddress.value = '';
  }

  bool _isBufferEqual(Uint8List a, Uint8List b) {
    if (identical(a, b)) return true;
    if (a.length != b.length) return false;
    for (int i = 0; i < a.length; i++) {
      if (a[i] != b[i]) return false;
    }
    return true;
  }

  /// Mengirim frame buffer 1024-byte OLED saat ini ke ESP32 dalam paket serial 1032 byte.
  /// Memiliki optimisasi Dirty Frame Checking:
  /// - Jika kanvas tidak berubah (statis), pengiriman radio Bluetooth ditahan untuk menghemat daya.
  /// - Frame statis hanya dikirim ulang sesekali sebagai heartbeat refresh (3s di foreground, 5s di background) sebagai failsafe.
  /// - Jika force == true (misal tombol manual / ganti template), frame langsung dikirim tanpa syarat.
  Future<bool> sendCurrentFrameToEsp32({bool force = false}) async {
    if (!isDeviceConnected.value || _isSendingFrame) return false;
    if (!Get.isRegistered<PreviewController>()) return false;

    _isSendingFrame = true;
    try {
      final previewCtrl = Get.find<PreviewController>();
      final Uint8List rawBuffer = await previewCtrl.generateSsd1306Buffer();
      if (rawBuffer.length != 1024) return false;

      final now = DateTime.now();
      final effectiveFps = isAppInBackground.value ? backgroundFps.value : streamFps.value;
      final throttleMs = (1000 / effectiveFps).round();

      if (!force && _lastBufferSent != null && _lastBufferSentTime != null) {
        final int elapsedMs = now.difference(_lastBufferSentTime!).inMilliseconds;

        // 1. Rate Limiting: jangan kirim lebih cepat dari interval FPS yang ditentukan
        if (elapsedMs < throttleMs) {
          return true;
        }

        // 2. Dirty Frame Checking: Jika buffer kanvas 100% sama dengan frame terakhir,
        // tahan pengiriman RF Bluetooth. Kirimkan hanya saat interval heartbeat tercapai
        // (3 detik di foreground, 5 detik di background/layar mati) sebagai failsafe tampilan OLED.
        final bool isUnchanged = _isBufferEqual(_lastBufferSent!, rawBuffer);
        final int keepAliveMs = isAppInBackground.value ? 5000 : 3000;
        if (isUnchanged && elapsedMs < keepAliveMs) {
          return true; // Hemat transmisi Bluetooth: lewati paket redundan
        }
      }

      final Uint8List packet = OledCanvasService.createEsp32FramePacket(rawBuffer);

      final bool? sent = await _channel.invokeMethod<bool>('sendBytes', {'bytes': packet});
      if (sent == true) {
        _lastBufferSent = Uint8List.fromList(rawBuffer);
        _lastBufferSentTime = now;
        lastSentPacket.value = packet;
        lastSentTimestamp.value = now;
        sentFrameCount.value++;
        lastPacketSize.value = packet.length;
        isLastPacketCompressed.value = (packet.length > 2 && packet[2] == 0x02);
        compressionRatio.value = (1.0 - (packet.length / 1032.0)).clamp(0.0, 1.0);
      }
      return sent ?? false;
    } catch (e) {
      debugPrint('Error kirim frame ke ESP32: $e');
      return false;
    } finally {
      _isSendingFrame = false;
    }
  }

  /// Mengirim string teks ASCII ke ESP32 (respons/perintah)
  Future<bool> sendText(String text) async {
    if (!isDeviceConnected.value) return false;
    try {
      final bool? sent = await _channel.invokeMethod<bool>('sendText', {'text': text});
      return sent ?? false;
    } catch (e) {
      debugPrint('Error sendText ke ESP32: $e');
      return false;
    }
  }

  /// Membuka pengaturan Bluetooth Android bawaan agar user bisa mem-pair perangkat baru
  Future<void> openBluetoothSettings() async {
    try {
      await _channel.invokeMethod('openBluetoothSettings');
    } catch (_) {}
  }

  void _startAutoSync() {
    _stopAutoSync();
    // Di background / layar mati gunakan backgroundFps, di foreground gunakan streamFps
    final effectiveFps = isAppInBackground.value ? backgroundFps.value : streamFps.value;
    final intervalMs = (1000 / effectiveFps).round().clamp(33, 1000);
    _autoSyncTimer = Timer.periodic(Duration(milliseconds: intervalMs), (_) {
      if (isDeviceConnected.value && isAutoSync.value) {
        sendCurrentFrameToEsp32();
      }
    });
  }

  void _stopAutoSync() {
    _autoSyncTimer?.cancel();
    _autoSyncTimer = null;
  }

  @override
  void onClose() {
    WidgetsBinding.instance.removeObserver(this);
    _stopAutoSync();
    _stopAutoReconnect();
    super.onClose();
  }
}
