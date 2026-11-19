import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../core/api/api_client.dart';
import '../../../core/auth/social_auth_service.dart';
import '../../../core/storage/secure_storage.dart';

class OTPRequestScreen extends ConsumerStatefulWidget {
  const OTPRequestScreen({super.key});

  @override
  ConsumerState<OTPRequestScreen> createState() => _OTPRequestScreenState();
}

class _OTPRequestScreenState extends ConsumerState<OTPRequestScreen> {
  final _phoneController = TextEditingController();
  bool _isLoading = false;
  String? _errorMsg;

  Future<void> _sendOTP() async {
    final phone = _phoneController.text.trim();
    if (phone.length < 8) {
      setState(() => _errorMsg = 'Inserisci un numero valido');
      return;
    }

    setState(() {
      _isLoading = true;
      _errorMsg = null;
    });

    try {
      await ref.read(apiClientProvider).requestOTP(phone);
      if (mounted) context.pushNamed('otp_verify', extra: phone);
    } catch (e) {
      setState(() => _errorMsg = 'Errore invio OTP. Riprova.');
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  Future<void> _socialLogin(String provider) async {
    setState(() { _isLoading = true; _errorMsg = null; });
    try {
      final token = provider == 'google'
          ? await SocialAuthService.signInWithGoogle()
          : await SocialAuthService.signInWithApple();
      if (token == null) return; // utente ha annullato

      final result = await ref.read(apiClientProvider).socialLogin(provider, token);
      await SecureStorage.saveTokens(
        accessToken: result['access'],
        refreshToken: result['refresh'],
      );
      if (mounted) context.goNamed('radar');
    } catch (e) {
      setState(() => _errorMsg = 'Accesso non riuscito. Riprova.');
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  @override
  void dispose() {
    _phoneController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF0F0F23),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 32),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const SizedBox(height: 60),

              // Logo / Brand
              _buildBrand().animate().fadeIn(duration: 600.ms),

              const SizedBox(height: 56),

              // Titolo
              const Text(
                'Il tuo numero\ndi telefono',
                style: TextStyle(
                  color: Colors.white,
                  fontSize: 32,
                  fontWeight: FontWeight.w800,
                  height: 1.2,
                ),
              ).animate().slideX(begin: -0.2, duration: 500.ms, delay: 100.ms),

              const SizedBox(height: 8),

              Text(
                'Ti mandiamo un codice. Nessun dato salvato.',
                style: TextStyle(color: Colors.white38, fontSize: 15),
              ).animate().fadeIn(delay: 200.ms),

              const SizedBox(height: 40),

              // Input telefono
              _buildPhoneInput().animate().slideY(begin: 0.2, delay: 300.ms),

              if (_errorMsg != null) ...[
                const SizedBox(height: 12),
                Text(_errorMsg!, style: const TextStyle(color: Color(0xFFFF6B6B))),
              ],

              const SizedBox(height: 32),

              // Bottone invia
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  onPressed: _isLoading ? null : _sendOTP,
                  style: ElevatedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 18),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(20),
                    ),
                    backgroundColor: const Color(0xFF6C63FF),
                  ),
                  child: _isLoading
                      ? const SizedBox(
                          width: 22,
                          height: 22,
                          child: CircularProgressIndicator(
                              strokeWidth: 2, color: Colors.white),
                        )
                      : const Text(
                          'Invia codice →',
                          style: TextStyle(
                              fontSize: 17, fontWeight: FontWeight.w700),
                        ),
                ),
              ).animate().fadeIn(delay: 400.ms),

              const SizedBox(height: 24),

              Row(
                children: [
                  const Expanded(child: Divider(color: Colors.white10)),
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 12),
                    child: Text('oppure', style: TextStyle(color: Colors.white38, fontSize: 13)),
                  ),
                  const Expanded(child: Divider(color: Colors.white10)),
                ],
              ),

              const SizedBox(height: 20),

              _buildSocialButton(
                label: 'Continua con Google',
                icon: Icons.g_mobiledata,
                onTap: _isLoading ? null : () => _socialLogin('google'),
              ),
              const SizedBox(height: 12),
              _buildSocialButton(
                label: 'Continua con Apple',
                icon: Icons.apple,
                onTap: _isLoading ? null : () => _socialLogin('apple'),
              ),

              const Spacer(),

              // Note privacy
              Center(
                child: Text(
                  '🔒  Numero non condiviso, mai.',
                  style: TextStyle(color: Colors.white24, fontSize: 12),
                ),
              ),
              const SizedBox(height: 24),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildBrand() {
    return Row(
      children: [
        Container(
          width: 44,
          height: 44,
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              colors: [Color(0xFF6C63FF), Color(0xFF00D4FF)],
            ),
            borderRadius: BorderRadius.circular(14),
          ),
          child: const Icon(Icons.radar, color: Colors.white, size: 24),
        ),
        const SizedBox(width: 12),
        const Text(
          'wid',
          style: TextStyle(
            color: Colors.white,
            fontSize: 22,
            fontWeight: FontWeight.w800,
            letterSpacing: 0.5,
          ),
        ),
      ],
    );
  }

  Widget _buildSocialButton({
    required String label,
    required IconData icon,
    required VoidCallback? onTap,
  }) {
    return SizedBox(
      width: double.infinity,
      child: OutlinedButton.icon(
        onPressed: onTap,
        icon: Icon(icon, color: Colors.white70),
        label: Text(label, style: const TextStyle(color: Colors.white70, fontSize: 15)),
        style: OutlinedButton.styleFrom(
          padding: const EdgeInsets.symmetric(vertical: 14),
          side: const BorderSide(color: Colors.white10),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        ),
      ),
    );
  }

  Widget _buildPhoneInput() {
    return Container(
      decoration: BoxDecoration(
        color: const Color(0xFF1A1A2E),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: Colors.white10),
      ),
      child: Row(
        children: [
          // Prefisso paese
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 18),
            decoration: const BoxDecoration(
              border: Border(right: BorderSide(color: Colors.white10)),
            ),
            child: const Text(
              '🇮🇹 +39',
              style: TextStyle(color: Colors.white70, fontSize: 15),
            ),
          ),
          Expanded(
            child: TextField(
              controller: _phoneController,
              keyboardType: TextInputType.phone,
              inputFormatters: [FilteringTextInputFormatter.digitsOnly],
              style: const TextStyle(color: Colors.white, fontSize: 17),
              decoration: InputDecoration(
                border: InputBorder.none,
                contentPadding: const EdgeInsets.symmetric(horizontal: 16),
                hintText: '3xx xxx xxxx',
                hintStyle: TextStyle(color: Colors.white24),
              ),
              onSubmitted: (_) => _sendOTP(),
            ),
          ),
        ],
      ),
    );
  }
}
