import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../../app/theme/brand_tokens.dart';
import '../../../../core/network/mobile_api.dart';
import '../../../../core/widgets/caregrid_brand.dart';
import '../../../live_services/presentation/screens/live_services_screen.dart';
import 'food_listing_form.dart';
import '../../../auth/presentation/screens/account_security_screen.dart';

/// The restaurant's live, tenant-scoped food records (never demo counters).
class RestaurantListing {
  RestaurantListing(Map row)
      : id = row['id']?.toString() ?? '',
        title = row['title']?.toString() ?? 'Food listing',
        details = (row['details'] as Map? ?? {}).map((key, value) =>
            MapEntry(key.toString(), value?.toString() ?? '')),
        actions = (row['actions'] as List? ?? []).whereType<Map>()
            .map((action) => Map<String, dynamic>.from(action)).toList();

  final String id, title;
  final Map<String, String> details;
  final List<Map<String, dynamic>> actions;

  String get status => details['Status']?.toLowerCase() ?? 'unknown';
  int amount(String key) => int.tryParse(details[key] ?? '') ?? 0;
  int get available => amount('Available portions');
  int get reserved => amount('Reserved portions');
  int get pending => amount('Pending requests');
  int get collected => amount('Collected portions');
  int get missed => amount('Missed pickups awaiting closure');
  bool get isSuspended => status == 'suspended';
  bool get isClosed => const {'expired', 'withdrawn', 'cancelled', 'distributed'}.contains(status);
  bool get isOpen => !isClosed && !isSuspended;
  bool get hasPickup => pending > 0 || reserved > 0 || missed > 0 || bookings.isNotEmpty;
  bool get needsAttention => missed > 0 || actions.any((a) =>
      const {'approve', 'reject', 'missed'}.contains(a['action']));
  List<MapEntry<String, String>> get bookings => details.entries.where((entry) =>
      entry.key.startsWith('Incoming NGO request') ||
      entry.key.startsWith('Outgoing restaurant invitation')).toList();
}

/// Only the restaurant role is routed here by the authenticated workspace.
/// All actions come from the existing food workflow response, so tenant and
/// role permissions remain enforced on the server.
class LiveRestaurantWorkspace extends StatefulWidget {
  const LiveRestaurantWorkspace({
    super.key,
    required this.api,
    required this.profile,
    required this.onRefresh,
    required this.onSignOut,
  });

  final MobileApi api;
  final Map<String, dynamic> profile;
  final Future<void> Function() onRefresh;
  final Future<void> Function() onSignOut;

  @override
  State<LiveRestaurantWorkspace> createState() => _LiveRestaurantWorkspaceState();
}

class _LiveRestaurantWorkspaceState extends State<LiveRestaurantWorkspace> {
  int _tab = 0;
  String _filter = 'All';
  String _search = '';
  bool _busy = true;
  String? _error;
  List<RestaurantListing> _listings = [];
  Map<String, dynamic>? _create;

