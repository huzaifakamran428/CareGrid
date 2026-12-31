/// Signed-in beneficiary portal. Account and card state stay with the session owner.
import 'package:caregrid_mobile/core/widgets/caregrid_motion.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../../../../app/theme/brand_tokens.dart';
import '../../../../core/network/mobile_api.dart';
import '../../../../core/widgets/caregrid_brand.dart';
import '../../../complaints_feedback/presentation/screens/live_complaints_screen.dart';
import '../../../live_services/presentation/screens/live_services_screen.dart';
import '../../../chatbot/presentation/screens/live_help_screen.dart';
import '../widgets/beneficiary_navigation.dart';
import '../widgets/live_components.dart';
import 'live_labs.dart';

class LiveDashboard extends StatefulWidget {
  const LiveDashboard(
      {super.key,
      required this.api,
      required this.profile,
      required this.card,
      required this.identity,
      required this.onRefresh,
      required this.onSignOut});
  final MobileApi api;
  final Data profile, card;
  final Widget identity;
  final Future<void> Function() onRefresh, onSignOut;
  @override
  State<LiveDashboard> createState() => _LiveDashboardState();
}

class _LiveDashboardState extends State<LiveDashboard> {
  int _tab = 0, _reload = 0;
  bool _reportsOnly = false,
      _showPass = false,
      _newComplaint = false,
      _deleting = false;
  Data get _summary => widget.profile['dashboard'] as Data? ?? const {};
  Data? get _plan => _summary['welfare'] as Data?;
  bool get _active => widget.card['status'] == 'active';

  void _select(int index, {bool reports = false, bool complaint = false}) {
    if (index == _tab && !_showPass && !_reportsOnly && !complaint) return;
    setState(() {
      _tab = index;
      _showPass = false;
      _newComplaint = complaint;
      _reportsOnly = reports;
      _reload++;
    });
    widget.onRefresh();
  }

  Future<void> _refresh() async {
    await widget.onRefresh();
    if (mounted) setState(() => _reload++);
  }

  Future<void> _push(Widget screen) async {
    await Navigator.of(context)
        .push(MaterialPageRoute<void>(builder: (_) => screen));
    if (mounted && widget.api.signedIn) await widget.onRefresh();
  }

  void _open(String id, String title, {String? action}) {
    _push(LiveModuleScreen(
        api: widget.api, module: id, title: title, initialAction: action));
  }

