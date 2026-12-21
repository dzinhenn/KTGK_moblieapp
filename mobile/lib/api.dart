import 'dart:convert';

import 'package:http/http.dart' as http;

// Điện thoại thật: trỏ về IP Wi-Fi của máy Mac chạy backend (cổng 8000).
// Phải cùng mạng Wi-Fi với điện thoại.
const String baseUrl = 'http://10.0.3.2:8000/api/v1';

class ApiException implements Exception {
  final int status;
  final String message;
  ApiException(this.status, this.message);

  @override
  String toString() => message;
}

/// Gọi API sinh viên (các route /exams của backend).
class Api {
  static String? token;

  static Map<String, String> _headers({bool json = false}) => {
        if (token != null) 'Authorization': 'Bearer $token',
        if (json) 'Content-Type': 'application/json',
      };

  static dynamic _decode(http.Response res) {
    final body = res.body.isEmpty ? null : jsonDecode(utf8.decode(res.bodyBytes));
    if (res.statusCode >= 400) {
      var message = 'Lỗi ${res.statusCode}';
      if (body is Map && body['detail'] is String) {
        message = body['detail'] as String;
      }
      throw ApiException(res.statusCode, message);
    }
    return body;
  }

  static Future<void> login(String email, String password) async {
    final res = await http.post(
      Uri.parse('$baseUrl/login/access-token'),
      body: {'username': email, 'password': password},
    );
    final data = _decode(res) as Map<String, dynamic>;
    token = data['access_token'] as String;
  }

  static void logout() => token = null;

  static Future<List<Map<String, dynamic>>> listExams() async {
    final res = await http.get(Uri.parse('$baseUrl/exams'), headers: _headers());
    return (_decode(res) as List).cast<Map<String, dynamic>>();
  }

  static Future<Map<String, dynamic>> startAttempt(String examId) async {
    final res = await http.post(
      Uri.parse('$baseUrl/exams/$examId/attempts'),
      headers: _headers(),
    );
    return _decode(res) as Map<String, dynamic>;
  }

  static Future<Map<String, dynamic>> getAttempt(String attemptId) async {
    final res = await http.get(
      Uri.parse('$baseUrl/exams/attempts/$attemptId'),
      headers: _headers(),
    );
    return _decode(res) as Map<String, dynamic>;
  }

  /// [choice] là mã gốc A-D (trường "key" trong đáp án), hoặc null để bỏ chọn.
  static Future<void> saveChoice(String attemptId, String questionId, String? choice) async {
    final res = await http.put(
      Uri.parse('$baseUrl/exams/attempts/$attemptId/answers/$questionId'),
      headers: _headers(json: true),
      body: jsonEncode({'choice': choice}),
    );
    _decode(res);
  }

  static Future<Map<String, dynamic>> submit(String attemptId) async {
    final res = await http.post(
      Uri.parse('$baseUrl/exams/attempts/$attemptId/submit'),
      headers: _headers(),
    );
    return _decode(res) as Map<String, dynamic>;
  }

  static Future<List<Map<String, dynamic>>> myAttempts() async {
    final res = await http.get(Uri.parse('$baseUrl/exams/attempts/mine'), headers: _headers());
    return (_decode(res) as List).cast<Map<String, dynamic>>();
  }
}