  String _profileValue(String key, [String fallback = 'Not recorded']) {
    final value = widget.profile[key]?.toString().trim() ?? '';
    return value.isEmpty ? fallback : value;
  }

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    if (!mounted) return;
    setState(() { _busy = true; _error = null; });
    try {
      final data = await widget.api.request('workflows/food/');
      if (!mounted) return;
      if (data['records'] is! List || data['forms'] is! List) {
        throw const MobileApiException('Food service is unavailable. Please contact your NGO.');
      }
      final listings = (data['records'] as List).whereType<Map>()
          .map(RestaurantListing.new).toList();
      final forms = (data['forms'] as List).whereType<Map>()
          .where((form) => form['action'] == 'create');
      setState(() {
        _listings = listings;
        _create = forms.isEmpty ? null : Map<String, dynamic>.from(forms.first);
      });
    } catch (error) {
      if (mounted) {
        setState(() {
          _listings = [];
          _create = null;
          _error = error is MobileApiException ? error.message : 'Unable to load your food listings.';
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _refresh() async {
    if (_busy) return;
    await widget.onRefresh();
    if (mounted) await _load();
  }

  Future<void> _publish() async {
    final spec = _create;
    if (_busy || spec == null) return;
    final saved = await showWorkflowAction(
      context, api: widget.api, module: 'food', spec: spec,
      pickupAddress: _profileValue('address', ''),
    );
    if (saved == true && mounted) {
      _searchController.clear();
      setState(() { _tab = 1; _filter = 'All'; _search = ''; });
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Food listing published.')));
      await _load();
    }
  }

  Future<void> _details(RestaurantListing listing) async {
    if (_busy) return;
    final saved = await Navigator.of(context).push<bool>(MaterialPageRoute(
      builder: (_) => _RestaurantListingDetail(api: widget.api, listing: listing),
    ));
    if (saved == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Listing updated.')));
      await _load();
    }
  }

  void _security() => Navigator.of(context).push(MaterialPageRoute<void>(
    builder: (_) => AccountSecurityScreen(api: widget.api),
  ));

  void _module(String module, String title) {
    Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) =>
        LiveModuleScreen(api: widget.api, module: module, title: title)));
  }

  Widget _metric(String label, String value, IconData icon) => Expanded(
    child: Card(
      elevation: 0,
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Icon(icon, color: CareGridPalette.primary, size: 22),
          const SizedBox(height: 12),
          Text(value, style: Theme.of(context).textTheme.headlineMedium),
          const SizedBox(height: 3),
          Text(label, style: Theme.of(context).textTheme.bodyMedium),
        ]),
      ),
    ),
  );

  Widget _notice(String title, String message, IconData icon, {Widget? action}) => Card(
    elevation: 0,
    child: Padding(
      padding: const EdgeInsets.all(18),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(icon, size: 30, color: CareGridPalette.primary),
        const SizedBox(height: 9),
        Text(title, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 5),
        Text(message),
        if (action != null) ...[const SizedBox(height: 10), action],
      ]),
    ),
  );

  List<Widget> _overview() {
    final open = _listings.where((listing) => listing.isOpen && listing.available > 0).length;
    final attention = _listings.where((listing) => listing.needsAttention).toList();
    final suspended = _listings.where((listing) => listing.isSuspended).length;
    return [
      Text('Restaurant dashboard', style: Theme.of(context).textTheme.headlineMedium),
      const SizedBox(height: 6),
      Text(_profileValue('full_name', 'Your restaurant'),
          style: Theme.of(context).textTheme.titleMedium),
      if (_profileValue('ngo_name', '').isNotEmpty)
        Text('Partner NGO: ${_profileValue('ngo_name')}'),
      const SizedBox(height: 16),
      Container(
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(
          gradient: CareGridPalette.headerGradient,
          borderRadius: BorderRadius.circular(18),
        ),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const Icon(Icons.volunteer_activism_outlined, size: 30, color: Colors.white),
          const SizedBox(height: 10),
          const Text('Share surplus food', style: TextStyle(fontSize: 21, fontWeight: FontWeight.w800, color: Colors.white)),
          const SizedBox(height: 6),
          const Text('Publish food available for collection by your eligible NGO.',
              style: TextStyle(color: Colors.white, height: 1.4)),
          const SizedBox(height: 16),
          FilledButton.icon(
            key: const Key('restaurant-create-listing'),
            style: FilledButton.styleFrom(backgroundColor: Colors.white, foregroundColor: CareGridPalette.primaryDeep),
            onPressed: _busy || _create == null ? null : _publish,
            icon: const Icon(Icons.add), label: const Text('List surplus food'),
          ),
        ]),
      ),
      const SizedBox(height: 17),
      if (!_busy && _error == null) ...[
        Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          _metric('Available listings', '$open', Icons.inventory_2_outlined),
          const SizedBox(width: 10),
          _metric('Listings needing review', '${attention.length}', Icons.pending_actions_outlined),
        ]),
        if (suspended > 0) OutlinedButton.icon(
          icon: const Icon(Icons.pause_circle_outline),
          label: Text('Suspended listings ($suspended)'),
          onPressed: () {
            _searchController.clear();
            setState(() { _filter = 'Suspended'; _search = ''; _tab = 1; });
          },
        ),
        if (_listings.length >= 100) const Padding(
          padding: EdgeInsets.only(top: 7),
          child: Text('Counts reflect the latest 100 listings returned by CareGrid.'),
        ),
        const SizedBox(height: 20),
        Text('Collection requests', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 10),
        if (attention.isEmpty)
          _notice('No requests to review', 'Incoming requests and missed collections will appear here.',
              Icons.event_available_outlined)
        else
          for (final item in attention.take(3)) ...[
            _listingCard(item), const SizedBox(height: 10),
          ],
        const SizedBox(height: 8),
        OutlinedButton.icon(
          onPressed: () => setState(() => _tab = 2),
          icon: const Icon(Icons.local_shipping_outlined),
          label: const Text('View pickups'),
        ),
      ],
    ];
  }

  Widget _listingCard(RestaurantListing listing) {
    final important = listing.needsAttention;
    return Card(
      elevation: 0,
      child: InkWell(
        borderRadius: BorderRadius.circular(CareGridLayout.cardRadius),
        onTap: _busy ? null : () => _details(listing),
        child: Padding(
          padding: const EdgeInsets.all(15),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(color: CareGridPalette.paleMint, borderRadius: BorderRadius.circular(12)),
                child: const Icon(Icons.restaurant_outlined, color: CareGridPalette.primary),
              ),
              const SizedBox(width: 11),
              Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(listing.title, style: Theme.of(context).textTheme.titleMedium),
                if ((listing.details['Food type'] ?? '').isNotEmpty) Text(listing.details['Food type']!),
                const SizedBox(height: 5),
                _Status(status: listing.status),
              ])),
              const Icon(Icons.chevron_right_rounded, color: CareGridPalette.secondaryText),
            ]),
            const SizedBox(height: 13),
            _StockSummary(listing: listing),
            if ((listing.details['Deadline (PKT)'] ?? '').isNotEmpty) ...[
              const SizedBox(height: 8),
              Text('Deadline: ${listing.details['Deadline (PKT)']} PKT'),
            ],
            if (important) ...[
              const SizedBox(height: 8),
              Text('Action required', style: TextStyle(color: CareGridPalette.goldDeep, fontWeight: FontWeight.w700)),
            ],
          ]),
        ),
      ),
    );
  }

  List<Widget> _listingPage() {
    final query = _search.trim().toLowerCase();
    final items = _listings.where((listing) {
      if (_filter == 'Open' && !listing.isOpen) return false;
      if (_filter == 'Suspended' && !listing.isSuspended) return false;
      if (_filter == 'Closed' && !listing.isClosed) return false;
      return query.isEmpty || '${listing.title} ${listing.details['Food type'] ?? ''}'.toLowerCase().contains(query);
    }).toList();
    return [
      Text('Food listings', style: Theme.of(context).textTheme.headlineMedium),
      const SizedBox(height: 12),
      FilledButton.icon(
        onPressed: _busy || _create == null ? null : _publish,
        icon: const Icon(Icons.add), label: const Text('List surplus food'),
      ),
      const SizedBox(height: 14),
      TextField(
        key: const Key('restaurant-listing-search'),
        controller: _searchController,
        onChanged: (value) => setState(() => _search = value),
        decoration: const InputDecoration(labelText: 'Search food listings', prefixIcon: Icon(Icons.search)),
      ),
      const SizedBox(height: 8),
      Wrap(spacing: 8, children: [
        for (final filter in ['All', 'Open', 'Suspended', 'Closed'])
          ChoiceChip(label: Text(filter), selected: _filter == filter,
            onSelected: (_) => setState(() => _filter = filter)),
      ]),
      const SizedBox(height: 12),
      if (!_busy && _error == null && items.isEmpty)
        _notice(_listings.isEmpty ? 'No food listings yet' : 'No matching listings',
            _listings.isEmpty ? 'Publish your first surplus food offer.' : 'Try another search or filter.',
            Icons.inventory_2_outlined),
      for (final item in items) ...[_listingCard(item), const SizedBox(height: 10)],
    ];
  }

  final _searchController = TextEditingController();

  List<Widget> _pickups() {
    final records = _listings.where((listing) => listing.hasPickup).toList();
    records.sort((a, b) => (b.needsAttention ? 1 : 0).compareTo(a.needsAttention ? 1 : 0));
    return [
      Text('Pickups & collections', style: Theme.of(context).textTheme.headlineMedium),
      const SizedBox(height: 6),
      const Text('Review NGO requests, reserved stock, invitations and pickup history.'),
      const SizedBox(height: 15),
      if (!_busy && _error == null && records.isEmpty)
        _notice('No pickup activity', 'Collections will appear when an NGO requests food or your restaurant sends an invitation.',
            Icons.local_shipping_outlined),
      for (final listing in records) ...[_listingCard(listing), const SizedBox(height: 10)],
    ];
  }

  List<Widget> _profilePage() => [
    Text('Restaurant account', style: Theme.of(context).textTheme.headlineMedium),
    const SizedBox(height: 14),
    Card(elevation: 0, child: ListTile(
      leading: const Icon(Icons.security, color: CareGridPalette.primary),
      title: const Text('Security Preferences'),
      subtitle: const Text('Email, two-step verification and Google sign-in'),
      trailing: const Icon(Icons.chevron_right),
      onTap: _security,
    )),
    const SizedBox(height: 10),
    Card(
      elevation: 0,
      child: Column(children: [
        ListTile(leading: const Icon(Icons.storefront_outlined),
          title: Text(_profileValue('full_name', 'Restaurant')), subtitle: const Text('Restaurant')),
        for (final entry in const {
          'email': 'Email', 'phone': 'Phone', 'address': 'Pickup address',
          'ngo_name': 'Partner NGO', 'account_status': 'Account status',
        }.entries)
          ListTile(title: Text(entry.value), subtitle: Text(_profileValue(entry.key))),
      ]),
    ),
    const SizedBox(height: 15),
    Card(
      elevation: 0,
      child: Column(children: [
        ListTile(leading: const Icon(Icons.help_outline), title: const Text('CareGrid help'),
            trailing: const Icon(Icons.chevron_right), onTap: () => _module('assistant', 'CareGrid help')),
        ListTile(leading: const Icon(Icons.notifications_outlined), title: const Text('Notifications'),
            trailing: const Icon(Icons.chevron_right), onTap: () => _module('notifications', 'Notifications')),
        ListTile(leading: const Icon(Icons.apps), title: const Text('All services'),
            trailing: const Icon(Icons.chevron_right), onTap: () => Navigator.of(context).push(
              MaterialPageRoute<void>(builder: (_) => LiveServicesScreen(api: widget.api)))),
        ListTile(leading: const Icon(Icons.logout), title: const Text('Sign out'), onTap: widget.onSignOut),
      ]),
    ),
  ];

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final children = switch (_tab) {
      1 => _listingPage(),
      2 => _pickups(),
      3 => _profilePage(),
      _ => _overview(),
    };
    return Scaffold(
      backgroundColor: CareGridPalette.canvas,
      appBar: AppBar(
        title: const CareGridBrandStrip(compact: true, inverse: false),
        actions: [
          IconButton(tooltip: 'Refresh', onPressed: _busy ? null : _refresh, icon: const Icon(Icons.refresh)),
          IconButton(tooltip: 'Security Preferences', onPressed: _security, icon: const Icon(Icons.security)),
          IconButton(tooltip: 'Notifications', onPressed: () => _module('notifications', 'Notifications'),
              icon: const Icon(Icons.notifications_none_rounded)),
        ],
      ),
      body: Column(children: [
        if (_busy) const LinearProgressIndicator(),
        Expanded(
          child: RefreshIndicator(
            onRefresh: _refresh,
            child: ListView(
              key: PageStorageKey('restaurant-tab-$_tab'),
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.fromLTRB(16, 14, 16, 20),
              children: [
                if (_error != null && _tab != 3) ...[
                  _notice('Food service unavailable', _error!, Icons.error_outline,
                      action: OutlinedButton(onPressed: _load, child: const Text('Try again'))),
                  const SizedBox(height: 12),
                ],
                ...children,
              ],
            ),
          ),
        ),
      ]),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: (index) => setState(() => _tab = index),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.dashboard_outlined), label: 'Home'),
          NavigationDestination(icon: Icon(Icons.restaurant_menu), label: 'Listings'),
          NavigationDestination(icon: Icon(Icons.local_shipping_outlined), label: 'Pickups'),
          NavigationDestination(icon: Icon(Icons.person_outline), label: 'Profile'),
        ],
      ),
    );
  }
}

