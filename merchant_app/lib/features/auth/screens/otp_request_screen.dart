import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../core/api/api_client.dart';
import '../../../core/auth/social_auth_service.dart';
import '../../../core/storage/secure_storage.dart';

// ─────────────────────────────────────────────────────────────────────────────
// OTP REQUEST
// ─────────────────────────────────────────────────────────────────────────────

class MerchantOTPRequestScreen extends ConsumerStatefulWidget {
  const MerchantOTPRequestScreen({super.key});

  @override
  ConsumerState<MerchantOTPRequestScreen> createState() =>
      _MerchantOTPRequestScreenState();
}

class _MerchantOTPRequestScreenState
    extends ConsumerState<MerchantOTPRequestScreen> {
  final _phoneController = TextEditingController();
  bool _isLoading = false;
  String? _error;

  Future<void> _send() async {
    final phone = _phoneController.text.trim();
    if (phone.length < 8) {
      setState(() => _error = 'Inserisci un numero valido');
      return;
    }
    setState(() { _isLoading = true; _error = null; });
    try {
      await ref.read(merchantApiProvider).requestOTP(phone);
      if (mounted) context.pushNamed('otp_verify', extra: phone);
    } catch (_) {
      setState(() => _error = 'Errore invio OTP.');
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  Future<void> _socialLogin(String provider) async {
    setState(() { _isLoading = true; _error = null; });
    try {
      final token = provider == 'google'
          ? await SocialAuthService.signInWithGoogle()
          : await SocialAuthService.signInWithApple();
      if (token == null) return; // utente ha annullato

      final result = await ref.read(merchantApiProvider).socialLogin(provider, token);
      await SecureStorage.saveTokens(
        accessToken: result['access'],
        refreshToken: result['refresh'],
      );
      if (mounted) context.goNamed('dashboard');
    } catch (e) {
      setState(() => _error = 'Accesso non riuscito. Riprova.');
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  @override
  void dispose() { _phoneController.dispose(); super.dispose(); }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF0A0A1A),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 32),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const SizedBox(height: 60),
              // Brand merchant
              Row(children: [
                Container(
                  width: 44, height: 44,
                  decoration: BoxDecoration(
                    gradient: const LinearGradient(
                        colors: [Color(0xFFFF6B35), Color(0xFFFFD700)]),
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: const Icon(Icons.store, color: Colors.white, size: 24),
                ),
                const SizedBox(width: 12),
                const Text('wid\nmerchant',
                  style: TextStyle(color: Colors.white, fontSize: 18,
                      fontWeight: FontWeight.w800, height: 1.2)),
              ]).animate().fadeIn(duration: 500.ms),
              const SizedBox(height: 52),
              const Text('Accedi al\npannello merchant',
                style: TextStyle(color: Colors.white, fontSize: 30,
                    fontWeight: FontWeight.w800, height: 1.2),
              ).animate().slideX(begin: -0.2, duration: 400.ms),
              const SizedBox(height: 8),
              Text('Numero di telefono del tuo account business',
                style: TextStyle(color: Colors.white38, fontSize: 14)),
              const SizedBox(height: 40),
              // Input
              Container(
                decoration: BoxDecoration(
                  color: const Color(0xFF1C1C2E),
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(color: Colors.white10),
                ),
                child: Row(children: [
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 18),
                    decoration: const BoxDecoration(
                        border: Border(right: BorderSide(color: Colors.white10))),
                    child: const Text('🇮🇹 +39',
                        style: TextStyle(color: Colors.white70, fontSize: 15)),
                  ),
                  Expanded(child: TextField(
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
                    onSubmitted: (_) => _send(),
                  )),
                ]),
              ).animate().slideY(begin: 0.2, delay: 200.ms),
              if (_error != null) ...[
                const SizedBox(height: 10),
                Text(_error!, style: const TextStyle(color: Color(0xFFFF6B6B))),
              ],
              const SizedBox(height: 32),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  onPressed: _isLoading ? null : _send,
                  style: ElevatedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 18),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
                    backgroundColor: const Color(0xFFFF6B35),
                  ),
                  child: _isLoading
                      ? const SizedBox(width: 22, height: 22,
                          child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                      : const Text('Accedi →',
                          style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                ),
              ).animate().fadeIn(delay: 300.ms),

              const SizedBox(height: 24),
              Row(children: [
                const Expanded(child: Divider(color: Colors.white10)),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  child: Text('oppure', style: TextStyle(color: Colors.white38, fontSize: 13)),
                ),
                const Expanded(child: Divider(color: Colors.white10)),
              ]),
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
            ],
          ),
        ),
      ),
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
}

