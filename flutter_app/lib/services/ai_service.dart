import 'api_client.dart';

class AiService {
  final _dio = ApiClient.instance.dio;

  Future<Map<String, dynamic>> getRagStatus(String projectId) async {
    final res = await _dio.get('/projects/$projectId/rag/status');
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<Map<String, dynamic>> indexRag(String projectId) async {
    final res = await _dio.post('/projects/$projectId/rag/index');
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<Map<String, dynamic>> generateRecommendations(
    String projectId, {
    String? analysisId,
  }) async {
    final res = await _dio.post(
      '/projects/$projectId/recommendations',
      data: {'analysis_id': ?analysisId},
    );
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<Map<String, dynamic>> listRecommendations(String projectId) async {
    final res = await _dio.get('/projects/$projectId/recommendations');
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<Map<String, dynamic>> askQuestion(String projectId, String question) async {
    final res = await _dio.post(
      '/projects/$projectId/ai/ask',
      data: {'question': question},
    );
    return Map<String, dynamic>.from(res.data as Map);
  }
}
