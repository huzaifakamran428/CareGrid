import 'package:caregrid_mobile/core/widgets/header_surface.dart';
import 'package:caregrid_mobile/features/sponsor/presentation/screens/fundraising_donor_screen.dart';
import 'package:caregrid_mobile/core/widgets/caregrid_brand.dart';
import 'package:caregrid_mobile/core/widgets/caregrid_motion.dart';
import 'package:caregrid_mobile/features/ai_studio/presentation/screens/ai_studio.dart';
import 'dart:async';
import 'dart:typed_data';
import 'package:url_launcher/url_launcher.dart';
import 'package:flutter/foundation.dart';
import '../../../live_services/presentation/screens/live_services_screen.dart';
import 'live_dashboard.dart';
import '../../../restaurant/presentation/screens/live_restaurant_workspace.dart';
import 'package:flutter/material.dart';
import '../../../../app/theme/brand_tokens.dart';
import '../../../../core/network/mobile_api.dart';
import '../widgets/live_digital_id_card.dart';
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
  Uint8List? _photo;
  String? _challenge, _error;
  bool _authenticator = false, _googleAvailable = false, _googleWaiting = false;
  int _googleGeneration = 0;
  bool _busy = true, _remember = false, _refreshing = false;
  int _generation = 0;
  Timer? _poll;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _restore();
    _loadGoogleAvailability();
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
      final photo = card['status'] == 'active'
          ? await _api.digitalIdPhoto()
          : null;
      if (!mounted || generation != _generation) return;
      setState(() {
        _profile = profile;
        _card = card;
        // Reuse identical bytes to avoid churning Flutter's in-memory cache.
        if (!listEquals(_photo, photo)) _photo = photo;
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
          _photo = null;
          _error = e.message;
        });
    } finally {
      _refreshing = false;
    }
  }

  Future<void> _loadGoogleAvailability() async {
    try {
      final result = await _api.request('auth/google/availability/', auth: false);
      if (mounted) setState(() => _googleAvailable = result['enabled'] == true);
    } catch (_) {
      // The normal sign-in remains usable if Google is unavailable.
    }
  }

  void _cancelGoogle() {
    _googleGeneration++;
    if (mounted) setState(() {
      _googleWaiting = false;
      _busy = false;
      _error = null;
    });
  }

  Future<void> _beginGoogleLogin(bool remember) async {
    if (_busy || _api.signedIn || !_googleAvailable) return;
    final generation = ++_googleGeneration;
    setState(() {
      _busy = true;
      _googleWaiting = true;
      _remember = remember;
      _error = null;
    });
    try {
      final flow = await _api.beginGoogle();
      if (!mounted || generation != _googleGeneration) return;
      final url = _api.googleBrowserUri(flow['url'] as String);
      if (!await launchUrl(url, mode: LaunchMode.externalApplication)) {
        throw const MobileApiException('Could not open the browser. Try again.');
      }
      final deadline = DateTime.now().add(const Duration(minutes: 5));
      if (mounted && generation == _googleGeneration) {
        setState(() => _error = 'Complete Google sign-in in your browser, then return to CareGrid.');
      }
      while (mounted && generation == _googleGeneration && DateTime.now().isBefore(deadline)) {
        final result = await _api.pollGoogle(flow['id'] as String, flow['poll_secret'] as String);
        if (!mounted || generation != _googleGeneration) return;
        if (result['status'] == 'ready') {
          final challenge = result['challenge_id'];
          if (challenge is! String || challenge.isEmpty) {
            throw const MobileApiException('Invalid Google sign-in response.');
          }
          setState(() {
            _challenge = challenge;
            _authenticator = result['method'] == 'totp';
            _error = null;
          });
          return;
        }
        await Future<void>.delayed(const Duration(seconds: 3));
      }
      if (mounted && generation == _googleGeneration) {
        setState(() => _error = 'Google sign-in expired. Try again.');
      }
    } on MobileApiException catch (e) {
      if (mounted && generation == _googleGeneration) setState(() => _error = e.message);
    } catch (_) {
      if (mounted && generation == _googleGeneration) setState(() => _error = 'Google sign-in could not be completed.');
    } finally {
      if (mounted && generation == _googleGeneration) setState(() {
        _googleWaiting = false;
        _busy = false;
      });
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
      final challenge = await _api.login(email, password);
      if (mounted) setState(() {
        _challenge = challenge;
        _authenticator = _api.loginMethod == "totp";
      });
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
      _photo = null;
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
    _googleGeneration++;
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

  Future<void> _openOfficerPortal() async {
    final section = await showModalBottomSheet<String>(
      context: context,
      useSafeArea: true,
      showDragHandle: true,
      builder: (sheet) => ListView(
        shrinkWrap: true,
        padding: const EdgeInsets.fromLTRB(18, 0, 18, 24),
        children: [
          Text('NGO services', style: Theme.of(sheet).textTheme.titleLarge),
          const SizedBox(height: 8),
          const Text('Opens the secure portal in your browser. Sign in with your NGO account if prompted.'),
          const Divider(),
          for (final task in const [
            ('notifications', Icons.notifications_outlined, 'Listing alerts'),
            ('food', Icons.local_shipping_outlined, 'Pickups and bookings'),
            ('eligibility', Icons.fact_check_outlined, 'Eligibility and daily needs'),
            ('planner', Icons.restaurant_outlined, 'Food allocation'),
            ('subsidies', Icons.percent, 'Personal subsidies'),
          ])
            CareEntry(
              child: ListTile(
                leading: Icon(task.$2, color: CareGridPalette.primaryDeep),
                title: Text(task.$3),
                trailing: const Icon(Icons.open_in_new, size: 18),
                onTap: () => Navigator.pop(sheet, task.$1),
              ),
            ),
        ],
      ),
    );
    if (section == null || !mounted) return;
    try {
      final url = _api.portalUri('/account/').replace(queryParameters: {'section': section});
      if (await launchUrl(url, mode: LaunchMode.externalApplication)) return;
    } catch (_) {
      // The configured portal may be unavailable on this device.
    }
    if (mounted) setState(() => _error = 'Could not open the NGO portal.');
  }

  Widget _login() {
    if (_challenge == null) {
      return UnifiedAuthScreen(
        onAuthenticated: widget.onDemoAuthenticated ?? (_) {},
        onLiveSignIn: _beginLogin,
        onOfficerPortal: _openOfficerPortal,
        onLiveSignup: _api.signup,
        onGoogleSignIn: _googleAvailable ? _beginGoogleLogin : null,
        onCancelGoogle: _googleWaiting ? _cancelGoogle : null,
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
                  Text(_authenticator ? 'Verify with Authenticator' : 'Verify your email',
                      style: const TextStyle(fontSize: 24, fontWeight: FontWeight.bold)),
                  Text(_authenticator
                      ? 'Enter the six-digit Google Authenticator code or one unused 16-character recovery code.'
                      : 'Enter the six-digit code sent to your email. It expires after five minutes.'),
                  const SizedBox(height: 12),
                  TextFormField(
                      controller: _code,
                      keyboardType: _authenticator ? TextInputType.text : TextInputType.number,
                      maxLength: _authenticator ? 16 : 6,
                      decoration: InputDecoration(
                          labelText: _authenticator ? 'Authenticator or recovery code' : 'Email verification code'),
                      validator: (v) =>
                          (_authenticator ? RegExp(r'^(\d{6}|[a-fA-F0-9]{16})$') : RegExp(r'^\d{6}$')).hasMatch(v?.trim() ?? '')
                              ? null
                              : 'Enter a valid verification code'),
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

  Widget _cardView() => LiveDigitalIdCard(
        card: _card ?? const {},
        profile: _profile ?? const {},
        photo: _photo,
      );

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
                    if (const ['ngo', 'ngo-admin'].contains(_profile?['role']))
                      FilledButton.icon(
                        onPressed: _openOfficerPortal,
                        icon: const Icon(Icons.open_in_new),
                        label: const Text('NGO officer portal'),
                      )
                    else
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
      if (_profile?['role'] == 'restaurant') {
        return LiveRestaurantWorkspace(
          api: _api,
          profile: _profile!,
          onRefresh: _refresh,
          onSignOut: _logout,
        );
      }
      if (const ['sponsor', 'ngo', 'ngo-admin', 'pharmacy', 'lab']
          .contains(_profile?['role'])) return _partnerDashboard();
      return _dashboard();
    }
    return CareEntry(key: ValueKey(_challenge != null), child: _login());
  }
}

