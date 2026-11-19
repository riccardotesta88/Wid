import 'dart:async';
import 'dart:convert';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:mqtt_client/mqtt_client.dart';
import 'package:mqtt_client/mqtt_server_client.dart';
import 'package:logger/logger.dart';

final merchantMqttProvider =
    Provider<MerchantMqttService>((ref) => MerchantMqttService());

final merchantMqttEventProvider =
    StreamProvider<MerchantMqttEvent>((ref) {
  return ref.watch(merchantMqttProvider).eventStream;
});

// ─────────────────────────────────────────────────────────────────────────────
// EVENTI MQTT MERCHANT
// ─────────────────────────────────────────────────────────────────────────────

abstract class MerchantMqttEvent {}

/// Ricevuto quando un coupon viene validato con successo
class CouponValidatedEvent extends MerchantMqttEvent {
  final String couponId;
  final double receiptValue;
  final double commissionCharged;
  CouponValidatedEvent({
    required this.couponId,
    required this.receiptValue,
    required this.commissionCharged,
  });
}

/// Saldo wallet sceso sotto la soglia di blocco
class WalletLowEvent extends MerchantMqttEvent {
  final double balance;
  WalletLowEvent({required this.balance});
}

/// Conferma che l'offerta lampo è stata ricevuta dai lead
class FlashOfferAckEvent extends MerchantMqttEvent {
  final String offerId;
  final int notifiedCount;
  FlashOfferAckEvent({required this.offerId, required this.notifiedCount});
}

// ─────────────────────────────────────────────────────────────────────────────
// MERCHANT MQTT SERVICE
// ─────────────────────────────────────────────────────────────────────────────

class MerchantMqttService {
  static const _host = String.fromEnvironment('MQTT_HOST', defaultValue: 'localhost');
  static const _port = 1883;
  static const _user = 'wid';
  static const _pass = 'mqtt_pass';

  MqttServerClient? _client;
  final _logger = Logger();
  final _eventController = StreamController<MerchantMqttEvent>.broadcast();
  Stream<MerchantMqttEvent> get eventStream => _eventController.stream;

  String? _merchantId;

  Future<bool> connect(String merchantId) async {
    _merchantId = merchantId;
    final clientId = 'merchant_${merchantId}_${DateTime.now().millisecondsSinceEpoch}';

    _client = MqttServerClient.withPort(_host, clientId, _port);
    _client!.keepAlivePeriod = 60;
    _client!.autoReconnect = true;
    _client!.logging(on: false);

    final connMsg = MqttConnectMessage()
        .withClientIdentifier(clientId)
        .authenticateAs(_user, _pass)
        .startClean()
        .withWillQos(MqttQos.atLeastOnce);
    _client!.connectionMessage = connMsg;

    try {
      await _client!.connect();
      _setupListener();
      _subscribeMerchantTopics(merchantId);
      _logger.i('Merchant MQTT connesso: $clientId');
      return true;
    } catch (e) {
      _logger.e('Merchant MQTT errore: $e');
      return false;
    }
  }

  void _subscribeMerchantTopics(String merchantId) {
    // Topic specifici per questo merchant
    _subscribe('wid/merchant/$merchantId/coupon/validated');
    _subscribe('wid/merchant/$merchantId/wallet/low');
    _subscribe('wid/merchant/$merchantId/flash/ack');
  }

  void _setupListener() {
    _client!.updates!.listen((messages) {
      for (final msg in messages) {
        final payload = (msg.payload as MqttPublishMessage).payload.message;
        final json = Map<String, dynamic>.from(
          jsonDecode(utf8.decode(payload)) as Map,
        );
        _parseAndEmit(msg.topic, json);
      }
    });
  }

  void _parseAndEmit(String topic, Map<String, dynamic> json) {
    if (topic.contains('/coupon/validated')) {
      _eventController.add(CouponValidatedEvent(
        couponId: json['coupon_id'] ?? '',
        receiptValue: (json['receipt_value'] as num?)?.toDouble() ?? 0,
        commissionCharged: (json['commission_charged'] as num?)?.toDouble() ?? 0,
      ));
    } else if (topic.contains('/wallet/low')) {
      _eventController.add(WalletLowEvent(
        balance: (json['balance'] as num?)?.toDouble() ?? 0,
      ));
    } else if (topic.contains('/flash/ack')) {
      _eventController.add(FlashOfferAckEvent(
        offerId: json['offer_id'] ?? '',
        notifiedCount: json['notified_count'] as int? ?? 0,
      ));
    }
  }

  void _subscribe(String topic) {
    _client?.subscribe(topic, MqttQos.atLeastOnce);
    _logger.d('Merchant MQTT subscribe: $topic');
  }

  bool get isConnected =>
      _client?.connectionStatus?.state == MqttConnectionState.connected;

  void disconnect() {
    _client?.disconnect();
    _eventController.close();
  }
}
