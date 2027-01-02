import 'dart:convert';

import 'package:caregrid_mobile/app/theme/caregrid_theme.dart';
import 'package:caregrid_mobile/core/network/mobile_api.dart';
import 'package:caregrid_mobile/features/restaurant/presentation/screens/food_listing_form.dart';
import 'package:caregrid_mobile/features/restaurant/presentation/screens/live_restaurant_workspace.dart';
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

Map<String, dynamic> createSpec({bool defaults = false}) => {
  'action': 'create',
  'label': 'List surplus food',
  'fields': [
    for (final name in ['title', 'food_type', 'description', 'quantity', 'unit',
        'pickup_address', 'pickup_latitude', 'pickup_longitude', 'pickup_from', 'expires_at'])
      {
        'name': name, 'label': name,
        'required': !const {'pickup_latitude', 'pickup_longitude', 'pickup_from'}.contains(name),
        'kind': name == 'quantity' ? 'number' : 'text',
        if (defaults && name == 'expires_at')
          'value': DateTime.now().toUtc().add(const Duration(days: 1)).toIso8601String(),
        if (name == 'unit') 'value': 'portions',
      },
  ],
};

Map<String, dynamic> listing(String title, {bool pending = false}) => {
  'id': '1', 'title': title,
  'details': {
    'Status': 'available', 'Quantity': '12 portions', 'Food type': 'Cooked meals',
    'Available portions': '12', 'Reserved portions': '0',
    'Collected portions': '0', 'Pending requests': pending ? '5' : '0',
    'Pickup': 'Fictional restaurant, test street', 'Deadline (PKT)': '04 Jan 2027 18:00',
    if (pending) 'Incoming NGO request #7': 'Test NGO | 5 requested | Requested',
  },
  'actions': [
    if (pending) {'action': 'approve', 'label': 'Approve collection', 'fields': []},
    if (pending) {'action': 'invite', 'label': 'Invite nearby NGO', 'fields': []},
  ],
};

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUp(() => FlutterSecureStorage.setMockInitialValues({'caregrid.mobile.session.v1': 'test-token'}));

  test('map pin accepts a coordinate pair or a full coordinate-query URL only', () {
    expect(PickupPin.parse('30.1, 70.2')!.query, '30.1000000,70.2000000');
    expect(PickupPin.parse('https://www.google.com/maps/search/?api=1&query=30.1%2C70.2')!.latitude, 30.1);
    expect(PickupPin.parse('91, 70'), isNull);
    expect(PickupPin.parse('30, 181'), isNull);
    expect(PickupPin.parse('https://example.org/?q=30,70'), isNull);
    expect(PickupPin.parse('https://www.google.com/maps/@30,70,12z'), isNull);
    expect(pickupMapUri('Test street').host, 'www.google.com');
  });

  test('quantity-only edits never enter the full editor', () {
    final spec = createSpec();
    spec['action'] = 'edit';
    for (final field in spec['fields'] as List) {
      if (field['name'] != 'quantity') field['kind'] = 'hidden';
    }
    expect(FoodListingForm.supports('food', spec), isFalse);
    expect(FoodListingForm.supports('food', createSpec()), isTrue);
  });

  testWidgets('restaurant overview exposes real records, actions, navigation and profile', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(() { tester.view.resetPhysicalSize(); tester.view.resetDevicePixelRatio(); });
    final api = MobileApi(baseUrl: 'https://caregrid.example/api/mobile/v1',
      client: MockClient((_) async => http.Response(jsonEncode({
        'forms': [createSpec()], 'records': [listing('Test rice', pending: true)],
      }), 200)));
    await api.restore();
    await tester.pumpWidget(MaterialApp(theme: CareGridTheme.light, home: LiveRestaurantWorkspace(
      api: api,
      profile: const {'full_name': 'Test restaurant', 'email': 'test@example.test'},
      onRefresh: () async {}, onSignOut: () async {},
    )));
    await tester.pumpAndSettle();
    expect(find.text('Restaurant dashboard'), findsOneWidget);
    expect(find.byKey(const Key('restaurant-create-listing')), findsOneWidget);
    expect(find.text('Available listings'), findsOneWidget);
    expect(find.byType(NavigationBar), findsOneWidget);
    expect(find.text('test@example.test'), findsNothing);

    await tester.tap(find.text('Pickups'));
    await tester.pumpAndSettle();
    expect(find.text('Test rice'), findsOneWidget);
    await tester.tap(find.text('Test rice'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Approve collection'), 160, scrollable: find.byType(Scrollable).first);
    expect(find.text('Approve collection'), findsOneWidget);
    expect(find.text('Invite nearby NGO'), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.text('Profile'));
    await tester.pumpAndSettle();
    expect(find.text('test@example.test'), findsOneWidget);
    await tester.tap(find.byTooltip('Security Preferences'));
    await tester.pumpAndSettle();
    expect(find.text('Account security'), findsOneWidget);
    expect(find.text('Verified email'), findsOneWidget);
    expect(find.text('Two-step verification'), findsOneWidget);
    expect(find.byKey(const Key('open-security-preferences')), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('Restaurant account'), findsOneWidget);
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox.shrink());
    api.close();
  });

  testWidgets('publish validates input, submits correct API values and refreshes live listings', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(() { tester.view.resetPhysicalSize(); tester.view.resetDevicePixelRatio(); });
    Map<String, dynamic>? payload;
    var reads = 0;
    final api = MobileApi(baseUrl: 'https://caregrid.example/api/mobile/v1',
      client: MockClient((request) async {
        if (request.method == 'POST') {
          payload = jsonDecode(request.body) as Map<String, dynamic>;
          return http.Response('{"ok":true,"record_id":"1"}', 200);
        }
        reads++;
        return http.Response(jsonEncode({
          'forms': [createSpec(defaults: true)],
          'records': [if (payload != null) listing(payload!['title'] as String)],
        }), 200);
      }));
    await api.restore();
    await tester.pumpWidget(MaterialApp(theme: CareGridTheme.light, home: LiveRestaurantWorkspace(
      api: api, profile: const {'full_name': 'Test restaurant', 'address': 'Fictional restaurant'},
      onRefresh: () async {}, onSignOut: () async {},
    )));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('restaurant-create-listing')));
    await tester.pumpAndSettle();
    expect(find.text('New food donation'), findsOneWidget);
    await tester.tap(find.byKey(const Key('publish-food-listing')));
    await tester.pumpAndSettle();
    expect(find.text('Enter a food name.'), findsOneWidget);
    expect(payload, isNull);
    final fields = find.byType(TextFormField);
    await tester.ensureVisible(fields.at(0));
    await tester.enterText(fields.at(0), 'Test rice boxes');
    await tester.ensureVisible(find.byType(DropdownButtonFormField<String>));
    await tester.tap(find.byType(DropdownButtonFormField<String>));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cooked meals').last);
    await tester.pumpAndSettle();
    final description = find.widgetWithText(TextFormField, 'Description *');
    await tester.ensureVisible(description);
    await tester.enterText(description, 'Sealed meal boxes');
    final quantity = find.widgetWithText(TextFormField, 'Number of portions *');
    await tester.ensureVisible(quantity);
    await tester.enterText(quantity, '12');
    await tester.tap(find.byKey(const Key('publish-food-listing')));
    await tester.pumpAndSettle();
    expect(payload!['title'], 'Test rice boxes');
    expect(payload!['food_type'], 'Cooked meals');
    expect(payload!['description'], 'Sealed meal boxes');
    expect(payload!['quantity'], '12');
    expect(payload!['unit'], 'portions');
    expect(payload!['pickup_address'], 'Fictional restaurant');
    expect(payload!['pickup_latitude'], '');
    expect(payload!['pickup_longitude'], '');
    expect(payload!['pickup_from'], '');
    expect(DateTime.parse(payload!['expires_at'] as String).isUtc, isTrue);
    expect(payload!['request_key'], matches(RegExp(r'^[0-9a-f-]{36}$')));
    expect(reads, greaterThanOrEqualTo(2));
    expect(find.text('Test rice boxes'), findsOneWidget);
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox.shrink());
    api.close();
  });
  testWidgets('suspend and resume use server actions and keep hidden version data', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(() { tester.view.resetPhysicalSize(); tester.view.resetDevicePixelRatio(); });
    var suspended = false;
    var version = 1;
    final submissions = <Map<String, dynamic>>[];
    final api = MobileApi(baseUrl: 'https://caregrid.example/api/mobile/v1',
      client: MockClient((request) async {
        if (request.method == 'POST') {
          final data = jsonDecode(request.body) as Map<String, dynamic>;
          submissions.add(data);
          suspended = data['action'] == 'suspend';
          version++;
          return http.Response('{"ok":true,"record_id":"1"}', 200);
        }
        final record = listing('Test rice');
        final details = record['details'] as Map;
        details['Status'] = suspended ? 'suspended' : 'available';
        details['Available portions'] = suspended ? '0' : '12';
        details['Suspension reason'] = suspended ? 'Kitchen maintenance' : '';
        record['actions'] = [
          {
            'action': suspended ? 'resume' : 'suspend',
            'label': suspended ? 'Resume listing' : 'Suspend listing',
            'fields': [
              if (!suspended) {'name': 'reason', 'kind': 'text', 'label': 'Suspension reason', 'required': true},
              {'name': 'version', 'kind': 'hidden', 'value': '$version', 'required': true},
            ],
          },
        ];
        return http.Response(jsonEncode({'forms': [createSpec()], 'records': [record]}), 200);
      }));
    await api.restore();
    await tester.pumpWidget(MaterialApp(theme: CareGridTheme.light, home: LiveRestaurantWorkspace(
      api: api, profile: const {'full_name': 'Test restaurant'}, onRefresh: () async {}, onSignOut: () async {},
    )));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Listings'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Test rice'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Suspend listing'));
    await tester.pumpAndSettle();
    expect(find.text('version'), findsNothing);
    await tester.tap(find.widgetWithText(FilledButton, 'Suspend listing'));
    await tester.pumpAndSettle();
    expect(find.text('Required'), findsOneWidget);
    expect(submissions, isEmpty);
    await tester.enterText(find.byType(TextFormField), 'Kitchen maintenance');
    await tester.tap(find.widgetWithText(FilledButton, 'Suspend listing'));
    await tester.pumpAndSettle();
    expect(submissions.single, {'action': 'suspend', 'record_id': '1', 'reason': 'Kitchen maintenance', 'version': '1'});
    await tester.tap(find.widgetWithText(ChoiceChip, 'Suspended'));
    await tester.pumpAndSettle();
    expect(find.text('Test rice'), findsOneWidget);
    await tester.tap(find.text('Test rice'));
    await tester.pumpAndSettle();
    expect(find.text('New requests and approvals are paused. Existing approved pickups remain valid.'), findsOneWidget);
    await tester.tap(find.text('Resume listing'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Resume listing'));
    await tester.pumpAndSettle();
    expect(submissions.last, {'action': 'resume', 'record_id': '1', 'version': '2'});
    expect(find.text('Test rice'), findsNothing);
    await tester.tap(find.widgetWithText(ChoiceChip, 'Open'));
    await tester.pumpAndSettle();
    expect(find.text('Test rice'), findsOneWidget);
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox.shrink());
    api.close();
  });

}
