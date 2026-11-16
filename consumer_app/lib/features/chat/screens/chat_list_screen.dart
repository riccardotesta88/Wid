import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../core/api/api_client.dart';

final activeSessionsProvider =
    FutureProvider<List<dynamic>>((ref) async {
  return ref.read(apiClientProvider).getActiveSessions();
});

class ChatListScreen extends ConsumerWidget {
  const ChatListScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final sessionsAsync = ref.watch(activeSessionsProvider);

    return Scaffold(
      backgroundColor: const Color(0xFF0F0F23),
      body: SafeArea(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _buildHeader(ref),
            Expanded(
              child: sessionsAsync.when(
                loading: () => const Center(
                  child: CircularProgressIndicator(color: Color(0xFF6C63FF)),
                ),
                error: (e, _) => Center(
                  child: Text('Errore: $e',
                      style: const TextStyle(color: Colors.white38)),
                ),
                data: (sessions) => sessions.isEmpty
                    ? _buildEmptyState()
                    : _buildSessionList(context, sessions),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildHeader(WidgetRef ref) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(24, 20, 24, 8),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          const Text(
            'CHAT',
            style: TextStyle(
              color: Colors.white,
              fontSize: 28,
              fontWeight: FontWeight.w800,
              letterSpacing: 4,
            ),
          ),
          IconButton(
            icon: const Icon(Icons.refresh, color: Colors.white38),
            onPressed: () => ref.refresh(activeSessionsProvider),
          ),
        ],
      ),
    );
  }

  Widget _buildEmptyState() {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          const Text('💬', style: TextStyle(fontSize: 64)),
          const SizedBox(height: 16),
          const Text(
            'Nessuna chat attiva',
            style: TextStyle(
                color: Colors.white, fontSize: 20, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          Text(
            'Attiva il radar e fai un match\nper iniziare a chattare.',
            textAlign: TextAlign.center,
            style: TextStyle(color: Colors.white38, fontSize: 14),
          ),
        ],
      ).animate().fadeIn(duration: 500.ms),
    );
  }

  Widget _buildSessionList(BuildContext context, List<dynamic> sessions) {
    return ListView.builder(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      itemCount: sessions.length,
      itemBuilder: (_, i) {
        final session = sessions[i] as Map<String, dynamic>;
        return _SessionTile(session: session)
            .animate()
            .slideX(begin: 0.15, delay: (i * 80).ms);
      },
    );
  }
}

class _SessionTile extends StatelessWidget {
  final Map<String, dynamic> session;

  const _SessionTile({required this.session});

  @override
  Widget build(BuildContext context) {
    final sessionId = session['session_id'] as String;
    final blur = session['blur_level'] as int? ?? 100;
    final name = session['other_display_name'] as String? ?? '???';
    final unlockPct = 100 - blur;

    return GestureDetector(
      onTap: () => context.goNamed('chat', pathParameters: {'sessionId': sessionId}),
      child: Container(
        margin: const EdgeInsets.symmetric(vertical: 6),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: const Color(0xFF1A1A2E),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: Colors.white.withOpacity(0.05)),
        ),
        child: Row(
          children: [
            // Avatar sfocato
            _BlurredAvatarMini(blur: blur),
            const SizedBox(width: 16),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    name,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 4),
                  // Barra unblur
                  Row(
                    children: [
                      Expanded(
                        child: ClipRRect(
                          borderRadius: BorderRadius.circular(4),
                          child: LinearProgressIndicator(
                            value: unlockPct / 100,
                            backgroundColor: Colors.white10,
                            valueColor: AlwaysStoppedAnimation(
                              unlockPct < 30
                                  ? const Color(0xFFFF6B6B)
                                  : unlockPct < 70
                                      ? const Color(0xFFFFB74D)
                                      : const Color(0xFF00FF88),
                            ),
                            minHeight: 4,
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Text(
                        '$unlockPct%',
                        style: TextStyle(color: Colors.white38, fontSize: 11),
                      ),
                    ],
                  ),
                ],
              ),
            ),
            const Icon(Icons.chevron_right, color: Colors.white24),
          ],
        ),
      ),
    );
  }
}

class _BlurredAvatarMini extends StatelessWidget {
  final int blur;
  const _BlurredAvatarMini({required this.blur});

  @override
  Widget build(BuildContext context) {
    final sigma = (blur / 100.0) * 8.0;
    return ClipOval(
      child: ImageFiltered(
        imageFilter: ImageFilter.blur(sigmaX: sigma, sigmaY: sigma),
        child: Container(
          width: 52,
          height: 52,
          decoration: BoxDecoration(
            gradient: LinearGradient(
              colors: [
                const Color(0xFF6C63FF).withOpacity(0.4),
                const Color(0xFF00D4FF).withOpacity(0.3),
              ],
            ),
          ),
          child: const Icon(Icons.person, color: Colors.white30, size: 28),
        ),
      ),
    );
  }
}
