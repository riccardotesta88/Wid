import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../core/api/api_client.dart';
import '../../../core/storage/secure_storage.dart';

class OTPVerifyScreen extends ConsumerStatefulWidget {
  final String phoneNumber;
  const OTPVerifyScreen({super.key, required this.phoneNumber});

  @override
  ConsumerState<OTPVerifyScreen> createState() => _OTPVerifyScreenState();
}

class _OTPVerifyScreenState extends ConsumerState<OTPVerifyScreen> {
  // 6 controller, uno per cifra
  final List<TextEditingController> _controllers =
      List.generate(6, (_) => TextEditingController());
  final List<FocusNode> _focusNodes = List.generate(6, (_) => FocusNode());

  bool _isLoading = false;
  String? _errorMsg;
  int _resendCooldown = 30;
  Timer? _cooldownTimer;

  @override
  void initState() {
    super.initState();
    _startCooldown();
    // Focus automatico sul primo campo
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _focusNodes[0].requestFocus();
    });
  }

  void _startCooldown() {
    _cooldownTimer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (_resendCooldown == 0) {
        t.cancel();
      } else {
        setState(() => _resendCooldown--);
      }
    });
  }

  String get _enteredCode =>
      _controllers.map((c) => c.text).join();

  Future<void> _verify() async {
    if (_enteredCode.length < 6) {
      setState(() => _errorMsg = 'Inserisci tutte e 6 le cifre');
      return;
    }

    setState(() {
      _isLoading = true;
      _errorMsg = null;
    });

    try {
      final result = await ref.read(apiClientProvider).verifyOTP(
            widget.phoneNumber,
            _enteredCode,
          );

      await SecureStorage.saveTokens(
        accessToken: result['access'],
        refreshToken: result['refresh'],
      );

      // Salva userId se presente nei dati
      // (il backend può aggiungerlo al token payload)

      if (mounted) context.goNamed('radar');
    } catch (e) {
      setState(() => _errorMsg = 'Codice errato o scaduto. Riprova.');
      // Reset campi
      for (final c in _controllers) {
        c.clear();
      }
      _focusNodes[0].requestFocus();
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  Future<void> _resendOTP() async {
    if (_resendCooldown > 0) return;
    try {
      await ref.read(apiClientProvider).requestOTP(widget.phoneNumber);
      setState(() => _resendCooldown = 30);
      _startCooldown();
    } catch (_) {}
  }

  @override
  void dispose() {
    for (final c in _controllers) c.dispose();
    for (final f in _focusNodes) f.dispose();
    _cooldownTimer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF0F0F23),
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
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

              const Text(
                'Inserisci il\ncodice ricevuto',
                style: TextStyle(
                  color: Colors.white,
                  fontSize: 32,
                  fontWeight: FontWeight.w800,
                  height: 1.2,
                ),
              ).animate().slideX(begin: -0.2, duration: 400.ms),

              const SizedBox(height: 10),

              Text(
                'Inviato a ${widget.phoneNumber}',
                style: TextStyle(color: Colors.white38, fontSize: 15),
              ).animate().fadeIn(delay: 100.ms),

              const SizedBox(height: 48),

              // Griglia OTP 6 cifre
              _buildOtpGrid().animate().slideY(begin: 0.2, delay: 200.ms),

              if (_errorMsg != null) ...[
                const SizedBox(height: 16),
                Center(
                  child: Text(
                    _errorMsg!,
                    style: const TextStyle(color: Color(0xFFFF6B6B), fontSize: 14),
                  ).animate().shakeX(),
                ),
              ],

              const SizedBox(height: 40),

              // Bottone verifica
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  onPressed: (_isLoading || _enteredCode.length < 6)
                      ? null
                      : _verify,
                  style: ElevatedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 18),
                    shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(20)),
                  ),
                  child: _isLoading
                      ? const SizedBox(
                          width: 22,
                          height: 22,
                          child: CircularProgressIndicator(
                              strokeWidth: 2, color: Colors.white),
                        )
                      : const Text(
                          'Accedi →',
                          style: TextStyle(
                              fontSize: 17, fontWeight: FontWeight.w700),
                        ),
                ),
              ).animate().fadeIn(delay: 300.ms),

              const SizedBox(height: 24),

              // Reinvia codice
              Center(
                child: TextButton(
                  onPressed: _resendCooldown == 0 ? _resendOTP : null,
                  child: Text(
                    _resendCooldown > 0
                        ? 'Rinvia tra $_resendCooldown secondi'
                        : 'Non hai ricevuto il codice? Rinvia',
                    style: TextStyle(
                      color: _resendCooldown == 0
                          ? const Color(0xFF6C63FF)
                          : Colors.white24,
                      fontSize: 14,
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildOtpGrid() {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: List.generate(6, (i) => _OtpCell(
        controller: _controllers[i],
        focusNode: _focusNodes[i],
        onChanged: (val) {
          if (val.isNotEmpty && i < 5) {
            _focusNodes[i + 1].requestFocus();
          }
          // Auto-submit quando tutti i campi sono pieni
          if (_enteredCode.length == 6) _verify();
          setState(() {});
        },
        onBackspace: () {
          if (i > 0) {
            _controllers[i - 1].clear();
            _focusNodes[i - 1].requestFocus();
          }
        },
      )),
    );
  }
}

class _OtpCell extends StatelessWidget {
  final TextEditingController controller;
  final FocusNode focusNode;
  final ValueChanged<String> onChanged;
  final VoidCallback onBackspace;

  const _OtpCell({
    required this.controller,
    required this.focusNode,
    required this.onChanged,
    required this.onBackspace,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 48,
      height: 60,
      child: RawKeyboardListener(
        focusNode: FocusNode(),
        onKey: (event) {
          if (event is RawKeyDownEvent &&
              event.logicalKey == LogicalKeyboardKey.backspace &&
              controller.text.isEmpty) {
            onBackspace();
          }
        },
        child: TextField(
          controller: controller,
          focusNode: focusNode,
          textAlign: TextAlign.center,
          keyboardType: TextInputType.number,
          maxLength: 1,
          inputFormatters: [FilteringTextInputFormatter.digitsOnly],
          style: const TextStyle(
            color: Colors.white,
            fontSize: 24,
            fontWeight: FontWeight.w800,
          ),
          decoration: InputDecoration(
            counterText: '',
            filled: true,
            fillColor: const Color(0xFF1A1A2E),
            border: OutlineInputBorder(
              borderRadius: BorderRadius.circular(16),
              borderSide: BorderSide.none,
            ),
            focusedBorder: OutlineInputBorder(
              borderRadius: BorderRadius.circular(16),
              borderSide: const BorderSide(color: Color(0xFF6C63FF), width: 2),
            ),
          ),
          onChanged: onChanged,
        ),
      ),
    );
  }
}
