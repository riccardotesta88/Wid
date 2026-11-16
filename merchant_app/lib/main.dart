import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'core/router/app_router.dart';
import 'core/storage/secure_storage.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await SecureStorage.init();
  runApp(const ProviderScope(child: AntiTinderMerchantApp()));
}

class AntiTinderMerchantApp extends ConsumerWidget {
  const AntiTinderMerchantApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(appRouterProvider);
    return MaterialApp.router(
      title: 'AntiTinder Merchant',
      debugShowCheckedModeBanner: false,
      theme: MerchantTheme.dark(),
      routerConfig: router,
    );
  }
}

class MerchantTheme {
  static ThemeData dark() {
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      colorScheme: ColorScheme.fromSeed(
        seedColor: const Color(0xFFFF6B35), // Arancio merchant (distinto dal viola consumer)
        brightness: Brightness.dark,
        primary: const Color(0xFFFF6B35),
        secondary: const Color(0xFFFFD700), // Oro
        surface: const Color(0xFF1C1C2E),
        background: const Color(0xFF0A0A1A),
      ),
      cardTheme: CardTheme(
        color: const Color(0xFF1C1C2E),
        elevation: 0,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: const Color(0xFFFF6B35),
          foregroundColor: Colors.white,
          elevation: 0,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
          padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 16),
        ),
      ),
    );
  }
}
