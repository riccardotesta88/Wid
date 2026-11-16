import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';

final walletProvider = FutureProvider<Map<String, dynamic>>((ref) async {
  return ref.read(merchantApiProvider).getWallet();
});

class WalletScreen extends ConsumerStatefulWidget {
  const WalletScreen({super.key});

  @override
  ConsumerState<WalletScreen> createState() => _WalletScreenState();
}

class _WalletScreenState extends ConsumerState<WalletScreen> {
  final _depositController = TextEditingController();
  bool _isDepositing = false;

  @override
  void dispose() {
    _depositController.dispose();
    super.dispose();
  }

  Future<void> _createDeposit() async {
    final amount = double.tryParse(_depositController.text.replaceAll(',', '.'));
    if (amount == null || amount < 100) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Deposito minimo: €100')),
      );
      return;
    }

    setState(() => _isDepositing = true);
    try {
      final result = await ref.read(merchantApiProvider).createDepositIntent(amount);
      // In produzione: apri Stripe payment sheet con result['client_secret']
      // flutter_stripe: await Stripe.instance.initPaymentSheet(...)
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Payment Intent creato: ${result['payment_intent_id']?.substring(0, 16)}...'),
            backgroundColor: const Color(0xFF00FF88),
          ),
        );
        ref.refresh(walletProvider);
        _depositController.clear();
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Errore: $e'), backgroundColor: Colors.red),
        );
      }
    } finally {
      if (mounted) setState(() => _isDepositing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final walletAsync = ref.watch(walletProvider);

    return Scaffold(
      backgroundColor: const Color(0xFF0A0A1A),
      body: SafeArea(
        child: RefreshIndicator(
          color: const Color(0xFFFF6B35),
          onRefresh: () async => ref.refresh(walletProvider),
          child: walletAsync.when(
            loading: () =>
                const Center(child: CircularProgressIndicator(color: Color(0xFFFF6B35))),
            error: (e, _) => Center(
              child: Text('Errore: $e', style: const TextStyle(color: Colors.white38)),
            ),
            data: (wallet) => _buildContent(wallet),
          ),
        ),
      ),
    );
  }

  Widget _buildContent(Map<String, dynamic> wallet) {
    final balance = wallet['balance'] ?? '0.00';
    final isBlocked = wallet['is_blocked'] as bool? ?? false;
    final totalDeposited = wallet['total_deposited'] ?? '0.00';
    final totalCommissions = wallet['total_commissions_paid'] ?? '0.00';
    final transactions = wallet['recent_transactions'] as List? ?? [];

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        // Header
        const Text('WALLET',
          style: TextStyle(color: Colors.white, fontSize: 24,
              fontWeight: FontWeight.w800, letterSpacing: 3)),
        const SizedBox(height: 20),

        // Balance card
        Container(
          padding: const EdgeInsets.all(24),
          decoration: BoxDecoration(
            gradient: LinearGradient(
              colors: isBlocked
                  ? [const Color(0xFF3D1515), const Color(0xFF2A0A0A)]
                  : [const Color(0xFF1C2A1C), const Color(0xFF0A1A0A)],
            ),
            borderRadius: BorderRadius.circular(24),
            border: Border.all(
              color: isBlocked
                  ? const Color(0xFFFF6B6B).withOpacity(0.4)
                  : const Color(0xFF00FF88).withOpacity(0.2),
            ),
          ),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              const Icon(Icons.account_balance_wallet,
                  color: Color(0xFF00FF88), size: 18),
              const SizedBox(width: 8),
              Text('SALDO DISPONIBILE',
                style: TextStyle(color: Colors.white38, fontSize: 11,
                    letterSpacing: 1)),
            ]),
            const SizedBox(height: 12),
            Text('€$balance',
              style: TextStyle(
                color: isBlocked ? const Color(0xFFFF6B6B) : Colors.white,
                fontSize: 44, fontWeight: FontWeight.w900,
              )),
            if (isBlocked) ...[
              const SizedBox(height: 8),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                decoration: BoxDecoration(
                  color: const Color(0xFFFF6B6B).withOpacity(0.2),
                  borderRadius: BorderRadius.circular(10),
                ),
                child: const Text(
                  '⚠️ Saldo sotto €15 — Visibilità radar bloccata',
                  style: TextStyle(color: Color(0xFFFF6B6B), fontSize: 12,
                      fontWeight: FontWeight.w600),
                ),
              ),
            ],
            const SizedBox(height: 16),
            Row(children: [
              _MiniStat('Totale ricaricato', '€$totalDeposited'),
              const SizedBox(width: 16),
              _MiniStat('Commissioni pagate', '€$totalCommissions'),
            ]),
          ]),
        ).animate().slideY(begin: 0.15, duration: 400.ms),

        const SizedBox(height: 24),

        // Deposit section
        Text('Ricarica wallet',
          style: TextStyle(color: Colors.white70, fontSize: 16,
              fontWeight: FontWeight.w700)),
        const SizedBox(height: 12),
        Row(children: [
          // Importi rapidi
          ...[100, 200, 500].map((v) => Padding(
            padding: const EdgeInsets.only(right: 8),
            child: OutlinedButton(
              onPressed: () {
                _depositController.text = v.toString();
                setState(() {});
              },
              style: OutlinedButton.styleFrom(
                foregroundColor: const Color(0xFFFF6B35),
                side: const BorderSide(color: Color(0xFFFF6B35), width: 1.5),
                shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(12)),
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              ),
              child: Text('€$v',
                style: const TextStyle(fontWeight: FontWeight.w700)),
            ),
          )),
        ]),
        const SizedBox(height: 12),

        Row(children: [
          Expanded(
            child: TextField(
              controller: _depositController,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              style: const TextStyle(color: Colors.white, fontSize: 18),
              onChanged: (_) => setState(() {}),
              decoration: InputDecoration(
                prefixText: '€ ',
                prefixStyle: TextStyle(color: Colors.white38, fontSize: 18),
                hintText: 'importo (min. 100)',
                hintStyle: TextStyle(color: Colors.white24),
                filled: true,
                fillColor: const Color(0xFF1C1C2E),
                border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(16),
                    borderSide: BorderSide.none),
                focusedBorder: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(16),
                    borderSide: const BorderSide(color: Color(0xFFFF6B35))),
              ),
            ),
          ),
          const SizedBox(width: 12),
          ElevatedButton(
            onPressed: _isDepositing ? null : _createDeposit,
            style: ElevatedButton.styleFrom(
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 18),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
            ),
            child: _isDepositing
                ? const SizedBox(width: 20, height: 20,
                    child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                : const Text('Ricarica', style: TextStyle(fontWeight: FontWeight.w700)),
          ),
        ]),

        const SizedBox(height: 28),

        // Transazioni recenti
        Text('Transazioni recenti',
          style: TextStyle(color: Colors.white38, fontSize: 12,
              fontWeight: FontWeight.w600, letterSpacing: 1)),
        const SizedBox(height: 12),

        if (transactions.isEmpty)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 24),
            child: Center(child: Text('Nessuna transazione',
              style: TextStyle(color: Colors.white24))),
          )
        else
          ...transactions.asMap().entries.map((e) {
            final tx = e.value as Map<String, dynamic>;
            return _TransactionTile(tx: tx)
                .animate()
                .slideX(begin: 0.1, delay: (e.key * 60).ms);
          }),
      ],
    );
  }
}

