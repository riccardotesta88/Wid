import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class SecureStorage {
  static const FlutterSecureStorage _storage = FlutterSecureStorage(
    aOptions: AndroidOptions(encryptedSharedPreferences: true),
    iOptions: IOSOptions(accessibility: KeychainAccessibility.first_unlock),
  );

  static const _keyAccess = 'access_token';
  static const _keyRefresh = 'refresh_token';
  static const _keyUserId = 'user_id';

  static Future<void> init() async {
    // Verifica integrità storage al lancio
  }

  static Future<void> saveTokens({
    required String accessToken,
    required String refreshToken,
  }) async {
    await _storage.write(key: _keyAccess, value: accessToken);
    await _storage.write(key: _keyRefresh, value: refreshToken);
  }

  static Future<String?> getAccessToken() async =>
      _storage.read(key: _keyAccess);

  static Future<String?> getRefreshToken() async =>
      _storage.read(key: _keyRefresh);

  static Future<void> saveUserId(String userId) async =>
      _storage.write(key: _keyUserId, value: userId);

  static Future<String?> getUserId() async =>
      _storage.read(key: _keyUserId);

  static Future<void> clearTokens() async {
    await _storage.delete(key: _keyAccess);
    await _storage.delete(key: _keyRefresh);
    await _storage.delete(key: _keyUserId);
  }
}
