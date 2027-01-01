import 'package:caregrid_mobile/core/network/mobile_api.dart';
import 'package:caregrid_mobile/features/ai_studio/presentation/screens/ai_studio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('Only NGO Admin can enter fundraising and verification', (
    tester,
  ) async {
    final api = MobileApi(baseUrl: 'https://caregrid.example/api/mobile/v1');
    addTearDown(api.close);
    Uri? opened;
    Future<bool> openPortal(Uri uri) async {
      opened = uri;
      return true;
    }

    for (final role in [
      'ngo',
      'sponsor',
      'beneficiary',
      'lab',
      'restaurant',
      'pharmacy',
      'ngo-admin',
    ]) {
      await tester.pumpWidget(
        MaterialApp(
          home: AiStudio(
            key: ValueKey(role), api: api, role: role, openPortal: openPortal,
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(
        find.text('Fundraising Agent'),
        role == 'ngo-admin' ? findsOneWidget : findsNothing,
      );
      expect(
        find.text('Verification AI'),
        role == 'ngo-admin' ? findsOneWidget : findsNothing,
      );
    }
    await tester.tap(find.text('Fundraising Agent'));
    await tester.pumpAndSettle();
    expect(opened?.host, 'caregrid.example');
    expect(opened?.path, '/fundraising/');
    expect(opened?.queryParameters['tab'], isNull);
    await tester.tap(find.text('Social media connections'));
    await tester.pumpAndSettle();
    expect(opened?.host, 'caregrid.example');
    expect(opened?.path, '/fundraising/');
    expect(opened?.queryParameters['tab'], 'social');
    await tester.pumpWidget(const SizedBox.shrink());
  });
}
