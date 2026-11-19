// wid — Generatore design tokens (JSON → Dart)
//
// Legge l'unica fonte di verità `docs/design-tokens.json` (palette, tipografia,
// spacing, radius, shadow, motion V15 — Piano V16 Sez. 1) e genera lo stesso file
// Dart `lib/core/theme/design_tokens.g.dart` in ENTRAMBE le app Flutter
// (consumer_app e merchant_app), così palette e token restano sempre coerenti tra
// le due app e con il JSON (vedi ADR template per eventuali modifiche ai token:
// qualsiasi cambio di palette/spacing V15 passa da qui, non da modifiche manuali
// ai file generati).
//
// Uso:
//   dart run tools/design_tokens/generate_tokens.dart
//
// Esegui dalla root del monorepo (o passa --root=<path>). Il file generato è
// marcato "non editare a mano": chi vuole cambiare un token modifica
// docs/design-tokens.json e rilancia questo script.
library;

import 'dart:convert';
import 'dart:io';

const _generatedHeader = '''
// GENERATO AUTOMATICAMENTE — NON MODIFICARE A MANO.
// Fonte: docs/design-tokens.json
// Rigenera con: dart run tools/design_tokens/generate_tokens.dart
//
// ignore_for_file: type=lint
''';

const _outputRelativePath = 'lib/core/theme/design_tokens.g.dart';

const _targetApps = ['consumer_app', 'merchant_app'];

void main(List<String> args) {
  final rootArg = args.firstWhere(
    (a) => a.startsWith('--root='),
    orElse: () => '',
  );
  final root = rootArg.isEmpty
      ? _findRepoRoot(Directory.current)
      : Directory(rootArg.substring('--root='.length));

  final tokensFile = File('${root.path}/docs/design-tokens.json');
  if (!tokensFile.existsSync()) {
    stderr.writeln('design-tokens.json non trovato in ${tokensFile.path}');
    exit(1);
  }

  final tokens = jsonDecode(tokensFile.readAsStringSync()) as Map<String, dynamic>;
  final dartSource = _generateDartSource(tokens);

  var written = 0;
  for (final app in _targetApps) {
    final outFile = File('${root.path}/$app/$_outputRelativePath');
    if (!outFile.parent.existsSync()) {
      stderr.writeln('Salto $app: ${outFile.parent.path} non esiste.');
      continue;
    }
    outFile.writeAsStringSync(dartSource);
    stdout.writeln('✓ scritto ${outFile.path}');
    written++;
  }

  if (written == 0) {
    stderr.writeln('Nessun file scritto: controlla --root o la struttura del repo.');
    exit(1);
  }
}

/// Risale dalla cwd finché non trova `docs/design-tokens.json` (root del monorepo).
Directory _findRepoRoot(Directory start) {
  var dir = start;
  for (var i = 0; i < 6; i++) {
    if (File('${dir.path}/docs/design-tokens.json').existsSync()) return dir;
    final parent = dir.parent;
    if (parent.path == dir.path) break;
    dir = parent;
  }
  return start;
}

