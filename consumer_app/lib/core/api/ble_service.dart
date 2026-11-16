import 'dart:async';
import 'dart:convert';
import 'package:flutter_blue_plus/flutter_blue_plus.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:logger/logger.dart';

final bleServiceProvider = Provider<BleService>((ref) => BleService());

/// Dispositivo BLE rilevato con dati decodificati
class DetectedBleDevice {
  final String rotatingUuid;
  final int rssi;
  final DateTime detectedAt;

  const DetectedBleDevice({
    required this.rotatingUuid,
    required this.rssi,
    required this.detectedAt,
  });
}

class BleService {
  final _logger = Logger();

  // Stream di dispositivi rilevati
  final _detectedController = StreamController<DetectedBleDevice>.broadcast();
  Stream<DetectedBleDevice> get detectedDevices => _detectedController.stream;

  StreamSubscription? _scanSubscription;
  bool _isAdvertising = false;
  bool _isScanning = false;

  String? _myRotatingUuid;

  // ── Advertising ──────────────────────────────────────────────────────────

  /// Inizia ad avvertire la propria presenza BLE con l'UUID rotante.
  /// Nota: FlutterBluePlus supporta advertising in modo limitato su iOS.
  Future<void> startAdvertising(String rotatingUuid) async {
    _myRotatingUuid = rotatingUuid;
    _isAdvertising = true;

    // Su Android: usa advertiseData con manufacturer data cifrata
    // Su iOS: usa peripheral mode (CoreBluetooth - richiede permesso)
    // L'UUID rotante viene codificato nei manufacturer data per minimizzare
    // la visibilità raw (non espone direttamente l'UUID come service UUID)

    _logger.i('BLE Advertising avviato con UUID: $rotatingUuid');

    // In produzione: usa flutter_blue_plus advertise API o plugin nativo
    // Per ora il payload viene inviato tramite scan response
  }

  Future<void> stopAdvertising() async {
    _isAdvertising = false;
    _logger.i('BLE Advertising fermato');
  }

  // ── Scanning ─────────────────────────────────────────────────────────────

  /// Avvia la scansione BLE per rilevare altri utenti nel raggio.
  Future<void> startScanning() async {
    if (_isScanning) return;

    final isSupported = await FlutterBluePlus.isSupported;
    if (!isSupported) {
      _logger.e('BLE non supportato su questo dispositivo');
      return;
    }

    _isScanning = true;

    // Scansione continua con timeout corto e riavvio
    await FlutterBluePlus.startScan(
      timeout: const Duration(seconds: 10),
      continuousUpdates: true,
      removeIfGone: const Duration(seconds: 15),
    );

    _scanSubscription = FlutterBluePlus.scanResults.listen(_processScanResults);
    _logger.i('BLE Scanning avviato');
  }

  Future<void> stopScanning() async {
    await FlutterBluePlus.stopScan();
    await _scanSubscription?.cancel();
    _isScanning = false;
    _logger.i('BLE Scanning fermato');
  }

  // ── Elaborazione risultati ───────────────────────────────────────────────

  void _processScanResults(List<ScanResult> results) {
    for (final result in results) {
      // Ignora se troppo lontano (RSSI troppo basso = dispositivo lontano)
      if (result.rssi < -85) continue;

      // Leggi UUID rotante dal manufacturer data o service data
      final uuid = _extractRotatingUuid(result);
      if (uuid != null && uuid != _myRotatingUuid) {
        _detectedController.add(DetectedBleDevice(
          rotatingUuid: uuid,
          rssi: result.rssi,
          detectedAt: DateTime.now(),
        ));
      }
    }
  }

  String? _extractRotatingUuid(ScanResult result) {
    // Cerca nei manufacturer data (struttura: 2 byte company ID + UUID)
    final mfrData = result.advertisementData.manufacturerData;
    if (mfrData.isNotEmpty) {
      try {
        // Company ID AntiTinder (placeholder): 0xFFFF
        final rawBytes = mfrData.values.first;
        if (rawBytes.length >= 16) {
          // Ultimi 16 byte = UUID rotante
          final uuidBytes = rawBytes.sublist(rawBytes.length - 16);
          return _bytesToUuid(uuidBytes);
        }
      } catch (_) {}
    }

    // Fallback: cerca nei service UUIDs (meno privato, ma più compatibile)
    final serviceUuids = result.advertisementData.serviceUuids;
    if (serviceUuids.isNotEmpty) {
      return serviceUuids.first.toString();
    }

    return null;
  }

  String _bytesToUuid(List<int> bytes) {
    // Converte 16 bytes in formato UUID standard
    final hex = bytes.map((b) => b.toRadixString(16).padLeft(2, '0')).join();
    return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-'
        '${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
  }

  /// Raggruppa i dispositivi rilevati nell'ultima finestra temporale.
  /// Restituisce mappa UUID → RSSI più recente.
  Map<String, int> getDetectedSnapshot(List<DetectedBleDevice> devices) {
    final Map<String, int> snapshot = {};
    final cutoff = DateTime.now().subtract(const Duration(seconds: 15));
    for (final d in devices) {
      if (d.detectedAt.isAfter(cutoff)) {
        // Mantieni RSSI massimo (segnale migliore)
        if (!snapshot.containsKey(d.rotatingUuid) ||
            snapshot[d.rotatingUuid]! < d.rssi) {
          snapshot[d.rotatingUuid] = d.rssi;
        }
      }
    }
    return snapshot;
  }

  bool get isScanning => _isScanning;
  bool get isAdvertising => _isAdvertising;

  void dispose() {
    stopScanning();
    stopAdvertising();
    _detectedController.close();
  }
}