// ─────────────────────────────────────────────────────────────────────────────
// OTP VERIFY
// ─────────────────────────────────────────────────────────────────────────────

class MerchantOTPVerifyScreen extends ConsumerStatefulWidget {
  final String phoneNumber;
  const MerchantOTPVerifyScreen({super.key, required this.phoneNumber});

  @override
  ConsumerState<MerchantOTPVerifyScreen> createState() =>
      _MerchantOTPVerifyScreenState();
}

class _MerchantOTPVerifyScreenState
    extends ConsumerState<MerchantOTPVerifyScreen> {
  final List<TextEditingController> _c = List.generate(6, (_) => TextEditingController());
  final List<FocusNode> _fn = List.generate(6, (_) => FocusNode());
  bool _isLoading = false;
  String? _error;
  int _cooldown = 30;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (_cooldown == 0) t.cancel();
      else setState(() => _cooldown--);
    });
    WidgetsBinding.instance.addPostFrameCallback((_) => _fn[0].requestFocus());
  }

  String get _code => _c.map((c) => c.text).join();

  Future<void> _verify() async {
    if (_code.length < 6) { setState(() => _error = 'Codice incompleto'); return; }
    setState(() { _isLoading = true; _error = null; });
    try {
      final res = await ref.read(merchantApiProvider).verifyOTP(widget.phoneNumber, _code);
      await SecureStorage.saveTokens(
          accessToken: res['access'], refreshToken: res['refresh']);
      if (mounted) context.goNamed('dashboard');
    } catch (_) {
      setState(() => _error = 'Codice errato o scaduto.');
      for (final c in _c) c.clear();
      _fn[0].requestFocus();
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  @override
  void dispose() {
    for (final c in _c) c.dispose();
    for (final f in _fn) f.dispose();
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF0A0A1A),
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios, color: Colors.white54),
          onPressed: () => context.pop(),
        ),
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 32),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const SizedBox(height: 20),
              const Text('Inserisci il\ncodice ricevuto',
                style: TextStyle(color: Colors.white, fontSize: 30,
                    fontWeight: FontWeight.w800, height: 1.2)),
              const SizedBox(height: 10),
              Text('Inviato a ${widget.phoneNumber}',
                style: TextStyle(color: Colors.white38, fontSize: 14)),
              const SizedBox(height: 48),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: List.generate(6, (i) => SizedBox(
                  width: 48, height: 60,
                  child: TextField(
                    controller: _c[i],
                    focusNode: _fn[i],
                    textAlign: TextAlign.center,
                    keyboardType: TextInputType.number,
                    maxLength: 1,
                    inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                    style: const TextStyle(color: Colors.white, fontSize: 24, fontWeight: FontWeight.w800),
                    decoration: InputDecoration(
                      counterText: '',
                      filled: true,
                      fillColor: const Color(0xFF1C1C2E),
                      border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(16),
                          borderSide: BorderSide.none),
                      focusedBorder: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(16),
                          borderSide: const BorderSide(color: Color(0xFFFF6B35), width: 2)),
                    ),
                    onChanged: (val) {
                      if (val.isNotEmpty && i < 5) _fn[i + 1].requestFocus();
                      if (_code.length == 6) _verify();
                      setState(() {});
                    },
                  ),
                )),
              ),
              if (_error != null) ...[
                const SizedBox(height: 16),
                Center(child: Text(_error!,
                    style: const TextStyle(color: Color(0xFFFF6B6B)))),
              ],
              const SizedBox(height: 40),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  onPressed: (_isLoading || _code.length < 6) ? null : _verify,
                  style: ElevatedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 18),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
                    backgroundColor: const Color(0xFFFF6B35),
                  ),
                  child: _isLoading
                      ? const SizedBox(width: 22, height: 22,
                          child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                      : const Text('Accedi →',
                          style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                ),
              ),
              const SizedBox(height: 20),
              Center(child: TextButton(
                onPressed: _cooldown == 0 ? () async {
                  await ref.read(merchantApiProvider).requestOTP(widget.phoneNumber);
                  setState(() => _cooldown = 30);
                } : null,
                child: Text(
                  _cooldown > 0 ? 'Rinvia tra $_cooldown s' : 'Rinvia codice',
                  style: TextStyle(
                    color: _cooldown == 0 ? const Color(0xFFFF6B35) : Colors.white24),
                ),
              )),
            ],
          ),
        ),
      ),
    );
  }
}
