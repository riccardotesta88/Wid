import 'dart:async';
import 'dart:convert';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:mqtt_client/mqtt_client.dart';
import 'package:mqtt_client/mqtt_server_client.dart';
import 'package:logger/logger.dart';

final mqttServiceProvider = Provider<MqttService>((ref) => MqttService());

/// Stream di eventi MQTT tipizzati — consumati dalla UI
final mqttEventStreamProvider = StreamProvider<MqttEvent>((ref) {
  return ref.watch(mqttServiceProvider).eventStream;
});

// ─────────────────────────────────────────────────────────────────────────────
// EVENTI MQTT TIPIZZATI
// ─────────────────────────────────────────────────────────────────────────────

abstract class MqttEvent {}

class RadarMatchEvent extends MqttEvent {
  final String sessionId;
  final double affinity;
  final List<Map<String, dynamic>> sharedTags;
  final double? distance;
  RadarMatchEvent({
    required this.sessionId,
    required this.affinity,
    required this.sharedTags,
    this.distance,
  });
}

class TagTappedEvent extends MqttEvent {
  final String sessionId;
  final String tappedTagId;
  TagTappedEvent({required this.sessionId, required this.tappedTagId});
}

class MatchConfirmedEvent extends MqttEvent {
  final String sessionId;
  final String chatSessionId;
  MatchConfirmedEvent({required this.sessionId, required this.chatSessionId});
}

class ChatMessageEvent extends MqttEvent {
  final String sessionId;
  final String senderId;
  final String content;
  final DateTime timestamp;
  ChatMessageEvent({
    required this.sessionId,
    required this.senderId,
    required this.content,
    required this.timestamp,
  });
}

class WipeEvent extends MqttEvent {
  final String sessionId;
  WipeEvent({required this.sessionId});
}

class FlashOfferEvent extends MqttEvent {
  final String offerId;
  final String merchantName;
  final String title;
  final int discount;
  final DateTime expiresAt;
  FlashOfferEvent({
    required this.offerId,
    required this.merchantName,
    required this.title,
    required this.discount,
    required this.expiresAt,
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// MQTT SERVICE
// ─────────────────────────────────────────────────────────────────────────────

class MqttService {
  static const String _host = 'localhost'; // Cambia con IP server in prod
  static const int _port = 1883;
  static const String _mqttUser = 'antitinder';
  static const String _mqttPass = 'mqtt_pass';

  MqttServerClient? _client;
  final _logger = Logger();
  final _eventController = StreamController<MqttEvent>.broadcast();

  Stream<MqttEvent> get eventStream => _eventController.stream;

  String? _userId;
  final List<String> _subscribedTopics = [];

  // ── Connessione ──────────────────────────────────────────────────────────

  Future<bool> connect(String userId) async {
    _userId = userId;
    final clientId = 'antitinder_${userId}_${DateTime.now().millisecondsSinceEpoch}';

    _client = MqttServerClient.withPort(_host, clientId, _port);
    _client!.keepAlivePeriod = 60;
    _client!.autoReconnect = true;
    _client!.logging(on: false);

    final connMessage = MqttConnectMessage()
        .withClientIdentifier(clientId)
        .authenticateAs(_mqttUser, _mqttPass)
        .startClean()
        .withWillQos(MqttQos.atLeastOnce);
    _client!.connectionMessage = connMessage;

    try {
      await _client!.connect();
      _logger.i('MQTT Connesso come $clientId');
      _setupMessageListener();
      _subscribeToUserTopics(userId);
      return true;
    } catch (e) {
      _logger.e('MQTT Errore connessione: $e');
      return false;
    }
  }

  void _subscribeToUserTopics(String userId) {
    _subscribe('antitinder/radar/$userId/signal');
    _subscribe('antitinder/uuid/rotate');
  }

  void subscribeToChat(String sessionId) {
    _subscribe('antitinder/chat/$sessionId/message');
    _subscribe('antitinder/chat/$sessionId/wipe');
  }

  void unsubscribeFromChat(String sessionId) {
    _unsubscribe('antitinder/chat/$sessionId/message');
    _unsubscribe('antitinder/chat/$sessionId/wipe');
  }

  // ── Parsing messaggi ─────────────────────────────────────────────────────

  void _setupMessageListener() {
    _client!.updates!.listen((List<MqttReceivedMessage<MqttMessage>> messages) {
      for (final msg in messages) {
        final topic = msg.topic;
        final payload = (msg.payload as MqttPublishMessage).payload.message;
        final json = Map<String, dynamic>.from(
          jsonDecode(utf8.decode(payload)) as Map,
        );
        _parseAndEmit(topic, json);
      }
    });
  }

  void _parseAndEmit(String topic, Map<String, dynamic> json) {
    final event = json['event'] as String?;

    if (topic.contains('/radar/') && topic.endsWith('/signal')) {
      switch (event) {
        case 'radar_match':
          _eventController.add(RadarMatchEvent(
            sessionId: json['session_id'],
            affinity: (json['affinity'] as num).toDouble(),
            sharedTags: List<Map<String, dynamic>>.from(json['shared_tags'] ?? []),
            distance: (json['distance'] as num?)?.toDouble(),
          ));
          break;
        case 'tag_tapped':
          _eventController.add(TagTappedEvent(
            sessionId: json['session_id'],
            tappedTagId: json['tapped_tag_id'],
          ));
          break;
        case 'match':
          _eventController.add(MatchConfirmedEvent(
            sessionId: json['session_id'],
            chatSessionId: json['chat_session_id'],
          ));
          break;
      }
    } else if (topic.contains('/chat/') && topic.endsWith('/message')) {
      final sessionId = _extractSessionIdFromChatTopic(topic);
      if (sessionId != null) {
        _eventController.add(ChatMessageEvent(
          sessionId: sessionId,
          senderId: json['sender_id'] ?? '',
          content: json['content'] ?? '',
          timestamp: DateTime.tryParse(json['timestamp'] ?? '') ?? DateTime.now(),
        ));
      }
    } else if (topic.contains('/chat/') && topic.endsWith('/wipe')) {
      final sessionId = _extractSessionIdFromChatTopic(topic);
      if (sessionId != null) {
        _eventController.add(WipeEvent(sessionId: sessionId));
      }
    }
  }

  String? _extractSessionIdFromChatTopic(String topic) {
    // antitinder/chat/{session_id}/message
    final parts = topic.split('/');
    return parts.length >= 3 ? parts[2] : null;
  }

  // ── Helpers ──────────────────────────────────────────────────────────────

  void _subscribe(String topic) {
    if (!_subscribedTopics.contains(topic)) {
      _client?.subscribe(topic, MqttQos.atLeastOnce);
      _subscribedTopics.add(topic);
      _logger.d('MQTT Subscribe: $topic');
    }
  }

  void _unsubscribe(String topic) {
    _client?.unsubscribe(topic);
    _subscribedTopics.remove(topic);
  }

  bool get isConnected =>
      _client?.connectionStatus?.state == MqttConnectionState.connected;

  void disconnect() {
    _client?.disconnect();
    _eventController.close();
  }
}
