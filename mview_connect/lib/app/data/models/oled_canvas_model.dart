import 'dart:convert';

enum CanvasElementType {
  text,
  image,
  shape,
}

class CanvasElement {
  String id;
  String name;
  CanvasElementType type;
  String variableKey;
  String customText;
  int x;
  int y;
  int width;
  int height;
  int fontSize;
  bool isBold;
  int threshold;
  bool invert;
  String colorMode; // 'auto', 'normal', 'inverted'
  int maxWords; // 0 = tampilkan semua kata, > 0 = batasi N kata
  bool isMarquee; // true = auto scroll running text
  int rotation; // 0, 90, 180, 270 (derajat rotasi)
  bool isVisible;

  CanvasElement({
    required this.id,
    required this.name,
    required this.type,
    required this.variableKey,
    this.customText = '',
    this.x = 0,
    this.y = 0,
    this.width = 32,
    this.height = 32,
    this.fontSize = 10,
    this.isBold = false,
    this.threshold = 128,
    this.invert = false,
    this.colorMode = 'auto',
    this.maxWords = 0,
    this.isMarquee = false,
    this.rotation = 0,
    this.isVisible = true,
  });

  bool get isAutoColor => colorMode == 'auto';
  bool get isNormalColor => colorMode == 'normal';
  bool get isInvertedColor => colorMode == 'inverted';

  CanvasElement copyWith({
    String? id,
    String? name,
    CanvasElementType? type,
    String? variableKey,
    String? customText,
    int? x,
    int? y,
    int? width,
    int? height,
    int? fontSize,
    bool? isBold,
    int? threshold,
    bool? invert,
    String? colorMode,
    int? maxWords,
    bool? isMarquee,
    int? rotation,
    bool? isVisible,
  }) {
    return CanvasElement(
      id: id ?? this.id,
      name: name ?? this.name,
      type: type ?? this.type,
      variableKey: variableKey ?? this.variableKey,
      customText: customText ?? this.customText,
      x: x ?? this.x,
      y: y ?? this.y,
      width: width ?? this.width,
      height: height ?? this.height,
      fontSize: fontSize ?? this.fontSize,
      isBold: isBold ?? this.isBold,
      threshold: threshold ?? this.threshold,
      invert: invert ?? this.invert,
      colorMode: colorMode ?? this.colorMode,
      maxWords: maxWords ?? this.maxWords,
      isMarquee: isMarquee ?? this.isMarquee,
      rotation: rotation ?? this.rotation,
      isVisible: isVisible ?? this.isVisible,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'name': name,
      'type': type.name,
      'variableKey': variableKey,
      'customText': customText,
      'x': x,
      'y': y,
      'width': width,
      'height': height,
      'fontSize': fontSize,
      'isBold': isBold,
      'threshold': threshold,
      'invert': invert,
      'colorMode': colorMode,
      'maxWords': maxWords,
      'isMarquee': isMarquee,
      'rotation': rotation,
      'isVisible': isVisible,
    };
  }

  factory CanvasElement.fromJson(Map<String, dynamic> json) {
    final legacyInvert = json['invert'] as bool? ?? false;
    final savedMode = json['colorMode'] as String?;
    final colorMode = savedMode ?? (legacyInvert ? 'inverted' : 'auto');

    return CanvasElement(
      id: json['id'] as String? ?? DateTime.now().millisecondsSinceEpoch.toString(),
      name: json['name'] as String? ?? 'Element',
      type: CanvasElementType.values.firstWhere(
        (e) => e.name == json['type'],
        orElse: () => CanvasElementType.text,
      ),
      variableKey: json['variableKey'] as String? ?? 'custom_text',
      customText: json['customText'] as String? ?? '',
      x: (json['x'] as num?)?.toInt() ?? 0,
      y: (json['y'] as num?)?.toInt() ?? 0,
      width: (json['width'] as num?)?.toInt() ?? 32,
      height: (json['height'] as num?)?.toInt() ?? 32,
      fontSize: (json['fontSize'] as num?)?.toInt() ?? 10,
      isBold: json['isBold'] as bool? ?? false,
      threshold: (json['threshold'] as num?)?.toInt() ?? 128,
      invert: legacyInvert,
      colorMode: colorMode,
      maxWords: (json['maxWords'] as num?)?.toInt() ?? 0,
      isMarquee: json['isMarquee'] as bool? ?? false,
      rotation: (json['rotation'] as num?)?.toInt() ?? 0,
      isVisible: json['isVisible'] as bool? ?? true,
    );
  }

