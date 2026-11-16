import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';

class FlashOfferScreen extends ConsumerStatefulWidget {
  const FlashOfferScreen({super.key});

  @override
  ConsumerState<FlashOfferScreen> createState() => _FlashOfferScreenState();
}

class _FlashOfferScreenState extends ConsumerState<FlashOfferScreen> {
  final _titleController = TextEditingController();
  final _descController = TextEditingController();

  int _discountPct = 20;
  int _durationMinutes = 45;
  int _maxRedemptions = 20;
  bool _isCreating = false;
  Map<String, dynamic>? _activeOffer;

  @override
  void dispose() {
    _titleController.dispose();
    _descController.dispose();
    super.dispose();
  }

  Future<void> _createOffer() async {
    if (_titleController.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Inserisci un titolo per l\'offerta')),
      );
      return;
    }

    setState(() => _isCreating = true);
    try {
      final result = await ref.read(merchantApiProvider).createFlashOffer(
        title: _titleController.text.trim(),
        description: _descController.text.trim(),
        discountPct: _discountPct,
        durationMinutes: _durationMinutes,
        maxRedemptions: _maxRedemptions,
      );
      setState(() => _activeOffer = result);
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Errore: $e'), backgroundColor: Colors.red),
        );
      }
    } finally {
      if (mounted) setState(() => _isCreating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF0A0A1A),
      body: SafeArea(
        child: _activeOffer != null
            ? _buildActiveOfferView()
            : _buildCreateForm(),
      ),
    );
  }

  Widget _buildCreateForm() {
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        // Header
        Row(children: [
          Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: const Color(0xFFFFD700).withOpacity(0.15),
              borderRadius: BorderRadius.circular(14),
            ),
            child: const Icon(Icons.flash_on, color: Color(0xFFFFD700), size: 24),
          ),
          const SizedBox(width: 14),
          Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Text('OFFERTA LAMPO',
              style: TextStyle(color: Colors.white, fontSize: 22,
                  fontWeight: FontWeight.w800, letterSpacing: 2)),
            Text('Notifica i lead nel tuo raggio',
              style: TextStyle(color: Colors.white38, fontSize: 12)),
          ]),
        ]).animate().fadeIn(),

        const SizedBox(height: 28),

        _styledField(_titleController, 'Titolo offerta', 'es. Aperitivo -50% ora!'),
        const SizedBox(height: 14),
        _styledField(_descController, 'Descrizione (opzionale)',
            'es. Solo per stasera: spritz e tagliere omaggio', maxLines: 3),

        const SizedBox(height: 24),

        // Sconto
        _SliderSection(
          label: 'Sconto',
          value: _discountPct.toDouble(),
          min: 5, max: 70, divisions: 13,
          display: '$_discountPct%',
          color: const Color(0xFFFFD700),
          onChanged: (v) => setState(() => _discountPct = v.round()),
        ),

        const SizedBox(height: 20),

        // Durata
        _SliderSection(
          label: 'Durata offerta',
          value: _durationMinutes.toDouble(),
          min: 15, max: 120, divisions: 7,
          display: '${_durationMinutes}min',
          color: const Color(0xFFFF6B35),
          onChanged: (v) => setState(() => _durationMinutes = v.round()),
        ),

        const SizedBox(height: 20),

        // Max riscatti
        _SliderSection(
          label: 'Max riscatti',
          value: _maxRedemptions.toDouble(),
          min: 5, max: 100, divisions: 19,
          display: '$_maxRedemptions persone',
          color: const Color(0xFF00FF88),
          onChanged: (v) => setState(() => _maxRedemptions = v.round()),
        ),

        const SizedBox(height: 28),

        // Preview card
        _OfferPreviewCard(
          title: _titleController.text.isEmpty ? 'Anteprima offerta' : _titleController.text,
          discount: _discountPct,
          duration: _durationMinutes,
        ).animate().fadeIn(),

        const SizedBox(height: 24),

        SizedBox(
          width: double.infinity,
          child: ElevatedButton(
            onPressed: _isCreating ? null : _createOffer,
            style: ElevatedButton.styleFrom(
              padding: const EdgeInsets.symmetric(vertical: 18),
              shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(20)),
              backgroundColor: const Color(0xFFFFD700),
              foregroundColor: Colors.black,
            ),
            child: _isCreating
                ? const SizedBox(width: 22, height: 22,
                    child: CircularProgressIndicator(strokeWidth: 2, color: Colors.black))
                : const Text('⚡ Pubblica offerta',
                    style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
          ),
        ),
      ],
    );
  }

  Widget _buildActiveOfferView() {
    final offer = _activeOffer!;
    final expiresAt = offer['expires_at'] as String?;

    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          const Text('⚡', style: TextStyle(fontSize: 72))
              .animate().scale(curve: Curves.elasticOut),
          const SizedBox(height: 20),
          const Text('Offerta pubblicata!',
            style: TextStyle(color: Colors.white, fontSize: 28,
                fontWeight: FontWeight.w800)),
          const SizedBox(height: 8),
          Text('Notifiche inviate ai lead nel tuo raggio.',
            style: TextStyle(color: Colors.white54, fontSize: 14)),
          const SizedBox(height: 32),

          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              color: const Color(0xFF1C1C2E),
              borderRadius: BorderRadius.circular(20),
              border: Border.all(
                  color: const Color(0xFFFFD700).withOpacity(0.3)),
            ),
            child: Column(children: [
              _ResultRow('Titolo', offer['title'] ?? '—'),
              const Divider(color: Colors.white10, height: 20),
              _ResultRow('Scade alle',
                expiresAt?.substring(11, 16) ?? '—'),
              const Divider(color: Colors.white10, height: 20),
              _ResultRow('ID offerta',
                '${(offer['offer_id'] as String?)?.substring(0, 8) ?? '—'}...'),
            ]),
          ),

          const Spacer(),

          SizedBox(
            width: double.infinity,
            child: ElevatedButton(
              onPressed: () => setState(() {
                _activeOffer = null;
                _titleController.clear();
                _descController.clear();
              }),
              child: const Text('Crea nuova offerta',
                style: TextStyle(fontWeight: FontWeight.w700)),
            ),
          ),
        ],
      ).animate().fadeIn(duration: 400.ms),
    );
  }

  Widget _styledField(TextEditingController c, String label, String hint,
      {int maxLines = 1}) {
    return TextField(
      controller: c,
      maxLines: maxLines,
      style: const TextStyle(color: Colors.white),
      onChanged: (_) => setState(() {}),
      decoration: InputDecoration(
        labelText: label,
        labelStyle: TextStyle(color: Colors.white38),
        hintText: hint,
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
    );
  }
}

