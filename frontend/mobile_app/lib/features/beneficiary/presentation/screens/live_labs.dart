/// The lab catalogue and booking history share the portal's protected workflow.
import 'package:material_ui/material_ui.dart';
import '../../../../core/network/mobile_api.dart';
import '../../../../app/theme/brand_tokens.dart';
import '../widgets/live_components.dart';

Future<void> downloadReport(
    BuildContext context, MobileApi api, String id) async {
  try {
    await api.saveWorkflowDocument('lab', id);
  } catch (e) {
    if (context.mounted)
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text(
              e is MobileApiException ? e.message : 'Download unavailable.')));
  }
}

class LiveLabs extends StatefulWidget {
  const LiveLabs(
      {super.key,
      required this.api,
      required this.bookings,
      required this.reportsOnly,
      required this.onChange,
      required this.onBrowse,
      required this.onBookings});
  final MobileApi api;
  final bool bookings, reportsOnly;
  final Future<void> Function() onChange;
  final VoidCallback onBrowse, onBookings;
  @override
  State<LiveLabs> createState() => _LiveLabsState();
}

class _LiveLabsState extends State<LiveLabs> {
  final _search = TextEditingController();
  late String _filter = widget.reportsOnly ? 'Reports' : 'All';
  List<Data> _items = [];
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final page = await widget.api.request('workflows/lab/');
      final field = widget.bookings ? 'booking' : 'slot';
      final rows = (page['records'] as List)
          .cast<Data>()
          .where((r) => r[field] != null)
          .toList();
      if (!widget.bookings) {
        rows.sort((a, b) {
          final left = a['slot'] as Data, right = b['slot'] as Data;
          final order =
              (right['subsidy'] as num).compareTo(left['subsidy'] as num);
          return order != 0
              ? order
              : (left['starts_at'] as String).compareTo(right['starts_at']);
        });
      }
      if (mounted) setState(() => _items = rows);
    } catch (e) {
      if (mounted)
        setState(() {
          _items = [];
          _error = e is MobileApiException
              ? e.message
              : 'Could not load lab records.';
        });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  bool _matches(Data r) {
    if (widget.bookings) {
      return switch (_filter) {
        'Upcoming' =>
          ['requested', 'approved'].contains(r['booking']['status']),
        'Completed' => r['booking']['status'] == 'completed',
        'Cancelled' =>
          ['cancelled', 'rejected'].contains(r['booking']['status']),
        'Reports' => r['download'] == true,
        _ => true,
      };
    }
    final slot = r['slot'];
    final haystack = "${r['title']} ${slot['lab']}".toLowerCase();
    return (_filter == 'All' || _filter == slot['category']) &&
        haystack.contains(_search.text.trim().toLowerCase());
  }

  Future<void> _perform(Data row, String action, {Data? replacement}) async {
    if (_busy) return;
    final slot = (replacement ?? row['slot'] ?? row['booking']) as Data;
    final cancel = action == 'cancel';
    final label = cancel
        ? 'Cancel appointment'
        : action == 'book'
            ? 'Request booking'
            : 'Reschedule';
    final confirmed = await showDialog<bool>(
        context: context,
        builder: (c) => AlertDialog(
                title: Text(label),
                scrollable: true,
                content: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(row['title'],
                          style: Theme.of(c).textTheme.titleMedium),
                      Text((row['slot'] ?? row['booking'])['lab']),
                      Text(dateText(slot['starts_at'], time: true)),
                      if (!cancel) ...[
                        const SizedBox(height: 10),
                        Text('You pay  ${money(slot['due'])}'),
                        const Text(
                            'The lab must approve this appointment. An active Digital ID is required.')
                      ],
                      if (cancel) const Text('Your slot will be released.'),
                    ]),
                actions: [
                  TextButton(
                      onPressed: () => Navigator.pop(c, false),
                      child: Text(cancel ? 'Keep booking' : 'Back')),
                  FilledButton(
                      onPressed: () => Navigator.pop(c, true),
                      child: const Text('Confirm')),
                ]));
    if (!mounted || confirmed != true) return;
    setState(() => _busy = true);
    var leavingCatalogue = false;
    try {
      await widget.api.workflowAction('lab', {
        'action': action,
        'record_id': row['id'],
        if (replacement != null) 'slot_id': '${replacement['slot_id']}',
        if (!cancel) 'expected_due': '${slot['due']}',
      }, {});
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text(cancel
              ? 'Booking cancelled.'
              : 'Booking submitted for lab approval.')));
      if (action == 'book') {
        leavingCatalogue = true;
        widget.onBookings();
        return;
      }
      await widget.onChange();
    } catch (e) {
      if (mounted)
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
            content: Text(e is MobileApiException
                ? e.message
                : 'Unable to save. Check your bookings before retrying.')));
    } finally {
      if (mounted) {
        setState(() => _busy = false);
        if (!leavingCatalogue) await _load();
      }
    }
  }

  Future<void> _reschedule(Data r) async {
    final choices = (r['booking']['alternatives'] as List? ?? []).cast<Data>();
    final replacement = await showModalBottomSheet<Data>(
        context: context,
        showDragHandle: true,
        builder: (c) => SafeArea(
                child: ListView(
                    shrinkWrap: true,
                    padding: const EdgeInsets.all(18),
                    children: [
                  Text('Choose a new time',
                      style: Theme.of(c).textTheme.titleMedium),
                  if (choices.isEmpty)
                    const Text(
                        'No other slots for this test at the same lab. Your current booking is unchanged.'),
                  for (final option in choices)
                    ListTile(
                        title: Text(dateText(option['starts_at'], time: true)),
                        subtitle: Text('You pay  ${money(option['due'])}'),
                        trailing: const Icon(Icons.chevron_right),
                        onTap: () => Navigator.pop(c, option)),
                ])));
    if (mounted && replacement != null)
      await _perform(r, 'reschedule', replacement: replacement);
  }

  Widget _slot(Data row) {
    final s = row['slot'] as Data;
    final ready = s['available'] > 0 && s['booked'] != true;
    final percent =
        s['price'] > 0 ? (100 * s['subsidy'] / s['price']).round() : 0;
    return Panel(children: [
      Wrap(spacing: 8, runSpacing: 5, children: [
        Tag(s['category']),
        if (percent > 0) Tag('$percent% Welfare Subsidy', gold: true)
      ]),
      const SizedBox(height: 10),
      Text(row['title'], style: Theme.of(context).textTheme.titleMedium),
      Text(s['lab']),
      Text(dateText(s['starts_at'], time: true)),
      const SizedBox(height: 12),
      Wrap(spacing: 24, runSpacing: 6, children: [
        Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Text('Standard fee'),
          Text(money(s['price']),
              style: TextStyle(
                  decoration:
                      s['subsidy'] > 0 ? TextDecoration.lineThrough : null))
        ]),
        Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Text('You pay'),
          Text(money(s['due']),
              style: const TextStyle(
                  color: CareGridPalette.primary,
                  fontWeight: FontWeight.w800,
                  fontSize: 18))
        ]),
      ]),
      if (s['instructions'] != '') Text('Preparation  ${s['instructions']}'),
      if (s['turnaround'] != '') Text('Report  ${s['turnaround']}'),
      const SizedBox(height: 12),
      Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 8,
          runSpacing: 8,
          children: [
            Text(
                "${s['available']} ${s['available'] == 1 ? 'slot' : 'slots'} available"),
            FilledButton(
                onPressed: _busy || !ready ? null : () => _perform(row, 'book'),
                child: Text(s['booked'] == true
                    ? 'Booked'
                    : ready
                        ? 'View & Book'
                        : 'Full')),
          ]),
    ]);
  }

  Widget _booking(Data row) {
    final b = row['booking'] as Data;
    final active = ['requested', 'approved'].contains(b['status']);
    return Panel(children: [
      Wrap(spacing: 8, runSpacing: 4, children: [
        Tag(b['status'].toString().replaceAll('_', ' ').toUpperCase()),
        if (row['download'] == true) const Tag('Report Ready', gold: true)
      ]),
      const SizedBox(height: 10),
      Text(row['title'], style: Theme.of(context).textTheme.titleMedium),
      Text('${b['lab']} · #${row['id']}'),
      Text(dateText(b['starts_at'], time: true)),
      if (active && b['instructions'] != '')
        Text('Preparation  ${b['instructions']}'),
      if (active || b['status'] == 'completed')
        Text('You pay  ${money(b['due'])} · Subsidy  ${money(b['subsidy'])}'),
      if (active) ...[
        const SizedBox(height: 10),
        Wrap(spacing: 8, children: [
          OutlinedButton(
              onPressed: _busy ? null : () => _reschedule(row),
              child: const Text('Reschedule')),
          TextButton(
              onPressed: _busy ? null : () => _perform(row, 'cancel'),
              child: const Text('Cancel',
                  style: TextStyle(color: CareGridPalette.danger))),
        ])
      ],
      if (row['download'] == true)
        FilledButton.icon(
            icon: const Icon(Icons.download),
            onPressed: () => downloadReport(context, widget.api, row['id']),
            label: const Text('Download report')),
    ]);
  }

  @override
  Widget build(BuildContext context) {
    final rows = _items.where(_matches).toList();
    return RefreshIndicator(
        onRefresh: _load,
        child: ListView.builder(
            padding: const EdgeInsets.all(16),
            physics: const AlwaysScrollableScrollPhysics(),
            itemCount: rows.length + 1,
            itemBuilder: (context, index) {
              if (index > 0)
                return Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: widget.bookings
                        ? _booking(rows[index - 1])
                        : _slot(rows[index - 1]));
              return Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (!widget.bookings) ...[
                      TextField(
                          controller: _search,
                          onChanged: (_) => setState(() {}),
                          decoration: const InputDecoration(
                              prefixIcon: Icon(Icons.search),
                              hintText: 'Search test or lab name…')),
                      const SizedBox(height: 10),
                    ],
                    Choices(
                        widget.bookings
                            ? const [
                                'All',
                                'Upcoming',
                                'Completed',
                                'Cancelled',
                                'Reports'
                              ]
                            : const [
                                'All',
                                'Blood Tests',
                                'Diabetes',
                                'Liver & Kidney',
                                'Radiology',
                                'Other'
                              ],
                        _filter,
                        (s) => setState(() => _filter = s)),
                    const SizedBox(height: 10),
                    Text(
                        widget.bookings
                            ? '${rows.length} matching records'
                            : 'Available tests (${rows.length}) · Sorted by subsidy',
                        style: Theme.of(context).textTheme.titleSmall),
                    const SizedBox(height: 12),
                    if (_busy) const LinearProgressIndicator(),
                    if (_error != null) ...[
                      Text(_error!),
                      TextButton(onPressed: _load, child: const Text('Retry'))
                    ],
                    if (!_busy && _error == null && rows.isEmpty)
                      Panel(children: [
                        const Icon(Icons.event_available_outlined,
                            size: 32, color: CareGridPalette.primary),
                        const SizedBox(height: 12),
                        Text(
                            widget.bookings
                                ? (_filter == 'Reports'
                                    ? 'No reports ready yet.'
                                    : 'No bookings match this filter.')
                                : _items.isEmpty
                                    ? 'No upcoming tests have been published by your NGO’s laboratories.'
                                    : 'No tests match your search.',
                            textAlign: TextAlign.center),
                        if (widget.bookings)
                          TextButton(
                              onPressed: widget.onBrowse,
                              child: const Text('Browse labs')),
                      ]),
                  ]);
            }));
  }
}
