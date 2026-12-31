import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:file_picker/file_picker.dart';
import '../../../../core/network/mobile_api.dart';
import '../../../../app/theme/brand_tokens.dart';

typedef SubmitRegistration = Future<SignupResult> Function(
    Map<String, String>, Map<String, PlatformFile>);

class LiveSignupForm extends StatefulWidget {
  const LiveSignupForm(
      {super.key,
      required this.submit,
      required this.onSignIn,
      this.loadNgos,
      this.initialRole = 'beneficiary'});
  final String initialRole;
  final Future<Map<String, dynamic>> Function()? loadNgos;
  final SubmitRegistration submit;
  final VoidCallback onSignIn;
  @override
  State<LiveSignupForm> createState() => _LiveSignupFormState();
}

class _LiveSignupFormState extends State<LiveSignupForm> {
  final _form = GlobalKey<FormState>();
  final _fields = {
    for (final k in [
      'full_name',
      'email',
      'phone',
      'address',
      'cnic',
      'password',
      'confirm'
    ])
      k: TextEditingController()
  };
  final _documents = <String, PlatformFile>{};
  late String _role;
  String? _ngo;
  List<Map<String, dynamic>> _ngos = [];
  bool _loadingNgos = true;
  String? _ngoError;
  String? _emailChallenge, _challengeEmail, _emailProof, _emailStatus;
  final _emailCode = TextEditingController();
  bool _emailBusy = false;

  Future<void> _sendEmailCode() async {
    final email = _fields['email']!.text.trim().toLowerCase();
    if (!RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$').hasMatch(email)) {
      setState(() => _emailStatus = 'Enter a valid email address.');
      return;
    }
    setState(() {
      _emailBusy = true;
      _emailChallenge = null;
      _emailProof = null;
      _emailStatus = null;
      _emailCode.clear();
    });
    final api = MobileApi();
    try {
      final result = await api.request('auth/email/request/', data: {'email': email}, auth: false);
      if (mounted && _fields['email']!.text.trim().toLowerCase() == email) {
        setState(() {
          _emailChallenge = result['challenge_id'] as String;
          _challengeEmail = email;
          _emailStatus = 'Code sent. Check your inbox.';
        });
      }
    } on MobileApiException catch (e) {
      if (mounted) setState(() => _emailStatus = e.message);
    } catch (_) {
      if (mounted) setState(() => _emailStatus = "Unable to verify the email. Try again.");
    } finally {
      api.close();
      if (mounted) setState(() => _emailBusy = false);
    }
  }

  Future<void> _verifyEmailCode() async {
    final challenge = _emailChallenge;
    final email = _challengeEmail;
    if (challenge == null || !RegExp(r'^\d{6}$').hasMatch(_emailCode.text.trim())) {
      setState(() => _emailStatus = 'Request and enter the six-digit email code.');
      return;
    }
    setState(() => _emailBusy = true);
    final api = MobileApi();
    try {
      final result = await api.request('auth/email/verify/', data: {
        'challenge_id': challenge, 'code': _emailCode.text.trim(),
      }, auth: false);
      if (mounted && _fields['email']!.text.trim().toLowerCase() == email &&
          _emailChallenge == challenge) {
        setState(() {
          _emailProof = result['email_proof'] as String;
          _emailCode.clear();
          _emailStatus = 'Email verified. Submit your application within ten minutes.';
        });
      }
    } on MobileApiException catch (e) {
      if (mounted) setState(() => _emailStatus = e.message);
    } catch (_) {
      if (mounted) setState(() => _emailStatus = "Unable to verify the email. Try again.");
    } finally {
      api.close();
      if (mounted) setState(() => _emailBusy = false);
    }
  }
  @override
  void initState() {
    super.initState();
    _role = widget.initialRole;
    _loadNgos();
  }

  Future<void> _loadNgos() async {
    setState(() {
      _loadingNgos = true;
      _ngoError = null;
    });
    try {
      final result = await (widget.loadNgos?.call() ??
          MobileApi().request('auth/signup/ngos/', auth: false));
      final records = (result['ngos'] as List).cast<Map<String, dynamic>>();
      if (mounted)
        setState(() {
          _ngos = records;
          _ngo = null;
        });
    } catch (_) {
      if (mounted)
        setState(() => _ngoError = 'Could not load registered NGOs.');
    } finally {
      if (mounted) setState(() => _loadingNgos = false);
    }
  }

  bool _eligible(Map<String, dynamic> ngo) =>
      ngo['plan'] == 'annual' ||
      (ngo['plan'] == 'trial' &&
          (_role != 'beneficiary' ||
              (ngo['beneficiary_slots_left'] as num? ?? 0) > 0));

  SignupResult? _result;
  String? _error;
  bool _busy = false, _hide = true;
  static const _roles = {
    'beneficiary': 'Beneficiary',
    'restaurant': 'Restaurant',
    'sponsor': 'Sponsor'
  };
  static const _required = {
    'beneficiary': ['identity', 'utility_bills', 'photo'],
    'restaurant': ['identity', 'registration'],
    'sponsor': ['identity']
  };
  static const _labels = {
    'identity': 'CNIC front and back (one file)',
    'utility_bills': 'Last 3 months utility bills (one file)',
    'photo': 'Applicant photograph (JPEG/PNG)',
    'income_proof': 'Salary slip / income proof (optional)',
    'registration': 'Business registration certificate'
  };

