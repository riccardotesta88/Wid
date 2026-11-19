import 'package:flutter/material.dart';

import 'design_tokens.g.dart';

export 'design_tokens.g.dart' show WidColors, WidFonts, WidTypeScale, WidSpacing, WidRadius, WidMotion, WidMatchExplosion;

/// Palette ufficiale wid V15 (Piano V16 §1). Fonte unica: docs/design-tokens.json,
/// generata in design_tokens.g.dart (dart run tools/design_tokens/generate_tokens.dart).
/// I font Nunito / Nunito Sans vanno aggiunti agli asset (Google Fonts, licenza OFL):
/// finché non sono presenti Flutter usa il font di sistema.
abstract final class WidTheme {
  static const _heading = WidFonts.heading;
  static const _body = WidFonts.body;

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