  static String encodeList(List<CanvasElement> elements) {
    return jsonEncode(elements.map((e) => e.toJson()).toList());
  }

  static List<CanvasElement> decodeList(String jsonStr) {
    try {
      final List<dynamic> decoded = jsonDecode(jsonStr) as List<dynamic>;
      return decoded.map((e) => CanvasElement.fromJson(e as Map<String, dynamic>)).toList();
    } catch (_) {
      return [];
    }
  }

  /// Preset 1: Default HUD Motor (Navigasi Maps Utama)
  static List<CanvasElement> get presetNavHUD => [
        CanvasElement(
          id: 'nav_arrow',
          name: 'Ikon Panah Maps',
          type: CanvasElementType.image,
          variableKey: 'maps_icon',
          x: 2,
          y: 14,
          width: 36,
          height: 36,
          threshold: 128,
          colorMode: 'auto',
        ),
        CanvasElement(
          id: 'nav_distance',
          name: 'Jarak / Belokan',
          type: CanvasElementType.text,
          variableKey: 'maps_title',
          x: 42,
          y: 16,
          fontSize: 13,
          isBold: true,
        ),
        CanvasElement(
          id: 'nav_street',
          name: 'Nama Jalan',
          type: CanvasElementType.text,
          variableKey: 'maps_content',
          x: 42,
          y: 36,
          fontSize: 9,
          isBold: false,
        ),
        CanvasElement(
          id: 'top_divider',
          name: 'Garis Pembatas Atas',
          type: CanvasElementType.shape,
          variableKey: 'line',
          x: 0,
          y: 11,
          width: 128,
          height: 1,
        ),
        CanvasElement(
          id: 'top_clock',
          name: 'Jam Digital',
          type: CanvasElementType.text,
          variableKey: 'clock',
          x: 88,
          y: 1,
          fontSize: 8,
          isBold: true,
        ),
        CanvasElement(
          id: 'top_battery',
          name: 'Baterai HP (Teks)',
          type: CanvasElementType.text,
          variableKey: 'battery_percent',
          x: 2,
          y: 1,
          fontSize: 8,
          isBold: false,
        ),
        CanvasElement(
          id: 'top_battery_icon',
          name: 'Ikon Baterai (Grafik)',
          type: CanvasElementType.shape,
          variableKey: 'battery_icon',
          x: 28,
          y: 1,
          width: 14,
          height: 8,
        ),
      ];

  /// Preset 2: Music Player HUD
  static List<CanvasElement> get presetMusicHUD => [
        CanvasElement(
          id: 'music_art',
          name: 'Album Art Media',
          type: CanvasElementType.image,
          variableKey: 'media_art',
          x: 2,
          y: 4,
          width: 32,
          height: 32,
          threshold: 128,
          colorMode: 'auto',
        ),
        CanvasElement(
          id: 'music_title',
          name: 'Judul Lagu',
          type: CanvasElementType.text,
          variableKey: 'media_title',
          x: 38,
          y: 6,
          fontSize: 11,
          isBold: true,
        ),
        CanvasElement(
          id: 'music_artist',
          name: 'Artis',
          type: CanvasElementType.text,
          variableKey: 'media_artist',
          x: 38,
          y: 22,
          fontSize: 9,
          isBold: false,
        ),
        CanvasElement(
          id: 'music_progress',
          name: 'Progress Bar Lagu',
          type: CanvasElementType.shape,
          variableKey: 'progress_bar',
          x: 4,
          y: 42,
          width: 120,
          height: 3,
        ),
        CanvasElement(
          id: 'music_time',
          name: 'Posisi & Durasi Lagu',
          type: CanvasElementType.text,
          variableKey: 'media_time_duration',
          x: 4,
          y: 50,
          fontSize: 8,
          isBold: false,
        ),
        CanvasElement(
          id: 'music_clock',
          name: 'Jam',
          type: CanvasElementType.text,
          variableKey: 'clock',
          x: 96,
          y: 50,
          fontSize: 8,
          isBold: true,
        ),
      ];

