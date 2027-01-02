import 'dart:convert';
import 'dart:typed_data';
import 'package:file_picker/file_picker.dart';
import 'package:http/http.dart' as http;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class MobileApiException implements Exception {
  final String message;
  final int status;
  const MobileApiException(this.message, [this.status = 0]);
}

typedef SignupResult = ({String reference, bool approved});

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
        if (path.startsWith('workflows/')) {
          throw MobileApiException(_workflowError(response), response.statusCode);
        }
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

  Future<SignupResult> signup(Map<String,String> fields, Map<String,PlatformFile> files) async {
    try {
      final req = http.MultipartRequest('POST', _uri('auth/signup/'));
      req.followRedirects = false;
      req.headers['Accept'] = 'application/json';
      req.fields.addAll(fields);
      for (final entry in files.entries) {
        final bytes = entry.value.bytes;
        if (bytes == null || bytes.isEmpty || bytes.length > 5 * 1024 * 1024) {
          throw const MobileApiException('Each document must be between 1 byte and 5 MB.');
        }
        req.files.add(http.MultipartFile.fromBytes(entry.key, bytes, filename: entry.value.name));
      }
      final response = await (() async {
        final streamed = await _client.send(req);
        return http.Response.fromStream(streamed);
      })().timeout(const Duration(seconds: 90));
      if (response.statusCode == 201) {
        final data = jsonDecode(response.body);
        if (data is Map<String, dynamic> && data['reference'] is String &&
            const ['approved', 'pending'].contains(data['status'])) {
          return (reference: data['reference'] as String, approved: data['status'] == 'approved');
        }
        throw const MobileApiException('Invalid registration response. Check your account before retrying.');
      }
      if (response.statusCode == 400) {
        final errors = jsonDecode(response.body);
        if (errors is Map<String,dynamic>) {
          throw MobileApiException(errors.entries.map((e) => '${e.key}: ${e.value}').join('\n'), 400);
        }
      }
      throw MobileApiException(response.statusCode == 429 ? 'Too many submissions. Try again later.' :
        'Application could not be submitted. Check your connection or contact support.', response.statusCode);
    } on MobileApiException { rethrow; }
    catch (_) { throw const MobileApiException('Unable to upload documents. Check your connection.'); }
  }

  String _loginMethod = "email";
  String get loginMethod => _loginMethod;

  Uri portalUri(String path) {
    final base = _uri('');
    return base.replace(path: path, query: null, fragment: null);
  }

  Uri googleBrowserUri(String value) {
    final url = Uri.tryParse(value);
    final base = _uri('');
    if (url == null || url.scheme != base.scheme || url.host != base.host ||
        url.port != base.port || url.userInfo.isNotEmpty || url.hasQuery ||
        url.hasFragment || !url.path.startsWith('/auth/google/mobile/')) {
      throw const MobileApiException('Invalid Google sign-in address.');
    }
    return url;
  }

  Future<Map<String, dynamic>> beginGoogle() =>
      request('auth/google/mobile/start/',data: {},auth: false);

  Future<Map<String, dynamic>> pollGoogle(String id,String secret) =>
      request('auth/google/mobile/poll/',data: {'id':id,'poll_secret':secret},auth: false);

  Future<String> login(String email, String password) async {
    final data = await request('auth/login/', data: {'email': email.trim(), 'password': password}, auth: false);
    final challenge = data['challenge_id'];
    if (challenge is! String || challenge.isEmpty) throw const MobileApiException('Invalid sign-in response.');
    _loginMethod = data["method"] == "totp" ? "totp" : "email";
    return challenge;
  }

  Future<void> verify(String challenge, String code, {required bool remember}) async {
    final data = await request('auth/verify/', data: {'challenge_id': challenge, 'code': code}, auth: false);
    if (!const ['beneficiary',...['restaurant','sponsor','ngo','ngo-admin','pharmacy','lab']].contains(data['role']) || data['token'] is! String || (data['token'] as String).isEmpty) {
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

  /// Fetch the current account's display thumbnail only. Never put bearer
  /// credentials in a URL or use a redirect/public photo endpoint.
  Future<Uint8List?> digitalIdPhoto() async {
    if (_token == null) throw const MobileApiException('Sign in required.', 401);
    const maxPhotoBytes = 256 * 1024;
    try {
      return await (() async {
        final req = http.Request('GET', _uri('beneficiary/me/digital-id/photo/'));
        req.followRedirects = false;
        req.headers.addAll({
          'Accept': 'image/jpeg, application/json',
          'Authorization': 'Bearer $_token',
        });
        final response = await _client.send(req);
        if (response.statusCode != 200 ||
            response.headers['content-type']?.split(';').first != 'image/jpeg' ||
            (response.contentLength ?? 0) > maxPhotoBytes) {
          // Close a rejected response without waiting on stream cancellation.
          // In particular an empty 404 must immediately clear the portrait.
          response.stream.listen((_) {}).cancel().ignore();
          if (response.statusCode == 401 || response.statusCode == 403) {
            throw MobileApiException('Account access restricted.', response.statusCode);
          }
          return null;
        }
        final bytes = BytesBuilder(copy: false);
        await for (final chunk in response.stream) {
          if (bytes.length + chunk.length > maxPhotoBytes) return null;
          bytes.add(chunk);
        }
        final photo = bytes.takeBytes();
        return photo.length >= 4 && photo[0] == 0xff && photo[1] == 0xd8 &&
                photo[photo.length - 2] == 0xff && photo.last == 0xd9
            ? photo : null;
      })().timeout(const Duration(seconds: 8));
    } on MobileApiException {
      rethrow;
    } catch (_) {
      // A missing or temporarily unavailable photo must not hide the card.
      return null;
    }
  }


  String _workflowError(http.Response response) {
    if (response.statusCode >= 500) return 'Service temporarily unavailable.';
    try {
      final result = jsonDecode(response.body);
      final messages = _workflowMessages(result);
      if (messages.isNotEmpty) return messages.join('\n');
    } catch (_) {}
    return 'Request rejected (HTTP ${response.statusCode}).';
  }

  /// Django REST validation errors may be strings, lists or field maps.
  /// Keep the meaningful message without displaying JSON/list punctuation.
  List<String> _workflowMessages(dynamic value, [String? label]) {
    if (value is String && value.trim().isNotEmpty) {
      return [if (label == null) value.trim() else '$label: ${value.trim()}'];
    }
    if (value is List) {
      return [for (final item in value) ..._workflowMessages(item, label)];
    }
    if (value is Map) {
      return [
        for (final entry in value.entries)
          ..._workflowMessages(entry.value,
              const {'detail', 'non_field_errors'}.contains(entry.key)
                  ? label
                  : _readableField(entry.key.toString())),
      ];
    }
    return [];
  }

  String _readableField(String field) {
    final label = field.replaceAll('_', ' ');
    return label.isEmpty ? 'Field' : label[0].toUpperCase() + label.substring(1);
  }

  Future<void> workflowAction(String module, Map<String, String> fields, Map<String, PlatformFile> files) async {
    if (files.isEmpty) { await request('workflows/$module/', data: fields); return; }
    if (_token == null) throw const MobileApiException('Sign in required.', 401);
    final req = http.MultipartRequest('POST', _uri('workflows/$module/'));
    req.followRedirects = false;
    req.headers.addAll({'Accept':'application/json','Authorization':'Bearer $_token'});
    req.fields.addAll(fields);
    for (final entry in files.entries) {
      final bytes = entry.value.bytes;
      if (bytes == null || bytes.isEmpty || bytes.length > 5 * 1024 * 1024) {
        throw const MobileApiException('Choose a file between 1 byte and 5 MB.');
      }
      req.files.add(http.MultipartFile.fromBytes(entry.key, bytes, filename: entry.value.name));
    }
    final response = await http.Response.fromStream(await _client.send(req).timeout(const Duration(seconds: 30))).timeout(const Duration(seconds: 30));
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw MobileApiException(_workflowError(response), response.statusCode);
    }
  }

  Future<void> saveWorkflowDocument(String module, String id) async {
    if (_token == null) throw const MobileApiException('Sign in required.', 401);
    final req = http.Request('GET', _uri('workflows/$module/$id/download/'));
    req.followRedirects = false;
    req.headers['Authorization'] = 'Bearer $_token';
    final response = await http.Response.fromStream(await _client.send(req).timeout(const Duration(seconds: 30))).timeout(const Duration(seconds: 30));
    if (response.statusCode != 200) throw MobileApiException('Download unavailable.', response.statusCode);
    final type = response.headers['content-type']?.split(';').first;
    final ext = {'application/pdf':'pdf','image/jpeg':'jpg','image/png':'png'}[type];
    if (ext == null) throw const MobileApiException('Unexpected file type.');
    await FilePicker.platform.saveFile(fileName: 'caregrid-$id.$ext', bytes: response.bodyBytes);
  }

  void close() => _client.close();
}

