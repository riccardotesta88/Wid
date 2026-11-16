import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../core/api/api_client.dart';

final leadsProvider = FutureProvider<Map<String, dynamic>>((ref) async {
  return ref.read(merchantApiProvider).getNearbyLeads();
});

final walletSummaryProvider = FutureProvider<Map<String, dynamic>>((ref) async {
  return ref.read(merchantApiProvider).getWallet();
});

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final leadsAsync = ref.watch(leadsProvider);
    final walletAsync = ref.watch(walletSummaryProvider);

    return Scaffold(
      backgroundColor: const Color(0xFF0A0A1A),
      body: SafeArea(
        child: RefreshIndicator(
          color: const Color(0xFFFF6B35),
          onRefresh: () async {
            ref.refresh(leadsProvider);
            ref.refresh(walletSummaryProvider);
          },
          child: ListView(
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
            children: [
              _buildHeader(),
              const SizedBox(height: 24),

              // Wallet status card
              walletAsync.when(
                loading: () => _loadingCard(),
                error: (e, _) => _errorCard('Wallet non disponibile'),
                data: (w) => _WalletCard(wallet: w),
              ).animate().slideY(begin: 0.15, duration: 400.ms),

              const SizedBox(height: 16),

              // Lead radar card
              leadsAsync.when(
                loading: () => _loadingCard(),
                error: (e, _) => _errorCard('Lead non disponibili'),
                data: (leads) => _LeadsCard(leads: leads),
              ).animate().slideY(begin: 0.15, delay: 100.ms, duration: 400.ms),

              const SizedBox(height: 16),

              // Quick actions
              _QuickActions().animate().fadeIn(delay: 200.ms),

              const SizedBox(height: 16),

              // Grafico leads per categoria
              leadsAsync.whenData((leads) {
                final byInterest = leads['leads_by_interest'] as Map<String, dynamic>? ?? {};
                if (byInterest.isEmpty) return const SizedBox.shrink();
                return _LeadsChart(byInterest: byInterest)
                    .animate()
                    .fadeIn(delay: 300.ms);
              }).value ?? const SizedBox.shrink(),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildHeader() {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('DASHBOARD',
              style: TextStyle(color: Colors.white, fontSize: 24,
                  fontWeight: FontWeight.w800, letterSpacing: 3)),
            Text('Pannello Merchant',
              style: TextStyle(color: Colors.white38, fontSize: 12)),
          ],
        ),
        Container(
          padding: const EdgeInsets.all(10),
          decoration: BoxDecoration(
            color: const Color(0xFFFF6B35).withOpacity(0.15),
            borderRadius: BorderRadius.circular(14),
          ),
          child: const Icon(Icons.store, color: Color(0xFFFF6B35), size: 22),
        ),
      ],
    );
  }

  Widget _loadingCard() => Container(
    height: 100,
    decoration: BoxDecoration(
      color: const Color(0xFF1C1C2E),
      borderRadius: BorderRadius.circular(20),
    ),
    child: const Center(
      child: CircularProgressIndicator(color: Color(0xFFFF6B35), strokeWidth: 2),
    ),
  );

  Widget _errorCard(String msg) => Container(
    height: 80,
    decoration: BoxDecoration(
      color: const Color(0xFF1C1C2E),
      borderRadius: BorderRadius.circular(20),
    ),
    child: Center(child: Text(msg, style: TextStyle(color: Colors.white38))),
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// WALLET CARD
// ─────────────────────────────────────────────────────────────────────────────

class _WalletCard extends StatelessWidget {
  final Map<String, dynamic> wallet;
  const _WalletCard({required this.wallet});

  @override
  Widget build(BuildContext context) {
    final balance = wallet['balance'] ?? '0.00';
    final isBlocked = wallet['is_blocked'] as bool? ?? false;
    final threshold = wallet['block_threshold_eur'] ?? 15;

    return GestureDetector(
      onTap: () => context.goNamed('wallet'),
      child: Container(
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            colors: isBlocked
                ? [const Color(0xFF3D1515), const Color(0xFF2A0A0A)]
                : [const Color(0xFF1A1A2E), const Color(0xFF16213E)],
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: isBlocked
                ? const Color(0xFFFF6B6B).withOpacity(0.4)
                : Colors.white.withOpacity(0.05),
          ),
        ),
        child: Row(children: [
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                const Icon(Icons.account_balance_wallet_outlined,
                    color: Color(0xFFFF6B35), size: 16),
                const SizedBox(width: 6),
                Text('WALLET', style: TextStyle(
                    color: Colors.white38, fontSize: 11, letterSpacing: 1)),
                if (isBlocked) ...[
                  const SizedBox(width: 8),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                    decoration: BoxDecoration(
                      color: const Color(0xFFFF6B6B).withOpacity(0.2),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: const Text('BLOCCATO',
                      style: TextStyle(color: Color(0xFFFF6B6B), fontSize: 9,
                          fontWeight: FontWeight.w800)),
                  ),
                ],
              ]),
              const SizedBox(height: 8),
              Text('€$balance',
                style: TextStyle(
                  color: isBlocked ? const Color(0xFFFF6B6B) : Colors.white,
                  fontSize: 32,
                  fontWeight: FontWeight.w800,
                ),
              ),
              if (isBlocked)
                Text('Ricarica per sbloccare la visibilità radar',
                  style: TextStyle(color: const Color(0xFFFF6B6B).withOpacity(0.7), fontSize: 12)),
            ]),
          ),
          Column(children: [
            const Icon(Icons.chevron_right, color: Colors.white24),
            const SizedBox(height: 4),
            Text('soglia\n€$threshold',
              textAlign: TextAlign.center,
              style: TextStyle(color: Colors.white24, fontSize: 10)),
          ]),
        ]),
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// LEADS CARD
// ─────────────────────────────────────────────────────────────────────────────

