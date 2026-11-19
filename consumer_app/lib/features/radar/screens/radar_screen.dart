import 'dart:async';
import 'dart:math';
import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';
import '../../../core/api/ble_service.dart';
import '../../../core/mqtt/mqtt_service.dart';
import '../../../core/storage/secure_storage.dart';

// ─────────────────────────────────────────────────────────────────────────────
// PROVIDERS
// ─────────────────────────────────────────────────────────────────────────────

final radarActiveProvider = StateProvider<bool>((ref) => false);
final detectedMatchesProvider = StateProvider<List<RadarMatch>>((ref) => []);
final myRotatingUuidProvider = StateProvider<String?>((ref) => null);

class RadarMatch {
  final String sessionId;
  final double affinity;
  final List<Map<String, dynamic>> sharedTags;
  final double? distance;

  const RadarMatch({
    required this.sessionId,
    required this.affinity,
    required this.sharedTags,
    this.distance,
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// RADAR SCREEN
// ─────────────────────────────────────────────────────────────────────────────

class RadarScreen extends ConsumerStatefulWidget {
  const RadarScreen({super.key});

  @override
  ConsumerState<RadarScreen> createState() => _RadarScreenState();
}

class _RadarScreenState extends ConsumerState<RadarScreen>
    with TickerProviderStateMixin {
  late AnimationController _pulseController;
  late AnimationController _rotateController;
  StreamSubscription? _mqttSub;
  StreamSubscription? _bleSub;
  Timer? _handshakeTimer;

  final List<DetectedBleDevice> _bleBuffer = [];

  @override
  void initState() {
    super.initState();
    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 2),
    )..repeat(reverse: true);
    _rotateController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 8),
    )..repeat();

