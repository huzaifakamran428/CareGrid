import 'package:caregrid_mobile/core/widgets/header_surface.dart';
import 'package:caregrid_mobile/core/widgets/caregrid_motion.dart';
import 'package:caregrid_mobile/core/widgets/caregrid_brand.dart';
import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';
import '../../../../core/network/mobile_api.dart';
import '../../../restaurant/presentation/screens/food_listing_form.dart';
import '../../../auth/presentation/screens/account_security_screen.dart';

/// Open a server-authorized action. Full food listing forms have a dedicated
/// UI; constrained edits and other workflows retain their descriptor fields.
Future<bool?> showWorkflowAction(
  BuildContext context, {
  required MobileApi api,
  required String module,
  required Map<String, dynamic> spec,
  String? id,
  String pickupAddress = '',
}) {
  for (final field in spec['fields'] as List) {
    if (field['kind'] == 'select' &&
        field['required'] == true &&
        (field['options'] as List).isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
        content: Text('No options for ${field["label"]} yet. Contact your NGO.'),
      ));
      return Future.value(false);
    }
  }
  return Navigator.of(context).push<bool>(MaterialPageRoute(
    builder: (_) => FoodListingForm.supports(module, spec)
        ? FoodListingForm(api: api, spec: spec, recordId: id, pickupAddress: pickupAddress)
        : _ActionScreen(api: api, module: module, spec: spec, id: id),
  ));
}

/// Shared API-driven mobile service navigator. Only approved modules and actions
/// returned for the signed-in user are rendered. No fallback sample records.
class LiveServicesScreen extends StatefulWidget {
  const LiveServicesScreen({super.key, required this.api});
  final MobileApi api;
  @override
  State<LiveServicesScreen> createState() => _LiveServicesScreenState();
}

class _LiveServicesScreenState extends State<LiveServicesScreen> {
  List<dynamic> _modules = [];
  String? _error;
  bool _busy = false;
  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final data = await widget.api.request('workflows/');
      if (mounted) setState(() => _modules = data['modules'] as List<dynamic>);
    } catch (e) {
      if (mounted)
        setState(() => _error =
            e is MobileApiException ? e.message : 'Unable to load services.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(flexibleSpace: const HeaderSurface(), title: const CareGridPageTitle('CareGrid services'), actions: [
          IconButton(
              onPressed: _busy ? null : _load, icon: const Icon(Icons.refresh))
        ]),
        body: ListView(padding: const EdgeInsets.all(16), children: [
          if (_busy) const LinearProgressIndicator(),
          if (_error != null)
            Text(_error!,
                style: TextStyle(color: Theme.of(context).colorScheme.error)),
          if (!_busy && _error == null && _modules.isEmpty)
            const Text('No services available for this account.'),
          for (final item in _modules)
            Card(
                child: ListTile(
                    title: Text('${item['label']}'),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => Navigator.of(context).push(
                        MaterialPageRoute<void>(
                            builder: (_) => LiveModuleScreen(
                                api: widget.api,
                                module: item['id'] as String,
                                title: item['label'] as String))))),
        ]),
      );
}

class LiveModuleScreen extends StatefulWidget {
  const LiveModuleScreen(
      {required this.api,
      required this.module,
      required this.title,
      this.offer,
      this.initialAction});
  final String? offer;
  final String? initialAction;
  final MobileApi api;
  final String module, title;
  @override
  State<LiveModuleScreen> createState() => LiveModuleScreenState();
}

