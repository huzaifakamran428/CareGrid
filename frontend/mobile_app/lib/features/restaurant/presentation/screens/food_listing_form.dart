import 'dart:math';

import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../../app/theme/brand_tokens.dart';
import '../../../../core/network/mobile_api.dart';
import '../../../../core/widgets/caregrid_brand.dart';

/// A confirmed pickup pin, not an inferred location or a map's camera centre.
class PickupPin {
  const PickupPin(this.latitude, this.longitude);

  final double latitude;
  final double longitude;

  static PickupPin? parse(String input) {
    var value = input.trim();
    final uri = Uri.tryParse(value);
    if (uri != null && uri.scheme == 'https' &&
        const {'www.google.com', 'maps.google.com', 'google.com'}.contains(uri.host)) {
      value = uri.queryParameters['query'] ?? uri.queryParameters['q'] ?? '';
    }
    final match = RegExp(r'^([+-]?\d+(?:\.\d+)?)\s*,\s*([+-]?\d+(?:\.\d+)?)$').firstMatch(value);
    if (match == null) return null;
    final lat = double.tryParse(match.group(1)!);
    final lon = double.tryParse(match.group(2)!);
    if (lat == null || lon == null || !lat.isFinite || !lon.isFinite ||
        lat.abs() > 90 || lon.abs() > 180) {
      return null;
    }
    return PickupPin(lat, lon);
  }

  String get latitudeValue => latitude.toStringAsFixed(7);
  String get longitudeValue => longitude.toStringAsFixed(7);
  String get query => '$latitudeValue,$longitudeValue';
}

Uri pickupMapUri(String query) => Uri.https('www.google.com', '/maps/search/', {
  'api': '1',
  'query': query,
});

String newFoodSubmissionKey() {
  final random = Random.secure();
  final bytes = List<int>.generate(16, (_) => random.nextInt(256));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  final hex = bytes.map((b) => b.toRadixString(16).padLeft(2, '0')).join();
  return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
}

/// The create and full-edit flows share a single form. Quantity-only edits
/// must use the server's restricted form, retaining its hidden original values.
class FoodListingForm extends StatefulWidget {
  const FoodListingForm({
    super.key,
    required this.api,
    required this.spec,
    this.recordId,
    this.pickupAddress = '',
  });

  final MobileApi api;
  final Map<String, dynamic> spec;
  final String? recordId;
  final String pickupAddress;

  static bool supports(String module, Map<String, dynamic> spec) {
    if (module != 'food' || !const {'create', 'edit'}.contains(spec['action'])) {
      return false;
    }
    final fields = (spec['fields'] as List? ?? []).whereType<Map>();
    return fields.any((field) => field['name'] == 'title' && field['kind'] != 'hidden') &&
        fields.any((field) => field['name'] == 'expires_at' && field['kind'] != 'hidden');
  }

  @override
  State<FoodListingForm> createState() => _FoodListingFormState();
}

class _FoodListingFormState extends State<FoodListingForm> {
  static const _categories = <String>[
    'Cooked meals', 'Bakery and bread', 'Fruit and vegetables',
    'Packaged food', 'Dairy products', 'Other',
  ];
  static const _pkt = Duration(hours: 5);

  final _form = GlobalKey<FormState>();
  late final String _submissionKey = newFoodSubmissionKey();
  late final Map<String, Map> _fields = {
    for (final field in (widget.spec['fields'] as List).whereType<Map>())
      field['name'].toString(): field,
  };
  late final _title = TextEditingController(text: _initial('title'));
  late final _description = TextEditingController(text: _initial('description'));
  late final _quantity = TextEditingController(text: _initial('quantity'));
  late final _address = TextEditingController(text: _initial('pickup_address').isEmpty && !_editing
      ? widget.pickupAddress : _initial('pickup_address'));
  late final _customType = TextEditingController(text: _categories.contains(_initial('food_type')) ? '' : _initial('food_type'));
  late String? _category = _initial('food_type').isEmpty ? null
      : _categories.where((c) => c != 'Other').contains(_initial('food_type'))
          ? _initial('food_type') : 'Other';
  late String? _unit = !_editing || const {'portion', 'portions'}.contains(_initial('unit'))
      ? (_editing ? _initial('unit') : 'portions') : null;
  late DateTime? _start = DateTime.tryParse(_initial('pickup_from'))?.toUtc();
  late DateTime? _deadline = DateTime.tryParse(_initial('expires_at'))?.toUtc();
  late PickupPin? _pin = PickupPin.parse('${_initial('pickup_latitude')},${_initial('pickup_longitude')}');
  bool _busy = false;
  bool _submitted = false;
  String? _error;

