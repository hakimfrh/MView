import 'dart:async';
import 'dart:ui';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:get/get.dart';
import 'package:notification_listener_service/notification_listener_service.dart';
import 'package:flutter_background_service/flutter_background_service.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:shared_preferences/shared_preferences.dart';

@pragma('vm:entry-point')
void onStart(ServiceInstance service) async {
  DartPluginRegistrant.ensureInitialized();
  
  if (service is AndroidServiceInstance) {
    service.on('setAsForeground').listen((event) {
      service.setAsForegroundService();
    });
    service.on('setAsBackground').listen((event) {
      service.setAsBackgroundService();
    });
    
    // Explicitly set as foreground service to ensure notification is shown
    service.setAsForegroundService();
    
    // Update notification info to show service is running
    service.setForegroundNotificationInfo(
      title: "MView Connect",
      content: "Service is running in background...",
    );
  }

  service.on('stopService').listen((event) {
    service.stopSelf();
  });
}

class NotificationService extends GetxService with WidgetsBindingObserver {
  final isListening = false.obs;
  
  // Status untuk ditampilkan di UI (Simple Mode)
  final mapsStatus = "Menunggu Notifikasi Maps...".obs;
  final mapsTitle = "".obs;
  final mapsContent = "".obs;
  final mapsIcon = Rx<Uint8List?>(null);
  final mapsTimestamp = Rx<DateTime?>(null);
  final isMapsNavigating = false.obs;

  // Variabel terperinci untuk Google Maps (Detailed Mode)
  final mapsPackageName = "".obs;
  final mapsId = 0.obs;
  final mapsIsOngoing = false.obs;
  final mapsCanReply = false.obs;
  final mapsHasRemoved = false.obs;
  final mapsAppIcon = Rx<Uint8List?>(null);
  final mapsExtrasPicture = Rx<Uint8List?>(null);

  // Status Media (Simple & Detailed Mode)
  final mediaStatus = "Tidak ada media yang diputar".obs;
  final mediaTitle = "".obs;
  final mediaArtist = "".obs;
  final mediaAlbum = "".obs;
  final mediaPositionMs = 0.obs;
  final mediaDurationMs = 0.obs;
  final mediaPlaybackSpeed = 1.0.obs;
  final mediaPackageName = "".obs;
  final mediaLargeIcon = Rx<Uint8List?>(null);
  final mediaAppIcon = Rx<Uint8List?>(null);
  final mediaIsOngoing = false.obs;
  final mediaLastChecked = Rx<DateTime?>(null);

  final serviceStatusMsg = "Service Stopped".obs;
  final isPlaying = false.obs;
  final batteryPercentage = 85.obs;

  // Switch View Mode: false = Simple (default), true = Detailed
  final isDetailedViewMode = false.obs;

  // Switch Silent Notification: false = Standard (saat ini), true = Silent (kategori senyap)
  final isSilentNotification = false.obs;

  Timer? _mediaPollTimer;
  StreamSubscription? _notificationSubscription;

  static const platform = MethodChannel('com.mview.connect/media');
  final backgroundService = FlutterBackgroundService();
  final FlutterLocalNotificationsPlugin flutterLocalNotificationsPlugin = FlutterLocalNotificationsPlugin();

  static const String channelId = 'mview_service_channel';
  static const String silentChannelId = 'mview_service_channel_silent';
  static const int notificationId = 888;