  void _feedback() => _open('feedback', 'Service feedback', action: 'rate');
  void _medicine() => _open('pharmacy', 'Subsidy & Meds');
  void _application() => showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (context) => SafeArea(
          child: SingleChildScrollView(
              padding: const EdgeInsets.all(18), child: _decision())));

  Future<void> _delete(Data item) async {
    final approved = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
                title: const Text('Delete prescription?'),
                content: Text(
                    'Remove prescription #${item['id']} and its uploaded document permanently?'),
                actions: [
                  TextButton(
                      onPressed: () => Navigator.pop(context, false),
                      child: const Text('Keep')),
                  FilledButton(
                      onPressed: () => Navigator.pop(context, true),
                      child: const Text('Delete')),
                ]));
    if (!mounted || approved != true) return;
    setState(() => _deleting = true);
    try {
      await widget.api.workflowAction(
          'pharmacy', {'action': 'delete', 'record_id': '${item['id']}'}, {});
      await widget.onRefresh();
    } on MobileApiException catch (e) {
      if (mounted)
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _deleting = false);
    }
  }

  Widget _header(BuildContext context) {
    final unread = _summary['unread'] as int? ?? 0;
    final titles = [
      'Welcome, ${widget.profile['full_name']}',
      'Subsidized Lab Tests',
      'My Lab Bookings & Reports',
      "We're here to help.",
      'Beneficiary profile'
    ];
    final info = [
      'Registered via ${widget.profile['ngo_name'] ?? 'your NGO'}',
      'Compare partner laboratories and book with your Digital ID.',
      'Manage appointments and download reports.',
      'Raise a concern and track each update in one place.',
      'Your NGO manages identity and verification details.'
    ];
    final small = MediaQuery.sizeOf(context).height < 520;
    return Padding(
        padding: EdgeInsets.fromLTRB(16, 8, 10, small ? 4 : 14),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            if (_showPass)
              IconButton(
                  tooltip: 'Back',
                  onPressed: () => setState(() => _showPass = false),
                  icon: const Icon(Icons.arrow_back, color: Colors.white)),
            const Expanded(
                child: Align(
                    alignment: Alignment.centerLeft,
                    child: FittedBox(
                        fit: BoxFit.scaleDown, child: CareGridBrandStrip()))),
            
            IconButton(
                tooltip: 'Notifications',
                onPressed: () => _open('notifications', 'Notifications'),
                icon: Badge(
                    isLabelVisible: unread > 0,
                    label: Text('$unread'),
                    backgroundColor: CareGridPalette.gold,
                    textColor: CareGridPalette.ink,
                    child: const Icon(Icons.notifications_outlined,
                        color: Colors.white))),
            IconButton(
                tooltip: 'Refresh',
                onPressed: _refresh,
                icon: const Icon(Icons.refresh, color: Colors.white)),
            IconButton(
                tooltip: 'Sign out',
                onPressed: widget.onSignOut,
                icon: const Icon(Icons.logout, color: Colors.white)),
          ]),
          if (!small) ...[
            const SizedBox(height: 8),
            Wrap(spacing: 8, runSpacing: 4, children: [
              CareGridSectionTag(_showPass
                  ? 'Digital ID'
                  : [
                      _active ? 'Verified beneficiary' : 'Beneficiary',
                      'Subsidized diagnostics',
                      'Appointments & reports',
                      'Beneficiary support',
                      'My account'
                    ][_tab]),
              if (_tab == 0 && _plan != null && !_showPass)
                Tag('Labs ${_plan!['lab_percent']}% · Meds ${_plan!['medicine_percent']}%'),
            ]),
            const SizedBox(height: 8),
            Text(_showPass ? 'Digital ID Pass' : titles[_tab],
                style: const TextStyle(
                    color: Colors.white,
                    fontSize: 21,
                    fontWeight: FontWeight.w800)),
            if (!_showPass)
              Text(info[_tab],
                  style: const TextStyle(color: Colors.white, fontSize: 13)),
            if (!_showPass && _tab == 0 && _plan != null)
              Text(
                  'Monthly subsidy balance  ${money(_plan!['balance'])} / ${money(_plan!['limit'])}',
                  style: const TextStyle(
                      color: Color(0xffdbfaf1),
                      fontSize: 13,
                      fontWeight: FontWeight.w600)),
          ]
        ]));
  }

  Widget _subsidies() {
    final plan = _plan;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text('Welfare overview', style: Theme.of(context).textTheme.titleMedium),
      const SizedBox(height: 10),
      if (plan == null)
        const Text('Contact your NGO to link an active welfare plan.')
      else ...[
        LayoutBuilder(builder: (context, c) {
          final values = [
            (
              Icons.medication_outlined,
              '${plan['medicine_percent']}%',
              'Medicine support'
            ),
            (Icons.science_outlined, '${plan['lab_percent']}%', 'Lab support'),
            (
              Icons.account_balance_wallet_outlined,
              money(plan['balance']),
              'Available balance'
            )
          ];
          final stack = c.maxWidth < 326 ||
              MediaQuery.textScalerOf(context).scale(14) > 18;
          final cards = [
            for (final metric in values)
              Panel(padding: 10, children: [
                Align(
                    alignment: Alignment.centerLeft,
                    child: Icon(metric.$1,
                        color: CareGridPalette.primary, size: 19)),
                const SizedBox(height: 8),
                Align(
                    alignment: Alignment.centerLeft,
                    child: FittedBox(
                        fit: BoxFit.scaleDown,
                        child: Text(metric.$2,
                            style: const TextStyle(
                                fontWeight: FontWeight.w800, fontSize: 17)))),
                const SizedBox(height: 4),
                Text(metric.$3, style: Theme.of(context).textTheme.bodySmall),
              ]),
          ];
          if (stack)
            return Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                spacing: 8,
                children: cards);
          return IntrinsicHeight(
              child: Row(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  spacing: 8,
                  children: [
                for (final card in cards) Expanded(child: card),
              ]));
        }),
        const SizedBox(height: 6),
        Text(
            (plan['limit'] as num? ?? 0) == 0
                ? 'No monthly subsidy has been assigned.'
                : '${money(plan['used'])} used or reserved this month. Reservations count against your limit.',
            style: Theme.of(context).textTheme.bodySmall),
      ]
    ]);
  }

  Widget _grid() => LayoutBuilder(builder: (context, c) {
        final n = c.maxWidth >= 640
            ? 3
            : c.maxWidth < 300
                ? 1
                : 2;
        final tiles = [
          ActionTile(
              Icons.document_scanner_outlined,
              'Upload Prescription',
              'PDF, JPEG or PNG',
              () => _open('pharmacy', 'My prescriptions', action: 'submit')),
          ActionTile(Icons.biotech_outlined, 'Subsidized Labs',
              'Search & book tests', () => _select(1)),
          ActionTile(Icons.medication_outlined, 'Subsidy & Meds',
              'Prescriptions & quotes', _medicine),
          ActionTile(
              Icons.smart_toy_outlined,
              'CareGrid AI Chat',
              'Platform help & history',
              () => _push(LiveHelpScreen(api: widget.api))),
          ActionTile(Icons.assignment_outlined, 'Medical Reports',
              'View & download', () => _select(2, reports: true)),
          ActionTile(Icons.verified_user_outlined, 'Application Status',
              'Documents & decision', _application),
        ];
        return Wrap(spacing: 10, runSpacing: 10, children: [
          for (final tile in tiles)
            SizedBox(width: (c.maxWidth - 10 * (n - 1) - 0.5) / n, child: tile),
        ]);
      });

  Widget _decision() {
    final app = _summary['application'] as Data?;
    final eligibility = _summary['eligibility'] as Data?;
    return Panel(children: [
      Text('Application Status',
          style: Theme.of(context).textTheme.titleMedium),
      if (app == null)
        const Text(
            'No linked application. Contact your NGO for registration details.')
      else ...[
        const SizedBox(height: 10),
        Wrap(children: [Tag('${app['status']}'.toUpperCase())]),
        SelectableText('Reference  ${app['id']}'),
        Text('Submitted  ${dateText(app['submitted'])}'),
        if (app['reviewed'] != null)
          Text('Reviewed  ${dateText(app['reviewed'])}'),
        if ((app['decision'] ?? '') != '') Text('${app['decision']}'),
        const Divider(height: 24),
        if (eligibility != null) ...[
          Text('Welfare eligibility',
              style: Theme.of(context).textTheme.titleSmall),
          Text('${eligibility['status']}'),
          if (eligibility['valid_through'] != null)
            Text('Valid through ${eligibility['valid_through']}'),
          if (eligibility['message'] != null)
            Text('${eligibility['message']}'),
          const Divider(height: 24),
        ],
        Text('Verification documents',
            style: Theme.of(context).textTheme.titleSmall),
        if ((app['documents'] as List).isEmpty)
          const Text('No documents on file.'),
        for (final doc in app['documents'])
          ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.description_outlined),
              title: Text('${doc['kind']}'.replaceAll('_', ' ')),
              subtitle: Text(doc['filename'])),
      ]
    ]);
  }

  Widget _prescription() {
    final rx = _summary['prescription'] as Data?;
    return Panel(children: [
      Text('My Uploaded Prescription',
          style: Theme.of(context).textTheme.titleMedium),
      if (rx == null)
        const Text(
            'No current prescription. Upload a document to request a pharmacy review.')
      else ...[
        const SizedBox(height: 6),
        Text(
            '#${rx['id']} · ${rx['pharmacy_name']} · ${dateText(rx['created_at'])}'),
        Wrap(children: [Tag(rx['status'])]),
        if (rx['quoted_amount'] != null)
          Text('After subsidy  ${money(rx['quoted_amount'] - rx['subsidy'])}'),
      ],
      const SizedBox(height: 10),
      Wrap(spacing: 10, runSpacing: 6, children: [
        OutlinedButton.icon(
            onPressed: _medicine,
            icon: const Icon(Icons.visibility_outlined),
            label: Text(rx?['status'] == 'submitted'
                ? 'View / Update'
                : 'View prescriptions')),
        if (rx?['status'] == 'submitted')
          OutlinedButton.icon(
              onPressed: _deleting ? null : () => _delete(rx!),
              style: OutlinedButton.styleFrom(
                  foregroundColor: CareGridPalette.danger),
              icon: const Icon(Icons.delete_outline),
              label: const Text('Delete')),
      ])
    ]);
  }

  Widget _reports() {
    final report = _summary['report'] as Data?;
    return Panel(children: [
      Text('Recent Lab Report', style: Theme.of(context).textTheme.titleMedium),
      if (report == null)
        const Text('Your reports will appear here once your lab uploads them.')
      else ...[
        Text('${report['name']} · ${report['lab_name']}'),
        Text(dateText(report['starts_at'])),
        TextButton.icon(
            onPressed: () =>
                downloadReport(context, widget.api, report['id'].toString()),
            icon: const Icon(Icons.download),
            label: const Text('Download report'))
      ],
      const SizedBox(height: 8),
      OutlinedButton(
          onPressed: () => _select(2),
          child: const Text('View My Lab Bookings')),
    ]);
  }

  Widget _scroll(List<Widget> items) => RefreshIndicator(
      onRefresh: _refresh,
      child: ListView(
          key: ValueKey('page-$_tab-$_showPass'),
          padding: const EdgeInsets.fromLTRB(16, 18, 16, 28),
          physics: const AlwaysScrollableScrollPhysics(),
          children: [
            for (var i=0;i<items.length;i++)
              CareEntry(step:i,child:Padding(padding: const EdgeInsets.only(bottom: 14), child: items[i]))
          ]));

  List<Widget> _helpActions() => [
        OutlinedButton(
            onPressed: () => _select(3, complaint: true),
            child: const Text('Need Help? Submit a Complaint')),
        OutlinedButton(
            onPressed: _feedback,
            child: const Text('Rate Services & Share Feedback')),
      ];
  Widget _passButton() => FilledButton.icon(
      onPressed: () {
        setState(() => _showPass = true);
        widget.onRefresh();
      },
      icon: const Icon(Icons.badge_outlined),
      label: const Text('Open Digital ID Pass'));

  Widget _digitalIdSubsidy() {
    // Prefer the current Digital ID response; older servers expose welfare on
    // the profile only. Never display example data for a live beneficiary.
    final subsidy = widget.card['subsidy'] as Data?;
    final plan = widget.card.containsKey('subsidy') ? subsidy : _plan;
    if (plan == null) {
      return const Text('Subsidy information is unavailable. Contact your NGO.');
    }
    final status = subsidy?['status'];
    return Panel(children: [
      Text('Current subsidy entitlements',
          style: Theme.of(context).textTheme.titleMedium),
      const SizedBox(height: 10),
      ListTile(
        contentPadding: EdgeInsets.zero,
        leading: const Icon(Icons.medication_outlined),
        title: const Text('Medicine subsidy'),
        trailing: Text('${_active ? plan['medicine_percent'] : 0}%'),
      ),
      ListTile(
        contentPadding: EdgeInsets.zero,
        leading: const Icon(Icons.science_outlined),
        title: const Text('Laboratory subsidy'),
        trailing: Text('${_active ? plan['lab_percent'] : 0}%'),
      ),
      Text('Assigned by: ${widget.card['ngo_name'] ?? widget.profile['ngo_name'] ?? 'Your NGO'}'),
      Text('Monthly allowance: ${money(subsidy?['monthly_limit'] ?? plan['limit'])}'),
      if (subsidy?['effective_from'] != null)
        Text('Rate validity: ${dateText(subsidy?['effective_from'])} — ${subsidy?['valid_through'] == null ? 'No fixed end date' : dateText(subsidy?['valid_through'])}'),
      if (status != null)
        Text(status == 'active' ? 'Subsidy status: Active' : 'Subsidy status: $status. Contact your NGO.'),
      const Text('Actual coverage depends on eligibility, remaining allowance and authorized NGO funds.'),
    ]);
  }

  Widget _body() {
    if (_showPass)
      return _scroll([
        widget.identity,
        if (_active) ...[
          Text('Expires: ${dateText(widget.card['expires_at'])}'),
          OutlinedButton.icon(
              onPressed: () async {
                await Clipboard.setData(
                    ClipboardData(text: widget.card['digital_id']));
                if (mounted)
                  ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(content: Text('Digital ID copied.')));
              },
              icon: const Icon(Icons.copy),
              label: const Text('Copy Digital ID')),
        ],
        _digitalIdSubsidy(),
        Text(
            'Last updated: ${dateText(widget.card['updated_at'], time: true)}'),
        const Text(
            'Live status refreshes every 15 seconds while the app is open.'),
      ]);
    switch (_tab) {
      case 1:
      case 2:
        return LiveLabs(
            key: ValueKey('labs-$_tab-$_reload'),
            api: widget.api,
            bookings: _tab == 2,
            reportsOnly: _reportsOnly,
            onChange: widget.onRefresh,
            onBrowse: () => _select(1),
            onBookings: () => _select(2));
      case 3:
        return LiveComplaintsScreen(
            key: ValueKey('support-$_reload'),
            api: widget.api,
            onFeedback: _feedback,
            startOpen: _newComplaint);
      case 4:
        return _scroll([
          Panel(children: [
            for (final field in const {
              'full_name': 'Full name',
              'email': 'Email',
              'cnic': 'CNIC',
              'phone': 'Phone',
              'address': 'Address',
              'ngo_name': 'Registered NGO',
              'account_status': 'Account status'
            }.entries)
              ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(field.value),
                  subtitle: SelectableText(
                      '${widget.profile[field.key] ?? "Not recorded"}')),
            const Text('Your NGO manages profile changes.'),
          ]),
          _passButton(),
          _decision(),
          _subsidies(),
          OutlinedButton(
              onPressed: () => _select(3),
              child: const Text('View & track all complaints')),
          ..._helpActions(),
          FilledButton(
              onPressed: widget.onSignOut, child: const Text('Sign out')),
        ]);
      default:
        return _scroll([
          widget.identity,
          _passButton(),
          _subsidies(),
          Text('Welfare Services',
              style: Theme.of(context).textTheme.titleMedium),
          _grid(),
          _prescription(),
          _reports(),
          ..._helpActions(),
          OutlinedButton.icon(
              onPressed: () => _open('food', 'Food redistribution'),
              icon: const Icon(Icons.restaurant_outlined),
              label: const Text('Food redistribution')),
          FilledButton(
              onPressed: () => _push(LiveServicesScreen(api: widget.api)),
              child: const Text('Open live services')),
        ]);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        backgroundColor: CareGridPalette.primary,
        body: SafeArea(
            bottom: false,
            child: Column(children: [
              ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 984),
                  child: _header(context)),
              Expanded(
                child: ClipRRect(
                    borderRadius:
                        const BorderRadius.vertical(top: Radius.circular(26)),
                    child: ColoredBox(
                        color: CareGridPalette.canvas,
                        child: Center(
                            child: ConstrainedBox(
                                constraints:
                                    const BoxConstraints(maxWidth: 984),
                                child: CareEntry(key:ValueKey('$_tab-$_showPass'),child: _body()))))),
              ),
            ])),
        bottomNavigationBar:
            BeneficiaryNavigation(index: _tab, onSelected: (i) => _select(i)),
      );
}
