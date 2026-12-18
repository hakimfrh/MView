package com.hdev.mview

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.ComponentName
import android.content.Context
import android.media.AudioManager
import android.media.MediaMetadata
import android.media.session.MediaController
import android.media.session.MediaSessionManager
import android.media.session.PlaybackState
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.view.KeyEvent
import androidx.annotation.NonNull
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private val CHANNEL = "com.mview.connect/media"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        createNotificationChannel()
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channelId = "mview_service_channel"
            val channelName = "MView Connect Service"
            val channelDescription = "Menjalankan service latar belakang MView Connect"
            val importance = NotificationManager.IMPORTANCE_HIGH

            val channel = NotificationChannel(channelId, channelName, importance).apply {
                description = channelDescription
                setShowBadge(true)
                lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC
            }

            val silentChannelId = "mview_service_channel_silent"
            val silentChannelName = "MView Connect Service (Silent)"
            val silentChannelDescription = "Menjalankan service latar belakang MView Connect (Kategori Senyap)"
            val silentImportance = NotificationManager.IMPORTANCE_LOW

            val silentChannel = NotificationChannel(silentChannelId, silentChannelName, silentImportance).apply {
                description = silentChannelDescription
                setShowBadge(false)
                lockscreenVisibility = android.app.Notification.VISIBILITY_SECRET
            }

            val notificationManager = getSystemService(NotificationManager::class.java)
            notificationManager?.createNotificationChannel(channel)
            notificationManager?.createNotificationChannel(silentChannel)
        }
    }

    private val BT_CHANNEL = "com.mview.connect/bluetooth"
    private var bluetoothManager: BluetoothSerialManager? = null

    override fun configureFlutterEngine(@NonNull flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)

        // 1. Media & System Channel
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, CHANNEL).setMethodCallHandler { call, result ->
            when (call.method) {
                "playPause" -> {
                    togglePlayPause()
                    result.success(true)
                }
                "next" -> {
                    skipNext()
                    result.success(true)
                }
                "previous" -> {
                    skipPrevious()
                    result.success(true)
                }
                "volumeUp" -> {
                    adjustVolume(AudioManager.ADJUST_RAISE)
                    result.success(true)
                }
                "volumeDown" -> {
                    adjustVolume(AudioManager.ADJUST_LOWER)
                    result.success(true)
                }
                "isPlaying" -> {
                    result.success(checkIsPlaying())
                }
                "getPlaybackInfo" -> {
                    result.success(getPlaybackInfo())
                }
                "seekTo" -> {
                    val pos = call.argument<Number>("positionMs")?.toLong() ?: 0L
                    seekTo(pos)
                    result.success(true)
                }
                "getBatteryLevel" -> {
                    val batteryManager = getSystemService(Context.BATTERY_SERVICE) as? android.os.BatteryManager
                    val level = batteryManager?.getIntProperty(android.os.BatteryManager.BATTERY_PROPERTY_CAPACITY) ?: 85
                    result.success(level)
                }
                "moveToBackground" -> {
                    moveTaskToBack(true)
                    result.success(true)
                }
                else -> result.notImplemented()
            }
        }

        // 2. Bluetooth Serial Channel (ESP32)
        val btMethodChannel = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, BT_CHANNEL)
        bluetoothManager = BluetoothSerialManager.getInstance(this, btMethodChannel)

        btMethodChannel.setMethodCallHandler { call, result ->
            val bt = bluetoothManager
            if (bt == null) {
                result.error("UNAVAILABLE", "Bluetooth manager belum diinisialisasi", null)
                return@setMethodCallHandler
            }

            when (call.method) {
                "getPairedDevices" -> {
                    result.success(bt.getPairedDevices())
                }
                "connect" -> {
                    val address = call.argument<String>("address") ?: ""
                    bt.connect(address) { success, err ->
                        if (success) {
                            result.success(true)
                        } else {
                            result.error("CONNECT_ERROR", err ?: "Gagal terhubung ke ESP32", null)
                        }
                    }
                }
                "disconnect" -> {
                    bt.disconnect()
                    result.success(true)
                }
                "isConnected" -> {
                    result.success(bt.isConnected)
                }
                "sendBytes" -> {
                    val bytes = call.argument<ByteArray>("bytes")
                    if (bytes != null) {
                        bt.sendBytes(bytes) { success ->
                            result.success(success)
                        }
                    } else {
                        result.success(false)
                    }
                }
                "sendText" -> {
                    val text = call.argument<String>("text") ?: ""
                    bt.sendText(text) { success ->
                        result.success(success)
                    }
                }
                "openBluetoothSettings" -> {
                    bt.openBluetoothSettings()
                    result.success(true)
                }
                else -> result.notImplemented()
            }
        }
    }

    private fun adjustVolume(direction: Int) {
        try {
            val audioManager = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
            audioManager?.adjustStreamVolume(AudioManager.STREAM_MUSIC, direction, AudioManager.FLAG_SHOW_UI)
        } catch (_: Exception) {}
    }

    private fun getActiveMediaController(): MediaController? {
        try {
            val mediaSessionManager = getSystemService(Context.MEDIA_SESSION_SERVICE) as? MediaSessionManager ?: return null
            val componentName = ComponentName(this, "notification.listener.service.NotificationListener")
            val controllers = mediaSessionManager.getActiveSessions(componentName)
            if (!controllers.isNullOrEmpty()) {
                return controllers.firstOrNull { it.playbackState?.state == PlaybackState.STATE_PLAYING }
                    ?: controllers.firstOrNull()
            }
        } catch (_: Exception) {
        }
        return null
    }

    private fun getPlaybackInfo(): Map<String, Any?> {
        val resultMap = HashMap<String, Any?>()
        val controller = getActiveMediaController()
        val audioManager = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
        val isAudioActive = audioManager?.isMusicActive == true

        if (controller != null) {
            val playbackState = controller.playbackState
            val metadata = controller.metadata
            val isPlaying = playbackState?.state == PlaybackState.STATE_PLAYING || isAudioActive

            resultMap["isPlaying"] = isPlaying
            resultMap["packageName"] = controller.packageName ?: ""
            resultMap["title"] = metadata?.getString(MediaMetadata.METADATA_KEY_TITLE) ?: ""
            resultMap["artist"] = metadata?.getString(MediaMetadata.METADATA_KEY_ARTIST) ?: ""
            resultMap["album"] = metadata?.getString(MediaMetadata.METADATA_KEY_ALBUM) ?: ""

            val duration = metadata?.getLong(MediaMetadata.METADATA_KEY_DURATION) ?: 0L
            resultMap["durationMs"] = if (duration > 0) duration else 0L

            var position = playbackState?.position ?: 0L
            val lastUpdateTime = playbackState?.lastPositionUpdateTime ?: 0L
            val speed = playbackState?.playbackSpeed ?: 1.0f

            if (isPlaying && lastUpdateTime > 0L) {
                val timeDiff = SystemClock.elapsedRealtime() - lastUpdateTime
                position += (timeDiff * speed).toLong()
            }

            if (position < 0) position = 0
            if (duration > 0 && position > duration) position = duration

            resultMap["positionMs"] = position
            resultMap["speed"] = speed.toDouble()
            return resultMap
        }

        resultMap["isPlaying"] = isAudioActive
        resultMap["packageName"] = ""
        resultMap["title"] = ""
        resultMap["artist"] = ""
        resultMap["album"] = ""
        resultMap["durationMs"] = 0L
        resultMap["positionMs"] = 0L
        resultMap["speed"] = 1.0
        return resultMap
    }

    private fun checkIsPlaying(): Boolean {
        val audioManager = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
        if (audioManager?.isMusicActive == true) {
            return true
        }

        val controller = getActiveMediaController()
        return controller?.playbackState?.state == PlaybackState.STATE_PLAYING
    }

    private fun togglePlayPause() {
        val controller = getActiveMediaController()
        if (controller != null) {
            val state = controller.playbackState?.state
            if (state == PlaybackState.STATE_PLAYING) {
                controller.transportControls.pause()
                return
            } else if (state == PlaybackState.STATE_PAUSED) {
                controller.transportControls.play()
                return
            }
        }
        sendMediaEvent(KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE)
    }

    private fun skipNext() {
        val controller = getActiveMediaController()
        if (controller != null) {
            controller.transportControls.skipToNext()
            return
        }
        sendMediaEvent(KeyEvent.KEYCODE_MEDIA_NEXT)
    }

    private fun skipPrevious() {
        val controller = getActiveMediaController()
        if (controller != null) {
            controller.transportControls.skipToPrevious()
            return
        }
        sendMediaEvent(KeyEvent.KEYCODE_MEDIA_PREVIOUS)
    }

    private fun seekTo(positionMs: Long) {
        val controller = getActiveMediaController()
        controller?.transportControls?.seekTo(positionMs)
    }

    private fun sendMediaEvent(keyCode: Int) {
        try {
            val audioManager = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
            if (audioManager != null) {
                val downEvent = KeyEvent(KeyEvent.ACTION_DOWN, keyCode)
                val upEvent = KeyEvent(KeyEvent.ACTION_UP, keyCode)
                audioManager.dispatchMediaKeyEvent(downEvent)
                audioManager.dispatchMediaKeyEvent(upEvent)
            }
        } catch (_: Exception) {}
    }

    override fun popSystemNavigator(): Boolean {
        // Alihkan tombol Back / exit gesture agar meminimalkan aplikasi ke background (Move to Back),
        // bukan mematikan Activity / Bluetooth connection!
        moveTaskToBack(true)
        return true
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        moveTaskToBack(true)
    }
}
