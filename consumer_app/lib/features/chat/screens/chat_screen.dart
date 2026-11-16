import 'dart:async';
import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';
import '../../../core/mqtt/mqtt_service.dart';
import '../../../core/storage/secure_storage.dart';

// ─────────────────────────────────────────────────────────────────────────────
// PROVIDERS
// ─────────────────────────────────────────────────────────────────────────────

final chatSessionProvider = FutureProvider.family<Map<String, dynamic>, String>(
    (ref, sessionId) async {
  final api = ref.read(apiClientProvider);
  return api.getChatSession(sessionId);
});

// ─────────────────────────────────────────────────────────────────────────────
// CHAT SCREEN
// ─────────────────────────────────────────────────────────────────────────────

class ChatScreen extends ConsumerStatefulWidget {
  final String sessionId;
  const ChatScreen({super.key, required this.sessionId});

  @override
  ConsumerState<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends ConsumerState<ChatScreen> {
  final _textController = TextEditingController();
  final _scrollController = ScrollController();
  final List<_ChatMessage> _messages = [];
  StreamSubscription? _mqttSub;

  Map<String, dynamic>? _sessionData;
  String? _myUserId;
  bool _isWiping = false;

  @override
  void initState() {
    super.initState();
    _loadSession();
    _subscribeToMQTT();
  }

  Future<void> _loadSession() async {
    _myUserId = await SecureStorage.getUserId();
    final api = ref.read(apiClientProvider);
    final data = await api.getChatSession(widget.sessionId);
    if (mounted) setState(() => _sessionData = data);

    // Sottoscrivi al topic chat
    ref.read(mqttServiceProvider).subscribeToChat(widget.sessionId);
  }

  void _subscribeToMQTT() {
    _mqttSub = ref.read(mqttEventStreamProvider.stream).listen((event) {
      if (event is ChatMessageEvent && event.sessionId == widget.sessionId) {
        if (mounted) {
          setState(() {
            _messages.add(_ChatMessage(
              content: event.content,
              senderId: event.senderId,
              timestamp: event.timestamp,
              isMe: event.senderId == _myUserId,
            ));
          });
          _scrollToBottom();
        }
      } else if (event is WipeEvent && event.sessionId == widget.sessionId) {
        _handleWipeReceived();
      }
    });
  }

  Future<void> _sendMessage() async {
    final content = _textController.text.trim();
    if (content.isEmpty) return;

    _textController.clear();

    try {
      final api = ref.read(apiClientProvider);
      final result = await api.sendMessage(widget.sessionId, content);

      // Aggiorna blur se cambiato
      if (result['blur_update'] != null && mounted) {
        final blurUpdate = result['blur_update'];
        setState(() {
          _sessionData?['blur_level'] = blurUpdate['new_blur'];
        });
        if (blurUpdate['new_blur'] < (blurUpdate['old_blur'] ?? 100)) {
          _showUnblurNotification(blurUpdate['new_blur']);
        }
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Errore invio: $e'), backgroundColor: Colors.red),
        );
      }
    }
  }