class _LeadsCard extends StatelessWidget {
  final Map<String, dynamic> leads;
  const _LeadsCard({required this.leads});

  @override
  Widget build(BuildContext context) {
    final total = leads['total_leads_nearby'] as int? ?? 0;
    final radius = leads['radius_meters'] as int? ?? 500;
    final visible = leads['merchant_visible'] as bool? ?? true;

    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: const Color(0xFF1C1C2E),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: Colors.white.withOpacity(0.05)),
      ),
      child: Row(children: [
        // Numero lead
        Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            const Icon(Icons.radar, color: Color(0xFFFF6B35), size: 16),
            const SizedBox(width: 6),
            Text('LEAD ATTIVI', style: TextStyle(
                color: Colors.white38, fontSize: 11, letterSpacing: 1)),
          ]),
          const SizedBox(height: 8),
          Text('$total',
            style: const TextStyle(color: Colors.white, fontSize: 48,
                fontWeight: FontWeight.w800)),
          Text('nel raggio di ${radius}m',
            style: TextStyle(color: Colors.white38, fontSize: 12)),
        ]),
        const Spacer(),
        // Indicatore visibilità
        Column(children: [
          Container(
            width: 56,
            height: 56,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: visible
                  ? const Color(0xFF00FF88).withOpacity(0.15)
                  : const Color(0xFFFF6B6B).withOpacity(0.15),
            ),
            child: Icon(
              visible ? Icons.visibility : Icons.visibility_off,
              color: visible ? const Color(0xFF00FF88) : const Color(0xFFFF6B6B),
              size: 26,
            ),
          ),
          const SizedBox(height: 6),
          Text(visible ? 'Visibile' : 'Nascosto',
            style: TextStyle(
              color: visible ? const Color(0xFF00FF88) : const Color(0xFFFF6B6B),
              fontSize: 11,
              fontWeight: FontWeight.w600,
            )),
        ]),
      ]),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// QUICK ACTIONS
// ─────────────────────────────────────────────────────────────────────────────

