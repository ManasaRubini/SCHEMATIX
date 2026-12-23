class RecentProjectItem {
  final String id;
  final String name;
  final String databaseType;
  final String status;
  final DateTime updatedAt;
  final int fileCount;
  final int analysisCount;

  const RecentProjectItem({
    required this.id,
    required this.name,
    required this.databaseType,
    required this.status,
    required this.updatedAt,
    required this.fileCount,
    required this.analysisCount,
  });

  factory RecentProjectItem.fromJson(Map<String, dynamic> json) {
    return RecentProjectItem(
      id: json['id'] as String,
      name: json['name'] as String,
      databaseType: json['database_type'] as String? ?? 'postgresql',
      status: json['status'] as String? ?? 'created',
      updatedAt: DateTime.parse(json['updated_at'] as String),
      fileCount: json['file_count'] as int? ?? 0,
      analysisCount: json['analysis_count'] as int? ?? 0,
    );
  }
}

class RecentAnalysisItem {
  final String id;
  final String projectId;
  final String projectName;
  final String overallRiskLevel;
  final int affectedComponentsCount;
  final String status;
  final DateTime createdAt;

  const RecentAnalysisItem({
    required this.id,
    required this.projectId,
    required this.projectName,
    required this.overallRiskLevel,
    required this.affectedComponentsCount,
    required this.status,
    required this.createdAt,
  });

  factory RecentAnalysisItem.fromJson(Map<String, dynamic> json) {
    return RecentAnalysisItem(
      id: json['id'] as String,
      projectId: json['project_id'] as String,
      projectName: json['project_name'] as String,
      overallRiskLevel: json['overall_risk_level'] as String? ?? 'LOW',
      affectedComponentsCount: json['affected_components_count'] as int? ?? 0,
      status: json['status'] as String? ?? 'completed',
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class DashboardSummary {
  final int totalProjects;
  final int totalSchemaAnalyses;
  final int highRiskChanges;
  final int criticalRiskChanges;
  final int totalAffectedComponents;
  final Map<String, int> riskDistribution;
  final List<RecentProjectItem> recentProjects;
  final List<RecentAnalysisItem> recentAnalyses;

  const DashboardSummary({
    required this.totalProjects,
    required this.totalSchemaAnalyses,
    required this.highRiskChanges,
    required this.criticalRiskChanges,
    required this.totalAffectedComponents,
    required this.riskDistribution,
    required this.recentProjects,
    required this.recentAnalyses,
  });

  factory DashboardSummary.fromJson(Map<String, dynamic> json) {
    final rawDist = json['risk_distribution'] as Map<String, dynamic>? ?? {};
    return DashboardSummary(
      totalProjects: json['total_projects'] as int? ?? 0,
      totalSchemaAnalyses: json['total_schema_analyses'] as int? ?? 0,
      highRiskChanges: json['high_risk_changes'] as int? ?? 0,
      criticalRiskChanges: json['critical_risk_changes'] as int? ?? 0,
      totalAffectedComponents: json['total_affected_components'] as int? ?? 0,
      riskDistribution: {
        'LOW': rawDist['LOW'] as int? ?? 0,
        'MEDIUM': rawDist['MEDIUM'] as int? ?? 0,
        'HIGH': rawDist['HIGH'] as int? ?? 0,
        'CRITICAL': rawDist['CRITICAL'] as int? ?? 0,
      },
      recentProjects: (json['recent_projects'] as List? ?? [])
          .map((e) => RecentProjectItem.fromJson(e as Map<String, dynamic>))
          .toList(),
      recentAnalyses: (json['recent_analyses'] as List? ?? [])
          .map((e) => RecentAnalysisItem.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}
