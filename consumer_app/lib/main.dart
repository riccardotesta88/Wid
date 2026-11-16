import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/router/app_router.dart';
import 'core/storage/secure_storage.dart';
import 'core/theme/wid_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await SecureStorage.init();
  runApp(const ProviderScope(child: WidApp()));
}

class WidApp extends ConsumerWidget {
  const WidApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(appRouterProvider);
    return MaterialApp.router(
      title: 'wid', // sempre minuscolo
      debugShowCheckedModeBanner: false,
      theme: WidTheme.dark(),
      routerConfig: router,
    );
  }
}