class _SliderSection extends StatelessWidget {
  final String label;
  final double value;
  final double min, max;
  final int divisions;
  final String display;
  final Color color;
  final ValueChanged<double> onChanged;

  const _SliderSection({
    required this.label, required this.value, required this.min,
    required this.max, required this.divisions, required this.display,
    required this.color, required this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
          Text(label, style: TextStyle(color: Colors.white70, fontSize: 14,
              fontWeight: FontWeight.w600)),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
            decoration: BoxDecoration(
              color: color.withOpacity(0.15),
              borderRadius: BorderRadius.circular(10),
            ),
            child: Text(display,
              style: TextStyle(color: color, fontWeight: FontWeight.w800, fontSize: 13)),
          ),
        ]),
        SliderTheme(
          data: SliderThemeData(
            activeTrackColor: color,
            inactiveTrackColor: color.withOpacity(0.15),
            thumbColor: color,
            overlayColor: color.withOpacity(0.1),
            trackHeight: 4,
          ),
          child: Slider(
            value: value, min: min, max: max, divisions: divisions,
            onChanged: onChanged,
          ),
        ),
      ],
    );
  }
}

class _OfferPreviewCard extends StatelessWidget {
  final String title;
  final int discount;
  final int duration;

  const _OfferPreviewCard({
    required this.title, required this.discount, required this.duration,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        gradient: LinearGradient(
          colors: [
            const Color(0xFFFFD700).withOpacity(0.15),
            const Color(0xFFFF6B35).withOpacity(0.10),
          ],
        ),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: const Color(0xFFFFD700).withOpacity(0.3)),
      ),
      child: Row(children: [
        Text('$discount%',
          style: const TextStyle(color: Color(0xFFFFD700), fontSize: 36,
              fontWeight: FontWeight.w900)),
        const SizedBox(width: 16),
        Expanded(child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(title,
              style: const TextStyle(color: Colors.white, fontSize: 15,
                  fontWeight: FontWeight.w700)),
            const SizedBox(height: 4),
            Text('Disponibile per ${duration}min',
              style: TextStyle(color: Colors.white38, fontSize: 12)),
          ],
        )),
        const Icon(Icons.flash_on, color: Color(0xFFFFD700), size: 22),
      ]),
    );
  }
}

class _ResultRow extends StatelessWidget {
  final String label;
  final String value;
  const _ResultRow(this.label, this.value);

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(label, style: TextStyle(color: Colors.white54, fontSize: 13)),
        Text(value, style: const TextStyle(color: Colors.white,
            fontSize: 14, fontWeight: FontWeight.w700)),
      ],
    );
  }
}
