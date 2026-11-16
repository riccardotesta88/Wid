import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../features/auth/screens/otp_request_screen.dart';
import '../../features/auth/screens/otp_verify_screen.dart';
import '../../features/dashboard/screens/dashboard_screen.dart';
import '../../features/scanner/screens/scanner_screen.dart';
import '../../features/flash_offer/screens/flash_offer_screen.dart';
import '../../features/wallet/screens/wallet_screen.dart';
import '../../features/profile/screens/merchant_profile_screen.dart';
import '../storage/secure_storage.dart';

final appRouterProvider = Provider<GoRouter>((ref) {
  return GoRouter(
    initialLocation: '/dashboard',
    redirect: (context, state) async {
      final token = await SecureStorage.getAccessToken();
      final isAuth = token != null && token.isNotEmpty;
      final isAuthRoute = state.matchedLocation.startsWith('/auth');
      if (!isAuth && !isAuthRoute) return '/auth/otp';
      if (isAuth && isAuthRoute) return '/dashboard';
      return null;
    },
    routes: [
      GoRoute(
        path: '/auth/otp',
        name: 'otp_request',
        builder: (_, __) => const MerchantOTPRequestScreen(),
      ),
      GoRoute(
        path: '/auth/otp/verify',
        name: 'otp_verify',
        builder: (_, state) => MerchantOTPVerifyScreen(
          phoneNumber: state.extra as String? ?? '',
        ),
      ),
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) =>
            MerchantShellScreen(navigationShell: shell),
        branches: [
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/dashboard',
              name: 'dashboard',
              builder: (_, __) => const DashboardScreen(),
            ),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/scanner',
              name: 'scanner',
              builder: (_, __) => const ScannerScreen(),
            ),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/flash-offer',
              name: 'flash_offer',
              builder: (_, __) => const FlashOfferScreen(),
            ),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/wallet',
              name: 'wallet',
              builder: (_, __) => const WalletScreen(),
            ),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/profile',
              name: 'profile',
              builder: (_, __) => const MerchantProfileScreen(),
            ),
          ]),
        ],
      ),
    ],
  );
});

class MerchantShellScreen extends StatelessWidget {
  final StatefulNavigationShell navigationShell;
  const MerchantShellScreen({super.key, required this.navigationShell});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: navigationShell,
      bottomNavigationBar: NavigationBar(
        selectedIndex: navigationShell.currentIndex,
        onDestinationSelected: (i) => navigationShell.goBranch(
          i,
          initialLocation: i == navigationShell.currentIndex,
        ),
        backgroundColor: const Color(0xFF1C1C2E),
        indicatorColor: const Color(0xFFFF6B35).withOpacity(0.2),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard, color: Color(0xFFFF6B35)),
            label: 'Dashboard',
          ),
          NavigationDestination(
            icon: Icon(Icons.qr_code_scanner_outlined),
            selectedIcon: Icon(Icons.qr_code_scanner, color: Color(0xFFFF6B35)),
            label: 'Scanner',
          ),
          NavigationDestination(
            icon: Icon(Icons.flash_on_outlined),
            selectedIcon: Icon(Icons.flash_on, color: Color(0xFFFF6B35)),
            label: 'Offerte',
          ),
          NavigationDestination(
            icon: Icon(Icons.account_balance_wallet_outlined),
            selectedIcon:
                Icon(Icons.account_balance_wallet, color: Color(0xFFFF6B35)),
            label: 'Wallet',
          ),
          NavigationDestination(
            icon: Icon(Icons.store_outlined),
            selectedIcon: Icon(Icons.store, color: Color(0xFFFF6B35)),
            label: 'Profilo',
          ),
        ],
      ),
    );
  }
}
