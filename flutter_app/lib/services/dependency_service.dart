import '../models/dependency_model.dart';
import 'api_client.dart';

class DependencyService {
  final _dio = ApiClient.instance.dio;

  Future<DependencyGraphModel> buildGraph(String projectId) async {
    final res = await _dio.post('/projects/$projectId/dependencies/build');
    return DependencyGraphModel.fromJson(Map<String, dynamic>.from(res.data as Map));
  }

  Future<DependencyGraphModel> getGraph(String projectId) async {
    final res = await _dio.get('/projects/$projectId/dependencies');
    return DependencyGraphModel.fromJson(Map<String, dynamic>.from(res.data as Map));
  }

  Future<DependencyTraceModel> traceNode({
    required String projectId,
    required String nodeId,
    String algorithm = 'bfs',
    int maxDepth = 5,
  }) async {
    final res = await _dio.get(
      '/projects/$projectId/dependencies/trace',
      queryParameters: {
        'node_id': nodeId,
        'algorithm': algorithm,
        'max_depth': maxDepth,
      },
    );
    return DependencyTraceModel.fromJson(Map<String, dynamic>.from(res.data as Map));
  }
}
