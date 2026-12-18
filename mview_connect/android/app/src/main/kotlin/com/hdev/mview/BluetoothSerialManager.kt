package com.hdev.mview

import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothSocket
import android.content.Context
import android.content.Intent
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.provider.Settings
import io.flutter.plugin.common.MethodChannel
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStream
import java.util.UUID
import java.util.concurrent.Executors

class BluetoothSerialManager(
    private val context: Context,
    private var channel: MethodChannel
) {
    companion object {
        // Standard Serial Port Profile (SPP) UUID for Classic Bluetooth
        private val SPP_UUID: UUID = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB")

        @Volatile
        private var instance: BluetoothSerialManager? = null

        fun getInstance(context: Context, channel: MethodChannel): BluetoothSerialManager {
            val existing = instance
            return if (existing != null) {
                existing.updateChannel(channel)
                existing
            } else {
                val created = BluetoothSerialManager(context.applicationContext, channel)
                instance = created
                created
            }
        }
    }

    fun updateChannel(newChannel: MethodChannel) {
        this.channel = newChannel
        // Jika sudah terhubung, segera kirim status ke channel baru
        if (isConnected) {
            mainHandler.post {
                channel.invokeMethod(
                    "onConnectionChanged",
                    mapOf(
                        "connected" to true,
                        "name" to (connectedDeviceName ?: ""),
                        "address" to (connectedDeviceAddress ?: "")
                    )
                )
            }
        }
    }

    private val bluetoothManager: BluetoothManager? =
        context.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager
    private val bluetoothAdapter: BluetoothAdapter? =
        bluetoothManager?.adapter ?: BluetoothAdapter.getDefaultAdapter()

    private var socket: BluetoothSocket? = null
    private var outputStream: OutputStream? = null
    private var readerThread: Thread? = null
    private val mainHandler = Handler(Looper.getMainLooper())
    private val executor = Executors.newSingleThreadExecutor()

    // WakeLock untuk mencegah CPU sleep saat layar mati / background
    private var wakeLock: PowerManager.WakeLock? = null
    private var consecutiveWriteErrors = 0

    var isConnected: Boolean = false
        private set
    var connectedDeviceName: String? = null
        private set
    var connectedDeviceAddress: String? = null
        private set

    private fun acquireWakeLock() {
        try {
            if (wakeLock == null) {
                val powerManager = context.getSystemService(Context.POWER_SERVICE) as? PowerManager
                wakeLock = powerManager?.newWakeLock(
                    PowerManager.PARTIAL_WAKE_LOCK,
                    "MView:BluetoothSerialLock"
                )?.apply {
                    setReferenceCounted(false)
                }
            }
            wakeLock?.acquire(24 * 60 * 60 * 1000L) // 24 jam safeguard
        } catch (_: Exception) {}
    }

    private fun releaseWakeLock() {
        try {
            if (wakeLock?.isHeld == true) {
                wakeLock?.release()
            }
        } catch (_: Exception) {}
    }

    @SuppressLint("MissingPermission")
    fun getPairedDevices(): List<Map<String, String>> {
        val list = mutableListOf<Map<String, String>>()
        try {
            val bonded = bluetoothAdapter?.bondedDevices
            if (bonded != null) {
                for (device in bonded) {
                    list.add(
                        mapOf(
                            "name" to (device.name ?: "Unknown Device"),
                            "address" to device.address
                        )
                    )
                }
            }
        } catch (_: Exception) {}
        return list
    }

    @SuppressLint("MissingPermission")
    fun connect(address: String, callback: (Boolean, String?) -> Unit) {
        if (bluetoothAdapter == null || !bluetoothAdapter.isEnabled) {
            callback(false, "Bluetooth tidak aktif pada smartphone")
            return
        }

        executor.execute {
            try {
                disconnectInternal()

                try {
                    bluetoothAdapter.cancelDiscovery()
                } catch (_: Exception) {}

                val device: BluetoothDevice = bluetoothAdapter.getRemoteDevice(address)
                val newSocket = device.createRfcommSocketToServiceRecord(SPP_UUID)
                newSocket.connect()

                socket = newSocket
                outputStream = newSocket.outputStream
                isConnected = true
                connectedDeviceName = device.name ?: address
                connectedDeviceAddress = address
                consecutiveWriteErrors = 0

                // Aktifkan WakeLock agar koneksi tidak diputus saat layar mati
                acquireWakeLock()

                startReaderThread(newSocket)

                mainHandler.post {
                    channel.invokeMethod(
                        "onConnectionChanged",
                        mapOf(
                            "connected" to true,
                            "name" to connectedDeviceName,
                            "address" to connectedDeviceAddress
                        )
                    )
                    callback(true, null)
                }
            } catch (e: Exception) {
                disconnectInternal()
                val errorMsg = e.message ?: "Gagal terhubung ke ESP32"
                mainHandler.post {
                    channel.invokeMethod(
                        "onConnectionChanged",
                        mapOf(
                            "connected" to false,
                            "error" to errorMsg
                        )
                    )
                    callback(false, errorMsg)
                }
            }
        }
    }

    fun disconnect() {
        executor.execute {
            disconnectInternal()
            mainHandler.post {
                channel.invokeMethod(
                    "onConnectionChanged",
                    mapOf("connected" to false)
                )
            }
        }
    }

    private fun disconnectInternal() {
        try {
            readerThread?.interrupt()
            readerThread = null
            outputStream?.close()
            outputStream = null
            socket?.close()
            socket = null
        } catch (_: Exception) {}
        isConnected = false
        connectedDeviceName = null
        connectedDeviceAddress = null
        consecutiveWriteErrors = 0
        releaseWakeLock()
    }

    private fun startReaderThread(s: BluetoothSocket) {
        readerThread = Thread {
            try {
                val reader = BufferedReader(InputStreamReader(s.inputStream, Charsets.UTF_8))
                while (!Thread.currentThread().isInterrupted && isConnected) {
                    val line = reader.readLine() ?: break
                    val trimmed = line.trim()
                    if (trimmed.isNotEmpty()) {
                        mainHandler.post {
                            channel.invokeMethod("onDataReceived", trimmed)
                        }
                    }
                }
            } catch (_: Exception) {
                // Koneksi terputus dari sisi ESP32
            } finally {
                if (isConnected) {
                    disconnectInternal()
                    mainHandler.post {
                        channel.invokeMethod(
                            "onConnectionChanged",
                            mapOf("connected" to false)
                        )
                    }
                }
            }
        }
        readerThread?.isDaemon = true
        readerThread?.start()
    }

    fun sendBytes(bytes: ByteArray, callback: (Boolean) -> Unit) {
        executor.execute {
            val success = try {
                val out = outputStream
                val currentSocket = socket
                if (out != null && isConnected && currentSocket?.isConnected == true) {
                    out.write(bytes)
                    out.flush()
                    consecutiveWriteErrors = 0
                    true
                } else {
                    false
                }
            } catch (e: Exception) {
                consecutiveWriteErrors++
                // Toleransi frame drop: hanya putuskan jika socket benar-benar tutup atau gagal 5x berturut-turut
                if (socket?.isConnected != true || consecutiveWriteErrors >= 5) {
                    disconnectInternal()
                    mainHandler.post {
                        channel.invokeMethod(
                            "onConnectionChanged",
                            mapOf("connected" to false, "error" to (e.message ?: "Koneksi terputus"))
                        )
                    }
                }
                false
            }
            mainHandler.post {
                callback(success)
            }
        }
    }

    fun sendText(text: String, callback: ((Boolean) -> Unit)? = null) {
        executor.execute {
            val success = try {
                val out = outputStream
                val currentSocket = socket
                if (out != null && isConnected && currentSocket?.isConnected == true) {
                    val line = if (text.endsWith("\n")) text else "$text\n"
                    out.write(line.toByteArray(Charsets.UTF_8))
                    out.flush()
                    true
                } else {
                    false
                }
            } catch (_: Exception) {
                false
            }
            if (callback != null) {
                mainHandler.post {
                    callback(success)
                }
            }
        }
    }

    fun openBluetoothSettings() {
        try {
            val intent = Intent(Settings.ACTION_BLUETOOTH_SETTINGS)
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(intent)
        } catch (_: Exception) {}
    }
}
