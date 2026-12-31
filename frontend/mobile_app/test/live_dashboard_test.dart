import 'dart:convert';
import 'package:caregrid_mobile/core/network/mobile_api.dart';
import 'package:caregrid_mobile/features/beneficiary/presentation/screens/live_beneficiary_workspace.dart';
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const profile = {
  'role': 'beneficiary',
  'account_status': 'active',
  'full_name': 'Portal User',
  'ngo_name': 'Portal NGO',
  'email': 'portal@example.test',
  'dashboard': {
    'unread': 3,
    'eligibility': {
      'status': 'Clarification requested',
      'message': 'Bring the missing bill to your NGO.'
    },
    'application': {
      'id': 'APP-10',
      'status': 'approved',
      'documents': [
        {'kind': 'identity', 'filename': 'identity.pdf'}
      ]
    },
    'welfare': {
      'lab_percent': 60,
      'medicine_percent': 20,
      'limit': 12345,
      'balance': 12045,
      'used': 300
    },
    'prescription': {
      'id': 49,
      'pharmacy_name': 'Portal Pharmacy',
      'status': 'quoted',
      'quoted_amount': 600.0,
      'subsidy': 120.0
    },
    'report': {'id': 4, 'name': 'Earlier test', 'lab_name': 'Portal Lab'},
  }
};
const slot = {
  'id': '7',
  'title': 'Blood study',
  'slot': {
    'lab': 'Portal Lab',
    'starts_at': '2030-01-20T10:00:00Z',
    'category': 'Blood Tests',
    'instructions': '',
    'turnaround': 'Tomorrow',
    'price': 500,
    'due': 200,
    'subsidy': 300,
    'available': 1,
    'booked': false,
  }
};
const appointment = {
  'id': '8',
  'title': 'Booked study',
  'booking': {
    'lab': 'Portal Lab',
    'starts_at': '2030-01-20T10:00:00Z',
    'status': 'requested',
    'instructions': '',
    'due': 200,
    'subsidy': 300,
    'alternatives': [],
  }
};

void main() {
  for (final width in [390.0, 1440.0]) {
    testWidgets('live dashboard from profile to booking and support, $width px',
        (tester) async {
      tester.view.devicePixelRatio = 1;
      tester.view.physicalSize = Size(width, 900);
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      FlutterSecureStorage.setMockInitialValues(
          {'caregrid.mobile.session.v1': 'token'});
      final actions = <Map<String, dynamic>>[];
      http.Response reply(Object data) => http.Response(jsonEncode(data), 200,
          headers: {'content-type': 'application/json'});
      final api = MobileApi(
          baseUrl: 'https://portal.example.test/api/mobile/v1',
          client: MockClient((r) async {
            expect(r.headers['Authorization'], 'Bearer token');
            final path = r.url.path;
            if (path.endsWith('/digital-id/'))
              return reply({
                'status': 'active',
                'digital_id': 'LIVE-10',
                'full_name': 'Portal User',
                'cnic': 'Not recorded',
                'address': 'City',
                'issued_at': '2026-01-20',
                'ngo_name': 'Portal NGO',
                'subsidy': {
                  'status': 'active',
                  'medicine_percent': 40,
                  'lab_percent': 75,
                  'monthly_limit': 12345,
                  'effective_from': '2026-01-21T00:00:00Z',
                  'valid_through': '2030-01-01'
                }
              });
            if (path.endsWith('/workflows/lab/')) {
              if (r.method == 'POST') {
                actions.add(jsonDecode(r.body));
                return reply({});
              }
              return reply({
                'records': [slot, if (actions.isNotEmpty) appointment]
              });
            }
            if (path.endsWith('/complaints/'))
              return reply({
                'complaints': [
                  {
                    'subject': 'Missing reference',
                    'description': 'Follow up',
                    'reference': 'R-10',
                    'status': 'in_progress'
                  },
                  {
                    'subject': 'Earlier complaint',
                    'description': 'Done',
                    'reference': 'R-9',
                    'status': 'resolved',
                    'admin_response': 'Resolved by NGO'
                  },
                ]
              });
            return reply(profile);
          }));
      await tester
          .pumpWidget(MaterialApp(home: LiveBeneficiaryWorkspace(api: api)));
      await tester.pumpAndSettle();
      Future<void> press(String name) async {
        final finder = find.text(name);
        await tester.ensureVisible(finder);
        await tester.pumpAndSettle();
        await tester.tap(finder);
        await tester.pumpAndSettle();
      }

      for (final tab in ['Home', 'Labs', 'Bookings', 'Support', 'Profile']) {
        expect(find.text(tab), findsOneWidget);
      }
      expect(find.text('LIVE-10'), findsOneWidget);
      expect(find.textContaining('Rs. 12,045 / Rs. 12,345'), findsOneWidget);
      await press('Open Digital ID Pass');
      expect(find.text('Copy Digital ID'), findsOneWidget);
      await tester.scrollUntilVisible(find.text('Medicine subsidy'), 100);
      await tester.pumpAndSettle();
      expect(find.text('40%'), findsOneWidget);
      expect(find.text('75%'), findsOneWidget);
      expect(find.text('Subsidy status: Active'), findsOneWidget);
      await tester.tap(find.byTooltip('Back'));
      await tester.pumpAndSettle();
      await tester.drag(find.byType(ListView).first, const Offset(0, -550));
      await tester.pumpAndSettle();
      for (final label in [
        'Upload Prescription',
        'Subsidized Labs',
        'CareGrid AI Chat',
        'Subsidy & Meds',
        'Medical Reports',
        'Application Status'
      ]) {
        expect(find.text(label), findsOneWidget);
      }
      await press('Application Status');
      expect(find.text('identity.pdf'), findsOneWidget);
      expect(find.text('Clarification requested'), findsOneWidget);
      expect(find.text('Bring the missing bill to your NGO.'), findsOneWidget);
      await tester.tapAt(const Offset(6, 6));
      await tester.pumpAndSettle();
      await press('Medical Reports');
      expect(find.text('No reports ready yet.'), findsOneWidget);
      await press('Labs');
      expect(find.text('Rs. 200'), findsOneWidget);
      await press('Diabetes');
      expect(find.text('No tests match your search.'), findsOneWidget);
      await press('Blood Tests');
      await tester.enterText(find.byType(TextField), 'unrelated');
      await tester.pumpAndSettle();
      expect(find.text('View & Book'), findsNothing);
      await tester.enterText(find.byType(TextField), 'Portal');
      await tester.pumpAndSettle();
      await press('View & Book');
      expect(actions, isEmpty);
      await press('Confirm');
      expect(actions, [
        {'action': 'book', 'record_id': '7', 'expected_due': '200'}
      ]);
      await press('Upcoming');
      expect(find.text('Booked study'), findsOneWidget);
      await press('Cancelled');
      expect(find.text('No bookings match this filter.'), findsOneWidget);
      await press('Support');
      expect(find.text('2 Total requests'), findsOneWidget);
      await press('Resolved');
      expect(find.text('Missing reference'), findsNothing);
      await press('Earlier complaint');
      expect(find.text('Resolved by NGO'), findsOneWidget);
      await press('Profile');
      expect(find.text('Beneficiary profile'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
    });
  }
}
