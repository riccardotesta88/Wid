import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../storage/secure_storage.dart';

const String _baseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://localhost:8000/api/v1',
);

final apiClientProvider = Provider<ApiClient>((ref) => ApiClient());

class ApiClient {
  late final Dio _dio;

  ApiClient() {
    _dio = Dio(BaseOptions(
      baseUrl: _baseUrl,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 15),
      headers: {'Content-Type': 'application/json'},
    ));

    _dio.interceptors.addAll([
      _AuthInterceptor(),
      LogInterceptor(requestBody: true, responseBody: true),
    ]);
  }

  // ── AUTH ────────────────────────────────────────────────────────────────
  Future<void> requestOTP(String phoneNumber) async {
    await _dio.post('/users/auth/otp/request/', data: {'phone_number': phoneNumber});
  }

  Future<Map<String, dynamic>> verifyOTP(String phone, String code) async {
    final res = await _dio.post('/users/auth/otp/verify/',
        data: {'phone_number': phone, 'otp_code': code});
    return res.data;
  }

  /// provider: 'google' | 'apple' | 'facebook' (ADR-0011).
  Future<Map<String, dynamic>> socialLogin(String provider, String token) async {
    final res = await _dio.post('/users/auth/social/',
        data: {'provider': provider, 'token': token});
    return res.data;
  }

  Future<void> logout() async {
    final refresh = await SecureStorage.getRefreshToken();
    if (refresh != null) {
      await _dio.post('/auth/token/logout/', data: {'refresh': refresh});
    }
  }

  // ── UTENTE ──────────────────────────────────────────────────────────────
  Future<Map<String, dynamic>> getMe() async {
    final res = await _dio.get('/users/me/');
    return res.data;
  }

  Future<Map<String, dynamic>> updateProfile(Map<String, dynamic> data) async {
    final res = await _dio.put('/users/me/', data: data);
    return res.data;
  }

  Future<List<dynamic>> getTags({String? category}) async {
    final res = await _dio.get('/users/tags/',
        queryParameters: category != null ? {'category': category} : null);
    return res.data as List;
  }

  Future<Map<String, dynamic>> toggleRadar() async {
    final res = await _dio.post('/users/radar/toggle/');
    return res.data;
  }

  // ── RADAR ───────────────────────────────────────────────────────────────
  Future<Map<String, dynamic>> rotateUUID() async {
    final res = await _dio.post('/radar/uuid/rotate/');
    return res.data;
  }

  Future<Map<String, dynamic>> sendHandshake({
    required String myUuid,
    required List<String> detectedUuids,
    Map<String, int>? rssiMap,
  }) async {
    final res = await _dio.post('/radar/handshake/', data: {
      'my_uuid': myUuid,
      'detected_uuids': detectedUuids,
      'rssi_map': rssiMap ?? {},
    });
    return res.data;
  }

  Future<Map<String, dynamic>> tapTag(String sessionId, String tagId) async {
    final res = await _dio.post('/radar/session/$sessionId/tap/',
        data: {'tag_id': tagId});
    return res.data;
  }

  // ── CHAT ────────────────────────────────────────────────────────────────
  Future<List<dynamic>> getActiveSessions() async {
    final res = await _dio.get('/chat/sessions/');
    return res.data['sessions'] as List;
  }

  Future<Map<String, dynamic>> getChatSession(String sessionId) async {
    final res = await _dio.get('/chat/session/$sessionId/');
    return res.data;
  }

  Future<Map<String, dynamic>> sendMessage(String sessionId, String content) async {
    final res = await _dio.post('/chat/session/$sessionId/send/',
        data: {'content': content});
    return res.data;
  }

  Future<void> wipeSession(String sessionId) async {
    await _dio.delete('/chat/session/$sessionId/wipe/');
  }

  Future<void> updateBLECopresence(String sessionId, double minutes) async {
    await _dio.post('/chat/session/$sessionId/ble-update/',
        data: {'minutes': minutes});
  }

  // ── NOTIFICHE ───────────────────────────────────────────────────────────
  Future<void> registerDeviceToken(String token, String platform) async {
    await _dio.post('/notifications/device/register/',
        data: {'token': token, 'platform': platform});
  }

  Future<Map<String, dynamic>> getMQTTConfig() async {
    final res = await _dio.get('/notifications/mqtt/status/');
    return res.data;
  }

  // ── MERCHANT / COUPON ────────────────────────────────────────────────────
  Future<Map<String, dynamic>> generateCoupon(String merchantId, {String? offerId}) async {
    final res = await _dio.post('/merchant/coupon/generate/', data: {
      'merchant_id': merchantId,
      if (offerId != null) 'offer_id': offerId,
    });
    return res.data;
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// INTERCEPTOR — Aggiunge JWT e gestisce refresh automatico
// ─────────────────────────────────────────────────────────────────────────────

class _AuthInterceptor extends Interceptor {
  @override
  Future<void> onRequest(
      RequestOptions options, RequestInterceptorHandler handler) async {
    // Endpoint pubblici — skip auth
    const publicPaths = ['/users/auth/', '/auth/token/'];
    final isPublic = publicPaths.any((p) => options.path.contains(p));

    if (!isPublic) {
      final token = await SecureStorage.getAccessToken();
      if (token != null) {
        options.headers['Authorization'] = 'Bearer $token';
      }
    }
    handler.next(options);
  }

  @override
  Future<void> onError(DioException err, ErrorInterceptorHandler handler) async {
    if (err.response?.statusCode == 401) {
      // Prova a fare il refresh del token
      final refreshToken = await SecureStorage.getRefreshToken();
      if (refreshToken != null) {
        try {
          final dio = Dio();
          final res = await dio.post('$_baseUrl/auth/token/refresh/',
              data: {'refresh': refreshToken});
          final newAccess = res.data['access'];
          await SecureStorage.saveTokens(
              accessToken: newAccess, refreshToken: refreshToken);

          // Riprova la richiesta originale
          err.requestOptions.headers['Authorization'] = 'Bearer $newAccess';
          final retry = await dio.fetch(err.requestOptions);
          return handler.resolve(retry);
        } catch (_) {
          await SecureStorage.clearTokens();
        }
      }
    }
    handler.next(err);
  }
}
