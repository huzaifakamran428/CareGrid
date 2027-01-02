import 'package:caregrid_mobile/app/theme/caregrid_theme.dart';
import 'package:caregrid_mobile/features/auth/presentation/screens/unified_auth_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('mobile sign-in displays the real Google logo and no NGO portal shortcut', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });
    bool? remember;
    await tester.pumpWidget(MaterialApp(theme: CareGridTheme.light, home: UnifiedAuthScreen(
      onAuthenticated: (_) {},
      onLiveSignIn: (email, password, remember) async {},
      onGoogleSignIn: (value) async { remember = value; },
    )));
    await tester.pumpAndSettle();
    final google = find.byKey(const Key('google-sign-in'));
    await tester.scrollUntilVisible(google, 160, scrollable: find.byType(Scrollable).first);
    await tester.pumpAndSettle();
    expect(find.text('NGO officer portal'), findsNothing);
    expect(find.text('Sign In & Launch Portal'), findsNothing);
    expect(find.text('Continue with Google'), findsOneWidget);
    final logo = tester.widget<Image>(find.byKey(const Key('google-sign-in-logo')));
    expect((logo.image as AssetImage).assetName, 'assets/images/google-g-logo.png');
    final logoBytes = await tester.runAsync(() => rootBundle.load('assets/images/google-g-logo.png'));
    expect(logoBytes!.lengthInBytes, greaterThan(100));
    final keep = find.text('Keep me signed in');
    await tester.ensureVisible(keep);
    await tester.tap(keep);
    await tester.pumpAndSettle();
    await tester.ensureVisible(google);
    await tester.tap(google);
    await tester.pumpAndSettle();
    expect(remember, isTrue);
    expect(tester.takeException(), isNull);
  });

  testWidgets('Google sign-in stays hidden when not configured', (tester) async {
    await tester.pumpWidget(MaterialApp(theme: CareGridTheme.light, home: UnifiedAuthScreen(
      onAuthenticated: (_) {}, onLiveSignIn: (email, password, remember) async {},
    )));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('google-sign-in')), findsNothing);
    expect(find.text('NGO officer portal'), findsNothing);
  });
}
