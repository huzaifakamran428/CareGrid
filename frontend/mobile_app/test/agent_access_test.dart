import 'package:caregrid_mobile/core/network/mobile_api.dart';
import 'package:caregrid_mobile/features/ai_studio/presentation/screens/ai_studio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('Only NGO Admin can enter fundraising and verification', (
    tester,
  ) async {
    final api = MobileApi();
    addTearDown(api.close);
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
          home: AiStudio(key: ValueKey(role), api: api, role: role),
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
    expect(find.text('Verify inputs'), findsOneWidget);
    await tester.enterText(find.byType(TextField).first, '70000');
    await tester.pump();
    expect(find.text('PKR 80,000'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
  });
}