class _QuickActions extends StatelessWidget {
  const _QuickActions();

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Azioni rapide',
          style: TextStyle(color: Colors.white38, fontSize: 12,
              fontWeight: FontWeight.w600, letterSpacing: 1)),
        const SizedBox(height: 12),
        Row(children: [
          Expanded(child: _ActionButton(
            icon: Icons.qr_code_scanner,
            label: 'Scansiona\nCoupon',
            color: const Color(0xFF6C63FF),
            onTap: () => context.goNamed('scanner'),
          )),
          const SizedBox(width: 12),
          Expanded(child: _ActionButton(
            icon: Icons.flash_on,
            label: 'Offerta\nLampo',
            color: const Color(0xFFFFD700),
            onTap: () => context.goNamed('flash_offer'),
          )),
          const SizedBox(width: 12),
          Expanded(child: _ActionButton(
            icon: Icons.add_card,
            label: 'Ricarica\nWallet',
            color: const Color(0xFF00FF88),
            onTap: () => context.goNamed('wallet'),
          )),
        ]),
      ],
    );
  }
}

class _ActionButton extends StatelessWidget {
  final IconData icon;
  final String label;
  final Color color;
  final VoidCallback onTap;

  const _ActionButton({
    required this.icon, required this.label,
    required this.color, required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 18),
        decoration: BoxDecoration(
          color: color.withOpacity(0.1),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: color.withOpacity(0.25)),
        ),
        child: Column(children: [
          Icon(icon, color: color, size: 26),
          const SizedBox(height: 8),
          Text(label,
            textAlign: TextAlign.center,
            style: TextStyle(color: color, fontSize: 11,
                fontWeight: FontWeight.w700, height: 1.3)),
        ]),
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// GRAFICO LEADS PER CATEGORIA
// ─────────────────────────────────────────────────────────────────────────────

class _LeadsChart extends StatelessWidget {
  final Map<String, dynamic> byInterest;
  const _LeadsChart({required this.byInterest});

  static const _categoryLabels = {
    'sport': '⚽ Sport',
    'music': '🎸 Musica',
    'food': '🍕 Food',
    'art': '🎨 Arte',
    'tech': '💻 Tech',
    'travel': '✈️ Travel',
    'cinema': '🎬 Cinema',
    'social': '🤝 Social',
    'other': '🏷️ Altro',
  };

  static const _categoryColors = {
    'sport': Color(0xFF00D4FF),
    'music': Color(0xFF6C63FF),
    'food': Color(0xFFFF6B35),
    'art': Color(0xFFFF6B6B),
    'tech': Color(0xFF00FF88),
    'travel': Color(0xFFFFD700),
    'cinema': Color(0xFFAA80FF),
    'social': Color(0xFFFF80AB),
    'other': Color(0xFF90A4AE),
  };

  @override
  Widget build(BuildContext context) {
    final entries = byInterest.entries.toList();
    if (entries.isEmpty) return const SizedBox.shrink();

    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: const Color(0xFF1C1C2E),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Distribuzione interessi',
            style: TextStyle(color: Colors.white70, fontSize: 14,
                fontWeight: FontWeight.w700)),
          const SizedBox(height: 16),
          SizedBox(
            height: 160,
            child: BarChart(BarChartData(
              barGroups: entries.asMap().entries.map((e) {
                final category = e.value.key;
                final count = (e.value.value as num).toDouble();
                return BarChartGroupData(
                  x: e.key,
                  barRods: [BarChartRodData(
                    toY: count,
                    color: _categoryColors[category] ?? const Color(0xFF6C63FF),
                    width: 18,
                    borderRadius: BorderRadius.circular(6),
                  )],
                );
              }).toList(),
              titlesData: FlTitlesData(
                bottomTitles: AxisTitles(
                  sideTitles: SideTitles(
                    showTitles: true,
                    getTitlesWidget: (val, meta) {
                      final cat = entries[val.toInt()].key;
                      final label = _categoryLabels[cat] ?? cat;
                      return Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Text(label.split(' ').first,
                          style: const TextStyle(color: Colors.white38, fontSize: 12)),
                      );
                    },
                  ),
                ),
                leftTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
                topTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
                rightTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
              ),
              gridData: FlGridData(show: false),
              borderData: FlBorderData(show: false),
            )),
          ),
        ],
      ),
    );
  }
}