String _generateDartSource(Map<String, dynamic> tokens) {
  final color = tokens['color'] as Map<String, dynamic>;
  final violet = color['violet'] as Map<String, dynamic>;
  final accent = color['accent'] as Map<String, dynamic>;
  final tag = color['tag'] as Map<String, dynamic>;
  final semantic = color['semantic'] as Map<String, dynamic>;
  final font = tokens['font'] as Map<String, dynamic>;
  final typeScale = tokens['typeScale'] as Map<String, dynamic>;
  final spacing = (tokens['spacing'] as List).cast<num>();
  final radius = tokens['radius'] as Map<String, dynamic>;
  final motion = tokens['motion'] as Map<String, dynamic>;

  final buffer = StringBuffer()
    ..writeln(_generatedHeader)
    ..writeln("import 'package:flutter/material.dart';")
    ..writeln()
    ..writeln('/// Palette ufficiale wid V15 (Piano V16 §1). Fonte unica: docs/design-tokens.json.')
    ..writeln('abstract final class WidColors {');

  void writeColor(String name, String hex) {
    buffer.writeln('  static const $name = Color(0x${_hexToArgb(hex)});');
  }

  for (final entry in violet.entries) {
    writeColor(_dartIdentifier(entry.key), entry.value as String);
  }
  for (final entry in accent.entries) {
    writeColor(_dartIdentifier(entry.key), entry.value as String);
  }
  for (final entry in semantic.entries) {
    writeColor(_dartIdentifier(entry.key), entry.value as String);
  }

  buffer
    ..writeln()
    ..writeln('  /// Colori bolle radar per macro-categoria (slug backend → colore).')
    ..writeln('  static const tag = <String, Color>{');
  for (final entry in tag.entries) {
    buffer.writeln("    '${entry.key}': Color(0x${_hexToArgb(entry.value as String)}),");
  }
  buffer
    ..writeln('  };')
    ..writeln('}')
    ..writeln();

  // ── Font family ───────────────────────────────────────────────────────
  final headingFamily = (font['heading'] as Map<String, dynamic>)['family'] as String;
  final bodyFamily = (font['body'] as Map<String, dynamic>)['family'] as String;
  buffer
    ..writeln('/// Famiglie tipografiche V15. Nomi senza spazi: devono combaciare con il')
    ..writeln("/// campo 'family' dichiarato in pubspec.yaml quando i font OFL sono aggiunti.")
    ..writeln('abstract final class WidFonts {')
    ..writeln("  static const heading = '${headingFamily.replaceAll(' ', '')}';")
    ..writeln("  static const body = '${bodyFamily.replaceAll(' ', '')}';")
    ..writeln('}')
    ..writeln();

  // ── Type scale ────────────────────────────────────────────────────────
  buffer
    ..writeln('/// Scala tipografica V15 (docs/design-tokens.json → typeScale).')
    ..writeln('abstract final class WidTypeScale {');
  for (final entry in typeScale.entries) {
    final name = entry.key as String;
    final def = entry.value as Map<String, dynamic>;
    final family = def['family'] == 'heading' ? 'WidFonts.heading' : 'WidFonts.body';
    final weight = def['weight'] as int;
    final size = def['size'];
    final tracking = def['tracking'];
    final lineHeight = def['lineHeight'];
    final uppercase = def['uppercase'] == true;

    final props = <String>[
      'fontFamily: $family',
      'fontWeight: FontWeight.w$weight',
      'fontSize: ${_asDouble(size)}',
      if (tracking != null) 'letterSpacing: ${_asDouble(tracking)}',
      if (lineHeight != null) 'height: ${_asDouble(lineHeight)}',
    ];
    buffer.writeln('  static const $name = TextStyle(${props.join(', ')});');
    if (uppercase) {
      buffer.writeln('  // nota: $name va resa uppercase lato widget (.toUpperCase()), non è parte dello stile.');
    }
  }
  buffer
    ..writeln('}')
    ..writeln();

  // ── Spacing ───────────────────────────────────────────────────────────
  buffer
    ..writeln('/// Scala di spaziatura V15, in logical pixel (docs/design-tokens.json → spacing).')
    ..writeln('abstract final class WidSpacing {');
  for (var i = 0; i < spacing.length; i++) {
    buffer.writeln('  static const double s$i = ${_asDouble(spacing[i])};');
  }
  buffer
    ..writeln('  static const List<double> all = [${spacing.map(_asDouble).join(', ')}];')
    ..writeln('}')
    ..writeln();

  // ── Radius ────────────────────────────────────────────────────────────
  buffer
    ..writeln('/// Raggi di arrotondamento V15 (docs/design-tokens.json → radius).')
    ..writeln('abstract final class WidRadius {');
  for (final entry in radius.entries) {
    buffer.writeln('  static const double ${_dartIdentifier(entry.key)} = ${_asDouble(entry.value)};');
  }
  buffer
    ..writeln('}')
    ..writeln();

  // ── Motion ────────────────────────────────────────────────────────────
  buffer
    ..writeln('/// Durate delle animazioni V15, in millisecondi (docs/design-tokens.json → motion).')
    ..writeln('abstract final class WidMotion {');
  for (final entry in motion.entries) {
    final key = _dartIdentifier(entry.key);
    final value = entry.value;
    if (value is List) {
      buffer.writeln('  static const List<int> $key = [${value.join(', ')}];');
    } else if (value is Map) {
      buffer.writeln('  // $key: ${jsonEncode(value)} (vedi WidMatchExplosion)');
    } else {
      buffer.writeln('  static const int $key = $value;');
    }
  }
  buffer.writeln('}');

  final matchExplosion = motion['matchExplosion'];
  if (matchExplosion is Map<String, dynamic>) {
    buffer
      ..writeln()
      ..writeln('/// Sequenza di animazione del match (docs/design-tokens.json → motion.matchExplosion).')
      ..writeln('abstract final class WidMatchExplosion {');
    for (final entry in matchExplosion.entries) {
      buffer.writeln('  static const int ${_dartIdentifier(entry.key)} = ${entry.value};');
    }
    buffer.writeln('}');
  }

  return buffer.toString();
}

/// "#RRGGBB" → "FFRRGGBB" (alpha opaco) in maiuscolo, pronto per `Color(0x...)`.
String _hexToArgb(String hex) {
  final clean = hex.replaceFirst('#', '').toUpperCase();
  return 'FF$clean';
}

/// camelCase/slug sicuri come identificatore Dart (gestisce "void" riservata e snake_case).
String _dartIdentifier(String key) {
  final camel = key.replaceAllMapped(
    RegExp(r'_([a-z])'),
    (m) => m.group(1)!.toUpperCase(),
  );
  const reserved = {'void', 'class', 'default', 'in', 'is', 'new'};
  return reserved.contains(camel) ? '${camel}_' : camel;
}

String _asDouble(dynamic n) {
  final d = (n as num).toDouble();
  return d == d.truncateToDouble() ? '${d.truncate()}.0' : '$d';
}
