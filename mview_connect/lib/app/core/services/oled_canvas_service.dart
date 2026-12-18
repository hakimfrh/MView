import 'dart:typed_data';
import 'dart:ui' as ui;
import 'package:flutter/material.dart';

class OledCanvasService {
  // Cache untuk bitmap hasil binarisasi agar rendering secepat kilat (60 FPS)
  static final Map<String, List<bool>> _bitmapCache = {};

  static void clearCache() {
    _bitmapCache.clear();
  }

  /// Mengubah byte gambar (PNG/JPEG dari Maps atau Media)
  /// menjadi 1-bit monochrome bitmap (`List<bool>`) berukuran targetWidth x targetHeight.
  ///
  /// Mode warna:
  /// - 'auto': Mendeteksi kecerahan foreground ikon secara cerdas. Jika HP dalam Dark Mode
  ///   sehingga ikon Google Maps berwarna hitam/gelap, mode Auto otomatis membalikkan
  ///   panahnya menjadi putih menyala di OLED hitam tanpa merusak transparansi latar.
  /// - 'normal': Binarisasi standar (terang -> putih, gelap -> hitam).
  /// - 'inverted': Membalikkan kecerahan (gelap -> putih, terang -> hitam).
  static Future<List<bool>> processToMonochromeBitmap(
    Uint8List sourceBytes, {
    required int targetWidth,
    required int targetHeight,
    int threshold = 128,
    String colorMode = 'auto',
    bool invert = false,
    bool enableDithering = true,
  }) async {
    final effectiveMode = (colorMode == 'auto' && invert) ? 'inverted' : colorMode;
    final int sampleHash = sourceBytes.isNotEmpty
        ? (sourceBytes[0] + (sourceBytes.lengthInBytes > 12 ? sourceBytes[12] : 0))
        : 0;
    final cacheKey =
        '${sourceBytes.lengthInBytes}_${sampleHash}_${targetWidth}_${targetHeight}_${threshold}_${effectiveMode}_$enableDithering';
    if (_bitmapCache.containsKey(cacheKey)) {
      return _bitmapCache[cacheKey]!;
    }

    try {
      final codec = await ui.instantiateImageCodec(
        sourceBytes,
        targetWidth: targetWidth,
        targetHeight: targetHeight,
      );
      final frameInfo = await codec.getNextFrame();
      final image = frameInfo.image;
      final byteData = await image.toByteData(format: ui.ImageByteFormat.rawRgba);
      image.dispose();
      codec.dispose();

      if (byteData == null) {
        return List.filled(targetWidth * targetHeight, false);
      }

      final int totalPixels = targetWidth * targetHeight;
      final List<bool> pixels = List.filled(totalPixels, false);

      int transparentCount = 0;
      int foregroundCount = 0;
      double totalFgLuminance = 0;
      double totalLuminance = 0;

      // Pass 1: Analisis kecerahan & transparansi ikon
      for (int i = 0; i < totalPixels; i++) {
        final int offset = i * 4;
        final int r = byteData.getUint8(offset);
        final int g = byteData.getUint8(offset + 1);
        final int b = byteData.getUint8(offset + 2);
        final int a = byteData.getUint8(offset + 3);

        final double lum = 0.299 * r + 0.587 * g + 0.114 * b;
        totalLuminance += lum;

        if (a < 50) {
          transparentCount++;
        } else {
          foregroundCount++;
          totalFgLuminance += lum;
        }
      }

      // Deteksi apakah gambar memiliki area transparan (khas ikon notifikasi/panah Maps)
      final bool hasTransparency = (transparentCount / totalPixels) > 0.05;
      bool shouldInvert = false;

      if (effectiveMode == 'inverted') {
        shouldInvert = true;
      } else if (effectiveMode == 'normal') {
        shouldInvert = false;
      } else {
        // Mode 'auto' cerdas:
        if (hasTransparency) {
          // Kasus ikon transparan (misal Google Maps navigation icon):
          // Jika ponsel dalam Dark Mode, panah yang dikirim berwarna gelap (r,g,b rendah).
          // Di layar OLED yang latarnya hitam, panah gelap akan lenyap jika tidak dibalik!
          if (foregroundCount > 0) {
            final double avgFgLum = totalFgLuminance / foregroundCount;
            // Jika foreground gelap (khas Dark Mode Android), invert agar menjadi putih menyala di OLED hitam
            shouldInvert = avgFgLum < threshold;
          }
        } else {
          // Kasus gambar penuh / album art tanpa transparansi:
          final double avgLum = totalLuminance / totalPixels;
          // Jika gambar dominan sangat terang (seperti dokumen atau sketsa hitam di atas putih)
          shouldInvert = avgLum > 180;
        }
      }

      // Pass 2: Binarisasi piksel menjadi 1-bit boolean
      if (!hasTransparency && enableDithering) {
        // Floyd-Steinberg Error-Diffusion Dithering untuk album art / foto solid
        final List<double> lumMatrix = List.filled(totalPixels, 0.0);
        for (int i = 0; i < totalPixels; i++) {
          final int offset = i * 4;
          final int r = byteData.getUint8(offset);
          final int g = byteData.getUint8(offset + 1);
          final int b = byteData.getUint8(offset + 2);
          lumMatrix[i] = 0.299 * r + 0.587 * g + 0.114 * b;
        }

        for (int y = 0; y < targetHeight; y++) {
          for (int x = 0; x < targetWidth; x++) {
            final int idx = y * targetWidth + x;
            final double oldVal = lumMatrix[idx].clamp(0.0, 255.0);
            final double newVal = oldVal >= threshold ? 255.0 : 0.0;
            pixels[idx] = shouldInvert ? (newVal == 0.0) : (newVal == 255.0);

            final double err = oldVal - newVal;
            // Tebarkan error Floyd-Steinberg: (x+1, y), (x-1, y+1), (x, y+1), (x+1, y+1)
            if (x + 1 < targetWidth) {
              lumMatrix[idx + 1] += err * (7.0 / 16.0);
            }
            if (y + 1 < targetHeight) {
              if (x - 1 >= 0) {
                lumMatrix[(y + 1) * targetWidth + (x - 1)] += err * (3.0 / 16.0);
              }
              lumMatrix[(y + 1) * targetWidth + x] += err * (5.0 / 16.0);
              if (x + 1 < targetWidth) {
                lumMatrix[(y + 1) * targetWidth + (x + 1)] += err * (1.0 / 16.0);
              }
            }
          }
        }
      } else {
        // Thresholding bersih (tanpa dithering atau untuk ikon transparan)
        for (int i = 0; i < totalPixels; i++) {
          final int offset = i * 4;
          final int r = byteData.getUint8(offset);
          final int g = byteData.getUint8(offset + 1);
          final int b = byteData.getUint8(offset + 2);
          final int a = byteData.getUint8(offset + 3);

          if (hasTransparency && a < 50) {
            pixels[i] = false;
          } else {
            final double lum = 0.299 * r + 0.587 * g + 0.114 * b;
            if (shouldInvert) {
              pixels[i] = lum < threshold;
            } else {
              pixels[i] = lum >= threshold;
            }
          }
        }
      }

      _bitmapCache[cacheKey] = pixels;
      return pixels;
    } catch (e) {
      debugPrint("Gagal memproses gambar monokrom: $e");
      return List.filled(targetWidth * targetHeight, false);
    }
  }