  Future<void> _wipeSession() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: const Color(0xFF1A1A2E),
        title: const Text('Cancella Tutto', style: TextStyle(color: Colors.white)),
        content: const Text(
          'Questa azione eliminerà la sessione su entrambi i dispositivi.\n'
          'Nessun dato verrà conservato.',
          style: TextStyle(color: Colors.white70),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Annulla', style: TextStyle(color: Colors.white38)),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(ctx, true),
            style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFFFF6B6B)),
            child: const Text('Cancella Tutto'),
          ),
        ],
      ),
    );

    if (confirmed == true) {
      setState(() => _isWiping = true);
      final api = ref.read(apiClientProvider);
      await api.wipeSession(widget.sessionId);
      _performLocalWipe();
    }
  }

  void _handleWipeReceived() {
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('⚠️ Sessione cancellata dall\'altro utente'),
          backgroundColor: Color(0xFFFF6B6B),
          duration: Duration(seconds: 3),
        ),
      );
      _performLocalWipe();
    }
  }

  void _performLocalWipe() {
    // Cancella tutti i messaggi locali
    setState(() {
      _messages.clear();
      _isWiping = false;
    });
    // Torna alla lista chat
    if (mounted) Navigator.of(context).pop();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 300),
          curve: Curves.easeOut,
        );
      }
    });
  }

  void _showUnblurNotification(int newBlur) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Row(
          children: [
            const Text('🔓 ', style: TextStyle(fontSize: 18)),
            Text(
              newBlur == 0
                  ? 'Profilo completamente sbloccato!'
                  : 'Foto parzialmente sbloccata ($newBlur% sfocatura)',
              style: const TextStyle(fontWeight: FontWeight.w600),
            ),
          ],
        ),
        backgroundColor: const Color(0xFF6C63FF),
        duration: const Duration(seconds: 3),
      ),
    );
  }

  @override
  void dispose() {
    _mqttSub?.cancel();
    _textController.dispose();
    _scrollController.dispose();
    ref.read(mqttServiceProvider).unsubscribeFromChat(widget.sessionId);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final blurLevel = (_sessionData?['blur_level'] as int?) ?? 100;
    final otherName = _sessionData?['other_user']?['display_name'] ?? '???';

    return Scaffold(
      backgroundColor: const Color(0xFF0F0F23),
      appBar: _buildAppBar(otherName, blurLevel),
      body: Column(
        children: [
          _BlurProgressBar(blurLevel: blurLevel),
          _buildOtherUserPreview(blurLevel),
          Expanded(child: _buildMessageList()),
          _buildInputBar(),
        ],
      ),
    );
  }

  AppBar _buildAppBar(String name, int blurLevel) {
    return AppBar(
      backgroundColor: const Color(0xFF1A1A2E),
      title: Row(
        children: [
          _BlurredAvatar(blurLevel: blurLevel, size: 36),
          const SizedBox(width: 12),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(name, style: const TextStyle(fontSize: 16, color: Colors.white)),
              Text(
                blurLevel > 0 ? '${100 - blurLevel}% sbloccato' : 'Profilo sbloccato ✓',
                style: TextStyle(fontSize: 11, color: Colors.white38),
              ),
            ],
          ),
        ],
      ),
      actions: [
        IconButton(
          icon: const Icon(Icons.delete_sweep_outlined, color: Color(0xFFFF6B6B)),
          tooltip: 'Cancella Tutto',
          onPressed: _isWiping ? null : _wipeSession,
        ),
      ],
    );
  }

  Widget _buildOtherUserPreview(int blurLevel) {
    if (blurLevel == 100) return const SizedBox.shrink();
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      color: const Color(0xFF16213E),
      child: Row(
        children: [
          _BlurredAvatar(blurLevel: blurLevel, size: 48),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (blurLevel < 50 && _sessionData?['other_user']?['age'] != null)
                  Text(
                    '${_sessionData!['other_user']['display_name']}, '
                    '${_sessionData!['other_user']['age']} anni',
                    style: const TextStyle(color: Colors.white70, fontSize: 13),
                  ),
                if (blurLevel == 0 && _sessionData?['other_user']?['bio'] != null)
                  Text(
                    _sessionData!['other_user']['bio'],
                    style: TextStyle(color: Colors.white38, fontSize: 12),
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildMessageList() {
    if (_messages.isEmpty) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.chat_bubble_outline, color: Colors.white12, size: 64),
            const SizedBox(height: 16),
            Text(
              'Inizia la conversazione!\nOgni 500 caratteri sblocca la foto.',
              textAlign: TextAlign.center,
              style: TextStyle(color: Colors.white24, fontSize: 14),
            ),
          ],
        ),
      );
    }

    return ListView.builder(
      controller: _scrollController,
      padding: const EdgeInsets.all(16),
      itemCount: _messages.length,
      itemBuilder: (_, i) => _MessageBubble(message: _messages[i]),
    );
  }

  Widget _buildInputBar() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      decoration: const BoxDecoration(
        color: Color(0xFF1A1A2E),
        border: Border(top: BorderSide(color: Colors.white10)),
      ),
      child: Row(
        children: [
          Expanded(
            child: TextField(
              controller: _textController,
              style: const TextStyle(color: Colors.white),
              maxLines: null,
              decoration: InputDecoration(
                hintText: 'Scrivi un messaggio...',
                hintStyle: TextStyle(color: Colors.white38),
                filled: true,
                fillColor: const Color(0xFF0F0F23),
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(24),
                  borderSide: BorderSide.none,
                ),
                contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
              ),
              onSubmitted: (_) => _sendMessage(),
            ),
          ),
          const SizedBox(width: 8),
          GestureDetector(
            onTap: _sendMessage,
            child: Container(
              width: 48,
              height: 48,
              decoration: const BoxDecoration(
                shape: BoxShape.circle,
                gradient: LinearGradient(
                  colors: [Color(0xFF6C63FF), Color(0xFF00D4FF)],
                ),
              ),
              child: const Icon(Icons.send_rounded, color: Colors.white, size: 20),
            ),
          ),
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// WIDGET: Barra progressiva unblur
// ─────────────────────────────────────────────────────────────────────────────

class _BlurProgressBar extends StatelessWidget {
  final int blurLevel;
  const _BlurProgressBar({required this.blurLevel});

  @override
  Widget build(BuildContext context) {
    final progress = (100 - blurLevel) / 100.0;
    return Container(
      height: 3,
      child: LinearProgressIndicator(
        value: progress,
        backgroundColor: Colors.white10,
        valueColor: const AlwaysStoppedAnimation(Color(0xFF6C63FF)),
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// WIDGET: Avatar sfocato progressivamente
// ─────────────────────────────────────────────────────────────────────────────

class _BlurredAvatar extends StatelessWidget {
  final int blurLevel;
  final double size;
  const _BlurredAvatar({required this.blurLevel, required this.size});

  @override
  Widget build(BuildContext context) {
    final sigma = (blurLevel / 100.0) * 10.0;
    return ClipOval(
      child: ImageFiltered(
        imageFilter: ImageFilter.blur(sigmaX: sigma, sigmaY: sigma),
        child: Container(
          width: size,
          height: size,
          color: const Color(0xFF6C63FF).withOpacity(0.3),
          child: const Icon(Icons.person, color: Colors.white30),
        ),
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// WIDGET: Bolla messaggio
// ─────────────────────────────────────────────────────────────────────────────

class _ChatMessage {
  final String content;
  final String senderId;
  final DateTime timestamp;
  final bool isMe;

  const _ChatMessage({
    required this.content,
    required this.senderId,
    required this.timestamp,
    required this.isMe,
  });
}

class _MessageBubble extends StatelessWidget {
  final _ChatMessage message;
  const _MessageBubble({required this.message});

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: message.isMe ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.symmetric(vertical: 4),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
        constraints: BoxConstraints(
          maxWidth: MediaQuery.of(context).size.width * 0.75,
        ),
        decoration: BoxDecoration(
          gradient: message.isMe
              ? const LinearGradient(
                  colors: [Color(0xFF6C63FF), Color(0xFF00D4FF)],
                )
              : null,
          color: message.isMe ? null : const Color(0xFF1A1A2E),
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(20),
            topRight: const Radius.circular(20),
            bottomLeft: Radius.circular(message.isMe ? 20 : 4),
            bottomRight: Radius.circular(message.isMe ? 4 : 20),
          ),
        ),
        child: Text(
          message.content,
          style: const TextStyle(color: Colors.white, fontSize: 15),
        ),
      ),
    ).animate().slideX(
          begin: message.isMe ? 0.3 : -0.3,
          duration: 250.ms,
          curve: Curves.easeOut,
        );
  }
}