class _Status extends StatelessWidget {
  const _Status({required this.status});
  final String status;

  @override
  Widget build(BuildContext context) {
    final positive = const {'available', 'approved', 'collected', 'distributed'}.contains(status);
    final suspended = status == 'suspended';
    final text = status.isEmpty ? 'Unknown' : status[0].toUpperCase() + status.substring(1).replaceAll('_', ' ');
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
      decoration: BoxDecoration(
        color: suspended ? CareGridPalette.goldTint : positive ? CareGridPalette.paleMint : CareGridPalette.paleNeutral,
        borderRadius: BorderRadius.circular(8),
      ),
      child: Text(text, style: TextStyle(
        color: suspended ? CareGridPalette.goldDeep : positive ? CareGridPalette.primaryDeep : CareGridPalette.secondaryText,
        fontWeight: FontWeight.w700, fontSize: 12,
      )),
    );
  }
}

class _StockSummary extends StatelessWidget {
  const _StockSummary({required this.listing});
  final RestaurantListing listing;

  @override
  Widget build(BuildContext context) => Wrap(
    spacing: 6, runSpacing: 6,
    children: [
      for (final entry in <String, int>{
        'Available': listing.available,
        'Reserved': listing.reserved,
        'Collected': listing.collected,
        if (listing.pending > 0) 'Requested': listing.pending,
      }.entries)
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 6),
          decoration: BoxDecoration(color: CareGridPalette.paleNeutral, borderRadius: BorderRadius.circular(8)),
          child: Text('${entry.key}: ${entry.value}', style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 12)),
        ),
    ],
  );
}

