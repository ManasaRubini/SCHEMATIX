import '../models/dashboard_model.dart';
import '../models/project_model.dart';
import 'api_client.dart';

class ProjectService {
  final _dio = ApiClient.instance.dio;

  Future<List<ProjectModel>> listProjects({String search = '', String sortBy = 'updated_at'}) async {
    final res = await _dio.get('/projects', queryParameters: {
      if (search.trim().isNotEmpty) 'search': search.trim(),
      'sort_by': sortBy,
    });
    final data = res.data as Map<String, dynamic>;
    return (data['items'] as List? ?? [])
        .map((e) => ProjectModel.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<ProjectModel> getProject(String id) async {
    final res = await _dio.get('/projects/$id');
    return ProjectModel.fromJson(res.data as Map<String, dynamic>);
  }

  Future<ProjectModel> createProject({
    required String name,
    String? description,
    String databaseType = 'postgresql',
    String programmingLanguage = 'python',
    String applicationType = 'backend_api',
  }) async {
    final res = await _dio.post('/projects', data: {
      'name': name,
      'description': description,
      'database_type': databaseType,
      'programming_language': programmingLanguage,
      'application_type': applicationType,
    });
    return ProjectModel.fromJson(res.data as Map<String, dynamic>);
  }

  Future<ProjectModel> updateProject({
    required String id,
    required String name,
    String? description,
    String databaseType = 'postgresql',
    String programmingLanguage = 'python',
    String applicationType = 'backend_api',
  }) async {
    final res = await _dio.put('/projects/$id', data: {
      'name': name,
      'description': description,
      'database_type': databaseType,
      'programming_language': programmingLanguage,
      'application_type': applicationType,
    });
    return ProjectModel.fromJson(res.data as Map<String, dynamic>);
  }

  Future<ProjectModel> duplicateProject(String id) async {
    final res = await _dio.post('/projects/$id/duplicate');
    return ProjectModel.fromJson(res.data as Map<String, dynamic>);
  }

  Future<void> deleteProject(String id) async {
    await _dio.delete('/projects/$id');
  }

  Future<DashboardSummary> getDashboardSummary() async {
    final res = await _dio.get('/dashboard/summary');
    return DashboardSummary.fromJson(res.data as Map<String, dynamic>);
  }

  Future<Map<String, dynamic>> getHealth() async {
    final res = await _dio.get('/health');
    return Map<String, dynamic>.from(res.data as Map);
  }
}