  /// Membuat buffer SSD1306 1024-byte (128x64, 8 page horizontal) dari Picture dengan kontrol grafis penuh
  /// Mendukung Supersampling (HD Offscreen Canvas downsampling 2x / 4x)
  static Uint8List convertRgbaToSsd1306Buffer(
    ByteData rawRgba,
    int width,
    int height, {
    int threshold = 110,
    double contrast = 1.0,
    bool invert = false,
    int scaleFactor = 1,
  }) {
    final buffer = Uint8List(1024);
    final int scale = scaleFactor > 0 ? scaleFactor : (width ~/ 128);
    final int stride = width * 4;

    for (int page = 0; page < 8; page++) {
      for (int x = 0; x < 128; x++) {
        int byteVal = 0;
        for (int bit = 0; bit < 8; bit++) {
          final int y = page * 8 + bit;

          double effectiveLum;
          if (scale <= 1) {
            final int offset = (y * 128 + x) * 4;
            final int r = rawRgba.getUint8(offset);
            final int g = rawRgba.getUint8(offset + 1);
            final int b = rawRgba.getUint8(offset + 2);
            final int a = rawRgba.getUint8(offset + 3);
            effectiveLum = (a / 255.0) * (0.299 * r + 0.587 * g + 0.114 * b);
          } else {
            // Box downsampling dari blok scale x scale subpixel di kanvas HD
            double sumLum = 0.0;
            final int startSrcX = x * scale;
            final int startSrcY = y * scale;
            for (int dy = 0; dy < scale; dy++) {
              final int srcY = startSrcY + dy;
              final int rowOffset = srcY * stride;
              for (int dx = 0; dx < scale; dx++) {
                final int srcX = startSrcX + dx;
                final int offset = rowOffset + (srcX * 4);
                final int r = rawRgba.getUint8(offset);
                final int g = rawRgba.getUint8(offset + 1);
                final int b = rawRgba.getUint8(offset + 2);
                final int a = rawRgba.getUint8(offset + 3);
                sumLum += (a / 255.0) * (0.299 * r + 0.587 * g + 0.114 * b);
              }
            }
            effectiveLum = sumLum / (scale * scale);
          }

          if (contrast != 1.0) {
            final double norm = effectiveLum / 255.0;
            final double adjusted = ((norm - 0.5) * contrast + 0.5).clamp(0.0, 1.0);
            effectiveLum = adjusted * 255.0;
          }

          bool isPixelOn = effectiveLum >= threshold;
          if (invert) {
            isPixelOn = !isPixelOn;
          }

          if (isPixelOn) {
            byteVal |= (1 << bit);
          }
        }
        buffer[page * 128 + x] = byteVal;
      }
    }
    return buffer;
  }

