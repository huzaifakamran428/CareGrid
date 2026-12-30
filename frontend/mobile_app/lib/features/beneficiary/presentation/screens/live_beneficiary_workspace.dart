import 'package:caregrid_mobile/core/widgets/header_surface.dart';
import 'package:caregrid_mobile/features/sponsor/presentation/screens/fundraising_donor_screen.dart';
import 'package:caregrid_mobile/core/widgets/caregrid_brand.dart';
import 'package:caregrid_mobile/core/widgets/caregrid_motion.dart';
import 'package:caregrid_mobile/features/ai_studio/presentation/screens/ai_studio.dart';
import 'dart:async';
import '../../../live_services/presentation/screens/live_services_screen.dart';
import 'live_dashboard.dart';
import 'package:flutter/material.dart';
import '../../../../app/theme/brand_tokens.dart';
import '../../../../core/network/mobile_api.dart';
import '../../../../core/widgets/caregrid_identity_card.dart';
import '../../../auth/presentation/screens/unified_auth_screen.dart';
import '../../../auth/domain/entities/portal_user.dart';

/// SP2-07 / SP2-08 / SP2-09: real beneficiary session; never falls back to demo records.
class LiveBeneficiaryWorkspace extends StatefulWidget {
  const LiveBeneficiaryWorkspace(
      {super.key, this.api, this.onDemoAuthenticated});
  final MobileApi? api;
  final ValueChanged<PortalUser>? onDemoAuthenticated;
  @override
  State<LiveBeneficiaryWorkspace> createState() =>
      _LiveBeneficiaryWorkspaceState();
}

