import 'package:flutter/material.dart';
import '../../../../core/network/mobile_api.dart';

class LiveComplaintsScreen extends StatefulWidget {
  const LiveComplaintsScreen({super.key, required this.api});
  final MobileApi api;
  @override
  State<LiveComplaintsScreen> createState() => _LiveComplaintsScreenState();
}

class _LiveComplaintsScreenState extends State<LiveComplaintsScreen> {
  final _form = GlobalKey<FormState>();
  final _subject = TextEditingController();
  final _description = TextEditingController();
  final _reference = TextEditingController();
  final _categories = const ['Registration', 'Food assistance', 'Healthcare', 'Laboratory', 'Account access', 'Other'];
  String _category = 'Registration';
  String? _error;
  bool _busy = false;
  List<dynamic> _rows = [];
  static const _path = 'beneficiary/me/complaints/';

  @override
  void initState() { super.initState(); _load(); }
  @override
  void dispose() { _subject.dispose(); _description.dispose(); _reference.dispose(); super.dispose(); }

  Future<void> _load() async {
    if (_busy) return;
    setState(() { _busy = true; _error = null; });
    try {
      final result = await widget.api.request(_path);
      if (mounted) setState(() => _rows = result['complaints'] as List<dynamic>);
    } catch (e) {
      if (mounted) setState(() => _error = e is MobileApiException ? e.message : 'Unable to load complaints.');
    } finally { if (mounted) setState(() => _busy = false); }
  }

  Future<void> _submit() async {
    if (_busy || !_form.currentState!.validate()) return;
    setState(() { _busy = true; _error = null; });
    try {
      final row = await widget.api.request(_path, data: {'category': _category, 'subject': _subject.text.trim(), 'description': _description.text.trim(), 'service_reference': _reference.text.trim()});
      if (!mounted) return;
      _subject.clear(); _description.clear(); _reference.clear();
      setState(() => _rows = [row, ..._rows]);
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Complaint saved to CareGrid.')));
    } catch (e) {
      if (mounted) setState(() => _error = e is MobileApiException ? e.message : 'Unable to submit complaint.');
    } finally { if (mounted) setState(() => _busy = false); }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Beneficiary support'), actions: [IconButton(onPressed: _busy ? null : _load, icon: const Icon(Icons.refresh))]),
    body: ListView(padding: const EdgeInsets.all(18), children: [
      if (_busy) const LinearProgressIndicator(),
      if (_error != null) Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
      Form(key: _form, child: Column(children: [
        DropdownButtonFormField<String>(value: _category, items: _categories.map((c) => DropdownMenuItem(value: c, child: Text(c))).toList(), onChanged: _busy ? null : (c) => setState(() => _category = c!)),
        TextFormField(controller: _subject, maxLength: 100, decoration: const InputDecoration(labelText: 'Subject'), validator: (s) => (s ?? '').trim().length < 5 ? 'At least 5 characters' : null),
        TextFormField(controller: _description, maxLength: 1200, minLines: 3, maxLines: 6, decoration: const InputDecoration(labelText: 'Description'), validator: (s) => (s ?? '').trim().length < 15 ? 'At least 15 characters' : null),
        TextFormField(controller: _reference, maxLength: 70, decoration: const InputDecoration(labelText: 'Service reference (optional)')),
        FilledButton(onPressed: _busy ? null : _submit, child: const Text('Submit complaint')),
      ])),
      const SizedBox(height: 24), const Text('My complaints'),
      if (_rows.isEmpty && !_busy && _error == null) const Text('No complaints yet.'),
      for (final row in _rows) Card(child: ExpansionTile(title: Text('${row['subject']}'), subtitle: Text('${row['status']}'), children: [ListTile(title: Text('${row['description']}'), subtitle: Text('Reference: ${row['reference']}')), if ('${row['admin_response']}'.isNotEmpty) ListTile(title: const Text('Support response'), subtitle: Text('${row['admin_response']}'))])),
    ]),
  );
}
