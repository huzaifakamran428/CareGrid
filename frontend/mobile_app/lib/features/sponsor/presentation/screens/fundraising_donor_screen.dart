import 'dart:math';
import 'package:material_ui/material_ui.dart';
import '../../../../core/network/mobile_api.dart';

/// Only current, officer-approved FAQ content from the signed-in sponsor's NGO.
class FundraisingDonorScreen extends StatefulWidget {
  const FundraisingDonorScreen({super.key, required this.api});
  final MobileApi api;

  @override
  State<FundraisingDonorScreen> createState() => _FundraisingDonorScreenState();
}

class _FundraisingDonorScreenState extends State<FundraisingDonorScreen> {
  final _question = TextEditingController();
  List<Map<String, dynamic>> _campaigns = [];
  String? _campaign, _error, _suggestion;
  String _language = 'en';
  Map<String, dynamic>? _reply;
  bool _busy = false;
  String? _lastKey, _lastSignature;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _question.dispose();
    super.dispose();
  }

  String _uuid() {
    final rng = Random.secure();
    final bytes = List<int>.generate(16, (_) => rng.nextInt(256));
    bytes[6] = (bytes[6] & 15) | 64;
    bytes[8] = (bytes[8] & 63) | 128;
    final s = bytes.map((x) => x.toRadixString(16).padLeft(2, '0')).join();
    return '${s.substring(0, 8)}-${s.substring(8, 12)}-${s.substring(12, 16)}-${s.substring(16, 20)}-${s.substring(20)}';
  }

  String _message(Object e) =>
      e is MobileApiException ? e.message : 'The request could not be completed.';

  Future<void> _load() async {
    if (_busy) return;
    setState(() { _busy = true; _error = null; _reply = null; });
    try {
      final data = await widget.api.request('fundraising/donor/campaigns/');
      final rows = (data['campaigns'] as List).map((r) => Map<String, dynamic>.from(r as Map)).toList();
      if (!mounted) return;
      setState(() {
        _campaigns = rows; _campaign = null; _suggestion = null; _question.clear();
      });
    } catch (e) {
      if (mounted) setState(() { _campaigns = []; _campaign = null; _error = _message(e); });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  List<String> get _questions {
    for (final row in _campaigns) {
      if ('${row['approval_id']}' == _campaign) {
        return (row['questions'] as Map).values.map((v) => (v as Map)[_language].toString()).toSet().toList();
      }
    }
    return [];
  }

  Future<void> _ask() async {
    final q = _question.text.trim();
    final campaign = _campaign;
    if (_busy || campaign == null || q.isEmpty || q.length > 500) return;
    final signature = '$campaign|$_language|$q';
    if (_lastSignature != signature || _lastKey == null) {
      _lastSignature = signature;
      _lastKey = _uuid();
    }
    setState(() { _busy = true; _error = null; _reply = null; });
    try {
      final reply = await widget.api.request('fundraising/approvals/$campaign/ask/', data: {
        'question': q, 'language': _language, 'request_key': _lastKey,
      });
      if (!mounted) return;
      setState(() {
        _reply = reply; _question.clear(); _suggestion = null;
        _lastSignature = null; _lastKey = null;
      });
    } catch (e) {
      if (mounted) setState(() => _error = _message(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Donor assistant'), actions: [
      IconButton(onPressed: _busy ? null : _load, icon: const Icon(Icons.refresh), tooltip: 'Refresh campaigns'),
    ]),
    body: ListView(padding: const EdgeInsets.all(16), children: [
      Text('Approved campaign questions', style: Theme.of(context).textTheme.headlineSmall),
      const Text('Ask about a verified campaign from your NGO. No payment is initiated. Do not enter personal or payment information.'),
      if (_busy) const LinearProgressIndicator(),
      if (_error != null) Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
      if (!_busy && _error == null && _campaigns.isEmpty) const Text('No current approved campaign FAQs are available.'),
      if (_campaigns.isNotEmpty) ...[
        const SizedBox(height: 16),
        DropdownButton<String>(
          isExpanded: true, value: _campaign, hint: const Text('Choose approved campaign'),
          items: _campaigns.map((r) => DropdownMenuItem<String>(
            value: '${r['approval_id']}', child: Text('Approved campaign #${r['approval_id']}'),
          )).toList(),
          onChanged: _busy ? null : (v) => setState(() {
            _campaign = v; _suggestion = null; _question.clear(); _reply = null;
          }),
        ),
        DropdownButton<String>(
          value: _language, items: const [
            DropdownMenuItem(value: 'en', child: Text('English')),
            DropdownMenuItem(value: 'ur', child: Text('اردو')),
          ],
          onChanged: _busy ? null : (v) => setState(() {
            _language = v ?? 'en'; _suggestion = null; _question.clear(); _reply = null;
          }),
        ),
        if (_campaign != null) ...[
          DropdownButton<String>(
            isExpanded: true, value: _suggestion, hint: const Text('Suggested questions'),
            items: _questions.map((q) => DropdownMenuItem<String>(value: q, child: Text(q, overflow: TextOverflow.ellipsis))).toList(),
            onChanged: _busy ? null : (v) => setState(() { _suggestion = v; _question.text = v ?? ''; }),
          ),
          TextField(controller: _question, enabled: !_busy, maxLength: 500,
            textDirection: _language == 'ur' ? TextDirection.rtl : TextDirection.ltr,
            decoration: const InputDecoration(labelText: 'Question', border: OutlineInputBorder()),
            onChanged: (_) => setState(() => _suggestion = null)),
          FilledButton(onPressed: _busy || _question.text.trim().isEmpty ? null : _ask, child: const Text('Ask')),
        ],
      ],
      if (_reply != null) Card(child: Padding(padding: const EdgeInsets.all(16), child: Column(
        crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(_reply!['human_escalation_required'] == true ? 'Human assistance required' : 'Approved FAQ answer',
            style: Theme.of(context).textTheme.titleMedium),
          SelectableText('${_reply!['answer']}', textDirection: _reply!['language'] == 'ur' ? TextDirection.rtl : TextDirection.ltr),
          if (_reply!['source'] is Map) Text('Source: approved campaign #${(_reply!['source'] as Map)['approval_id']}'),
          const Text('No payment initiated.'),
        ],
      ))),
    ]),
  );
}