  /// Bitmap fallback bawaan untuk panah belok kanan (32x32)
  static List<bool> getSampleTurnArrow(int targetWidth, int targetHeight, {bool invert = false}) {
    final List<bool> bitmap = List.filled(targetWidth * targetHeight, false);
    // Gambar panah belok kanan sederhana
    for (int y = 0; y < targetHeight; y++) {
      for (int x = 0; x < targetWidth; x++) {
        final double nx = x / targetWidth;
        final double ny = y / targetHeight;
        bool isArrow = false;
        // Badan panah lurus lalu belok kanan
        if (nx >= 0.2 && nx <= 0.4 && ny >= 0.4 && ny <= 0.8) {
          isArrow = true;
        }
        if (nx >= 0.3 && nx <= 0.7 && ny >= 0.3 && ny <= 0.5) {
          isArrow = true;
        }
        // Kepala panah kanan
        if (nx >= 0.6 && nx <= 0.9) {
          double dist = (ny - 0.4).abs();
          if (dist <= (0.9 - nx) * 0.8) {
            isArrow = true;
          }
        }
        bitmap[y * targetWidth + x] = invert ? !isArrow : isArrow;
      }
    }
    return bitmap;
  }

  /// Bitmap fallback bawaan untuk lambang nada musik (32x32)
  static List<bool> getSampleMusicNote(int targetWidth, int targetHeight, {bool invert = false}) {
    final List<bool> bitmap = List.filled(targetWidth * targetHeight, false);
    for (int y = 0; y < targetHeight; y++) {
      for (int x = 0; x < targetWidth; x++) {
        final double nx = x / targetWidth;
        final double ny = y / targetHeight;
        bool isNote = false;
        // Dua tiang not musik
        if ((nx >= 0.35 && nx <= 0.42 && ny >= 0.25 && ny <= 0.7) ||
            (nx >= 0.65 && nx <= 0.72 && ny >= 0.25 && ny <= 0.6)) {
          isNote = true;
        }
        // Balok atas
        if (nx >= 0.35 && nx <= 0.72 && ny >= 0.2 && ny <= 0.32) {
          isNote = true;
        }
        // Bulatan not kiri
        if ((nx - 0.3).abs() * (nx - 0.3).abs() + (ny - 0.7).abs() * (ny - 0.7).abs() < 0.015) {
          isNote = true;
        }
        // Bulatan not kanan
        if ((nx - 0.6).abs() * (nx - 0.6).abs() + (ny - 0.6).abs() * (ny - 0.6).abs() < 0.015) {
          isNote = true;
        }
        bitmap[y * targetWidth + x] = invert ? !isNote : isNote;
      }
    }
    return bitmap;
  }

