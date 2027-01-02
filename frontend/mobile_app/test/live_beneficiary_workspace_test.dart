import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:caregrid_mobile/core/network/mobile_api.dart';
import 'package:caregrid_mobile/features/beneficiary/presentation/screens/live_beneficiary_workspace.dart';

void main() {
  testWidgets('resuming with a revoked session closes an open service page', (tester) async {
    FlutterSecureStorage.setMockInitialValues({'caregrid.mobile.session.v1': 'test-token'});
    var revoked = false;
    final api = MobileApi(
      baseUrl: 'https://caregrid.example/api/mobile/v1',
      client: MockClient((request) async {
        if (revoked) return http.Response('{}', 401);
        if (request.url.path.endsWith('/workflows/food/')) {
          return http.Response('{"records":[],"forms":[]}', 200);
        }
        if (request.url.path.endsWith('/workflows/')) {
          return http.Response('{"modules":[{"id":"food","label":"Food listings"}]}', 200);
        }
        return http.Response('{"role":"restaurant","account_status":"active","full_name":"Test partner"}', 200);
      }),
    );
    await tester.pumpWidget(MaterialApp(home: LiveBeneficiaryWorkspace(api: api)));
    await tester.pumpAndSettle();
    expect(find.text('Restaurant dashboard'), findsOneWidget);
    await tester.tap(find.text('Profile'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('All services'), 200,
        scrollable: find.byType(Scrollable).first);
    // A cached ListView child may be built but still below the visible viewport.
    await tester.ensureVisible(find.text('All services'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('All services'));
    await tester.pumpAndSettle();
    expect(find.text('Food listings'), findsOneWidget);
    // Widget tests do not automatically enter the foreground. Trigger the
    // workspace's resume check while the service route is on top.
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    revoked = true;
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pump();
    await tester.pumpAndSettle();
    expect(api.signedIn, isFalse);
    expect(find.text('Food listings'), findsNothing);
    expect(find.text('Sign In to CareGrid'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
  });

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

