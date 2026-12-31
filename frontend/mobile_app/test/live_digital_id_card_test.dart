import 'package:caregrid_mobile/features/beneficiary/presentation/widgets/live_digital_id_card.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

const _profile = <String, dynamic>{
  'dashboard': {
    'welfare': {'medicine_percent': 99, 'lab_percent': 99, 'limit': 8000},
  },
};

const _base = <String, dynamic>{
  'status': 'active',
  'digital_id': 'CG-UNIQUE-210',
  'full_name': 'Fictional beneficiary',
  'ngo_name': 'Community Welfare NGO',
  'cnic': 'PRIVATE-CNIC',
  'address': 'PRIVATE-ADDRESS',
  'issued_at': '2026-12-01',
  'expires_at': '2027-12-01',
};

void main() {
  testWidgets('compact live pass fits narrow and desktop layouts and hides private fields',
      (tester) async {
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    tester.view.devicePixelRatio = 1;
    for (final width in [320.0, 1440.0]) {
      tester.view.physicalSize = Size(width, 850);
      await tester.pumpWidget(MaterialApp(
        home: Scaffold(
          body: Padding(
            padding: const EdgeInsets.all(12),
            child: LiveDigitalIdCard(
              profile: _profile,
              card: {
                ..._base,
                'subsidy': {
                  'status': 'active',
                  'medicine_percent': 0,
                  'lab_percent': 75.5,
                  'monthly_limit': 1500,
                  'reason': 'PRIVATE-REASON',
                },
              },
            ),
          ),
        ),
      ));
      await tester.pumpAndSettle();
      final size = tester.getSize(find.byKey(const ValueKey('live-compact-digital-id')));
      expect(size.width, lessThanOrEqualTo(420));
      // The test font is much wider than the production font; the card
      // may grow to keep text readable on a 320px screen.
      expect(size.height, lessThan(width == 320 ? 400 : 350));
      expect(find.text('CG-UNIQUE-210'), findsOneWidget);
      expect(find.text('0%'), findsOneWidget);
      expect(find.text('75.5%'), findsOneWidget);
      expect(find.text('Subsidy status: Active'), findsOneWidget);
      for (final private in ['PRIVATE-CNIC', 'PRIVATE-ADDRESS', 'PRIVATE-REASON']) {
        expect(find.text(private), findsNothing);
      }
      expect(tester.takeException(), isNull);
    }
  });

  testWidgets('unassigned, suspended and unavailable coverage never show stale rates',
      (tester) async {
    Future<void> show(Map<String, dynamic> card) async {
      await tester.pumpWidget(MaterialApp(
          home: Scaffold(body: LiveDigitalIdCard(card: card, profile: _profile))));
      await tester.pumpAndSettle();
    }

    await show({..._base, 'subsidy': {'status': 'unassigned', 'medicine_percent': 0, 'lab_percent': 0}});
    expect(find.text('Subsidy status: Unassigned'), findsOneWidget);
    expect(find.text('—'), findsNWidgets(2));
    await show({..._base, 'subsidy': {'status': 'suspended', 'medicine_percent': 50, 'lab_percent': 75}});
    expect(find.text('Subsidy status: Suspended'), findsOneWidget);
    expect(find.text('0%'), findsNWidgets(2));
    await show({..._base, 'subsidy': {
      'status': 'expired', 'medicine_percent': 50, 'lab_percent': 75,
      'inactive_reason': 'The assigned subsidy has expired.',
      'eligibility_status': 'Confirmed',
    }});
    expect(find.text('The assigned subsidy has expired.'), findsOneWidget);
    expect(find.text('Subsidy status: Expired'), findsOneWidget);
    expect(find.text('0%'), findsNWidgets(2));
    await show({..._base, 'subsidy': null});
    expect(find.text('Subsidy status: Unavailable'), findsOneWidget);
    expect(find.text('99%'), findsNothing);
    await show({..._base, 'status': 'blocked', 'subsidy': {'status': 'inactive', 'medicine_percent': 50, 'lab_percent': 75}});
    expect(find.text('CG-UNIQUE-210'), findsNothing);
    expect(find.text('ID unavailable for services'), findsOneWidget);
    expect(find.text('0%'), findsNWidgets(2));
  });
}