  bool get _editing => widget.spec['action'] == 'edit';
  String _initial(String key) => _fields[key]?['value']?.toString() ?? '';
  bool _required(String key) => _fields[key]?['required'] == true;
  String? _validateText(String? value, String label, int limit, {bool required = true}) {
    final trimmed = (value ?? '').trim();
    if (required && trimmed.isEmpty) return 'Enter $label.';
    if (trimmed.length > limit) return 'Use at most $limit characters.';
    return null;
  }

  @override
  void dispose() {
    _title.dispose();
    _description.dispose();
    _quantity.dispose();
    _address.dispose();
    _customType.dispose();
    super.dispose();
  }

  Future<void> _openMap(String query) async {
    if (query.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Enter the pickup address first.')));
      return;
    }
    try {
      if (!await launchUrl(pickupMapUri(query.trim()), mode: LaunchMode.externalApplication)) {
        throw StateError('Map unavailable');
      }
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Could not open the map.')));
      }
    }
  }

  Future<void> _attachPin() async {
    final result = await showDialog<PickupPin>(
      context: context,
      builder: (context) => _PickupPinDialog(initial: _pin),
    );
    if (mounted && result != null) setState(() => _pin = result);
  }

  Future<DateTime?> _chooseDate(DateTime? value) async {
    final now = DateTime.now().toUtc().add(_pkt);
    final initial = (value?.add(_pkt) ?? now.add(const Duration(hours: 1)));
    final today = DateTime(now.year, now.month, now.day);
    final first = initial.isBefore(today) ? DateTime(initial.year, initial.month, initial.day) : today;
    final day = await showDatePicker(
      context: context,
      initialDate: DateTime(initial.year, initial.month, initial.day),
      firstDate: first,
      lastDate: DateTime(now.year + 5, 12, 31),
      helpText: 'Select date (Pakistan time)',
    );
    if (day == null || !mounted) return null;
    final time = await showTimePicker(
      context: context,
      initialTime: TimeOfDay.fromDateTime(initial),
      helpText: 'Select time (PKT)',
    );
    if (time == null || !mounted) return null;
    return DateTime.utc(day.year, day.month, day.day, time.hour, time.minute).subtract(_pkt);
  }

  Future<void> _submit() async {
    if (_busy) return;
    FocusScope.of(context).unfocus();
    setState(() { _submitted = true; _error = null; });
    final invalid = _form.currentState!.validateGranularly();
    if (invalid.isNotEmpty) {
      await Scrollable.ensureVisible(invalid.first.context,
          duration: const Duration(milliseconds: 250), alignment: .12);
      return;
    }
    final values = <String, String>{
      for (final item in _fields.values)
        if (item['kind'] == 'hidden') item['name'].toString(): item['value']?.toString() ?? '',
      'action': widget.spec['action'].toString(),
      if (widget.recordId != null) 'record_id': widget.recordId!,
      if (!_editing) 'request_key': _submissionKey,
      'title': _title.text.trim(),
      'food_type': _category == 'Other' ? _customType.text.trim() : _category ?? '',
      'description': _description.text.trim(),
      'quantity': _quantity.text.trim(),
      'unit': _unit!,
      'pickup_address': _address.text.trim(),
      'pickup_latitude': _pin?.latitudeValue ?? '',
      'pickup_longitude': _pin?.longitudeValue ?? '',
      'pickup_from': _start?.toIso8601String() ?? '',
      'expires_at': _deadline!.toIso8601String(),
    };
    setState(() => _busy = true);
    try {
      await widget.api.workflowAction('food', values, {});
      if (mounted) Navigator.of(context).pop(true);
    } catch (error) {
      if (mounted) {
        setState(() => _error = error is MobileApiException
            ? error.message : 'Unable to save the listing. Please try again.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _section(String title, IconData icon, List<Widget> children) {
    return Card(
      elevation: 0,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [
            Icon(icon, size: 21, color: CareGridPalette.primary),
            const SizedBox(width: 9),
            Expanded(child: Text(title, style: Theme.of(context).textTheme.titleMedium)),
          ]),
          const SizedBox(height: 16),
          for (var i = 0; i < children.length; i++) ...[
            if (i > 0) const SizedBox(height: 14),
            children[i],
          ],
        ]),
      ),
    );
  }

  Widget _textField({
    required String label,
    required TextEditingController controller,
    required String? Function(String?) validator,
    String? hint,
    int lines = 1,
    TextInputType? keyboard,
  }) => TextFormField(
    controller: controller,
    enabled: !_busy,
    keyboardType: keyboard,
    textCapitalization: keyboard == TextInputType.number ? TextCapitalization.none : TextCapitalization.sentences,
    maxLines: lines,
    textInputAction: lines == 1 ? TextInputAction.next : TextInputAction.newline,
    decoration: InputDecoration(labelText: label, hintText: hint),
    validator: validator,
    onChanged: controller == _address ? (_) => setState(() => _pin = null) : null,
  );

  Widget _dateField({required bool deadline}) {
    final label = deadline ? 'Collection deadline *' : 'Pickup starts (optional)';
    return FormField<DateTime>(
      initialValue: deadline ? _deadline : _start,
      validator: (value) {
        if (deadline) {
          if (value == null) return 'Choose a collection deadline.';
          if (!value.isAfter(DateTime.now().toUtc())) return 'Choose a deadline in the future.';
        }
        if (_start != null && _deadline != null && !_start!.isBefore(_deadline!)) {
          return deadline ? 'Deadline must be after pickup starts.' : 'Pickup must start before the deadline.';
        }
        return null;
      },
      builder: (state) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        InkWell(
          borderRadius: BorderRadius.circular(14),
          onTap: _busy ? null : () async {
            final value = await _chooseDate(state.value);
            if (value == null || !mounted) return;
            setState(() {
              if (deadline) { _deadline = value; } else { _start = value; }
            });
            state.didChange(value);
          },
          child: InputDecorator(
            decoration: InputDecoration(
              labelText: label,
              prefixIcon: const Icon(Icons.calendar_today_outlined),
              errorText: state.errorText,
              suffixIcon: !deadline && state.value != null ? IconButton(
                tooltip: 'Clear pickup start',
                onPressed: _busy ? null : () {
                  setState(() => _start = null);
                  state.didChange(null);
                },
                icon: const Icon(Icons.close),
              ) : const Icon(Icons.expand_more),
            ),
            child: Text(state.value == null
                ? (deadline ? 'Select date and time' : 'Available immediately')
                : '${DateFormat('dd MMM yyyy, h:mm a').format(state.value!.add(_pkt))} PKT'),
          ),
        ),
      ]),
    );
  }

  @override
  Widget build(BuildContext context) {
    final categoryRequired = _required('food_type');
    final descriptionRequired = _required('description');
    return Scaffold(
        appBar: AppBar(title: CareGridPageTitle(_editing ? 'Edit food listing' : 'List surplus food')),
        body: Form(
          key: _form,
          autovalidateMode: _submitted ? AutovalidateMode.onUserInteraction : AutovalidateMode.disabled,
          child: Column(children: [
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(16, 14, 16, 20),
                keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
                // Keep every FormField mounted, including off-screen required fields.
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                  Text(_editing ? 'Update your offer' : 'New food donation', style: Theme.of(context).textTheme.headlineMedium),
                  const SizedBox(height: 4),
                  const Text('Fields marked * are required. Your NGO will see the pickup details.'),
                  const SizedBox(height: 16),
                  _section('Food details', Icons.restaurant_menu, [
                    _textField(label: 'Food name *', controller: _title,
                      hint: 'e.g. Chicken rice boxes', validator: (v) => _validateText(v, 'a food name', 160)),
                    DropdownButtonFormField<String>(
                      initialValue: _category,
                      isExpanded: true,
                      decoration: InputDecoration(labelText: 'Food category${categoryRequired ? ' *' : ''}'),
                      hint: const Text('Select category'),
                      items: _categories.map((c) => DropdownMenuItem(value: c, child: Text(c))).toList(),
                      onChanged: _busy ? null : (value) => setState(() => _category = value),
                      validator: (v) => categoryRequired && v == null ? 'Choose a food category.' : null,
                    ),
                    if (_category == 'Other')
                      _textField(label: 'Food category name *', controller: _customType,
                        validator: (v) => _validateText(v, 'a category name', 60)),
                    _textField(label: 'Description${descriptionRequired ? ' *' : ''}',
                      controller: _description, hint: 'Contents, packaging and any known allergens',
                      lines: 3, validator: (v) => _validateText(v, 'a description', 500, required: descriptionRequired)),
                  ]),
                  const SizedBox(height: 12),
                  _section('Quantity', Icons.inventory_2_outlined, [
                    _textField(label: 'Number of portions *', controller: _quantity,
                      hint: 'e.g. 12', keyboard: TextInputType.number, validator: (value) {
                        final quantity = int.tryParse((value ?? '').trim());
                        return quantity == null || quantity < 1 || quantity > 100000
                            ? 'Enter a whole number between 1 and 100,000.' : null;
                      }),
                    if (_unit == null)
                      DropdownButtonFormField<String>(
                        initialValue: _unit, isExpanded: true,
                        decoration: const InputDecoration(labelText: 'Unit *', helperText: 'Confirm the quantity in portions.'),
                        items: const [DropdownMenuItem(value: 'portions', child: Text('Portions'))],
                        validator: (v) => v == null ? 'Confirm portions as the unit.' : null,
                        onChanged: _busy ? null : (v) => setState(() => _unit = v),
                      )
                    else
                      const Text('Unit: portions'),
                  ]),
                  const SizedBox(height: 12),
                  _section('Pickup location', Icons.location_on_outlined, [
                    _textField(label: 'Pickup address *', controller: _address, lines: 2,
                      hint: 'Restaurant, street, area and city', validator: (v) => _validateText(v, 'the pickup address', 300)),
                    OutlinedButton.icon(
                      onPressed: _busy || (_pin == null && _address.text.trim().isEmpty)
                          ? null : () => _openMap(_pin?.query ?? _address.text),
                      icon: const Icon(Icons.map_outlined),
                      label: const Text('Open pickup location on map'),
                    ),
                    if (_pin != null)
                      ListTile(
                        contentPadding: EdgeInsets.zero,
                        leading: const Icon(Icons.check_circle, color: CareGridPalette.primary),
                        title: const Text('Map pin attached'),
                        subtitle: Text(_pin!.query),
                        trailing: IconButton(tooltip: 'Remove map pin', icon: const Icon(Icons.close),
                          onPressed: _busy ? null : () => setState(() => _pin = null)),
                      ),
                    TextButton.icon(
                      onPressed: _busy ? null : _attachPin,
                      icon: const Icon(Icons.add_location_alt_outlined),
                      label: Text(_pin == null ? 'Attach map pin (optional)' : 'Change map pin'),
                    ),
                    const Text('A confirmed map pin allows CareGrid to check whether your approved NGO covers this pickup area.'),
                  ]),
                  const SizedBox(height: 12),
                  _section('Collection window', Icons.schedule, [
                    _dateField(deadline: false),
                    _dateField(deadline: true),
                    const Text('Times are shown in Pakistan Standard Time (PKT).'),
                  ]),
                  ],
                ),
              ),
            ),
            Material(
              color: Colors.white,
              elevation: 2,
              child: SafeArea(
                top: false,
                minimum: const EdgeInsets.fromLTRB(16, 10, 16, 10),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  if (_error != null) Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
                  ),
                  FilledButton.icon(
                    key: const Key('publish-food-listing'),
                    onPressed: _busy ? null : _submit,
                    icon: _busy ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                        : Icon(_editing ? Icons.save_outlined : Icons.check_circle_outline),
                    label: Text(_busy ? 'Saving…' : _editing ? 'Save changes' : 'Publish food listing'),
                  ),
                ]),
              ),
            ),
          ]),
        ),
    );
  }
}

class _PickupPinDialog extends StatefulWidget {
  const _PickupPinDialog({this.initial});
  final PickupPin? initial;

  @override
  State<_PickupPinDialog> createState() => _PickupPinDialogState();
}

class _PickupPinDialogState extends State<_PickupPinDialog> {
  final _form = GlobalKey<FormState>();
  late final _input = TextEditingController(text: widget.initial?.query ?? '');

  @override
  void dispose() {
    _input.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Attach pickup pin'),
    content: Form(
      key: _form,
      child: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, children: [
        const Text('In Maps, drop a pin on the exact pickup entrance and copy its coordinate pair. Paste it here. Full Google Maps links containing a coordinate query also work.'),
        const SizedBox(height: 12),
        TextFormField(
          controller: _input,
          decoration: const InputDecoration(labelText: 'Map pin', hintText: 'Latitude, longitude'),
          validator: (v) => PickupPin.parse(v ?? '') == null
              ? 'Paste a valid latitude, longitude pair. Short map links are not supported.' : null,
        ),
      ])),
    ),
    actions: [
      TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
      FilledButton(onPressed: () {
        if (_form.currentState!.validate()) Navigator.pop(context, PickupPin.parse(_input.text));
      }, child: const Text('Attach pin')),
    ],
  );
}