  /// Preset 3: Minimalist Speed & Turn HUD
  static List<CanvasElement> get presetMinimalHUD => [
        CanvasElement(
          id: 'min_arrow',
          name: 'Ikon Arah',
          type: CanvasElementType.image,
          variableKey: 'maps_icon',
          x: 4,
          y: 8,
          width: 48,
          height: 48,
          threshold: 128,
          colorMode: 'auto',
        ),
        CanvasElement(
          id: 'min_instruction',
          name: 'Instruksi Utama',
          type: CanvasElementType.text,
          variableKey: 'maps_title',
          x: 56,
          y: 12,
          fontSize: 14,
          isBold: true,
        ),
        CanvasElement(
          id: 'min_distance',
          name: 'Jarak',
          type: CanvasElementType.text,
          variableKey: 'maps_content',
          x: 56,
          y: 36,
          fontSize: 10,
          isBold: false,
        ),
      ];
}

class OledTemplate {
  final String id;
  final String name;
  final bool isCustom;
  final List<CanvasElement> elements;
  final DateTime createdAt;
  bool isActive; // Flag apakah template aktif dalam siklus pergantian layar (cycling)

  OledTemplate({
    required this.id,
    required this.name,
    this.isCustom = true,
    required this.elements,
    DateTime? createdAt,
    this.isActive = true,
  }) : createdAt = createdAt ?? DateTime.now();

  OledTemplate copyWith({
    String? id,
    String? name,
    bool? isCustom,
    List<CanvasElement>? elements,
    DateTime? createdAt,
    bool? isActive,
  }) {
    return OledTemplate(
      id: id ?? this.id,
      name: name ?? this.name,
      isCustom: isCustom ?? this.isCustom,
      elements: elements ?? this.elements,
      createdAt: createdAt ?? this.createdAt,
      isActive: isActive ?? this.isActive,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'name': name,
      'isCustom': isCustom,
      'elements': elements.map((e) => e.toJson()).toList(),
      'createdAt': createdAt.millisecondsSinceEpoch,
      'isActive': isActive,
    };
  }

  factory OledTemplate.fromJson(Map<String, dynamic> json) {
    final elementsList = (json['elements'] as List<dynamic>?)
            ?.map((e) => CanvasElement.fromJson(e as Map<String, dynamic>))
            .toList() ??
        [];
    return OledTemplate(
      id: json['id'] as String? ?? DateTime.now().millisecondsSinceEpoch.toString(),
      name: json['name'] as String? ?? 'Template',
      isCustom: json['isCustom'] as bool? ?? true,
      elements: elementsList,
      createdAt: json['createdAt'] != null
          ? DateTime.fromMillisecondsSinceEpoch(json['createdAt'] as int)
          : DateTime.now(),
      isActive: json['isActive'] as bool? ?? true,
    );
  }

  static String encodeTemplates(List<OledTemplate> templates) {
    return jsonEncode(templates.map((t) => t.toJson()).toList());
  }

  static List<OledTemplate> decodeTemplates(String jsonStr) {
    try {
      final List<dynamic> decoded = jsonDecode(jsonStr) as List<dynamic>;
      return decoded.map((e) => OledTemplate.fromJson(e as Map<String, dynamic>)).toList();
    } catch (_) {
      return [];
    }
  }

  static List<OledTemplate> get defaultTemplates => [
        OledTemplate(
          id: 'default_nav',
          name: 'HUD Navigasi Motor',
          isCustom: false,
          elements: CanvasElement.presetNavHUD,
        ),
        OledTemplate(
          id: 'default_music',
          name: 'Music Player HUD',
          isCustom: false,
          elements: CanvasElement.presetMusicHUD,
        ),
        OledTemplate(
          id: 'default_minimal',
          name: 'Template Minimalist',
          isCustom: false,
          elements: CanvasElement.presetMinimalHUD,
        ),
      ];
}
