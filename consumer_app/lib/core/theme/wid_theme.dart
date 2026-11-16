import 'package:flutter/material.dart';

/// Palette ufficiale wid V15 (Piano V16 §1). Fonte unica: design-tokens.
/// I font Nunito / Nunito Sans vanno aggiunti agli asset (Google Fonts, licenza OFL):
/// finché non sono presenti Flutter usa il font di sistema.
abstract final class WidColors {
  static const void_ = Color(0xFF0D0B1A); // background primario
  static const deep = Color(0xFF160F2E); // card, drawer
  static const night = Color(0xFF1E1245); // surface elevata, modal
  static const nebula = Color(0xFF2D1B69); // input, surface interattiva
  static const core = Color(0xFF4C2FA0); // pressed / active
  static const signal = Color(0xFF6C63FF); // brand primario, anello radar
  static const aura = Color(0xFFA78BFA); // testo secondario
  static const mist = Color(0xFFC4B5FD); // placeholder
  static const haze = Color(0xFFEDE9FE);
  static const spark = Color(0xFFF97316); // CTA, "i" del logo, core radar
  static const ember = Color(0xFFFB923C); // hover CTA
  static const glow = Color(0xFFFDB274);
  static const dawn = Color(0xFFFED7AA);
  static const success = Color(0xFF39D353);
  static const warning = Color(0xFFFFA502);
  static const error = Color(0xFFFF4757);

  /// Colori bolle radar per macro-categoria (slug backend → colore)
  static const tag = <String, Color>{
    'musica': Color(0xFFFF6B9D),
    'cibo_drink': Color(0xFFFFB347),
    'cultura_arte': Color(0xFF7FDBFF),
    'sport_outdoor': Color(0xFF39D353),
    'tech_creativita': Color(0xFF00CED1),
    'nightlife_sociale': Color(0xFFFF4757),
    'viaggi_lifestyle': Color(0xFFFFA502),
    'interessi_locali': Color(0xFFA29BFE),
  };
}

abstract final class WidTheme {
  static const _heading = 'Nunito';
  static const _body = 'NunitoSans';

  /// [accent] = colore delle CTA: Spark per l'app consumer, Spark anche per la merchant (variante Orange).
  static ThemeData dark({Color primary = WidColors.signal, Color accent = WidColors.spark}) {
    final scheme = ColorScheme(
      brightness: Brightness.dark,
      primary: primary,
      onPrimary: Colors.white,
      secondary: accent,
      onSecondary: Colors.white,
      tertiary: WidColors.aura,
      onTertiary: WidColors.void_,
      error: WidColors.error,
      onError: Colors.white,
      surface: WidColors.void_,
      onSurface: Colors.white,
      surfaceContainer: WidColors.deep,
      surfaceContainerHigh: WidColors.night,
      onSurfaceVariant: WidColors.aura,
      outline: WidColors.nebula,
    );
    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: WidColors.void_,
      fontFamily: _body,
      textTheme: const TextTheme(
        displayLarge: TextStyle(fontFamily: _heading, fontWeight: FontWeight.w800, fontSize: 48, letterSpacing: -1),
        headlineLarge: TextStyle(fontFamily: _heading, fontWeight: FontWeight.w800, fontSize: 32, letterSpacing: -0.5),
        headlineMedium: TextStyle(fontFamily: _heading, fontWeight: FontWeight.w700, fontSize: 24),
        titleLarge: TextStyle(fontFamily: _heading, fontWeight: FontWeight.w700, fontSize: 20),
        titleMedium: TextStyle(fontFamily: _heading, fontWeight: FontWeight.w600, fontSize: 18),
        bodyLarge: TextStyle(fontSize: 16, height: 1.6),
        bodyMedium: TextStyle(fontSize: 14, height: 1.6),
        bodySmall: TextStyle(fontSize: 12, height: 1.5),
        labelLarge: TextStyle(fontFamily: _heading, fontWeight: FontWeight.w700, fontSize: 13),
        labelSmall: TextStyle(fontWeight: FontWeight.w600, fontSize: 11, letterSpacing: 2),
      ),
      cardTheme: CardThemeData(
        color: WidColors.deep,
        elevation: 0,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: accent,
          foregroundColor: Colors.white,
          elevation: 0,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
          padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 16),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: WidColors.nebula,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: WidColors.nebula,
        hintStyle: const TextStyle(color: WidColors.mist),
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide.none),
      ),
    );
  }
}
