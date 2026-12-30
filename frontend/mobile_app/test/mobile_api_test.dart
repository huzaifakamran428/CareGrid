import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:caregrid_mobile/core/network/mobile_api.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUp(() => FlutterSecureStorage.setMockInitialValues({}));

  test('password and OTP exchange; profile bearer token; logout', () async {
    final calls = <String>[];
    final api = MobileApi(baseUrl: 'https://example.test/api/mobile/v1', client: MockClient((r) async {
      calls.add(r.url.path);
      switch (r.url.path.split('/').where((x) => x.isNotEmpty).last) {
        case 'login':
          expect(jsonDecode(r.body)['email'], 'test@example.com');
          return http.Response('{"challenge_id":"test-challenge"}', 200);
        case 'verify':
          expect(jsonDecode(r.body)['code'], '123456');
          return http.Response('{"token":"test-token","role":"beneficiary"}', 200);
        case 'logout':
          expect(r.headers['Authorization'], 'Bearer test-token');
          return http.Response('', 204);
        default:
          expect(r.headers['Authorization'], 'Bearer test-token');
          return http.Response('{"role":"beneficiary","account_status":"active"}', 200);
      }
    }));
    expect(await api.login('test@example.com','password'), 'test-challenge');
    await api.verify('test-challenge','123456',remember:true);
    expect((await api.profile())['role'], 'beneficiary');
    await api.signOut();
    expect(api.signedIn,false);
    expect(calls.length,4);
    api.close();
  });

  test('signup preserves the server decision for sponsor registration', () async {
    for (final status in ['approved', 'pending']) {
      final api = MobileApi(
        baseUrl: 'https://example.test/api/mobile/v1',
        client: MockClient((request) async {
          expect(request.url.path, '/api/mobile/v1/auth/signup/');
          return http.Response(jsonEncode({'reference': 'sample-ref', 'status': status}), 201);
        }),
      );
      final result = await api.signup({'role': 'sponsor'}, {});
      expect(result.reference, 'sample-ref');
      expect(result.approved, status == 'approved');
      expect(api.signedIn, isFalse);
      api.close();
    }
  });

  test('unauthorized roles are rejected', () async {
    final api = MobileApi(baseUrl: 'https://example.test/api/mobile/v1', client: MockClient((_) async =>
      http.Response('{"role":"unsupported-role","token":"token"}',200)));
    await expectLater(api.verify('challenge','123456',remember:false),throwsA(isA<MobileApiException>()));
    expect(api.signedIn,false);
    api.close();
  });

  test('HTTP blocked unless development flag supplied', () async {
    final api = MobileApi(baseUrl:'http://example.test',client:MockClient((_) async => throw StateError('Must not send')));
    await expectLater(api.login('test@example.com','password'),throwsA(isA<MobileApiException>()));
    api.close();
  });
}
