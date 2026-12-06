import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class MobileApiException implements Exception {
  final String message;
  final int status;
  const MobileApiException(this.message, [this.status = 0]);
}

class MobileApi {
  MobileApi({http.Client? client, FlutterSecureStorage? storage, String? baseUrl})
      : _client = client ?? http.Client(),
        _storage = storage ?? const FlutterSecureStorage(),
        _baseUrl = baseUrl ?? const String.fromEnvironment('CAREGRID_API_URL');
  final http.Client _client;
  final FlutterSecureStorage _storage;
  final String _baseUrl;
  static const _key = 'caregrid.mobile.session.v1';
  String? _token;
  bool get signedIn => _token != null;

  Uri _uri(String path) {
    final base = Uri.tryParse(_baseUrl);
    const allowLocal = bool.fromEnvironment('CAREGRID_ALLOW_LOCAL_HTTP');
    if (base == null || base.host.isEmpty ||
        (base.scheme != 'https' && !(allowLocal && base.scheme == 'http')) ||
        base.userInfo.isNotEmpty || base.hasQuery || base.hasFragment) {
      throw const MobileApiException('Set a valid HTTPS CareGrid API URL.');
    }
    return Uri.parse('${_baseUrl.replaceFirst(RegExp(r"/+$"), "")}/$path');
  }

  Future<Map<String, dynamic>> request(String path, {Map<String, dynamic>? data, bool auth = true}) async {
    if (auth && _token == null) throw const MobileApiException('Sign in required.', 401);
    final headers = {'Accept': 'application/json',
      if (data != null) 'Content-Type': 'application/json',
      if (auth) 'Authorization': 'Bearer $_token'};
    try {
      final req = http.Request(data == null ? 'GET' : 'POST', _uri(path));
      req.followRedirects = false;
      req.headers.addAll(headers);
      if (data != null) req.body = jsonEncode(data);
      final response = await (() async {
        final streamed = await _client.send(req);
        return http.Response.fromStream(streamed);
      })().timeout(const Duration(seconds: 15));
      if (response.statusCode == 204) return {};
      if (response.statusCode < 200 || response.statusCode >= 300) {
        throw MobileApiException(
          switch (response.statusCode) {
            401 => 'Invalid credentials, expired session or restricted account.',
            403 => 'Access denied.',
            429 => 'Too many attempts. Try again later.',
            503 => 'Email delivery unavailable. Try again later.',
            400 => 'Check the submitted details.',
            _ => 'The server could not complete the request.',
          }, response.statusCode);
      }
      final result = jsonDecode(response.body);
      if (result is! Map<String, dynamic>) throw const MobileApiException('Invalid server response.');
      return result;
    } on MobileApiException { rethrow; }
      catch (_) { throw const MobileApiException('Unable to connect to CareGrid. Check your connection.'); }
  }

  Future<String> login(String email, String password) async {
    final data = await request('auth/login/', data: {'email': email.trim(), 'password': password}, auth: false);
    final challenge = data['challenge_id'];
    if (challenge is! String || challenge.isEmpty) throw const MobileApiException('Invalid sign-in response.');
    return challenge;
  }

  Future<void> verify(String challenge, String code, {required bool remember}) async {
    final data = await request('auth/verify/', data: {'challenge_id': challenge, 'code': code}, auth: false);
    if (data['role'] != 'beneficiary' || data['token'] is! String || (data['token'] as String).isEmpty) {
      throw const MobileApiException('Unauthorized mobile role.');
    }
    _token = data['token'] as String;
    try {
      if (remember) {
        await _storage.write(key: _key, value: _token);
      } else {
        await _storage.delete(key: _key);
      }
    } catch (_) {
      try { await signOut(); } catch (_) { _token = null; }
      throw const MobileApiException('Secure session storage unavailable.');
    }
  }

  Future<bool> restore() async {
    _token = await _storage.read(key: _key);
    return signedIn;
  }

  Future<void> clear() async {
    _token = null;
    await _storage.delete(key: _key);
  }

  Future<void> signOut() async {
    try {
      if (signedIn) await request('auth/logout/', data: {});
    } on MobileApiException {
      // Local session must be cleared even when the server is unavailable.
    } finally {
      await clear();
    }
  }

  Future<Map<String, dynamic>> profile() => request('beneficiary/me/');
  Future<Map<String, dynamic>> status() => request('beneficiary/me/status/');
  Future<Map<String, dynamic>> digitalId() => request('beneficiary/me/digital-id/');
  void close() => _client.close();
}