class _LiveBeneficiaryWorkspaceState extends State<LiveBeneficiaryWorkspace>
    with WidgetsBindingObserver {
  late final MobileApi _api = widget.api ?? MobileApi();
  final _code = TextEditingController();
  final _form = GlobalKey<FormState>();
  Map<String, dynamic>? _profile, _card;
  String? _challenge, _error;
  bool _busy = true, _remember = false, _refreshing = false;
  int _generation = 0;
  Timer? _poll;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _restore();
    _poll = Timer.periodic(const Duration(seconds: 15), (_) {
      if (_api.signedIn &&
          !_busy &&
          WidgetsBinding.instance.lifecycleState == AppLifecycleState.resumed) {
        _refresh();
      }
    });
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed && _api.signedIn && !_busy)
      _refresh();
  }

  Future<void> _restore() async {
    try {
      if (await _api.restore()) {
        if (mounted) setState(() {});
        await _refresh();
      }
    } catch (_) {
      if (mounted)
        setState(() => _error = 'Secure session unavailable. Sign in again.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _refresh() async {
    if (_refreshing || !_api.signedIn) return;
    _refreshing = true;
    final generation = _generation;
    try {
      final account = await _api.status();
      if (!const [
            'beneficiary',
            ...['restaurant', 'sponsor', 'ngo', 'ngo-admin', 'pharmacy', 'lab']
          ].contains(account['role']) ||
          account['account_status'] != 'active') {
        throw const MobileApiException('Account access restricted.', 403);
      }
      final profile = await _api.profile();
      if (profile['role'] != account['role'] ||
          profile['account_status'] != 'active') {
        throw const MobileApiException('Account access restricted.', 403);
      }
      final card = account['role'] == 'beneficiary'
          ? await _api.digitalId()
          : <String, dynamic>{};
      if (!mounted || generation != _generation) return;
      setState(() {
        _profile = profile;
        _card = card;
        _error = null;
      });
    } on MobileApiException catch (e) {
      if (!mounted || generation != _generation) return;
      if (e.status == 401 || e.status == 403) {
        _generation++;
        // A periodic refresh can revoke the session while a child page is visible.
        final workspace = ModalRoute.of(context);
        if (workspace != null && workspace.isActive && !workspace.isCurrent) {
          Navigator.of(context).popUntil((route) => route == workspace);
        }
        try {
          await _api.clear();
        } catch (_) {}
      }
      if (mounted)
        setState(() {
          _profile = null;
          _card = null;
          _error = e.message;
        });
    } finally {
      _refreshing = false;
    }
  }

  Future<void> _beginLogin(String email, String password, bool remember) async {
    if (_busy || _api.signedIn) return;
    setState(() {
      _busy = true;
      _error = null;
      _remember = remember;
    });
    try {
      _api.rememberDemoLogin = remember;
      final challenge = await _api.login(email, password);
      if (_api.signedIn && challenge.isEmpty) {
        if (mounted) await _refresh();
        return;
      }
      if (mounted) setState(() => _challenge = challenge);
    } on MobileApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (_) {
      if (mounted)
        setState(() => _error = 'Unable to complete secure sign-in.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _submit() async {
    if (_busy || !(_form.currentState?.validate() ?? false)) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      if (_challenge == null) return;
      await _api.verify(_challenge!, _code.text.trim(), remember: _remember);
      if (!mounted) return;
      _code.clear();
      setState(() => _challenge = null);
      await _refresh();
    } on MobileApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (_) {
      if (mounted)
        setState(() => _error = 'Unable to complete secure sign-in.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _logout() async {
    _generation++;
    setState(() {
      _busy = true;
      _profile = null;
      _card = null;
      _error = null;
    });
    try {
      await _api.signOut();
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to clear secure storage.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    _poll?.cancel();
    WidgetsBinding.instance.removeObserver(this);
    _code.dispose();
    _api.close();
    super.dispose();
  }

  String _value(Map<String, dynamic>? map, String key) {
    final value = map?[key]?.toString().trim() ?? '';
    return value.isEmpty ? 'Not recorded' : value;
  }

  Widget _notice(String text) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child:
            Text(text, style: const TextStyle(color: CareGridPalette.danger)),
      );

  Widget _login() {
    if (_challenge == null) {
      return UnifiedAuthScreen(
        onAuthenticated: widget.onDemoAuthenticated ?? (_) {},
        onLiveSignIn: _beginLogin,
        onLiveSignup: _api.signup,
        busy: _busy,
        error: _error,
        allowDemoPreview: false,
      );
    }
    return Scaffold(
      body: SafeArea(
          child: Center(
              child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Form(
            key: _form,
            child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Image.asset('assets/images/caregrid_logo.png', height: 88),
                  const Text('Verify your email',
                      style:
                          TextStyle(fontSize: 24, fontWeight: FontWeight.bold)),
                  const Text(
                      'Enter the six-digit code sent to your email. It expires after five minutes.'),
                  const SizedBox(height: 12),
                  TextFormField(
                      controller: _code,
                      keyboardType: TextInputType.number,
                      maxLength: 6,
                      decoration: const InputDecoration(
                          labelText: 'Email verification code'),
                      validator: (v) =>
                          RegExp(r'^\d{6}$').hasMatch(v?.trim() ?? '')
                              ? null
                              : 'Enter a six-digit code'),
                  TextButton(
                      onPressed: _busy
                          ? null
                          : () => setState(() {
                                _challenge = null;
                                _error = null;
                                _code.clear();
                              }),
                      child: const Text('Back / request another code')),
                  if (_error != null) _notice(_error!),
                  FilledButton(
                      onPressed: _busy ? null : _submit,
                      child: const Text('Verify and sign in')),
                  if (_busy) const Center(child: CircularProgressIndicator()),
                ])),
      ))),
    );
  }

  Widget _cardView() {
    final status = _value(_card, 'status');
    if (status != 'active') {
      return Card(
          child: Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Digital ID',
                        style: TextStyle(
                            fontSize: 20, fontWeight: FontWeight.bold)),
                    _notice(
                        'Status: ${status.replaceAll('_', ' ').toUpperCase()}'),
                    const Text(
                        'This ID cannot be used for services. Contact your NGO for assistance.'),
                  ])));
    }
    return CareGridIdentityCard(
      name: _value(_card, 'full_name'),
      digitalId: _value(_card, 'digital_id'),
      issuedAt: _value(_card, 'issued_at'),
      cnic: _value(_card, 'cnic'),
      address: _value(_card, 'address'),
      status: 'ACTIVE',
      liveRecord: true,
    );
  }

  Widget _field(String label, String key) => ListTile(
        title: Text(label),
        subtitle: Text(_value(_profile, key)),
      );

  Widget _partnerDashboard() => Scaffold(
        appBar: AppBar(flexibleSpace: const HeaderSurface(), 
            title: const CareGridBrandStrip(compact: true, inverse: false),
            actions: [
              IconButton(
                  onPressed: _busy ? null : _refresh,
                  tooltip: 'Refresh',
                  icon: const Icon(Icons.refresh)),
              IconButton(
                  onPressed: _busy ? null : _logout,
                  tooltip: 'Sign out',
                  icon: const Icon(Icons.logout)),
            ]),
        body: CareBackdrop(
            child: RefreshIndicator(
                onRefresh: _refresh,
                child: ListView(
                  physics: const AlwaysScrollableScrollPhysics(),
                  padding: const EdgeInsets.all(18),
                  children: [
                    CareEntry(
                        child: Container(
                            decoration: BoxDecoration(
                                gradient: CareGridPalette.headerGradient,
                                borderRadius: BorderRadius.circular(24)),
                            child: CareHalo(
                                child: Padding(
                                    padding: const EdgeInsets.all(22),
                                    child: Column(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.stretch,
                                        children: [
                                          Text(
                                              _value(_profile, 'role')
                                                  .replaceAll('-', ' ')
                                                  .toUpperCase(),
                                              style: const TextStyle(
                                                  fontWeight: FontWeight.w800,
                                                  color: Color(0xffffd68a),
                                                  letterSpacing: 1.6)),
                                          const SizedBox(height: 12),
                                          Text(
                                              "Welcome, ${_value(_profile, 'full_name')}",
                                              style: const TextStyle(
                                                  fontSize: 23,
                                                  fontWeight: FontWeight.w800,
                                                  color: Colors.white)),
                                          const SizedBox(height: 10),
                                          Text(
                                              switch (_profile?['role']) {
                                                'ngo-admin' =>
                                                  'Review proposals, compare documents and plan assistance.',
                                                'ngo' =>
                                                  'View your organization’s services and account details.',
                                                'pharmacy' =>
                                                  'Review a sample prescription or open live pharmacy services.',
                                                _ =>
                                                  'Open your services or check your account details below.',
                                              },
                                              style: const TextStyle(
                                                  color: Color(0xffddf5eb),
                                                  height: 1.5)),
                                        ]))))),
                    if (_profile?['role'] == 'sponsor') const FundraisingLink(donor: true),
                    if (const ['ngo-admin', 'pharmacy']
                        .contains(_profile?['role']))
                      CareEntry(
                          child: Padding(
                              padding: const EdgeInsets.symmetric(vertical: 18),
                              child: StudioLink(
                                  api: _api,
                                  role: _profile!['role'] as String))),
                    if (!const ['ngo', 'ngo-admin'].contains(_profile?['role']))
                      FilledButton(
                          onPressed: () => Navigator.of(context).push(
                              MaterialPageRoute<void>(
                                  builder: (_) =>
                                      LiveServicesScreen(api: _api))),
                          child: const Text('Open live services')),
                    const SizedBox(height: 12),
                    CareEntry(
                        step: 2,
                        child: Card(
                            child: Column(children: [
                          _field('Account type', 'role'),
                          _field('Email', 'email'),
                          _field('Phone', 'phone'),
                          _field('Address', 'address'),
                          _field('Account status', 'account_status'),
                        ]))),
                    const SizedBox(height: 12),
                  ],
                ))),
      );

  Widget _dashboard() {
    if (_profile == null || _card == null) {
      return Scaffold(
          body: Center(
              child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(mainAxisSize: MainAxisSize.min, children: [
                    if (_error != null)
                      _notice(_error!)
                    else
                      const CircularProgressIndicator(),
                    TextButton(
                        onPressed: _busy ? null : _refresh,
                        child: const Text('Retry')),
                    TextButton(
                        onPressed: _busy ? null : _logout,
                        child: const Text('Sign out')),
                  ]))));
    }
    return LiveDashboard(
        api: _api,
        profile: _profile!,
        card: _card!,
        identity: _cardView(),
        onRefresh: _refresh,
        onSignOut: _logout);
  }

  @override
  Widget build(BuildContext context) {
    if (_api.signedIn) {
      if (const ['restaurant', 'sponsor', 'ngo', 'ngo-admin', 'pharmacy', 'lab']
          .contains(_profile?['role'])) return _partnerDashboard();
      return _dashboard();
    }
    return CareEntry(key: ValueKey(_challenge != null), child: _login());
  }
}
