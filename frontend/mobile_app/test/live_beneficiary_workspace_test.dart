import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:caregrid_mobile/core/network/mobile_api.dart';
import 'package:caregrid_mobile/features/beneficiary/presentation/screens/live_beneficiary_workspace.dart';

void main() {
  testWidgets('restored session shows server data; blocked account returns to sign in', (tester) async {
    FlutterSecureStorage.setMockInitialValues({'caregrid.mobile.session.v1':'test-token'});
    var blocked = false;
    var cardBlocked = false;
    final api = MobileApi(baseUrl:'https://caregrid.example/api/mobile/v1',
      client: MockClient((r) async {
        if (blocked) return http.Response('{}',401);
        if (r.url.path.endsWith('/status/')) return http.Response('{"role":"beneficiary","account_status":"active"}',200);
        if (r.url.path.endsWith('/digital-id/')) {
          return http.Response(cardBlocked ? '{"status":"blocked"}' :
              '{"status":"active","digital_id":"CG-TEST","full_name":"Test Beneficiary","cnic":"Not recorded","address":"Test address","issued_at":"2026-12-01"}',200);
        }
        return http.Response('{"role":"beneficiary","account_status":"active","full_name":"Test Beneficiary","ngo_name":"Test NGO","email":"test@example.test"}',200);
      }));
    await tester.pumpWidget(MaterialApp(home:LiveBeneficiaryWorkspace(api:api)));
    await tester.pumpAndSettle();
    expect(find.text('Welcome, Test Beneficiary'), findsOneWidget);
    expect(find.byType(NavigationBar), findsOneWidget);
    cardBlocked = true;
    await tester.tap(find.byTooltip('Refresh'));
    await tester.pumpAndSettle();
    expect(find.text('Status: BLOCKED'), findsOneWidget);
    expect(find.text('CG-TEST'), findsNothing);
    blocked = true;
    await tester.tap(find.byTooltip('Refresh'));
    await tester.pumpAndSettle();
    expect(find.byType(NavigationBar), findsNothing);
    expect(find.text('Sign In to CareGrid'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
  });
}