class _MiniStat extends StatelessWidget {
  final String label;
  final String value;
  const _MiniStat(this.label, this.value);

  @override
  Widget build(BuildContext context) {
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(label, style: TextStyle(color: Colors.white38, fontSize: 10)),
      Text(value, style: const TextStyle(color: Colors.white70,
          fontSize: 14, fontWeight: FontWeight.w700)),
    ]);
  }
}

class _TransactionTile extends StatelessWidget {
  final Map<String, dynamic> tx;
  const _TransactionTile({required this.tx});

  static const _icons = {
    'deposit': Icons.add_circle_outline,
    'commission': Icons.remove_circle_outline,
    'refund': Icons.replay,
  };

  static const _colors = {
    'deposit': Color(0xFF00FF88),
    'commission': Color(0xFFFF6B35),
    'refund': Color(0xFF6C63FF),
  };

  @override
  Widget build(BuildContext context) {
    final type = tx['type'] as String? ?? 'deposit';
    final amount = tx['amount'] as String? ?? '0';
    final balanceAfter = tx['balance_after'] as String? ?? '—';
    final createdAt = (tx['created_at'] as String?)?.substring(0, 16) ?? '—';
    final color = _colors[type] ?? Colors.white38;
    final icon = _icons[type] ?? Icons.circle;
    final isDebit = type == 'commission';

    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      decoration: BoxDecoration(
        color: const Color(0xFF1C1C2E),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Row(children: [
        Container(
          width: 36, height: 36,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: color.withOpacity(0.15),
          ),
          child: Icon(icon, color: color, size: 18),
        ),
        const SizedBox(width: 14),
        Expanded(child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              type == 'deposit' ? 'Deposito'
                : type == 'commission' ? 'Commissione'
                : 'Rimborso',
              style: const TextStyle(color: Colors.white, fontSize: 14,
                  fontWeight: FontWeight.w600),
            ),
            Text(createdAt, style: TextStyle(color: Colors.white38, fontSize: 11)),
          ],
        )),
        Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
          Text(
            '${isDebit ? '-' : '+'}€${amount.replaceAll('-', '')}',
            style: TextStyle(color: color, fontSize: 15,
                fontWeight: FontWeight.w800),
          ),
          Text('→ €$balanceAfter',
            style: TextStyle(color: Colors.white24, fontSize: 10)),
        ]),
      ]),
    );
  }
}
