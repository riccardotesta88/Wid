import 'package:google_sign_in/google_sign_in.dart';
import 'package:sign_in_with_apple/sign_in_with_apple.dart';

/// Wrapper sugli SDK nativi Google/Apple (ADR-0011). Ritorna il token da
/// inviare a `POST /users/auth/social/`, verificato sempre server-side.
class SocialAuthService {
  static final GoogleSignIn _google = GoogleSignIn(scopes: ['email']);

  /// null se l'utente annulla il flusso.
  static Future<String?> signInWithGoogle() async {
    final account = await _google.signIn();
    if (account == null) return null;
    final auth = await account.authentication;
    return auth.idToken;
  }

  static Future<void> signOutGoogle() => _google.signOut();

  /// null se l'utente annulla il flusso.
  static Future<String?> signInWithApple() async {
    try {
      final credential = await SignInWithApple.getAppleIDCredential(
        scopes: [AppleIDAuthorizationScopes.email],
      );
      return credential.identityToken;
    } on SignInWithAppleAuthorizationException catch (e) {
      if (e.code == AuthorizationErrorCode.canceled) return null;
      rethrow;
    }
  }
}
