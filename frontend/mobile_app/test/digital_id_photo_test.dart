import 'dart:convert';
import 'dart:typed_data';

import 'package:caregrid_mobile/core/network/mobile_api.dart';
import 'package:caregrid_mobile/features/beneficiary/presentation/screens/live_beneficiary_workspace.dart';
import 'package:caregrid_mobile/features/beneficiary/presentation/widgets/live_digital_id_card.dart';
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

// Tiny synthetic JPEGs, never real beneficiary photographs.
final red = base64Decode(
    '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAHAAUDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAb/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFQEBAQAAAAAAAAAAAAAAAAAABgf/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIRAxEAPwCLAGVxf//Z');
final blue = base64Decode(
    '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAHAAUDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAf/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFQEBAQAAAAAAAAAAAAAAAAAABQf/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIRAxEAPwCOALiMf//Z');
const photoKey = ValueKey('digital-id-photo');
const fallbackKey = ValueKey('digital-id-photo-fallback');
const photoPath = '/api/mobile/v1/beneficiary/me/digital-id/photo/';
const profile = {
  'role': 'beneficiary',
  'account_status': 'active',
  'full_name': 'Fictional Beneficiary',
  'ngo_name': 'Test NGO',
};
const activeCard = {
  'status': 'active',
  'digital_id': 'SYNTHETIC-23',
  'full_name': 'Fictional Beneficiary',
  'subsidy': {
    'status': 'active',
    'medicine_percent': 40,
    'lab_percent': 25,
    'monthly_limit': 5000,
  },
};

http.Response jpeg(Uint8List bytes) => http.Response.bytes(
    bytes, 200, headers: {'content-type': 'image/jpeg'});

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUp(() => FlutterSecureStorage.setMockInitialValues(
      {'caregrid.mobile.session.v1': 'synthetic-token'}));

  test('photo is self-scoped, authenticated, HTTPS and never redirects', () async {
    var response = jpeg(red);
    final api = MobileApi(
      baseUrl: 'https://portal.example.test/api/mobile/v1',
      client: MockClient((request) async {
        expect(request.url.path, photoPath);
        expect(request.url.scheme, 'https');
        expect(request.url.query, isEmpty);
        expect(request.headers['Authorization'], 'Bearer synthetic-token');
        expect(request.followRedirects, isFalse);
        return response;
      }),
    );
    await expectLater(api.digitalIdPhoto(),
        throwsA(isA<MobileApiException>().having((e) => e.status, 'status', 401)));
    expect(await api.restore(), isTrue);
    expect(await api.digitalIdPhoto(), orderedEquals(red));
    for (final bad in [
      http.Response('', 404),
      http.Response('', 503),
      http.Response('', 302, headers: {'location': 'https://other.example.test'}),
      http.Response('not an image', 200, headers: {'content-type': 'image/jpeg'}),
      http.Response.bytes(red, 200, headers: {'content-type': 'application/json'}),
      jpeg(Uint8List(256 * 1024 + 1)),
    ]) {
      response = bad;
      expect(await api.digitalIdPhoto(), isNull);
    }
    for (final code in [401, 403]) {
      response = http.Response('', code);
      await expectLater(api.digitalIdPhoto(),
          throwsA(isA<MobileApiException>().having((e) => e.status, 'status', code)));
    }
    api.close();
  });

  testWidgets('card displays its supplied portrait and uses a placeholder when absent or blocked',
      (tester) async {
    Future<void> show(Uint8List? bytes, {String status = 'active'}) async {
      await tester.pumpWidget(MaterialApp(
        home: Scaffold(body: LiveDigitalIdCard(
          card: {...activeCard, 'status': status}, profile: profile, photo: bytes,
        )),
      ));
      await tester.pumpAndSettle();
    }
    await show(red);
    expect(find.byKey(photoKey), findsOneWidget);
    final image = tester.widget<Image>(find.byKey(photoKey));
    expect((image.image as MemoryImage).bytes, orderedEquals(red));
    expect(image.fit, BoxFit.cover);
    expect(find.text('40%'), findsOneWidget);
    expect(find.text('25%'), findsOneWidget);
    await show(null);
    expect(find.byKey(photoKey), findsNothing);
    expect(find.byKey(fallbackKey), findsOneWidget);
    await show(blue, status: 'blocked');
    expect(find.byKey(photoKey), findsNothing);
    expect(find.byKey(fallbackKey), findsOneWidget);
    expect(find.text('SYNTHETIC-23'), findsNothing);
  });

  testWidgets('live refresh gets NGO replacement, clears missing photo and revokes session',
      (tester) async {
    var photo = jpeg(red);
    var status = 'active';
    var photoCalls = 0;
    final api = MobileApi(
      baseUrl: 'https://portal.example.test/api/mobile/v1',
      client: MockClient((request) async {
        if (request.url.path == photoPath) {
          photoCalls++;
          return photo;
        }
        if (request.url.path.endsWith('/digital-id/')) {
          return http.Response(jsonEncode({...activeCard, 'status': status}), 200);
        }
        return http.Response(jsonEncode(profile), 200);
      }),
    );
    await tester.pumpWidget(MaterialApp(home: LiveBeneficiaryWorkspace(api: api)));
    await tester.pumpAndSettle();
    Uint8List displayedBytes() =>
        (tester.widget<Image>(find.byKey(photoKey)).image as MemoryImage).bytes;
    expect(displayedBytes(), orderedEquals(red));
    Future<void> refresh() async {
      await tester.tap(find.byTooltip('Refresh'));
      await tester.pumpAndSettle();
    }
    photo = jpeg(blue);
    await refresh();
    expect(displayedBytes(), orderedEquals(blue));
    photo = http.Response('', 404);
    await refresh();
    expect(find.byKey(photoKey), findsNothing);
    expect(find.byKey(fallbackKey), findsOneWidget);
    expect(find.text('SYNTHETIC-23'), findsOneWidget);
    status = 'blocked';
    final callsBeforeBlock = photoCalls;
    await refresh();
    expect(photoCalls, callsBeforeBlock);
    expect(find.byKey(photoKey), findsNothing);
    status = 'active';
    photo = http.Response('', 401);
    await refresh();
    expect(api.signedIn, isFalse);
    expect(find.byKey(photoKey), findsNothing);
    expect(find.text('Sign In to CareGrid'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
  });
}