  Future<NotificationService> init() async {
    WidgetsBinding.instance.addObserver(this);

    // 0. Muat preferensi dari SharedPreferences
    try {
      final prefs = await SharedPreferences.getInstance();
      isDetailedViewMode.value = prefs.getBool('detailed_view_mode') ?? false;
      isSilentNotification.value = prefs.getBool('silent_notification') ?? false;
    } catch (_) {}

    // 1. Inisialisasi flutter local notifications
    const AndroidInitializationSettings initializationSettingsAndroid =
        AndroidInitializationSettings('@mipmap/ic_launcher');
    const InitializationSettings initializationSettings =
        InitializationSettings(android: initializationSettingsAndroid);
    await flutterLocalNotificationsPlugin.initialize(settings: initializationSettings);

    // 2. Buat Notification Channels: Standar (HIGH) & Senyap (LOW)
    const AndroidNotificationChannel standardChannel = AndroidNotificationChannel(
      channelId, 
      'MView Connect Service', 
      description: 'Menjalankan service MView Connect di latar belakang',
      importance: Importance.high,
      playSound: false,
      enableVibration: false,
    );

    const AndroidNotificationChannel silentChannel = AndroidNotificationChannel(
      silentChannelId, 
      'MView Connect Service (Silent)', 
      description: 'Menjalankan service MView Connect di latar belakang (Kategori Senyap)',
      importance: Importance.low,
      playSound: false,
      enableVibration: false,
      showBadge: false,
    );

    final androidPlugin = flutterLocalNotificationsPlugin
        .resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();
    await androidPlugin?.createNotificationChannel(standardChannel);
    await androidPlugin?.createNotificationChannel(silentChannel);

    // 3. Konfigurasi Background Service dengan type dataSync
    await backgroundService.configure(
      androidConfiguration: AndroidConfiguration(
        onStart: onStart,
        autoStart: false,
        isForegroundMode: true,
        notificationChannelId: isSilentNotification.value ? silentChannelId : channelId,
        initialNotificationTitle: 'MView Connect',
        initialNotificationContent: isSilentNotification.value
            ? 'MView Service is running silently...'
            : 'MView Service is running in background...',
        foregroundServiceNotificationId: notificationId,
        foregroundServiceTypes: [
          AndroidForegroundType.dataSync,
          AndroidForegroundType.connectedDevice,
        ],
      ),
      iosConfiguration: IosConfiguration(
        autoStart: false,
        onForeground: onStart,
        onBackground: (ServiceInstance service) => true,
      ),
    );

    // 4. Sinkronkan status service saat aplikasi pertama kali dibuka
    await syncServiceStatus();
    await updateBatteryLevel();

    return this;
  }