class LiveModuleScreenState extends State<LiveModuleScreen> {
  Map<String, dynamic>? _page;
  bool _opened = false;
  String? _error;
  bool _busy = false;
  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final assignment = widget.module == 'food' &&
          RegExp(r'^assignment-\d+$').hasMatch(widget.offer ?? '')
          ? '?assignment=${widget.offer!.substring(11)}' : '';
      final data = await widget.api.request('workflows/${widget.module}/$assignment');
      if (!mounted) return;
      setState(() => _page = data);
      if (!_opened && widget.initialAction != null) {
        _opened = true;
        for (final form in data['forms'] as List) {
          if (form['action'] == widget.initialAction) {
            WidgetsBinding.instance.addPostFrameCallback((_) {
              if (mounted) _action(Map<String, dynamic>.from(form as Map));
            });
          }
        }
      }
    } catch (e) {
      if (mounted)
        setState(() {
          _page = null;
          _error =
              e is MobileApiException ? e.message : 'Unable to read records.';
        });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _action(Map<String, dynamic> spec, [String? id]) async {
    if (_busy) return;
    final saved = await showWorkflowAction(context, api: widget.api,
        module: widget.module, spec: spec, id: id);
    if (mounted && saved == true) await _load();
  }

  Future<void> _download(String id) async {
    try {
      await widget.api.saveWorkflowDocument(widget.module, id);
    } catch (e) {
      if (mounted)
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
            content: Text(e is MobileApiException
                ? e.message
                : 'Download unavailable.')));
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(flexibleSpace: const HeaderSurface(), title: CareGridPageTitle(widget.title), actions: [
          if (widget.module == 'food')
            IconButton(
              tooltip: 'Security Preferences',
              icon: const Icon(Icons.security),
              onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(
                builder: (_) => AccountSecurityScreen(api: widget.api),
              )),
            ),
          IconButton(
              onPressed: _busy ? null : _load, icon: const Icon(Icons.refresh))
        ]),
        body: ListView(padding: const EdgeInsets.all(16), children: [
          if (_busy) const LinearProgressIndicator(),
          if (_error != null)
            Text(_error!,
                style: TextStyle(color: Theme.of(context).colorScheme.error)),
          if (_page != null) ...[
            Text('${_page!['description']}'),
            for (final spec in _page!['forms'] as List)
              Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: FilledButton(
                      onPressed: _busy
                          ? null
                          : () =>
                              _action(Map<String, dynamic>.from(spec as Map)),
                      child: Text('${spec['label']}'))),
            const SizedBox(height: 16),
            if (widget.offer != null && !(_page!['records'] as List).any(
                (row) => widget.offer == (row['anchor'] ?? 'offer-${row['id']}')))
              const Text('This food record is no longer available to your account.')
            else if ((_page!['records'] as List).isEmpty)
              const Text('No records yet.'),
            for (final record in (_page!['records'] as List).where((row) =>
                widget.offer == null || widget.offer == (row['anchor'] ?? 'offer-${row['id']}')))
              CareEntry(child: Card(
                  margin: const EdgeInsets.only(bottom: 12),
                  child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('${record['title']}',
                                style: Theme.of(context).textTheme.titleMedium),
                            for (final item
                                in (record['details'] as Map).entries)
                              Padding(
                                  padding: const EdgeInsets.only(top: 6),
                                  child: Text('${item.key}: ${item.value}')),
                            if (widget.module == 'notifications' && record['link'] is String && record['link'] != '')
                                FilledButton.icon(
                                  icon: const Icon(Icons.schedule),
                                  label: Text(record['link_label'] as String? ?? 'View pickup window'),
                                  onPressed: () => Navigator.of(context).push(MaterialPageRoute(
                                    builder: (_) => LiveModuleScreen(api: widget.api, module: 'food',
                                      title: 'Food collection', offer: Uri.parse(record['link'] as String).fragment),
                                  )),
                                ),
                            if (record['download'] == true)
                              TextButton.icon(
                                  onPressed: _busy
                                      ? null
                                      : () => _download(record['id'] as String),
                                  icon: const Icon(Icons.download),
                                  label: const Text('Download document')),
                            for (final spec in record['actions'] as List)
                              OutlinedButton(
                                  onPressed: _busy
                                      ? null
                                      : () => _action(
                                          Map<String, dynamic>.from(
                                              spec as Map),
                                          record['id'] as String),
                                  child: Text('${spec['label']}')),
                          ])))),
          ],
        ]),
      );
}

