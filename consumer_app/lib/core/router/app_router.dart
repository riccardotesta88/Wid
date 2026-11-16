import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../features/auth/screens/otp_request_screen.dart';
import '../../features/auth/screens/otp_verify_screen.dart';
import '../../features/radar/screens/radar_screen.dart';
import '../../features/chat/screens/chat_screen.dart';
import '../../features/chat/screens/chat_list_screen.dart';
import '../../features/profile/screens/profile_screen.dart';
import '../storage/secure_storage.dart';

final appRouterProvider = Provider<GoRouter>((ref) {
  return GoRouter(
    initialLocation: '/radar',
    redirect: (context, state) async {
      final token = await SecureStorage.getAccessToken();
      final isAuth = token != null && token.isNotEmpty;
      final isAuthRoute = state.matchedLocation.startsWith('/auth');

      if (!isAuth && !isAuthRoute) return '/auth/otp';
      if (isAuth && isAuthRoute) return '/radar';
      return null;
    },
    routes: [
      // ── Autenticazione ──────────────────────────────
      GoRoute(
        path: '/auth/otp',
        name: 'otp_request',
        builder: (_, __) => const OTPRequestScreen(),
      ),
      GoRoute(
        path: '/auth/otp/verify',
        name: 'otp_verify',
        builder: (_, state) {
          final phone = state.extra as String? ?? '';
          return OTPVerifyScreen(phoneNumber: phone);
        },
      ),

      // ── App Principale (Bottom Nav Shell) ───────────
      StatefulShellRoute.indexedStack(
        builder: (context, state, navigationShell) {
          return MainShellScreen(navigationShell: navigationShell);
        },
        branches: [
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/radar',
              name: 'radar',
              builder: (_, __) => const RadarScreen(),
            ),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/chats',
              name: 'chat_list',
              builder: (_, __) => const ChatListScreen(),
              routes: [
                GoRoute(
                  path: ':sessionId',
                  name: 'chat',
                  builder: (_, state) {
                    final sessionId = state.pathParameters['sessionId']!;
                    return ChatScreen(sessionId: sessionId);
                  },
                ),
              ],
            ),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/profile',
              name: 'profile',
              builder: (_, __) => const ProfileScreen(),
            ),
          ]),
        ],
      ),
    ],
    errorBuilder: (context, state) => Scaffold(
      body: Center(child: Text('Pagina non trovata: ${state.error}')),
    ),
  );
});

class MainShellScreen extends StatelessWidget {
  final StatefulNavigationShell navigationShell;

  const MainShellScreen({super.key, required this.navigationShell});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: navigationShell,
      bottomNavigationBar: NavigationBar(
        selectedIndex: navigationShell.currentIndex,
        onDestinationSelected: (index) {
          navigationShell.goBranch(
            index,
            initialLocation: index == navigationShell.currentIndex,
          );
        },
        backgroundColor: const Color(0xFF1A1A2E),
        indicatorColor: const Color(0xFF6C63FF).withOpacity(0.2),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.radar_outlined),
            selectedIcon: Icon(Icons.radar, color: Color(0xFF6C63FF)),
            label: 'Radar',
          ),
          NavigationDestination(
            icon: Icon(Icons.chat_bubble_outline),
            selectedIcon: Icon(Icons.chat_bubble, color: Color(0xFF6C63FF)),
            label: 'Chat',
          ),
          NavigationDestination(
            icon: Icon(Icons.person_outline),
            selectedIcon: Icon(Icons.person, color: Color(0xFF6C63FF)),
            label: 'Profilo',
          ),
        ],
      ),
    );
  }
}
