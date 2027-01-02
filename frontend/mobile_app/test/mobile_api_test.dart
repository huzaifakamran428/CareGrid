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
  test('authenticator preference is server-selected and accepts recovery codes', () async {
    final api = MobileApi(baseUrl: 'https://example.test/api/mobile/v1', client: MockClient((request) async {
      if (request.url.path.endsWith('/login/')) {
        return http.Response('{"challenge_id":"totp-challenge","method":"totp"}',200);
      }
      expect(jsonDecode(request.body)['code'], '1234567890ABCDEF');
      return http.Response('{"token":"test-token","role":"beneficiary"}',200);
    }));
    expect(await api.login('test@example.com','password'), 'totp-challenge');
    expect(api.loginMethod,'totp');
    await api.verify('totp-challenge','1234567890ABCDEF',remember:false);
    expect(api.signedIn,isTrue);
    api.close();
  });

  test('Google browser handoff rejects foreign URLs and sends polling proof in POST', () async {
    final api = MobileApi(baseUrl: 'https://example.test/api/mobile/v1',client:MockClient((request) async {
      expect(request.headers['Authorization'],isNull);
      if (request.url.path.endsWith('/start/')) {
        return http.Response('{"id":"flow","poll_secret":"private-secret","url":"https://example.test/auth/google/mobile/flow/"}',200);
      }
      expect(jsonDecode(request.body),{'id':'flow','poll_secret':'private-secret'});
      expect(request.method,'POST');
      return http.Response('{"status":"ready","challenge_id":"otp","method":"email"}',200);
    }));
    final flow=await api.beginGoogle();
    expect(api.googleBrowserUri(flow['url'] as String).host,'example.test');
    expect(()=>api.googleBrowserUri('https://malicious.test/auth/google/mobile/flow/'),throwsA(isA<MobileApiException>()));
    expect((await api.pollGoogle('flow','private-secret'))['challenge_id'],'otp');
    expect(api.signedIn,isFalse);
    api.close();
  });
  test('workflow validation uses readable messages for lists and fields', () async {
    var response = '["This field is required."]';
    final api = MobileApi(baseUrl: 'https://example.test/api/mobile/v1',
      client: MockClient((request) async => request.url.path.endsWith('/verify/')
          ? http.Response('{"token":"test-token","role":"restaurant"}', 200)
          : http.Response(response, 400)));
    await api.verify('challenge', '123456', remember: false);
    await expectLater(api.workflowAction('food', {'action': 'create'}, {}),
        throwsA(isA<MobileApiException>().having((e) => e.message, 'message', 'This field is required.')));
    response = '{"pickup_address":["Enter a pickup address."],"detail":"Please retry."}';
    await expectLater(api.workflowAction('food', {'action': 'create'}, {}),
        throwsA(isA<MobileApiException>().having((e) => e.message, 'message',
            'Pickup address: Enter a pickup address.\nPlease retry.')));
    api.close();
  });
}