/// Use the same descriptor-driven authorized operations, without displaying
/// all the raw server fields on the dashboard.
class _RestaurantListingDetail extends StatelessWidget {
  const _RestaurantListingDetail({required this.api, required this.listing});
  final MobileApi api;
  final RestaurantListing listing;

  Future<void> _action(BuildContext context, Map<String, dynamic> action) async {
    final saved = await showWorkflowAction(context, api: api, module: 'food', spec: action, id: listing.id);
    if (saved == true && context.mounted) Navigator.of(context).pop(true);
  }

  Future<void> _map(BuildContext context, String address) async {
    try {
      if (!await launchUrl(pickupMapUri(address), mode: LaunchMode.externalApplication)) {
        throw StateError('Map unavailable');
      }
    } catch (_) {
      if (context.mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Could not open the map.')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final pickup = listing.details['Pickup'] ?? '';
    final management = listing.actions.where((a) => const {'edit', 'cancel', 'suspend', 'resume'}.contains(a['action']));
    final bookings = listing.actions.where((a) => !const {'edit', 'cancel', 'suspend', 'resume'}.contains(a['action']));
    return Scaffold(
      appBar: AppBar(title: const CareGridPageTitle('Food listing details')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(listing.title, style: Theme.of(context).textTheme.headlineMedium),
          const SizedBox(height: 6),
          Align(alignment: Alignment.centerLeft, child: _Status(status: listing.status)),
          if (listing.isSuspended) ...[
            const SizedBox(height: 12),
            const Text('New requests and approvals are paused. Existing approved pickups remain valid.'),
          ],
          if (management.isNotEmpty) ...[
            const SizedBox(height: 14),
            Text('Manage this listing', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            for (final action in management)
              Padding(padding: const EdgeInsets.only(bottom: 8), child: OutlinedButton.icon(
                onPressed: () => _action(context, action),
                icon: Icon(switch (action['action']) {
                  'suspend' => Icons.pause_circle_outline,
                  'resume' => Icons.play_circle_outline,
                  'cancel' => Icons.remove_circle_outline,
                  _ => Icons.edit_outlined,
                }),
                style: action['action'] == 'cancel'
                    ? OutlinedButton.styleFrom(foregroundColor: Theme.of(context).colorScheme.error) : null,
                label: Text(action['label'].toString()),
              )),
          ],
          const SizedBox(height: 14),
          Card(
            elevation: 0,
            child: Padding(padding: const EdgeInsets.all(16), child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Text('Stock and food', style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 12),
                _StockSummary(listing: listing),
                for (final key in ['Quantity', 'Food type', 'Description', 'Suspension reason', 'Withdrawal reason'])
                  if ((listing.details[key] ?? '').isNotEmpty) ...[
                    const SizedBox(height: 10), Text(key, style: const TextStyle(fontWeight: FontWeight.w700)),
                    Text(listing.details[key]!),
                  ],
              ],
            )),
          ),
          const SizedBox(height: 12),
          Card(
            elevation: 0,
            child: Padding(padding: const EdgeInsets.all(16), child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Text('Pickup details', style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 10),
                if (pickup.isNotEmpty) ...[
                  Text(pickup),
                  OutlinedButton.icon(onPressed: () => _map(context, pickup),
                      icon: const Icon(Icons.map_outlined), label: const Text('View pickup address on map')),
                ],
                for (final key in ['Pickup starts (PKT)', 'Deadline (PKT)'])
                  if ((listing.details[key] ?? '').isNotEmpty)
                    ListTile(contentPadding: EdgeInsets.zero, title: Text(key), subtitle: Text(listing.details[key]!)),
              ],
            )),
          ),
          const SizedBox(height: 18),
          Text('NGO collection activity', style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 9),
          if (listing.bookings.isEmpty) const Text('No requests or invitations recorded.'),
          for (final entry in listing.bookings)
            Padding(padding: const EdgeInsets.only(bottom: 7), child: Card(
              elevation: 0,
              child: Padding(padding: const EdgeInsets.all(14), child: Column(
                crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(entry.key, style: const TextStyle(fontWeight: FontWeight.w700)),
                  const SizedBox(height: 5),
                  for (final detail in entry.value.split(' | ')) Text(detail),
                ],
              )),
            )),
          if (listing.missed > 0) Text('${listing.missed} missed pickup(s) awaiting closure.'),
          if (bookings.isNotEmpty) ...[
            const SizedBox(height: 10),
            for (final action in bookings)
              Padding(padding: const EdgeInsets.only(bottom: 8), child: FilledButton(
                onPressed: () => _action(context, action), child: Text(action['label'].toString()),
              )),
          ],
        ],
      ),
    );
  }
}
