import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../storage/secure_storage.dart';

const String _baseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://localhost:8000/api/v1',
);

final merchantApiProvider = Provider<MerchantApiClient>((ref) => MerchantApiClient());

class MerchantApiClient {
  late final Dio _dio;

  MerchantApiClient() {
    _dio = Dio(BaseOptions(
      baseUrl: _baseUrl,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 15),
      headers: {'Content-Type': 'application/json'},
    ));
    _dio.interceptors.add(_MerchantAuthInterceptor());
  }

  // ── AUTH ────────────────────────────────────────────────────────────────
  Future<void> requestOTP(String phone) async {
    await _dio.post('/users/auth/otp/request/', data: {'phone_number': phone});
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

  // ── MERCHANT PROFILE ────────────────────────────────────────────────────
  Future<Map<String, dynamic>> getMerchantProfile() async {
    final res = await _dio.get('/merchant/profile/');
    return res.data;
  }

  Future<void> updateMerchantProfile(Map<String, dynamic> data) async {
    await _dio.put('/merchant/profile/', data: data);
  }

  // ── LEAD / DASHBOARD ────────────────────────────────────────────────────
  Future<Map<String, dynamic>> getNearbyLeads() async {
    final res = await _dio.get('/merchant/leads/');
    return res.data;
  }

  // ── WALLET ──────────────────────────────────────────────────────────────
  Future<Map<String, dynamic>> getWallet() async {
    final res = await _dio.get('/wallet/');
    return res.data;
  }

  Future<Map<String, dynamic>> createDepositIntent(double amountEur) async {
    final res = await _dio.post('/wallet/deposit/', data: {'amount_eur': amountEur});
    return res.data;
  }

  // ── FLASH OFFER ─────────────────────────────────────────────────────────
  Future<Map<String, dynamic>> createFlashOffer({
    required String title,
    required String description,
    required int discountPct,
    required int durationMinutes,
    int maxRedemptions = 20,
  }) async {
    final res = await _dio.post('/merchant/flash-offer/', data: {
      'title': title,
      'description': description,
      'discount_percentage': discountPct,
      'duration_minutes': durationMinutes,
      'max_redemptions': maxRedemptions,
    });
    return res.data;
  }

  // ── COUPON ──────────────────────────────────────────────────────────────
  /// Restituisce sempre l'esito (anche orange/red, HTTP 409/422) invece di lanciare eccezione.
  Future<Map<String, dynamic>> validateCoupon({
    required String qrPayload,
    required double receiptValue,
  }) async {
    final res = await _dio.post(
      '/merchant/coupon/validate/',
      data: {'qr_payload': qrPayload, 'receipt_value': receiptValue},
      options: Options(validateStatus: (s) => s != null && s < 500),
    );
    return Map<String, dynamic>.from(res.data as Map);
  }
}

class _MerchantAuthInterceptor extends Interceptor {
  @override
  Future<void> onRequest(
      RequestOptions options, RequestInterceptorHandler handler) async {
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
      final refresh = await SecureStorage.getRefreshToken();
      if (refresh != null) {
        try {
          final dio = Dio();
          final res = await dio.post('$_baseUrl/auth/token/refresh/',
              data: {'refresh': refresh});
          final newAccess = res.data['access'];
          await SecureStorage.saveTokens(
              accessToken: newAccess, refreshToken: refresh);
          err.requestOptions.headers['Authorization'] = 'Bearer $newAccess';
          final retry = await dio.fetch(err.requestOptions);
          return handler.resolve(retry);
        } catch (_) {
          await SecureStorage.clearAll();
        }
      }
    }
    handler.next(err);
  }
}
