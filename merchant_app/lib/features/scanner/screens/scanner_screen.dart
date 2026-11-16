import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import '../../../core/api/api_client.dart';

class ScannerScreen extends ConsumerStatefulWidget {
  const ScannerScreen({super.key});

  @override
  ConsumerState<ScannerScreen> createState() => _ScannerScreenState();
}

class _ScannerScreenState extends ConsumerState<ScannerScreen> {
  final MobileScannerController _controller = MobileScannerController();
  final _receiptController = TextEditingController();

  bool _scanning = true;
  String? _scannedCouponId;
  bool _isValidating = false;
  Map<String, dynamic>? _validationResult;

  @override
  void dispose() {
    _controller.dispose();
    _receiptController.dispose();
    super.dispose();
  }

  void _onDetect(BarcodeCapture capture) {
    if (!_scanning) return;
    final barcode = capture.barcodes.firstOrNull;
    if (barcode?.rawValue == null) return;

    final raw = barcode!.rawValue!;
    // Formato atteso: antitinder://coupon/{coupon_id}
    if (raw.startsWith('antitinder://coupon/')) {
      final couponId = raw.replaceFirst('antitinder://coupon/', '');
      setState(() {
        _scanning = false;
        _scannedCouponId = couponId;
      });
      _controller.stop();
    }
  }

  Future<void> _validateCoupon() async {
    final receipt = double.tryParse(_receiptController.text.replaceAll(',', '.'));
    if (receipt == null || receipt <= 0) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Inserisci un valore scontrino valido')),
      );
      return;
    }

    setState(() => _isValidating = true);
    try {
      final result = await ref.read(merchantApiProvider).validateCoupon(
        couponId: _scannedCouponId!,
        receiptValue: receipt,
      );
      setState(() => _validationResult = result);
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Errore validazione: $e'),
              backgroundColor: Colors.red),
        );
      }
    } finally {
      if (mounted) setState(() => _isValidating = false);
    }
  }

  void _reset() {
    setState(() {
      _scanning = true;
      _scannedCouponId = null;
      _validationResult = null;
      _receiptController.clear();
    });
    _controller.start();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF0A0A1A),
      body: SafeArea(
        child: Column(
          children: [
            _buildHeader(),
            Expanded(
              child: _validationResult != null
                  ? _buildSuccessView()
                  : _scannedCouponId != null
                      ? _buildReceiptInput()
                      : _buildScanner(),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildHeader() {
    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 16, 20, 8),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          const Text('SCANNER QR',
            style: TextStyle(color: Colors.white, fontSize: 22,
                fontWeight: FontWeight.w800, letterSpacing: 3)),
          if (_scannedCouponId != null || _validationResult != null)
            TextButton.icon(
              onPressed: _reset,
              icon: const Icon(Icons.refresh, size: 16, color: Color(0xFFFF6B35)),
              label: const Text('Nuovo scan',
                style: TextStyle(color: Color(0xFFFF6B35))),
            ),
        ],
      ),
    );
  }

  Widget _buildScanner() {
    return Column(
      children: [
        const SizedBox(height: 12),
        Text('Inquadra il QR del coupon utente',
          style: TextStyle(color: Colors.white38, fontSize: 14)),
        const SizedBox(height: 16),
        // Viewfinder scanner
        Expanded(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 32),
            child: ClipRRect(
              borderRadius: BorderRadius.circular(24),
              child: Stack(
                fit: StackFit.expand,
                children: [
                  MobileScanner(
                    controller: _controller,
                    onDetect: _onDetect,
                  ),
                  // Overlay cornice
                  CustomPaint(painter: _ScannerFramePainter()),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: 24),
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            IconButton(
              icon: ValueListenableBuilder(
                valueListenable: _controller,
                builder: (_, state, __) => Icon(
                  state.torchState == TorchState.on
                      ? Icons.flash_on
                      : Icons.flash_off,
                  color: Colors.white54,
                ),
              ),
              onPressed: () => _controller.toggleTorch(),
            ),
            const SizedBox(width: 16),
            Text('Torcia', style: TextStyle(color: Colors.white38, fontSize: 12)),
          ],
        ),
        const SizedBox(height: 24),
      ],
    );
  }

  Widget _buildReceiptInput() {
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              color: const Color(0xFF1C1C2E),
              borderRadius: BorderRadius.circular(20),
              border: Border.all(
                  color: const Color(0xFF00FF88).withOpacity(0.3)),
            ),
            child: Row(children: [
              const Icon(Icons.check_circle, color: Color(0xFF00FF88), size: 28),
              const SizedBox(width: 16),
              Expanded(child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('QR valido!',
                    style: TextStyle(color: Color(0xFF00FF88),
                        fontSize: 16, fontWeight: FontWeight.w800)),
                  Text('Coupon: ${_scannedCouponId!.substring(0, 8)}...',
                    style: TextStyle(color: Colors.white38, fontSize: 12)),
                ],
              )),
            ]),
          ).animate().scale(duration: 400.ms, curve: Curves.elasticOut),

          const SizedBox(height: 32),

          const Text('Valore scontrino (€)',
            style: TextStyle(color: Colors.white70, fontSize: 16,
                fontWeight: FontWeight.w700)),
          const SizedBox(height: 12),

          TextField(
            controller: _receiptController,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            style: const TextStyle(color: Colors.white, fontSize: 28,
                fontWeight: FontWeight.w800),
            decoration: InputDecoration(
              prefixText: '€ ',
              prefixStyle: TextStyle(color: Colors.white38, fontSize: 28),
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

          const SizedBox(height: 12),

          // Preview commissione
          if (_receiptController.text.isNotEmpty)
            Builder(builder: (_) {
              final val = double.tryParse(_receiptController.text.replaceAll(',', '.'));
              if (val == null) return const SizedBox.shrink();
              final commission = val * 0.15;
              return Container(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                decoration: BoxDecoration(
                  color: const Color(0xFFFF6B35).withOpacity(0.1),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text('Commissione piattaforma (15%)',
                      style: TextStyle(color: Colors.white54, fontSize: 13)),
                    Text('- €${commission.toStringAsFixed(2)}',
                      style: const TextStyle(color: Color(0xFFFF6B35),
                          fontWeight: FontWeight.w700)),
                  ],
                ),
              );
            }),

          const Spacer(),

          SizedBox(
            width: double.infinity,
            child: ElevatedButton(
              onPressed: _isValidating ? null : _validateCoupon,
              style: ElevatedButton.styleFrom(
                padding: const EdgeInsets.symmetric(vertical: 18),
                shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(20)),
              ),
              child: _isValidating
                  ? const SizedBox(width: 22, height: 22,
                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                  : const Text('Valida coupon →',
                      style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSuccessView() {
    final r = _validationResult!;
    final commission = r['commission_charged'] ?? '0.00';
    final newBalance = r['new_wallet_balance'] ?? '—';
    final walletWarning = r['wallet_warning'] as bool? ?? false;

    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          const Icon(Icons.check_circle, color: Color(0xFF00FF88), size: 80)
              .animate().scale(curve: Curves.elasticOut),
          const SizedBox(height: 24),
          const Text('Coupon validato!',
            style: TextStyle(color: Colors.white, fontSize: 28,
                fontWeight: FontWeight.w800)),
          const SizedBox(height: 8),
          Text('Lo sconto è stato applicato all\'utente.',
            style: TextStyle(color: Colors.white54, fontSize: 14)),
          const SizedBox(height: 32),
          _ResultRow(label: 'Scontrino', value: '€${r['receipt_value']}'),
          _ResultRow(
            label: 'Commissione (15%)',
            value: '- €$commission',
            valueColor: const Color(0xFFFF6B35),
          ),
          _ResultRow(label: 'Nuovo saldo wallet', value: '€$newBalance'),
          if (walletWarning) ...[
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: const Color(0xFFFF6B6B).withOpacity(0.15),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(
                    color: const Color(0xFFFF6B6B).withOpacity(0.4)),
              ),
              child: Row(children: [
                const Icon(Icons.warning_amber, color: Color(0xFFFF6B6B), size: 20),
                const SizedBox(width: 10),
                const Expanded(child: Text(
                  'Attenzione: saldo sotto la soglia di €15. '
                  'Ricarica per mantenere la visibilità radar.',
                  style: TextStyle(color: Color(0xFFFF6B6B), fontSize: 12),
                )),
              ]),
            ),
          ],
          const Spacer(),
          SizedBox(
            width: double.infinity,
            child: ElevatedButton(
              onPressed: _reset,
              child: const Text('Scansiona un altro coupon',
                style: TextStyle(fontWeight: FontWeight.w700)),
            ),
          ),
        ],
      ),
    ).animate().fadeIn(duration: 400.ms);
  }
}