  @override
  void dispose() {
    _emailCode.dispose();
    for (final controller in _fields.values) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _pick(String kind) async {
    if (_busy) return;
    try {
      final picked = await FilePicker.platform.pickFiles(
          type: FileType.custom,
          allowedExtensions: kind == 'photo'
              ? ['jpg', 'jpeg', 'png']
              : ['pdf', 'jpg', 'jpeg', 'png'],
          allowMultiple: false,
          withData: true);
      if (!mounted || picked == null) return;
      final file = picked.files.single;
      if (file.size == 0 || file.size > 5 * 1024 * 1024 || file.bytes == null) {
        setState(
            () => _error = 'Choose a readable document no larger than 5 MB.');
        return;
      }
      setState(() {
        _documents[kind] = file;
        _error = null;
      });
    } catch (_) {
      if (mounted) setState(() => _error = 'File selection failed. Try again.');
    }
  }

  Future<void> _submit() async {
    if (_busy || _emailBusy || !(_form.currentState?.validate() ?? false)) return;
    if (_emailProof == null || _challengeEmail != _fields['email']!.text.trim().toLowerCase()) {
      setState(() => _error = 'Verify your email address before submitting.');
      return;
    }
    if (_required[_role]!.any((k) => !_documents.containsKey(k))) {
      setState(
          () => _error = 'Attach every required document before submitting.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final payload = {
        for (final entry in _fields.entries)
          if (entry.key != 'confirm' &&
              (entry.key != 'cnic' || _role == 'beneficiary'))
            entry.key: entry.key == 'password'
                ? entry.value.text
                : entry.value.text.trim(),
        'email_proof': _emailProof!,
        'role': _role,
        'ngo_reference': _ngo!
      };
      final result = await widget.submit(payload, Map.of(_documents));
      if (!mounted) return;
      for (final c in _fields.values) {
        c.clear();
      }
      setState(() {
        _result = result;
        _documents.clear();
      });
    } on MobileApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to submit application.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _field(String key, String label,
          {TextInputType? keyboard, int max = 200}) =>
      Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: TextFormField(
            controller: _fields[key],
            enabled: !_busy,
            onChanged: key == 'email' ? (_) => setState(() {
              _emailProof = null;
              _emailChallenge = null;
              _challengeEmail = null;
              _emailStatus = null;
              _emailCode.clear();
            }) : null,
            keyboardType: keyboard,
            inputFormatters: key == 'cnic' ? [CnicFormatter()] : null,
            obscureText: (key == 'password' || key == 'confirm') && _hide,
            maxLength: max,
            decoration: InputDecoration(
                labelText: label,
                counterText: '',
                suffixIcon: key == 'password'
                    ? IconButton(
                        icon: Icon(
                            _hide ? Icons.visibility_off : Icons.visibility),
                        onPressed: () => setState(() => _hide = !_hide))
                    : null),
            validator: (v) {
              final value = v ?? '';
              if (value.trim().isEmpty) return 'Required';
              if (key == 'email' &&
                  !RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$').hasMatch(value.trim()))
                return 'Enter a valid email';
              if (key == 'cnic' &&
                  !RegExp(r'^\d{5}-\d{7}-\d$').hasMatch(value.trim()))
                return 'Use 12345-1234567-1';
              if (key == 'password' && value.length < 10)
                return 'Minimum 10 characters';
              if (key == 'confirm' && value != _fields['password']!.text)
                return 'Passwords do not match';
              if (key == 'full_name' && value.trim().length < 3)
                return 'Enter a name';
              if (key == 'phone' && value.trim().length < 7)
                return 'Enter a valid phone';
              return null;
            },
          ));

  @override
  Widget build(BuildContext context) {
    final result = _result;
    if (result != null) {
      return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        const Icon(Icons.check_circle_outline,
            size: 54, color: CareGridPalette.primary),
        Text(
            result.approved ? 'Registration complete' : 'Application submitted',
            style: const TextStyle(fontSize: 21, fontWeight: FontWeight.bold)),
        if (!result.approved)
          const Text('Status: Pending administrator review'),
        const SizedBox(height: 12),
        const Text('Application reference'),
        SelectableText(result.reference),
        const SizedBox(height: 12),
        Text(result.approved
            ? 'Sign in with your email and password, then enter your verification code.'
            : 'Sign in on the web portal to check your review status. Mobile services open after approval.'),
        const SizedBox(height: 12),
        FilledButton(
            onPressed: widget.onSignIn, child: const Text('Back to Sign In')),
      ]);
    }
    final required = _required[_role]!;
    return Form(
        key: _form,
        child:
            Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          DropdownButtonFormField<String>(
              initialValue: _role,
              decoration: const InputDecoration(labelText: 'Account type'),
              items: _roles.entries
                  .map((e) =>
                      DropdownMenuItem(value: e.key, child: Text(e.value)))
                  .toList(),
              onChanged: _busy
                  ? null
                  : (role) {
                      if (role != null)
                        setState(() {
                          _role = role;
                          _ngo = null;
                          _documents.clear();
                          _error = null;
                        });
                    }),
          const SizedBox(height: 12),
          Text(_role == 'sponsor'
              ? 'Register directly with your selected NGO. Use a fictional identity document for local testing.'
              : 'Submit your application for review. Use fictional identity documents during local testing.'),
          const SizedBox(height: 12),
          if (_loadingNgos) const LinearProgressIndicator(),
          if (_ngoError != null)
            TextButton(
                onPressed: _loadNgos, child: Text(_ngoError! + ' Retry')),
          DropdownButtonFormField<String>(
              key: ValueKey(_role + (_ngo ?? '')),
              initialValue: _ngo,
              isExpanded: true,
              decoration:
                  const InputDecoration(labelText: 'Select registered NGO'),
              items: _ngos
                  .where(_eligible)
                  .map((n) => DropdownMenuItem<String>(
                      value: n['id'] as String,
                      child: Text(n['name'] as String,
                          overflow: TextOverflow.ellipsis)))
                  .toList(),
              onChanged: _busy || _loadingNgos
                  ? null
                  : (value) => setState(() => _ngo = value),
              validator: (v) => v == null ? 'Select a registered NGO' : null),
          const SizedBox(height: 12),
          _field('full_name',
              _role == 'restaurant' ? 'Restaurant name' : 'Full legal name'),
          _field('email', 'Email address',
              keyboard: TextInputType.emailAddress, max: 150),
          OutlinedButton.icon(
            onPressed: _busy || _emailBusy ? null : _sendEmailCode,
            icon: const Icon(Icons.email_outlined),
            label: const Text('Send email verification code'),
          ),
          if (_emailChallenge != null && _emailProof == null) ...[
            TextField(
              controller: _emailCode, keyboardType: TextInputType.number,
              maxLength: 6,
              decoration: const InputDecoration(labelText: 'Email verification code'),
            ),
            FilledButton(onPressed: _emailBusy || _busy ? null : _verifyEmailCode,
                child: const Text('Verify email')),
          ],
          if (_emailBusy) const LinearProgressIndicator(),
          if (_emailStatus != null) Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Text(_emailStatus!),
          ),
          const SizedBox(height: 12),
          _field('phone', 'Phone number',
              keyboard: TextInputType.phone, max: 32),
          _field('address', 'Address', max: 500),
          if (_role == 'beneficiary')
            _field('cnic', 'CNIC number',
                keyboard: TextInputType.number, max: 15),
          _field('password', 'Create password', max: 128),
          _field('confirm', 'Confirm password', max: 128),
          const Text('Supporting documents',
              style: TextStyle(fontSize: 17, fontWeight: FontWeight.bold)),
          const Text('PDF, JPG or PNG; maximum 5 MB per file.'),
          const SizedBox(height: 8),
          for (final kind in [
            ...required,
            if (_role == 'beneficiary') 'income_proof'
          ])
            Card(
                child: ListTile(
              title: Text(_labels[kind]!),
              subtitle: Text(_documents[kind]?.name ??
                  (required.contains(kind)
                      ? 'Required — no file selected'
                      : 'Optional — no file selected')),
              trailing: IconButton(
                  tooltip: 'Choose ' + _labels[kind]!,
                  onPressed: _busy ? null : () => _pick(kind),
                  icon: const Icon(Icons.upload_file)),
              onTap: _busy ? null : () => _pick(kind),
            )),
          if (_error != null)
            Padding(
                padding: const EdgeInsets.symmetric(vertical: 12),
                child: Text(_error!,
                    style: const TextStyle(color: CareGridPalette.danger))),
          const SizedBox(height: 12),
          FilledButton(
              onPressed: _busy ? null : _submit,
              child: Text(_busy
                  ? 'Submitting...'
                  : (_role == 'sponsor'
                      ? 'Register sponsor'
                      : 'Submit for Admin Review'))),
          if (_busy)
            const Padding(
                padding: EdgeInsets.all(12), child: LinearProgressIndicator()),
          const Text(
              'NGO, pharmacy, lab and staff accounts use the unified web gateway.'),
        ]));
  }
}

class CnicFormatter extends TextInputFormatter {
  @override
  TextEditingValue formatEditUpdate(
      TextEditingValue oldValue, TextEditingValue newValue) {
    var digits = newValue.text.replaceAll(RegExp(r'[^0-9]'), '');
    if (digits.length > 13) digits = digits.substring(0, 13);
    final text = digits.length <= 5
        ? digits
        : digits.length <= 12
            ? '${digits.substring(0, 5)}-${digits.substring(5)}'
            : '${digits.substring(0, 5)}-${digits.substring(5, 12)}-${digits.substring(12)}';
    return TextEditingValue(
        text: text, selection: TextSelection.collapsed(offset: text.length));
  }
}