  /// Kompresi byte-level PackBits RLE secepat kilat (< 0.1 ms).
  /// Memangkas buffer 1024-byte OLED monokrom menjadi ~200 - 450 byte.
  static Uint8List compressPackBits(Uint8List data) {
    final int n = data.length;
    int i = 0;
    final BytesBuilder out = BytesBuilder(copy: false);

    while (i < n) {
      // Hitung deretan byte kembar berturut-turut (maks 128)
      int run = 1;
      final int b = data[i];
      while (i + run < n && data[i + run] == b && run < 128) {
        run++;
      }

      // Gunakan repeat run jika >= 3 byte kembar, atau >= 2 byte jika 0x00
      if (run >= 3 || (run >= 2 && b == 0)) {
        out.addByte(257 - run);
        out.addByte(b);
        i += run;
      } else {
        // Literal run untuk byte-byte berlainan
        final int litStart = i;
        int litLen = 0;
        while (i < n && litLen < 128) {
          if (i + 2 < n && data[i] == data[i + 1] && data[i] == data[i + 2]) {
            break;
          }
          if (i + 1 < n && data[i] == 0 && data[i + 1] == 0) {
            break;
          }
          litLen++;
          i++;
        }
        out.addByte(litLen - 1);
        out.add(data.sublist(litStart, litStart + litLen));
      }
    }
    return out.toBytes();
  }

  /// Membungkus 1024-byte buffer SSD1306 ke dalam paket transmisi serial untuk ESP32
  /// Dilengkapi kompresi adaptif PackBits RLE:
  /// - [0xAA, 0x55] : Header Magic Bytes (2 byte)
  /// - [0x01 / 0x02]: Frame Type (0x01 = Raw 1024, 0x02 = PackBits RLE Compressed)
  /// - [MSB, LSB]   : Payload Length Big-Endian (2 byte)
  /// - [Payload]    : Data bitmap (terkompresi ~200 - 450 byte atau raw 1024 byte)
  /// - [Checksum]   : 1-byte XOR checksum dari payload
  /// - [0x55, 0xAA] : Footer Magic Bytes (2 byte)
  static Uint8List createEsp32FramePacket(Uint8List ssd1306Buffer, {bool compress = true}) {
    if (ssd1306Buffer.length != 1024) {
      throw ArgumentError('Buffer SSD1306 harus tepat 1024 byte');
    }

    Uint8List payload = ssd1306Buffer;
    int frameType = 0x01; // FRAME_TYPE_OLED (Raw 1024 byte)

    if (compress) {
      final compressed = compressPackBits(ssd1306Buffer);
      if (compressed.length < 1024 - 16) {
        payload = compressed;
        frameType = 0x02; // FRAME_TYPE_RLE
      }
    }

    final int pLen = payload.length;
    final packet = Uint8List(5 + pLen + 3);

    // Header
    packet[0] = 0xAA;
    packet[1] = 0x55;

    // Type & Length
    packet[2] = frameType;
    packet[3] = (pLen >> 8) & 0xFF;
    packet[4] = pLen & 0xFF;

    // Payload
    packet.setRange(5, 5 + pLen, payload);

    // XOR Checksum
    int checksum = 0;
    for (int i = 0; i < pLen; i++) {
      checksum ^= payload[i];
    }
    packet[5 + pLen] = checksum;

    // Footer
    packet[5 + pLen + 1] = 0x55;
    packet[5 + pLen + 2] = 0xAA;

    return packet;
  }
}
