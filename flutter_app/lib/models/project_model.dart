class ProjectModel {
  final String id;
  final String ownerId;
  final String name;
  final String? description;
  final String databaseType;
  final String programmingLanguage;
  final String applicationType;
  final String status;
  final String healthStatus;
  final DateTime? lastAnalyzedAt;
  final DateTime createdAt;
  final DateTime updatedAt;
  final int fileCount;
  final int schemaVersionCount;
  final int tableCount;
  final int queryCount;
  final int analysisCount;
  final int componentCount;
  final int dependencyCount;

  const ProjectModel({
    required this.id,
    required this.ownerId,
    required this.name,
    this.description,
    required this.databaseType,
    required this.programmingLanguage,
    required this.applicationType,
    required this.status,
    required this.healthStatus,
    this.lastAnalyzedAt,
    required this.createdAt,
    required this.updatedAt,
    required this.fileCount,
    required this.schemaVersionCount,
    required this.tableCount,
    required this.queryCount,
    required this.analysisCount,
    required this.componentCount,
    required this.dependencyCount,
  });

  factory ProjectModel.fromJson(Map<String, dynamic> json) {
    return ProjectModel(
      id: json['id'] as String,
      ownerId: json['owner_id'] as String,
      name: json['name'] as String,
      description: json['description'] as String?,
      databaseType: json['database_type'] as String? ?? 'postgresql',
      programmingLanguage: json['programming_language'] as String? ?? 'python',
      applicationType: json['application_type'] as String? ?? 'backend_api',
      status: json['status'] as String? ?? 'created',
      healthStatus: json['health_status'] as String? ?? 'Not Analyzed',
      lastAnalyzedAt: json['last_analyzed_at'] != null
          ? DateTime.tryParse(json['last_analyzed_at'] as String)
          : null,
      createdAt: DateTime.parse(json['created_at'] as String),
      updatedAt: DateTime.parse(json['updated_at'] as String),
      fileCount: json['file_count'] as int? ?? 0,
      schemaVersionCount: json['schema_version_count'] as int? ?? 0,
      tableCount: json['table_count'] as int? ?? 0,
      queryCount: json['query_count'] as int? ?? 0,
      analysisCount: json['analysis_count'] as int? ?? 0,
      componentCount: json['component_count'] as int? ?? 0,
      dependencyCount: json['dependency_count'] as int? ?? 0,
    );
  }
}