  Future<void> setDetailedViewMode(bool value) async {
    isDetailedViewMode.value = value;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setBool('detailed_view_mode', value);
    } catch (_) {}
  }

  Future<void> setSilentNotification(bool value) async {
    isSilentNotification.value = value;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setBool('silent_notification', value);
    } catch (_) {}

    // Jika service sedang aktif, perbarui notifikasi ke channel yang dipilih
    if (isListening.value) {
      await flutterLocalNotificationsPlugin.cancel(id: notificationId);
      await _showForegroundNotification();
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      syncServiceStatus();
    }
  }

  Future<void> syncServiceStatus() async {
    try {
      bool running = await backgroundService.isRunning();
      if (running) {
        isListening.value = true;
        serviceStatusMsg.value = "Listening to Notifications...";
        _startMediaPolling();
        updatePlaybackState();
        await _readActiveNotifications();
        _listenToNotificationStream();
      }
    } catch (e) {
      debugPrint("Gagal sinkronisasi service status: $e");
    }
  }

  Future<void> _showForegroundNotification() async {
    final useSilent = isSilentNotification.value;
    final activeChannelId = useSilent ? silentChannelId : channelId;
    final activeImportance = useSilent ? Importance.low : Importance.high;
    final activePriority = useSilent ? Priority.low : Priority.high;

    final AndroidNotificationDetails androidDetails = AndroidNotificationDetails(
      activeChannelId,
      useSilent ? 'MView Connect Service (Silent)' : 'MView Connect Service',
      channelDescription: useSilent
          ? 'Menjalankan service MView Connect di latar belakang (Kategori Senyap)'
          : 'Menjalankan service MView Connect di latar belakang',
      importance: activeImportance,
      priority: activePriority,
      ongoing: true,
      autoCancel: false,
      playSound: false,
      enableVibration: false,
      channelShowBadge: !useSilent,
      icon: '@mipmap/ic_launcher',
    );
    final NotificationDetails notificationDetails = NotificationDetails(android: androidDetails);
    await flutterLocalNotificationsPlugin.show(
      id: notificationId,
      title: 'MView Connect',
      body: useSilent
          ? 'MView Service is running silently...'
          : 'MView Service is running in background...',
      notificationDetails: notificationDetails,
    );
  }

  Future<void> startService() async {
    // 1. Minta izin notifikasi biasa (Android 13+)
    var notifStatus = await Permission.notification.status;
    if (!notifStatus.isGranted) {
      notifStatus = await Permission.notification.request();
      if (!notifStatus.isGranted) {
        serviceStatusMsg.value = "Izin Notifikasi Ditolak!";
        return;
      }
    }

    // 2. Minta izin membaca notifikasi (Notification Access Settings)
    bool isGranted = await NotificationListenerService.isPermissionGranted();
    if (!isGranted) {
      serviceStatusMsg.value = "Beri akses Notification Listener lalu nyalakan ulang toggle!";
      await NotificationListenerService.requestPermission();
      return; 
    }

    // 3. Minta izin abaikan pengoptimalan baterai
    try {
      if (await Permission.ignoreBatteryOptimizations.isDenied) {
        await Permission.ignoreBatteryOptimizations.request();
      }
    } catch (_) {}

    // 4. Jalankan foreground background service
    isListening.value = true;
    serviceStatusMsg.value = "Listening to Notifications...";
    
    bool isRunning = await backgroundService.isRunning();
    if (!isRunning) {
      await backgroundService.startService();
    } else {
      backgroundService.invoke('setAsForeground');
    }

    await _showForegroundNotification();
    _startMediaPolling();
    updatePlaybackState();
    await _readActiveNotifications();
    _listenToNotificationStream();
  }

  void _listenToNotificationStream() {
    _notificationSubscription?.cancel();
    _notificationSubscription = NotificationListenerService.notificationsStream.listen((event) {
      _handleNotificationEvent(event);
    });
  }

  Future<void> _readActiveNotifications() async {
    try {
      final isGranted = await NotificationListenerService.isPermissionGranted();
      if (!isGranted) return;
      final activeNotifs = await NotificationListenerService.getActiveNotifications();
      for (final event in activeNotifs) {
        _handleNotificationEvent(event);
      }
    } catch (_) {
      // Abaikan deserialisasi notifikasi sistem lama yang memiliki field null
    }
  }

  void _handleNotificationEvent(dynamic event) {
    // 1. Google Maps
    if (event.packageName.contains('google.android.apps.maps')) {
      mapsPackageName.value = event.packageName;
      mapsId.value = event.id ?? 0;
      mapsIsOngoing.value = event.onGoing ?? false;
      mapsCanReply.value = event.canReply ?? false;
      mapsHasRemoved.value = event.hasRemoved ?? false;

      if (event.hasRemoved == true) {
        isMapsNavigating.value = false;
        mapsStatus.value = "Navigasi selesai / tidak aktif";
        mapsTitle.value = "";
        mapsContent.value = "";
        mapsIcon.value = null;
      } else {
        String title = event.title ?? "";
        String content = event.content ?? "";
        if (title.isNotEmpty || content.isNotEmpty) {
          isMapsNavigating.value = true;
          mapsTitle.value = title;
          mapsContent.value = content;
          mapsStatus.value = title.isNotEmpty && content.isNotEmpty
              ? "$title - $content"
              : (title.isNotEmpty ? title : content);

          if (event.largeIcon != null && event.largeIcon.isNotEmpty) {
            mapsIcon.value = event.largeIcon;
          } else if (event.appIcon != null && event.appIcon.isNotEmpty && mapsIcon.value == null) {
            mapsIcon.value = event.appIcon;
          }
          if (event.appIcon != null && event.appIcon.isNotEmpty) {
            mapsAppIcon.value = event.appIcon;
          }
          if (event.extrasPicture != null && event.extrasPicture.isNotEmpty) {
            mapsExtrasPicture.value = event.extrasPicture;
          }
          if (event.timestamp != null && event.timestamp > 0) {
            mapsTimestamp.value = DateTime.fromMillisecondsSinceEpoch(event.timestamp);
          } else {
            mapsTimestamp.value = DateTime.now();
          }
        }
      }
    }

    // 2. Media Controller (Spotify, Joox, YouTube Music, dll.)
    if (event.packageName.contains('spotify') || 
        event.packageName.contains('music') ||
        event.packageName.contains('joox') ||
        event.packageName.contains('resso') ||
        event.packageName.contains('youtube')) {
      
      mediaPackageName.value = event.packageName;
      mediaIsOngoing.value = event.onGoing ?? false;
      String title = event.title ?? "";
      String content = event.content ?? "";

      if (event.hasRemoved == true) {
        mediaStatus.value = "Tidak ada media yang diputar";
        mediaTitle.value = "";
        mediaArtist.value = "";
        mediaLargeIcon.value = null;
        isPlaying.value = false;
      } else {
        mediaTitle.value = title;
        mediaArtist.value = content;
        if (title.isNotEmpty || content.isNotEmpty) {
          mediaStatus.value = "$title - $content";
        }
        if (event.largeIcon != null && event.largeIcon.isNotEmpty) {
          mediaLargeIcon.value = event.largeIcon;
        }
        if (event.appIcon != null && event.appIcon.isNotEmpty) {
          mediaAppIcon.value = event.appIcon;
        }
        mediaLastChecked.value = DateTime.now();
        updatePlaybackState();
      }
    }
  }

  void _startMediaPolling() {
    _mediaPollTimer?.cancel();
    _mediaPollTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (isListening.value) {
        updatePlaybackState();
      }
    });
  }

  void stopService() {
    isListening.value = false;
    _mediaPollTimer?.cancel();
    _mediaPollTimer = null;
    _notificationSubscription?.cancel();
    _notificationSubscription = null;
    serviceStatusMsg.value = "Service Stopped";
    mapsStatus.value = "Menunggu Notifikasi Maps...";
    mapsTitle.value = "";
    mapsContent.value = "";
    mapsIcon.value = null;
    mapsTimestamp.value = null;
    isMapsNavigating.value = false;

    mediaStatus.value = "Tidak ada media yang diputar";
    mediaTitle.value = "";
    mediaArtist.value = "";
    mediaAlbum.value = "";
    mediaPositionMs.value = 0;
    mediaDurationMs.value = 0;
    mediaLargeIcon.value = null;
    isPlaying.value = false;

    backgroundService.invoke('stopService');
    flutterLocalNotificationsPlugin.cancel(id: notificationId);
  }

  Future<void> updatePlaybackState() async {
    try {
      final Map<dynamic, dynamic>? info =
          await platform.invokeMapMethod<dynamic, dynamic>('getPlaybackInfo');
      if (info != null) {
        final active = info['isPlaying'] as bool? ?? false;
        isPlaying.value = active;
        mediaPositionMs.value = (info['positionMs'] as num?)?.toInt() ?? 0;
        mediaDurationMs.value = (info['durationMs'] as num?)?.toInt() ?? 0;
        mediaPlaybackSpeed.value = (info['speed'] as num?)?.toDouble() ?? 1.0;

        final title = info['title'] as String? ?? '';
        final artist = info['artist'] as String? ?? '';
        final album = info['album'] as String? ?? '';
        final pkg = info['packageName'] as String? ?? '';

        if (title.isNotEmpty) mediaTitle.value = title;
        if (artist.isNotEmpty) mediaArtist.value = artist;
        if (album.isNotEmpty) mediaAlbum.value = album;
        if (pkg.isNotEmpty) mediaPackageName.value = pkg;

        if (mediaTitle.value.isNotEmpty || mediaArtist.value.isNotEmpty) {
          mediaStatus.value = mediaTitle.value.isNotEmpty && mediaArtist.value.isNotEmpty
              ? "${mediaTitle.value} - ${mediaArtist.value}"
              : (mediaTitle.value.isNotEmpty ? mediaTitle.value : mediaArtist.value);
        }
      }
      mediaLastChecked.value = DateTime.now();
      await updateBatteryLevel();
    } catch (_) {}
  }

  Future<void> updateBatteryLevel() async {
    try {
      final int? level = await platform.invokeMethod<int>('getBatteryLevel');
      if (level != null && level >= 0) {
        batteryPercentage.value = level;
      }
    } catch (_) {}
  }

  Future<void> seekMedia(int positionMs) async {
    try {
      await platform.invokeMethod('seekTo', {'positionMs': positionMs});
      mediaPositionMs.value = positionMs;
    } catch (_) {}
  }

  String formatDuration(int ms) {
    if (ms <= 0) return "00:00";
    final totalSeconds = (ms / 1000).floor();
    final minutes = (totalSeconds ~/ 60) % 60;
    final hours = totalSeconds ~/ 3600;
    final seconds = totalSeconds % 60;
    final secStr = seconds.toString().padLeft(2, '0');
    final minStr = minutes.toString().padLeft(2, '0');
    if (hours > 0) {
      return '$hours:$minStr:$secStr';
    }
    return '$minStr:$secStr';
  }

  Future<void> playPauseMedia() async {
    try {
      isPlaying.value = !isPlaying.value;
      await platform.invokeMethod('playPause');
      Future.delayed(const Duration(milliseconds: 300), () {
        updatePlaybackState();
      });
    } on PlatformException catch (_) {
      debugPrint("Gagal play/pause.");
    }
  }

  Future<void> nextMedia() async {
    try {
      await platform.invokeMethod('next');
      Future.delayed(const Duration(milliseconds: 300), () {
        updatePlaybackState();
      });
    } on PlatformException catch (_) {
      debugPrint("Gagal next.");
    }
  }

  Future<void> previousMedia() async {
    try {
      await platform.invokeMethod('previous');
      Future.delayed(const Duration(milliseconds: 300), () {
        updatePlaybackState();
      });
    } on PlatformException catch (_) {
      debugPrint("Gagal previous.");
    }
  }

  @override
  void onClose() {
    WidgetsBinding.instance.removeObserver(this);
    _mediaPollTimer?.cancel();
    _notificationSubscription?.cancel();
    super.onClose();
  }
}
