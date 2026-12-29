import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:caregrid_mobile/features/auth/presentation/screens/live_signup_form.dart';

void main() {
  testWidgets('live signup has empty real document selectors', (tester) async {
    await tester.pumpWidget(MaterialApp(home:Scaffold(body:SingleChildScrollView(
      child:LiveSignupForm(submit:(_,__) async => throw StateError('Unexpected submission'),onSignIn:() {},loadNgos:() async => {'ngos':[]}),
    ))));
    await tester.pump();
    expect(find.text('Select registered NGO'),findsOneWidget);
    expect(find.text('CNIC front and back (one file)'),findsOneWidget);
    expect(find.text('Required — no file selected'),findsNWidgets(3));
    expect(find.text('Submit for Admin Review'),findsOneWidget);
    await tester.tap(find.text('Beneficiary').first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Sponsor').last);
    await tester.pumpAndSettle();
    expect(find.text('Register sponsor'), findsOneWidget);
    expect(find.text('Submit for Admin Review'), findsNothing);
    expect(find.text('Required — no file selected'), findsOneWidget);
  });
}