class _ResultRow extends StatelessWidget {
  final String label;
  final String value;
  final Color? valueColor;

  const _ResultRow({required this.label, required this.value, this.valueColor});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: TextStyle(color: Colors.white54, fontSize: 14)),
          Text(value, style: TextStyle(
            color: valueColor ?? Colors.white,
            fontSize: 16, fontWeight: FontWeight.w700,
          )),
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// PAINTER: Cornice scanner QR
// ─────────────────────────────────────────────────────────────────────────────

class _ScannerFramePainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = const Color(0xFFFF6B35)
      ..strokeWidth = 3
      ..style = PaintingStyle.stroke;

    const cornerSize = 28.0;
    const margin = 48.0;
    final left = margin;
    final top = margin;
    final right = size.width - margin;
    final bottom = size.height - margin;

    // Angolo top-left
    canvas.drawPath(Path()
      ..moveTo(left, top + cornerSize)
      ..lineTo(left, top)
      ..lineTo(left + cornerSize, top), paint);

    // Angolo top-right
    canvas.drawPath(Path()
      ..moveTo(right - cornerSize, top)
      ..lineTo(right, top)
      ..lineTo(right, top + cornerSize), paint);

    // Angolo bottom-left
    canvas.drawPath(Path()
      ..moveTo(left, bottom - cornerSize)
      ..lineTo(left, bottom)
      ..lineTo(left + cornerSize, bottom), paint);

    // Angolo bottom-right
    canvas.drawPath(Path()
      ..moveTo(right - cornerSize, bottom)
      ..lineTo(right, bottom)
      ..lineTo(right, bottom - cornerSize), paint);
  }

  @override
  bool shouldRepaint(_) => false;
}
