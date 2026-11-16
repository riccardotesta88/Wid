import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/router/app_router.dart';
import 'core/storage/secure_storage.dart';
import 'core/theme/wid_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await SecureStorage.init();
  runApp(const ProviderScope(child: WidMerchantApp()));
}

class WidMerchantApp extends ConsumerWidget {
  const WidMerchantApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(appRouterProvider);
    return MaterialApp.router(
      title: 'wid merchant',
      debugShowCheckedModeBanner: false,
      // Variante Orange del brand per i materiali merchant (V15 §0.2)
      theme: WidTheme.dark(primary: WidColors.spark, accent: WidColors.spark),
      routerConfig: router,
    );
  }
}