class _ActionScreen extends StatefulWidget {
  const _ActionScreen(
      {required this.api, required this.module, required this.spec, this.id});
  final MobileApi api;
  final String module;
  final Map<String, dynamic> spec;
  final String? id;
  @override
  State<_ActionScreen> createState() => _ActionScreenState();
}

class _ActionScreenState extends State<_ActionScreen> {
  final _key = GlobalKey<FormState>();
  late final String _submissionKey = newFoodSubmissionKey();
  final _values = <String, String>{};
  final _files = <String, PlatformFile>{};
  bool _busy = false;
  String? _error;
  Future<void> _pick(String name) async {
    try {
      final result = await FilePicker.platform.pickFiles(
          type: FileType.custom,
          allowedExtensions: ['pdf', 'png', 'jpg', 'jpeg'],
          withData: true);
      if (result != null && mounted) {
        if (result.files.single.size > 5 * 1024 * 1024) {
          setState(() => _error = 'Maximum file size is 5 MB.');
          return;
        }
        setState(() => _files[name] = result.files.single);
      }
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to choose a file.');
    }
  }

  Future<void> _submit() async {
    if (_busy || !_key.currentState!.validate()) return;
    _key.currentState!.save();
    for (final field in widget.spec['fields'] as List) {
      if (field['kind'] == 'hidden') {
        _values[field['name'] as String] = field['value'] as String;
      }
    }
    if (widget.module == 'food' && widget.spec['action'] == 'create') {
      _values['request_key'] = _submissionKey;
    }
    for (final field in widget.spec['fields'] as List) {
      if (field['kind'] == 'file' &&
          field['required'] == true &&
          !_files.containsKey(field['name'])) {
        setState(() => _error = 'Please choose the required document.');
        return;
      }
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.api.workflowAction(
          widget.module,
          {
            'action': widget.spec['action'] as String,
            if (widget.id != null) 'record_id': widget.id!,
            ..._values
          },
          _files);
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted)
        setState(() => _error = e is MobileApiException
            ? e.message
            : 'Unable to save this record.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _field(Map f) {
    final name = f['name'] as String;
    final kind = f['kind'];
    final label = (f['label'] ?? '') as String;
    String? requiredValue(String? value) =>
        f['required'] == true && (value ?? '').trim().isEmpty
            ? 'Required'
            : null;
    if (kind == 'hidden') return const SizedBox.shrink();
    if (widget.module == 'food' && kind == 'datetime' &&
        const ['pickup_from', 'expires_at', 'proposed_pickup_at'].contains(name)) {
      return FormField<String>(
        initialValue: (f['value'] ?? '') as String,
        validator: (value) {
          final missing = requiredValue(value);
          if (missing != null) return missing;
          final time = DateTime.tryParse(value ?? '');
          if ((value ?? '').isNotEmpty && time == null) return 'Choose a valid date and time.';
          if (name == 'proposed_pickup_at' && time != null &&
              !time.isAfter(DateTime.now())) return 'Choose a future pickup time.';
          return null;
        },
        onSaved: (value) => _values[name] = value ?? '',
        builder: (state) {
          final local = DateTime.tryParse(state.value ?? '')?.toUtc().add(const Duration(hours: 5));
          return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            OutlinedButton.icon(
              icon: const Icon(Icons.schedule),
              label: Text(local == null
                  ? label
                  : '${label.split(' (').first}: ${MaterialLocalizations.of(context).formatMediumDate(local)} ${TimeOfDay.fromDateTime(local).format(context)} PKT'),
              onPressed: _busy ? null : () async {
                final now = DateTime.now().toUtc().add(const Duration(hours: 5));
                final initial = local ?? now.add(const Duration(hours: 1));
                final day = await showDatePicker(
                  context: context, initialDate: initial,
                  firstDate: DateTime(now.year - 1), lastDate: DateTime(now.year + 5),
                );
                if (day == null || !mounted) return;
                final time = await showTimePicker(context: context, initialTime: TimeOfDay.fromDateTime(initial));
                if (time == null || !mounted) return;
                state.didChange(DateTime.utc(day.year, day.month, day.day, time.hour, time.minute).subtract(const Duration(hours: 5)).toIso8601String());
              },
            ),
            if (f['required'] != true && local != null)
              TextButton(onPressed: _busy ? null : () => state.didChange(''), child: const Text('Clear time')),
            if (state.hasError) Text(state.errorText!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ]);
        },
      );
    }
    if (kind == 'file')
      return OutlinedButton.icon(
          onPressed: _busy ? null : () => _pick(name),
          icon: const Icon(Icons.upload_file),
          label: Text(_files[name]?.name ?? label));
    if (kind == 'select')
      return DropdownButtonFormField<String>(
          decoration: InputDecoration(labelText: label),
          isExpanded: true,
          items: (f['options'] as List)
              .map((o) => DropdownMenuItem<String>(
                  value: o['value'] as String,
                  child: Text(o['label'] as String,
                      overflow: TextOverflow.ellipsis)))
              .toList(),
          onChanged:
              _busy ? null : (v) => setState(() => _values[name] = v ?? ''),
          validator: requiredValue,
          onSaved: (v) => _values[name] = v ?? '');
    return TextFormField(
        initialValue: (f['value'] ?? '') as String,
        enabled: !_busy,
        obscureText: kind == 'password',
        decoration: InputDecoration(
            labelText: label,
            hintText: kind == 'datetime' ? '2027-01-01T12:00:00Z' : null),
        maxLines: name == 'reason' || name == 'note' ? 3 : 1,
        maxLength: name == 'reason' || name == 'note' ? 500 : null,
        keyboardType: kind == 'number'
            ? (widget.module == 'food' ? TextInputType.number : const TextInputType.numberWithOptions(decimal: true))
            : TextInputType.text,
        validator: (v) {
          final requiredError = requiredValue(v);
          if (requiredError != null) return requiredError;
          if (widget.module == 'food' && const {'quantity', 'approved_quantity', 'collected_quantity'}.contains(name)) {
            final amount = int.tryParse(v ?? '');
            if (amount == null || amount < 1 || amount > 100000) {
              return 'Enter a positive whole number (1–100000).';
            }
          }
          return null;
        },
        onSaved: (v) =>
            _values[name] = kind == 'password' ? (v ?? '') : (v ?? '').trim());
  }

  @override
  Widget build(BuildContext context) => Scaffold(
      appBar: AppBar(flexibleSpace: const HeaderSurface(), title: CareGridPageTitle('${widget.spec['label']}')),
      body: Form(
          key: _key,
          child: ListView(padding: const EdgeInsets.all(18), children: [
            if (_error != null)
              Text(_error!,
                  style: TextStyle(color: Theme.of(context).colorScheme.error)),
            for (final field in widget.spec['fields'] as List)
              if (field['kind'] != 'hidden') Padding(
                  padding: const EdgeInsets.only(bottom: 14),
                  child: _field(field as Map)),
            if (widget.module == 'food' && widget.spec['action'] == 'cancel')
              const Text('Withdraw this offer? Existing collection records are retained.'),
            if (widget.module == 'food' && widget.spec['action'] == 'suspend')
              const Padding(padding: EdgeInsets.only(bottom: 12),
                child: Text('Pause new requests, invitations and approvals. Existing approved pickups remain valid. You can resume before the deadline.')),
            if (widget.module == 'food' && widget.spec['action'] == 'resume')
              const Padding(padding: EdgeInsets.only(bottom: 12),
                child: Text('Resume accepting requests for the remaining portions. The original collection deadline still applies.')),
            if ((widget.spec['fields'] as List).isEmpty)
              Text(widget.spec['action'] == 'delete'
                  ? 'Delete this submitted prescription and its file permanently?'
                  : 'Confirm this action.'),
            FilledButton(
                onPressed: _busy ? null : _submit,
                child: Text(_busy ? 'Saving…' : widget.module == 'food' ? widget.spec['label'].toString() : 'Confirm')),
          ])));
}

