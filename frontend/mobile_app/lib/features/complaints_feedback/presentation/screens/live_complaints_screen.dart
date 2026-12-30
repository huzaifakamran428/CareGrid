import 'package:caregrid_mobile/core/widgets/header_surface.dart';
import 'package:caregrid_mobile/core/widgets/caregrid_brand.dart';
import 'package:flutter/material.dart';
import '../../../../core/network/mobile_api.dart';

import '../../../../app/theme/brand_tokens.dart';
import '../../../beneficiary/presentation/widgets/live_components.dart';

class LiveComplaintsScreen extends StatefulWidget {
  const LiveComplaintsScreen(
      {super.key, required this.api, this.onFeedback, this.startOpen = false});
  final VoidCallback? onFeedback;
  final bool startOpen;
  final MobileApi api;
  @override
  State<LiveComplaintsScreen> createState() => _LiveComplaintsScreenState();
}

class _LiveComplaintsScreenState extends State<LiveComplaintsScreen> {
  final _form = GlobalKey<FormState>();
  final _subject = TextEditingController();
  final _description = TextEditingController();
  final _reference = TextEditingController();
  final _categories = const [
    'Registration',
    'Food assistance',
    'Healthcare',
    'Laboratory',
    'Account access',
    'Other'
  ];
  String _category = 'Registration';
  String? _error;
  bool _busy = false;
  String _filter = 'All';
  late bool _open = widget.startOpen;
  List<dynamic> _rows = [];
  static const _path = 'beneficiary/me/complaints/';

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _subject.dispose();
    _description.dispose();
    _reference.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await widget.api.request(_path);
      if (mounted)
        setState(() => _rows = result['complaints'] as List<dynamic>);
    } catch (e) {
      if (mounted)
        setState(() => _error =
            e is MobileApiException ? e.message : 'Unable to load complaints.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _submit() async {
    if (_busy || !_form.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final row = await widget.api.request(_path, data: {
        'category': _category,
        'subject': _subject.text.trim(),
        'description': _description.text.trim(),
        'service_reference': _reference.text.trim()
      });
      if (!mounted) return;
      _subject.clear();
      _description.clear();
      _reference.clear();
      setState(() {
        _rows = [row, ..._rows];
        _filter = 'All';
        _open = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Complaint saved to CareGrid.')));
    } catch (e) {
      if (mounted)
        setState(() => _error = e is MobileApiException
            ? e.message
            : 'Unable to submit complaint.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final active = _rows.where((r) => r['status'] != 'resolved').length;
    final filtered = _rows
        .where((r) =>
            _filter == 'All' ||
            (_filter == 'Resolved') == (r['status'] == 'resolved'))
        .toList();
    final content = RefreshIndicator(
        onRefresh: _load,
        child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(16),
            children: [
              Wrap(spacing: 10, runSpacing: 6, children: [
                Tag(_rows.length == 1
                    ? '1 Total request'
                    : '${_rows.length} Total requests'),
                Tag(active == 1 ? '1 Active case' : '$active Active cases',
                    gold: true),
              ]),
              const SizedBox(height: 14),
              if (_busy) const LinearProgressIndicator(),
              if (_error != null)
                Text(_error!,
                    style: const TextStyle(color: CareGridPalette.danger)),
              Card(
                  child: ListTile(
                      leading: const Icon(Icons.edit_note_outlined,
                          color: CareGridPalette.primary),
                      title: const Text('Tell us what happened'),
                      subtitle: const Text(
                          'Submit a complaint and track its reference.'),
                      trailing:
                          Icon(_open ? Icons.expand_less : Icons.expand_more),
                      onTap: () => setState(() => _open = !_open))),
              if (_open)
                Panel(children: [
                  Form(
                      key: _form,
                      child: Column(children: [
                        DropdownButtonFormField<String>(
                            initialValue: _category,
                            items: _categories
                                .map((c) =>
                                    DropdownMenuItem(value: c, child: Text(c)))
                                .toList(),
                            onChanged: _busy
                                ? null
                                : (c) => setState(() => _category = c!)),
                        TextFormField(
                            controller: _subject,
                            maxLength: 100,
                            decoration:
                                const InputDecoration(labelText: 'Subject'),
                            validator: (s) => (s ?? '').trim().length < 5
                                ? 'At least 5 characters'
                                : null),
                        TextFormField(
                            controller: _description,
                            maxLength: 1200,
                            minLines: 3,
                            maxLines: 6,
                            decoration:
                                const InputDecoration(labelText: 'Description'),
                            validator: (s) => (s ?? '').trim().length < 15
                                ? 'At least 15 characters'
                                : null),
                        TextFormField(
                            controller: _reference,
                            maxLength: 70,
                            decoration: const InputDecoration(
                                labelText: 'Service reference (optional)')),
                        FilledButton(
                            onPressed: _busy ? null : _submit,
                            child: const Text('Submit complaint')),
                      ]))
                ]),
              if (widget.onFeedback != null) ...[
                const SizedBox(height: 12),
                OutlinedButton(
                    onPressed: widget.onFeedback,
                    child: const Text('Rate a service & share feedback'))
              ],
              const SizedBox(height: 18),
              Text('My complaints',
                  style: Theme.of(context).textTheme.titleLarge),
              Choices(const ['All', 'Active', 'Resolved'], _filter,
                  (s) => setState(() => _filter = s)),
              if (filtered.isEmpty && !_busy && _error == null)
                const Panel(children: [Text('No complaints in this view.')]),
              for (final row in filtered)
                Card(
                    margin: const EdgeInsets.only(top: 10),
                    child: ExpansionTile(
                        key: ValueKey(row['reference']),
                        title: Text(row['subject']),
                        subtitle: Text(
                            "${row['status'].toString().replaceAll('_', ' ')} · ${dateText(row['created_at'])}"),
                        expandedCrossAxisAlignment: CrossAxisAlignment.stretch,
                        childrenPadding:
                            const EdgeInsets.fromLTRB(16, 0, 16, 18),
                        children: [
                          SelectableText("Reference: ${row['reference']}"),
                          Text(row['description']),
                          if ((row['service_reference'] ?? '') != '')
                            Text("Service: ${row['service_reference']}"),
                          if ((row['admin_response'] ?? '') != '') ...[
                            const SizedBox(height: 10),
                            Text('Support response',
                                style: Theme.of(context).textTheme.titleMedium),
                            Text(row['admin_response']),
                          ],
                        ])),
            ]));
    if (widget.onFeedback != null) return content;
    return Scaffold(
        appBar: AppBar(flexibleSpace: const HeaderSurface(), title: const CareGridPageTitle('Beneficiary support')),
        body: content);
  }
}
