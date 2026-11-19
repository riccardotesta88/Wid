// GENERATO AUTOMATICAMENTE — NON MODIFICARE A MANO.
// Fonte: docs/design-tokens.json
// Rigenera con: dart run tools/design_tokens/generate_tokens.dart
//
// ignore_for_file: type=lint

import 'package:flutter/material.dart';

/// Palette ufficiale wid V15 (Piano V16 §1). Fonte unica: docs/design-tokens.json.
abstract final class WidColors {
  static const void_ = Color(0xFF0D0B1A);
  static const deep = Color(0xFF160F2E);
  static const night = Color(0xFF1E1245);
  static const nebula = Color(0xFF2D1B69);
  static const core = Color(0xFF4C2FA0);
  static const signal = Color(0xFF6C63FF);
  static const aura = Color(0xFFA78BFA);
  static const mist = Color(0xFFC4B5FD);
  static const haze = Color(0xFFEDE9FE);
  static const spark = Color(0xFFF97316);
  static const ember = Color(0xFFFB923C);
  static const glow = Color(0xFFFDB274);
  static const dawn = Color(0xFFFED7AA);
  static const pale = Color(0xFFFFF7ED);
  static const success = Color(0xFF39D353);
  static const warning = Color(0xFFFFA502);
  static const error = Color(0xFFFF4757);

  /// Colori bolle radar per macro-categoria (slug backend → colore).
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

/// Famiglie tipografiche V15. Nomi senza spazi: devono combaciare con il
/// campo 'family' dichiarato in pubspec.yaml quando i font OFL sono aggiunti.
abstract final class WidFonts {
  static const heading = 'Nunito';
  static const body = 'NunitoSans';
}

/// Scala tipografica V15 (docs/design-tokens.json → typeScale).
abstract final class WidTypeScale {
  static const display = TextStyle(fontFamily: WidFonts.heading, fontWeight: FontWeight.w800, fontSize: 48.0, letterSpacing: -1.0);
  static const h1 = TextStyle(fontFamily: WidFonts.heading, fontWeight: FontWeight.w800, fontSize: 32.0, letterSpacing: -0.5);
  static const h2 = TextStyle(fontFamily: WidFonts.heading, fontWeight: FontWeight.w700, fontSize: 24.0);
  static const h3 = TextStyle(fontFamily: WidFonts.heading, fontWeight: FontWeight.w700, fontSize: 20.0);
  static const h4 = TextStyle(fontFamily: WidFonts.heading, fontWeight: FontWeight.w600, fontSize: 18.0);
  static const bodyL = TextStyle(fontFamily: WidFonts.body, fontWeight: FontWeight.w400, fontSize: 16.0, height: 1.6);
  static const bodyM = TextStyle(fontFamily: WidFonts.body, fontWeight: FontWeight.w400, fontSize: 14.0, height: 1.6);
  static const bodyS = TextStyle(fontFamily: WidFonts.body, fontWeight: FontWeight.w400, fontSize: 12.0, height: 1.5);
  static const label = TextStyle(fontFamily: WidFonts.heading, fontWeight: FontWeight.w700, fontSize: 13.0);
  static const caption = TextStyle(fontFamily: WidFonts.body, fontWeight: FontWeight.w600, fontSize: 11.0, letterSpacing: 2.0);
  // nota: caption va resa uppercase lato widget (.toUpperCase()), non è parte dello stile.
}

/// Scala di spaziatura V15, in logical pixel (docs/design-tokens.json → spacing).
abstract final class WidSpacing {
  static const double s0 = 4.0;
  static const double s1 = 8.0;
  static const double s2 = 12.0;
  static const double s3 = 16.0;
  static const double s4 = 20.0;
  static const double s5 = 24.0;
  static const double s6 = 32.0;
  static const double s7 = 40.0;
  static const double s8 = 48.0;
  static const double s9 = 64.0;
  static const double s10 = 80.0;
  static const List<double> all = [4.0, 8.0, 12.0, 16.0, 20.0, 24.0, 32.0, 40.0, 48.0, 64.0, 80.0];
}

/// Raggi di arrotondamento V15 (docs/design-tokens.json → radius).
abstract final class WidRadius {
  static const double chip = 20.0;
  static const double button = 14.0;
  static const double card = 16.0;
  static const double modal = 20.0;
  static const double input = 12.0;
}

/// Durate delle animazioni V15, in millisecondi (docs/design-tokens.json → motion).
abstract final class WidMotion {
  static const List<int> micro = [100, 150];
  static const List<int> short = [200, 300];
  static const List<int> medium = [300, 500];
  static const int radarBreathing = 2500;
  static const int wavePassive = 3000;
  static const int waveActive = 2000;
  static const int bubbleFloat = 4000;
  static const int unblur = 800;
  // matchExplosion: {"launch":300,"collision":150,"burst":500,"slideChat":400} (vedi WidMatchExplosion)
}

/// Sequenza di animazione del match (docs/design-tokens.json → motion.matchExplosion).
abstract final class WidMatchExplosion {
  static const int launch = 300;
  static const int collision = 150;
  static const int burst = 500;
  static const int slideChat = 400;
}
