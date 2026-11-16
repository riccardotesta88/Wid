import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../core/api/api_client.dart';
import '../../../core/storage/secure_storage.dart';

final merchantProfileProvider = FutureProvider<Map<String, dynamic>>((ref) async {
  return ref.read(merchantApiProvider).getMerchantProfile();
});

class MerchantProfileScreen extends ConsumerStatefulWidget {
  const MerchantProfileScreen({super.key});

  @override
  ConsumerState<MerchantProfileScreen> createState() =>
      _MerchantProfileScreenState();
}

class _MerchantProfileScreenState extends ConsumerState<MerchantProfileScreen> {
  final _nameController = TextEditingController();
  final _descController = TextEditingController();
  final _addressController = TextEditingController();
  final _latController = TextEditingController();
  final _lngController = TextEditingController();

  bool _editMode = false;
  bool _isSaving = false;
  String _selectedCategory = 'bar';

  static const _categories = {
    'bar': '☕ Bar & Caffetteria',
    'restaurant': '🍽️ Ristorante',
    'club': '🎵 Club & Discoteca',
    'cinema': '🎬 Cinema',
    'shop': '🛍️ Negozio',
    'other': '🏪 Altro',
  };

  Future<void> _saveProfile() async {
    setState(() => _isSaving = true);
    try {
      await ref.read(merchantApiProvider).updateMerchantProfile({
        'business_name': _nameController.text,
        'description': _descController.text,
        'category': _selectedCategory,
        'address': _addressController.text,
        if (_latController.text.isNotEmpty) 'latitude': double.parse(_latController.text),
        if (_lngController.text.isNotEmpty) 'longitude': double.parse(_lngController.text),
      });
      ref.refresh(merchantProfileProvider);
      setState(() => _editMode = false);
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Errore: $e'), backgroundColor: Colors.red),
        );
      }
    } finally {
      if (mounted) setState(() => _isSaving = false);
    }
  }

  Future<void> _logout() async {
    try { await ref.read(merchantApiProvider).logout(); } catch (_) {}
    await SecureStorage.clearAll();
    if (mounted) context.goNamed('otp_request');
  }

  @override
  void dispose() {
    _nameController.dispose();
    _descController.dispose();
    _addressController.dispose();
    _latController.dispose();
    _lngController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final profileAsync = ref.watch(merchantProfileProvider);

    return Scaffold(
      backgroundColor: const Color(0xFF0A0A1A),
      body: SafeArea(
        child: profileAsync.when(
          loading: () => const Center(
              child: CircularProgressIndicator(color: Color(0xFFFF6B35))),
          error: (e, _) => Center(
            child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
              Text('Profilo non trovato', style: TextStyle(color: Colors.white)),
              const SizedBox(height: 12),
              ElevatedButton(
                onPressed: () => ref.refresh(merchantProfileProvider),
                child: const Text('Crea profilo merchant'),
              ),
            ]),
          ),
          data: (profile) {
            // Pre-popola campi
            if (_nameController.text.isEmpty) {
              _nameController.text = profile['business_name'] ?? '';
              _descController.text = profile['description'] ?? '';
              _addressController.text = profile['address'] ?? '';
              _selectedCategory = profile['category'] ?? 'bar';
              final loc = profile['location'] as Map?;
              if (loc != null) {
                _latController.text = '${loc['latitude'] ?? ''}';
                _lngController.text = '${loc['longitude'] ?? ''}';
              }
            }
            return _buildContent(profile);
          },
        ),
      ),
    );
  }

  Widget _buildContent(Map<String, dynamic> profile) {
    final isVisible = profile['is_visible_on_radar'] as bool? ?? true;
    final geofence = profile['geofence_radius_meters'] as int? ?? 500;

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        // Header
        Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
          const Text('PROFILO STORE',
            style: TextStyle(color: Colors.white, fontSize: 22,
                fontWeight: FontWeight.w800, letterSpacing: 2)),
          TextButton.icon(
            onPressed: () {
              if (_editMode) _saveProfile();
              else setState(() => _editMode = true);
            },
            icon: Icon(_editMode ? Icons.check : Icons.edit_outlined,
                size: 18, color: const Color(0xFFFF6B35)),
            label: Text(_editMode ? 'Salva' : 'Modifica',
              style: const TextStyle(color: Color(0xFFFF6B35))),
          ),
        ]).animate().fadeIn(),

        const SizedBox(height: 20),

        // Business card
        Container(
          padding: const EdgeInsets.all(20),
          decoration: BoxDecoration(
            color: const Color(0xFF1C1C2E),
            borderRadius: BorderRadius.circular(20),
          ),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            // Icona categoria
            Row(children: [
              Text(_categories[_selectedCategory]?.split(' ').first ?? '🏪',
                style: const TextStyle(fontSize: 36)),
              const SizedBox(width: 16),
              Expanded(child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(profile['business_name'] ?? '—',
                    style: const TextStyle(color: Colors.white, fontSize: 20,
                        fontWeight: FontWeight.w800)),
                  Text(_categories[profile['category']] ?? 'Categoria',
                    style: TextStyle(color: Colors.white38, fontSize: 13)),
                ],
              )),
            ]),

            const SizedBox(height: 16),

            // Status radar
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
              decoration: BoxDecoration(
                color: isVisible
                    ? const Color(0xFF00FF88).withOpacity(0.1)
                    : const Color(0xFFFF6B6B).withOpacity(0.1),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Row(children: [
                Icon(isVisible ? Icons.radar : Icons.radar_outlined,
                  color: isVisible ? const Color(0xFF00FF88) : const Color(0xFFFF6B6B),
                  size: 16),
                const SizedBox(width: 8),
                Text(
                  isVisible
                      ? 'Visibile sul radar — raggio ${geofence}m'
                      : 'Nascosto dal radar (saldo insufficiente)',
                  style: TextStyle(
                    color: isVisible ? const Color(0xFF00FF88) : const Color(0xFFFF6B6B),
                    fontSize: 12, fontWeight: FontWeight.w600,
                  ),
                ),
              ]),
            ),
          ]),
        ).animate().slideY(begin: 0.1, duration: 400.ms),

        const SizedBox(height: 20),

        // Edit form
        if (_editMode) ...[
          _styledField(_nameController, 'Nome attività', Icons.store),
          const SizedBox(height: 12),
          _styledField(_descController, 'Descrizione', Icons.description,
              maxLines: 3),
          const SizedBox(height: 12),
          _styledField(_addressController, 'Indirizzo', Icons.location_on),
          const SizedBox(height: 12),

          // Categoria dropdown
          DropdownButtonFormField<String>(
            value: _selectedCategory,
            dropdownColor: const Color(0xFF1C1C2E),
            style: const TextStyle(color: Colors.white),
            decoration: InputDecoration(
              labelText: 'Categoria',
              labelStyle: TextStyle(color: Colors.white38),
              prefixIcon: const Icon(Icons.category, color: Colors.white38, size: 20),
              filled: true,
              fillColor: const Color(0xFF1C1C2E),
              border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(16),
                  borderSide: BorderSide.none),
            ),
            items: _categories.entries.map((e) => DropdownMenuItem(
              value: e.key,
              child: Text(e.value, style: const TextStyle(color: Colors.white)),
            )).toList(),
            onChanged: (v) => setState(() => _selectedCategory = v!),
          ),
          const SizedBox(height: 12),

          // Coordinate
          Row(children: [
            Expanded(child: _styledField(_latController, 'Latitudine', Icons.my_location)),
            const SizedBox(width: 10),
            Expanded(child: _styledField(_lngController, 'Longitudine', Icons.my_location)),
          ]),
        ] else ...[
          // Vista
          _InfoTile(icon: Icons.location_on, label: 'Indirizzo',
            value: profile['address'] ?? '—'),
          const SizedBox(height: 8),
          _InfoTile(icon: Icons.category, label: 'Categoria',
            value: _categories[profile['category']] ?? '—'),
          if ((profile['description'] as String?)?.isNotEmpty == true) ...[
            const SizedBox(height: 8),
            _InfoTile(icon: Icons.description, label: 'Descrizione',
              value: profile['description']),
          ],
        ],

        const SizedBox(height: 32),

        // Logout
        _SettingsTile(
          icon: Icons.logout,
          label: 'Esci dall\'account',
          color: Colors.white54,
          onTap: _logout,
        ),

        const SizedBox(height: 24),
        Center(child: Text('AntiTinder Merchant v1.0',
          style: TextStyle(color: Colors.white24, fontSize: 11))),
      ],
    );
  }

  Widget _styledField(TextEditingController c, String label, IconData icon,
      {int maxLines = 1}) {
    return TextField(
      controller: c,
      maxLines: maxLines,
      style: const TextStyle(color: Colors.white),
      decoration: InputDecoration(
        labelText: label,
        labelStyle: TextStyle(color: Colors.white38),
        prefixIcon: Icon(icon, color: Colors.white38, size: 20),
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

class _InfoTile extends StatelessWidget {
  final IconData icon;
  final String label;
  final String value;
  const _InfoTile({required this.icon, required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      decoration: BoxDecoration(
        color: const Color(0xFF1C1C2E),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Row(children: [
        Icon(icon, color: Colors.white38, size: 18),
        const SizedBox(width: 14),
        Expanded(child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(label, style: TextStyle(color: Colors.white38, fontSize: 11)),
            const SizedBox(height: 2),
            Text(value, style: const TextStyle(color: Colors.white70, fontSize: 14)),
          ],
        )),
      ]),
    );
  }
}

class _SettingsTile extends StatelessWidget {
  final IconData icon;
  final String label;
  final Color color;
  final VoidCallback onTap;
  const _SettingsTile({
    required this.icon, required this.label,
    required this.color, required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
        decoration: BoxDecoration(
          color: const Color(0xFF1C1C2E),
          borderRadius: BorderRadius.circular(16),
        ),
        child: Row(children: [
          Icon(icon, color: color, size: 20),
          const SizedBox(width: 16),
          Text(label, style: TextStyle(color: color, fontSize: 15)),
          const Spacer(),
          Icon(Icons.chevron_right, color: color.withOpacity(0.4), size: 20),
        ]),
      ),
    );
  }
}