    _initMQTT();
  }

  Future<void> _initMQTT() async {
    final userId = await SecureStorage.getUserId();
    if (userId == null) return;
    final mqttService = ref.read(mqttServiceProvider);
    await mqttService.connect(userId);

    _mqttSub = ref.read(mqttEventStreamProvider.stream).listen((event) {
      if (event is RadarMatchEvent) {
        final matches = [...ref.read(detectedMatchesProvider)];
        // Evita duplicati
        if (!matches.any((m) => m.sessionId == event.sessionId)) {
          matches.add(RadarMatch(
            sessionId: event.sessionId,
            affinity: event.affinity,
            sharedTags: event.sharedTags,
            distance: event.distance,
          ));
          ref.read(detectedMatchesProvider.notifier).state = matches;
        }
      }
    });
  }

  Future<void> _toggleRadar() async {
    final api = ref.read(apiClientProvider);
    final isActive = ref.read(radarActiveProvider);

    try {
      final result = await api.toggleRadar();
      final nowActive = result['radar_active'] as bool;
      ref.read(radarActiveProvider.notifier).state = nowActive;

      if (nowActive) {
        await _startRadar();
      } else {
        await _stopRadar();
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Errore: $e')),
        );
      }
    }
  }

  Future<void> _startRadar() async {
    final api = ref.read(apiClientProvider);
    final bleService = ref.read(bleServiceProvider);

    // Ottieni UUID rotante
    final uuidData = await api.rotateUUID();
    final myUuid = uuidData['rotating_uuid'] as String;
    ref.read(myRotatingUuidProvider.notifier).state = myUuid;

    // Avvia BLE
    await bleService.startAdvertising(myUuid);
    await bleService.startScanning();

    // Buffer dispositivi BLE rilevati
    _bleSub = bleService.detectedDevices.listen((device) {
      _bleBuffer.add(device);
    });

    // Ogni 10 secondi invia handshake al server
    _handshakeTimer = Timer.periodic(const Duration(seconds: 10), (_) {
      _sendHandshake(myUuid, bleService);
    });
  }

  Future<void> _sendHandshake(String myUuid, BleService bleService) async {
    final api = ref.read(apiClientProvider);
    final snapshot = bleService.getDetectedSnapshot(_bleBuffer);

    if (snapshot.isEmpty) return;

    await api.sendHandshake(
      myUuid: myUuid,
      detectedUuids: snapshot.keys.toList(),
      rssiMap: snapshot,
    );
  }

  Future<void> _stopRadar() async {
    final bleService = ref.read(bleServiceProvider);
    _handshakeTimer?.cancel();
    await _bleSub?.cancel();
    await bleService.stopAdvertising();
    await bleService.stopScanning();
    _bleBuffer.clear();
    ref.read(detectedMatchesProvider.notifier).state = [];
  }

  @override
  void dispose() {
    _pulseController.dispose();
    _rotateController.dispose();
    _mqttSub?.cancel();
    _bleSub?.cancel();
    _handshakeTimer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isActive = ref.watch(radarActiveProvider);
    final matches = ref.watch(detectedMatchesProvider);

    return Scaffold(
      backgroundColor: const Color(0xFF0F0F23),
      body: SafeArea(
        child: Column(
          children: [
            _buildHeader(),
            Expanded(
              child: Stack(
                alignment: Alignment.center,
                children: [
                  // Cerchi radar pulsanti
                  if (isActive) ...[
                    _RadarRingWidget(
                        controller: _pulseController, radius: 80, delay: 0),
                    _RadarRingWidget(
                        controller: _pulseController, radius: 130, delay: 300),
                    _RadarRingWidget(
                        controller: _pulseController, radius: 180, delay: 600),
                    _RadarRingWidget(
                        controller: _pulseController, radius: 230, delay: 900),
                  ] else
                    _buildInactiveRadar(),

                  // Tag cloud: bolle con tag condivisi
                  if (isActive && matches.isNotEmpty)
                    _TagCloudWidget(matches: matches),

                  // Centro: pulsante on/off radar
                  _buildCenterButton(isActive),
                ],
              ),
            ),
            _buildStatusBar(isActive, matches.length),
          ],
        ),
      ),
    );
  }

  Widget _buildHeader() {
    return Padding(
      padding: const EdgeInsets.all(20),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'RADAR',
                style: TextStyle(
                  color: Colors.white,
                  fontSize: 28,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 4,
                ),
              ),
              Text(
                'Raggio 30m',
                style: TextStyle(
                    color: Colors.white38, fontSize: 12, letterSpacing: 1),
              ),
            ],
          ),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
            decoration: BoxDecoration(
              color: const Color(0xFF6C63FF).withOpacity(0.15),
              borderRadius: BorderRadius.circular(20),
              border: Border.all(color: const Color(0xFF6C63FF).withOpacity(0.4)),
            ),
            child: Row(
              children: [
                const Icon(Icons.security, color: Color(0xFF6C63FF), size: 14),
                const SizedBox(width: 6),
                Text(
                  'Privacy ON',
                  style: TextStyle(
                      color: const Color(0xFF6C63FF),
                      fontSize: 11,
                      fontWeight: FontWeight.w600),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildInactiveRadar() {
    return Column(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        const SizedBox(height: 80),
        Icon(Icons.radar_outlined, color: Colors.white12, size: 120),
        const SizedBox(height: 16),
        Text(
          'Radar inattivo',
          style: TextStyle(color: Colors.white24, fontSize: 16),
        ),
      ],
    );
  }

  Widget _buildCenterButton(bool isActive) {
    return GestureDetector(
      onTap: _toggleRadar,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 400),
        width: 80,
        height: 80,
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          gradient: LinearGradient(
            colors: isActive
                ? [const Color(0xFF6C63FF), const Color(0xFF00D4FF)]
                : [const Color(0xFF333355), const Color(0xFF222244)],
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
          boxShadow: isActive
              ? [BoxShadow(color: const Color(0xFF6C63FF).withOpacity(0.5), blurRadius: 30, spreadRadius: 5)]
              : [],
        ),
        child: Icon(
          isActive ? Icons.radar : Icons.power_settings_new,
          color: Colors.white,
          size: 36,
        ),
      ).animate(target: isActive ? 1 : 0).scale(
            begin: const Offset(1, 1),
            end: const Offset(1.05, 1.05),
            duration: 800.ms,
          ),
    );
  }

  Widget _buildStatusBar(bool isActive, int matchCount) {
    return Container(
      padding: const EdgeInsets.all(20),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceAround,
        children: [
          _StatusChip(
            label: isActive ? 'ATTIVO' : 'INATTIVO',
            color: isActive ? const Color(0xFF00FF88) : Colors.white24,
            icon: isActive ? Icons.wifi_tethering : Icons.wifi_tethering_off,
          ),
          _StatusChip(
            label: '$matchCount affinità',
            color: const Color(0xFF6C63FF),
            icon: Icons.people_outline,
          ),
          _StatusChip(
            label: 'Foto protetta',
            color: const Color(0xFFFF6B6B),
            icon: Icons.lock_outline,
          ),
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// WIDGET: Cerchi radar pulsanti
// ─────────────────────────────────────────────────────────────────────────────

class _RadarRingWidget extends StatelessWidget {
  final AnimationController controller;
  final double radius;
  final int delay;

  const _RadarRingWidget({
    required this.controller,
    required this.radius,
    required this.delay,
  });

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: controller,
      builder: (_, __) {
        final value = (controller.value + delay / 3000).clamp(0.0, 1.0);
        return Container(
          width: radius * 2,
          height: radius * 2,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            border: Border.all(
              color: const Color(0xFF6C63FF).withOpacity(0.3 * (1 - value)),
              width: 1.5,
            ),
          ),
        );
      },
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// WIDGET: Nuvola dei tag (Tag Cloud) — cuore della UI radar
// ─────────────────────────────────────────────────────────────────────────────

class _TagCloudWidget extends StatefulWidget {
  final List<RadarMatch> matches;
  const _TagCloudWidget({required this.matches});

  @override
  State<_TagCloudWidget> createState() => _TagCloudWidgetState();
}

class _TagCloudWidgetState extends State<_TagCloudWidget>
    with SingleTickerProviderStateMixin {
  late AnimationController _floatController;
  final _random = Random();

  @override
  void initState() {
    super.initState();
    _floatController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 4),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _floatController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    // Raccoglie tutti i tag unici da tutti i match
    final allTags = <Map<String, dynamic>>[];
    for (final match in widget.matches) {
      for (final tag in match.sharedTags) {
        if (!allTags.any((t) => t['id'] == tag['id'])) {
          allTags.add({...tag, 'session_id': match.sessionId});
        }
      }
    }

    return SizedBox(
      width: 300,
      height: 300,
      child: Stack(
        alignment: Alignment.center,
        children: allTags.asMap().entries.map((entry) {
          final i = entry.key;
          final tag = entry.value;
          final angle = (i / allTags.length) * 2 * pi;
          final radius = 80.0 + _random.nextDouble() * 60;
          final x = cos(angle) * radius;
          final y = sin(angle) * radius;

          return AnimatedBuilder(
            animation: _floatController,
            builder: (_, __) {
              final floatOffset = sin(_floatController.value * pi + i) * 8;
              return Transform.translate(
                offset: Offset(x, y + floatOffset),
                child: _TagBubble(
                  tag: tag,
                  onTap: () => _onTagTap(context, tag),
                ),
              );
            },
          );
        }).toList(),
      ),
    );
  }

  void _onTagTap(BuildContext context, Map<String, dynamic> tag) {
    showModalBottomSheet(
      context: context,
      backgroundColor: const Color(0xFF1A1A2E),
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (_) => _TagTapSheet(tag: tag),
    );
  }
}

class _TagBubble extends StatelessWidget {
  final Map<String, dynamic> tag;
  final VoidCallback onTap;

  const _TagBubble({required this.tag, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final emoji = tag['emoji'] as String? ?? '🏷️';
    final displayName = tag['display_name'] as String? ?? '#Tag';

    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
        decoration: BoxDecoration(
          gradient: const LinearGradient(
            colors: [Color(0xFF6C63FF), Color(0xFF00D4FF)],
          ),
          borderRadius: BorderRadius.circular(24),
          boxShadow: [
            BoxShadow(
              color: const Color(0xFF6C63FF).withOpacity(0.4),
              blurRadius: 12,
              spreadRadius: 1,
            ),
          ],
        ),
        child: Text(
          '$emoji $displayName',
          style: const TextStyle(
            color: Colors.white,
            fontSize: 12,
            fontWeight: FontWeight.w700,
          ),
        ),
      ),
    ).animate().scale(duration: 400.ms, curve: Curves.elasticOut);
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// BOTTOM SHEET: Tap su Tag
// ─────────────────────────────────────────────────────────────────────────────

class _TagTapSheet extends ConsumerWidget {
  final Map<String, dynamic> tag;
  const _TagTapSheet({required this.tag});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final emoji = tag['emoji'] as String? ?? '🏷️';
    final displayName = tag['display_name'] as String? ?? '#Tag';
    final sessionId = tag['session_id'] as String;
    final tagId = tag['id'] as String;

    return Padding(
      padding: const EdgeInsets.all(28),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 40,
            height: 4,
            decoration: BoxDecoration(
              color: Colors.white24,
              borderRadius: BorderRadius.circular(2),
            ),
          ),
          const SizedBox(height: 24),
          Text(emoji, style: const TextStyle(fontSize: 48)),
          const SizedBox(height: 12),
          Text(
            displayName,
            style: const TextStyle(
              color: Colors.white,
              fontSize: 22,
              fontWeight: FontWeight.w800,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            'Hai un interesse in comune!\nVuoi iniziare una conversazione?',
            textAlign: TextAlign.center,
            style: TextStyle(color: Colors.white54, fontSize: 14),
          ),
          const SizedBox(height: 28),
          SizedBox(
            width: double.infinity,
            child: ElevatedButton(
              onPressed: () async {
                Navigator.pop(context);
                await _sendTap(context, ref, sessionId, tagId);
              },
              style: ElevatedButton.styleFrom(
                padding: const EdgeInsets.symmetric(vertical: 16),
              ),
              child: const Text(
                '✨ Tap su questo Tag',
                style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
              ),
            ),
          ),
          const SizedBox(height: 12),
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: Text('Non ora', style: TextStyle(color: Colors.white38)),
          ),
        ],
      ),
    );
  }

  Future<void> _sendTap(
      BuildContext context, WidgetRef ref, String sessionId, String tagId) async {
    try {
      final api = ref.read(apiClientProvider);
      final result = await api.tapTag(sessionId, tagId);
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(result['message'] ?? 'Tap inviato!'),
            backgroundColor: const Color(0xFF6C63FF),
          ),
        );
      }
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Errore: $e'), backgroundColor: Colors.red),
        );
      }
    }
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// WIDGET: Status chip
// ─────────────────────────────────────────────────────────────────────────────

class _StatusChip extends StatelessWidget {
  final String label;
  final Color color;
  final IconData icon;

  const _StatusChip({
    required this.label,
    required this.color,
    required this.icon,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, color: color, size: 14),
        const SizedBox(width: 4),
        Text(label, style: TextStyle(color: color, fontSize: 11, fontWeight: FontWeight.w600)),
      ],
    );
  }
}
