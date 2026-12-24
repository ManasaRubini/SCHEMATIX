import '../models/migration_model.dart';
import 'api_client.dart';

class MigrationService {
  final _dio = ApiClient.instance.dio;

  Future<MigrationAnalysisModel> analyze({
    required String projectId,
    required String changeType,
    required String targetTable,
    String? targetColumn,
    required Map<String, dynamic> proposedSpec,
    String? description,
  }) async {
    final res = await _dio.post('/projects/$projectId/migration/analyze', data: {
      'change_type': changeType,
      'target_table': targetTable,
      'target_column': targetColumn,
      'proposed_spec': proposedSpec,
      'description': description,
    });
    return MigrationAnalysisModel.fromJson(Map<String, dynamic>.from(res.data as Map));
  }

  Future<List<WhatIfScenarioResultModel>> simulate({
    required String projectId,
    required List<Map<String, dynamic>> scenarios,
  }) async {
    final res = await _dio.post('/projects/$projectId/migration/simulate', data: {
      'scenarios': scenarios,
    });
    final data = res.data as Map<String, dynamic>;
    return (data['results'] as List? ?? [])
        .map((e) => WhatIfScenarioResultModel.fromJson(Map<String, dynamic>.from(e as Map)))
        .toList();
  }

  Future<ProjectRiskCenterModel> getRisks(
    String projectId, {
    String? severity,
    String search = '',
  }) async {
    final res = await _dio.get(
      '/projects/$projectId/risks',
      queryParameters: {
        'severity': ?severity,
        if (search.trim().isNotEmpty) 'search': search.trim(),
      },
    );
    return ProjectRiskCenterModel.fromJson(Map<String, dynamic>.from(res.data as Map));
  }
}
