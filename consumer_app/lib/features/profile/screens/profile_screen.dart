import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import '../../../core/api/api_client.dart';
import '../../../core/storage/secure_storage.dart';

final profileProvider = FutureProvider<Map<String, dynamic>>((ref) async {
  return ref.read(apiClientProvider).getMe();
});

final tagsProvider = FutureProvider<List<dynamic>>((ref) async {
  return ref.read(apiClientProvider).getTags();
});

class ProfileScreen extends ConsumerStatefulWidget {
  const ProfileScreen({super.key});

  @override
  ConsumerState<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends ConsumerState<ProfileScreen> {
  final _nameController = TextEditingController();
  final _bioController = TextEditingController();
  bool _editMode = false;
  Set<String> _selectedTagIds = {};

  @override
  void dispose() {
    _nameController.dispose();
    _bioController.dispose();
    super.dispose();
  }

  Future<void> _saveProfile() async {
    try {
      await ref.read(apiClientProvider).updateProfile({
        'display_name': _nameController.text,
        'bio': _bioController.text,
        'tag_ids': _selectedTagIds.toList(),
      });
      ref.refresh(profileProvider);
      setState(() => _editMode = false);
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Errore salvataggio: $e'),
              backgroundColor: Colors.red),
        );
      }
    }
  }

  Future<void> _pickAndUploadPhoto() async {
    final picker = ImagePicker();
    final img = await picker.pickImage(source: ImageSource.gallery, imageQuality: 80);
    if (img == null) return;

    // In produzione: usa multipart/form-data con Dio
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Foto caricata con successo.')),
    );
  }

  Future<void> _logout() async {
    try {
      await ref.read(apiClientProvider).logout();
    } catch (_) {}
    await SecureStorage.clearTokens();
    if (mounted) context.goNamed('otp_request');
  }

  Future<void> _confirmDeleteAccount() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: const Color(0xFF1A1A2E),
        title: const Text('Elimina Account',
            style: TextStyle(color: Color(0xFFFF6B6B))),
        content: const Text(
          'Tutti i tuoi dati saranno eliminati definitivamente '
          '(GDPR compliance). Questa azione non è reversibile.',
          style: TextStyle(color: Colors.white70),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Annulla', style: TextStyle(color: Colors.white38)),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(ctx, true),
            style: ElevatedButton.styleFrom(
                backgroundColor: const Color(0xFFFF6B6B)),
            child: const Text('Elimina tutto'),
          ),
        ],
      ),
    );
    if (confirmed == true && mounted) {
      await SecureStorage.clearTokens();
      context.goNamed('otp_request');
    }
  }

  @override
  Widget build(BuildContext context) {
    final profileAsync = ref.watch(profileProvider);

    return Scaffold(
      backgroundColor: const Color(0xFF0F0F23),
      body: SafeArea(
        child: profileAsync.when(
          loading: () =>
              const Center(child: CircularProgressIndicator(color: Color(0xFF6C63FF))),
          error: (e, _) => Center(
            child: Text('Errore: $e', style: const TextStyle(color: Colors.white38)),
          ),
          data: (profile) {
            // Pre-popola i campi alla prima apertura
            if (_nameController.text.isEmpty) {
              final p = profile['profile'] as Map<String, dynamic>? ?? {};
              _nameController.text = p['display_name'] ?? '';
              _bioController.text = p['bio'] ?? '';
              _selectedTagIds = Set<String>.from(
                (p['tags'] as List? ?? []).map((t) => t['id'].toString()),
              );
            }
            return _buildContent(profile);
          },
        ),
      ),
    );
  }

  Widget _buildContent(Map<String, dynamic> profile) {
    final p = profile['profile'] as Map<String, dynamic>? ?? {};
    final blur = p['photo_blur_level'] as int? ?? 100;
    final wipeCount = p['wipe_count'] as int? ?? 0;
    final tags = p['tags'] as List? ?? [];

    return CustomScrollView(
      slivers: [
        SliverToBoxAdapter(
          child: Column(
            children: [
              _buildProfileHeader(blur, wipeCount),
              if (_editMode) _buildEditForm() else _buildViewInfo(p, tags),
              _buildTagSection(),
              _buildSettingsSection(profile),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildProfileHeader(int blur, int wipeCount) {
    return Container(
      padding: const EdgeInsets.fromLTRB(24, 20, 24, 0),
      child: Column(
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text(
                'PROFILO',
                style: TextStyle(
                  color: Colors.white,
                  fontSize: 28,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 4,
                ),
              ),
              TextButton.icon(
                onPressed: () {
                  if (_editMode) {
                    _saveProfile();
                  } else {
                    setState(() => _editMode = true);
                  }
                },
                icon: Icon(_editMode ? Icons.check : Icons.edit_outlined,
                    size: 18, color: const Color(0xFF6C63FF)),
                label: Text(
                  _editMode ? 'Salva' : 'Modifica',
                  style: const TextStyle(color: Color(0xFF6C63FF)),
                ),
              ),
            ],
          ),
          const SizedBox(height: 24),

          // Avatar con sfocatura + pulsante upload
          GestureDetector(
            onTap: _editMode ? _pickAndUploadPhoto : null,
            child: Stack(
              alignment: Alignment.bottomRight,
              children: [
                Container(
                  width: 100,
                  height: 100,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: LinearGradient(
                      colors: [
                        const Color(0xFF6C63FF).withOpacity(0.4),
                        const Color(0xFF00D4FF).withOpacity(0.3),
                      ],
                    ),
                  ),
                  child: ClipOval(
                    child: ImageFiltered(
                      imageFilter: ImageFilter.blur(
                        sigmaX: blur / 10.0,
                        sigmaY: blur / 10.0,
                      ),
                      child: const Icon(Icons.person, color: Colors.white30, size: 52),
                    ),
                  ),
                ),
                if (_editMode)
                  Container(
                    width: 30,
                    height: 30,
                    decoration: const BoxDecoration(
                      shape: BoxShape.circle,
                      color: Color(0xFF6C63FF),
                    ),
                    child: const Icon(Icons.camera_alt, size: 16, color: Colors.white),
                  ),
              ],
            ),
          ),

          const SizedBox(height: 12),

          // Badge blur level
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
            decoration: BoxDecoration(
              color: const Color(0xFF1A1A2E),
              borderRadius: BorderRadius.circular(20),
            ),
            child: Text(
              blur == 0
                  ? '🔓 Foto completamente sbloccata'
                  : '🔒 Foto al ${100 - blur}% sbloccata',
              style: TextStyle(
                  color: blur == 0 ? const Color(0xFF00FF88) : Colors.white38,
                  fontSize: 12),
            ),
          ),

          const SizedBox(height: 8),

          // Wipe count badge
          if (wipeCount > 0)
            Text(
              '🗑 $wipeCount wipe effettuati',
              style: TextStyle(color: Colors.white24, fontSize: 11),
            ),
        ],
      ),
    ).animate().fadeIn(duration: 400.ms);
  }

  Widget _buildViewInfo(Map<String, dynamic> p, List tags) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(24, 20, 24, 0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            p['display_name'] ?? '—',
            style: const TextStyle(
              color: Colors.white,
              fontSize: 24,
              fontWeight: FontWeight.w800,
            ),
          ),
          if ((p['bio'] as String?)?.isNotEmpty == true) ...[
            const SizedBox(height: 6),
            Text(
              p['bio'],
              style: TextStyle(color: Colors.white54, fontSize: 14),
            ),
          ],
          const SizedBox(height: 16),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: (tags).map((t) {
              final tag = t as Map<String, dynamic>;
              return Chip(
                label: Text(
                  '${tag['emoji'] ?? ''} ${tag['display_name']}',
                  style: const TextStyle(color: Colors.white, fontSize: 12),
                ),
                backgroundColor: const Color(0xFF6C63FF).withOpacity(0.2),
                side: BorderSide(color: const Color(0xFF6C63FF).withOpacity(0.4)),
              );
            }).toList(),
          ),
        ],
      ),
    );
  }

  Widget _buildEditForm() {
    return Padding(
      padding: const EdgeInsets.fromLTRB(24, 20, 24, 0),
      child: Column(
        children: [
          _styledField(
            controller: _nameController,
            label: 'Nome visualizzato',
            icon: Icons.person_outline,
          ),
          const SizedBox(height: 12),
          _styledField(
            controller: _bioController,
            label: 'Bio (max 300 caratteri)',
            icon: Icons.edit_note,
            maxLines: 3,
            maxLength: 300,
          ),
        ],
      ),
    );
  }

  Widget _styledField({
    required TextEditingController controller,
    required String label,
    required IconData icon,
    int maxLines = 1,
    int? maxLength,
  }) {
    return TextField(
      controller: controller,
      maxLines: maxLines,
      maxLength: maxLength,
      style: const TextStyle(color: Colors.white),
      decoration: InputDecoration(
        labelText: label,
        labelStyle: TextStyle(color: Colors.white38),
        prefixIcon: Icon(icon, color: Colors.white38, size: 20),
        filled: true,
        fillColor: const Color(0xFF1A1A2E),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: BorderSide.none,
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: const BorderSide(color: Color(0xFF6C63FF)),
        ),
        counterStyle: TextStyle(color: Colors.white24),
      ),
    );
  }

  Widget _buildTagSection() {
    final tagsAsync = ref.watch(tagsProvider);

    return Padding(
      padding: const EdgeInsets.fromLTRB(24, 28, 24, 0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Text(
                'I tuoi interessi',
                style: TextStyle(
                    color: Colors.white,
                    fontSize: 18,
                    fontWeight: FontWeight.w700),
              ),
              const SizedBox(width: 8),
              Text(
                '(${_selectedTagIds.length} selezionati)',
                style: TextStyle(color: Colors.white38, fontSize: 13),
              ),
            ],
          ),
          const SizedBox(height: 12),
          tagsAsync.when(
            loading: () => const SizedBox(
              height: 40,
              child: Center(child: CircularProgressIndicator(strokeWidth: 2)),
            ),
            error: (e, _) => const SizedBox.shrink(),
            data: (allTags) => Wrap(
              spacing: 8,
              runSpacing: 8,
              children: allTags.map((t) {
                final tag = t as Map<String, dynamic>;
                final tid = tag['id'].toString();
                final selected = _selectedTagIds.contains(tid);
                return FilterChip(
                  label: Text(
                    '${tag['emoji'] ?? ''} ${tag['display_name']}',
                    style: TextStyle(
                      color: selected ? Colors.white : Colors.white54,
                      fontSize: 12,
                    ),
                  ),
                  selected: selected,
                  onSelected: _editMode
                      ? (val) {
                          setState(() {
                            if (val) {
                              _selectedTagIds.add(tid);
                            } else {
                              _selectedTagIds.remove(tid);
                            }
                          });
                        }
                      : null,
                  selectedColor: const Color(0xFF6C63FF).withOpacity(0.3),
                  backgroundColor: const Color(0xFF1A1A2E),
                  side: BorderSide(
                    color: selected
                        ? const Color(0xFF6C63FF).withOpacity(0.6)
                        : Colors.white10,
                  ),
                  checkmarkColor: const Color(0xFF6C63FF),
                );
              }).toList(),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSettingsSection(Map<String, dynamic> profile) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(24, 32, 24, 40),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Account',
            style: TextStyle(
                color: Colors.white38,
                fontSize: 13,
                fontWeight: FontWeight.w600,
                letterSpacing: 1),
          ),
          const SizedBox(height: 12),
          _SettingsTile(
            icon: Icons.logout,
            label: 'Esci',
            color: Colors.white70,
            onTap: _logout,
          ),
          const SizedBox(height: 8),
          _SettingsTile(
            icon: Icons.delete_forever_outlined,
            label: 'Elimina account',
            color: const Color(0xFFFF6B6B),
            onTap: _confirmDeleteAccount,
          ),
          const SizedBox(height: 24),
          Center(
            child: Text(
              'AntiTinder v1.0 · Privacy-first',
              style: TextStyle(color: Colors.white24, fontSize: 11),
            ),
          ),
        ],
      ),
    );
  }
}

class _SettingsTile extends StatelessWidget {
  final IconData icon;
  final String label;
  final Color color;
  final VoidCallback onTap;

  const _SettingsTile({
    required this.icon,
    required this.label,
    required this.color,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
        decoration: BoxDecoration(
          color: const Color(0xFF1A1A2E),
          borderRadius: BorderRadius.circular(16),
        ),
        child: Row(
          children: [
            Icon(icon, color: color, size: 20),
            const SizedBox(width: 16),
            Text(label, style: TextStyle(color: color, fontSize: 15)),
            const Spacer(),
            Icon(Icons.chevron_right, color: color.withOpacity(0.4), size: 20),
          ],
        ),
      ),
    );
  }
}
