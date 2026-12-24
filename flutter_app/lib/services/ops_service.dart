import 'dart:convert';
import 'package:dio/dio.dart';
import 'api_client.dart';

class OpsService {
  final _dio = ApiClient.instance.dio;

  // Regression Testing
  Future<Map<String, dynamic>> recommendTests(String projectId) async {
    final res = await _dio.post('/projects/$projectId/tests/recommend');
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<Map<String, dynamic>> listTests(String projectId) async {
    final res = await _dio.get('/projects/$projectId/tests/recommendations');
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<Map<String, dynamic>> updateChecklist(String projectId, String testId, String status) async {
    final res = await _dio.put(
      '/projects/$projectId/tests/recommendations/$testId',
      data: {'status': status},
    );
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<Map<String, dynamic>> executeTests(String projectId, {List<String>? testIds}) async {
    final res = await _dio.post(
      '/projects/$projectId/tests/execute',
      data: {'test_ids': ?testIds},
    );
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<Map<String, dynamic>> listTestResults(String projectId) async {
    final res = await _dio.get('/projects/$projectId/tests/results');
    return Map<String, dynamic>.from(res.data as Map);
  }

  // Reports
  Future<Map<String, dynamic>> generateReport(String projectId, {String? analysisId}) async {
    final res = await _dio.post(
      '/projects/$projectId/reports/generate',
      data: {'analysis_id': ?analysisId},
    );
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<List<Map<String, dynamic>>> listReports(String projectId) async {
    final res = await _dio.get('/projects/$projectId/reports');
    final data = res.data as Map<String, dynamic>;
    return (data['items'] as List? ?? [])
        .map((e) => Map<String, dynamic>.from(e as Map))
        .toList();
  }

  Future<String> fetchReportJsonPretty(String projectId, String reportId) async {
    final res = await _dio.get('/projects/$projectId/reports/$reportId/json');
    return const JsonEncoder.withIndent('  ').convert(res.data);
  }

  Future<List<int>> fetchReportPdfBytes(String projectId, String reportId) async {
    final res = await _dio.get<List<int>>(
      '/projects/$projectId/reports/$reportId/pdf',
      options: Options(responseType: ResponseType.bytes),
    );
    return res.data ?? [];
  }

  // History
  Future<List<Map<String, dynamic>>> listHistory(String projectId) async {
    final res = await _dio.get('/projects/$projectId/migration/history');
    return (res.data as List? ?? [])
        .map((e) => Map<String, dynamic>.from(e as Map))
        .toList();
  }

  Future<void> deleteAnalysis(String projectId, String analysisId) async {
    await _dio.delete('/projects/$projectId/migration/$analysisId');
  }
}
