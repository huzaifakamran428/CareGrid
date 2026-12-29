import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:caregrid_mobile/app/app.dart';

void main() {
  testWidgets('CareGrid mobile starts on secure auth screen', (tester) async {
    FlutterSecureStorage.setMockInitialValues({});
    await tester.pumpWidget(const CareGridApp());
    await tester.pumpAndSettle();
    expect(find.text('CareGrid'), findsWidgets);
    expect(find.text('Sign In to CareGrid'), findsOneWidget);
    expect(find.byType(NavigationBar), findsNothing);
    await tester.pumpWidget(const SizedBox.shrink());
  });
}
