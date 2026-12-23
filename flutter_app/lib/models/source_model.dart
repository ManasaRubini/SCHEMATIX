class ProjectFileModel {
  final String id;
  final String originalFilename;
  final String relativePath;
  final String fileExtension;
  final int fileSizeBytes;

  const ProjectFileModel({
    required this.id,
    required this.originalFilename,
    required this.relativePath,
    required this.fileExtension,
    required this.fileSizeBytes,
  });

  factory ProjectFileModel.fromJson(Map<String, dynamic> json) {
    return ProjectFileModel(
      id: json['id'] as String,
      originalFilename: json['original_filename'] as String,
      relativePath: json['relative_path'] as String,
      fileExtension: json['file_extension'] as String,
      fileSizeBytes: json['file_size_bytes'] as int? ?? 0,
    );
  }
}

class SourceComponentModel {
  final String id;
  final String componentType;
  final String name;
  final String language;
  final String filePath;
  final int? startLine;
  final int? endLine;

  const SourceComponentModel({
    required this.id,
    required this.componentType,
    required this.name,
    required this.language,
    required this.filePath,
    this.startLine,
    this.endLine,
  });

  factory SourceComponentModel.fromJson(Map<String, dynamic> json) {
    return SourceComponentModel(
      id: json['id'] as String,
      componentType: json['component_type'] as String,
      name: json['name'] as String,
      language: json['language'] as String,
      filePath: json['file_path'] as String,
      startLine: json['start_line'] as int?,
      endLine: json['end_line'] as int?,
    );
  }
}

class SqlQueryModel {
  final String id;
  final String? functionName;
  final String queryText;
  final String? operationType;
  final String filePath;
  final int? lineNumber;
  final List<String> referencedTables;
  final List<String> referencedColumns;
  final bool isDynamic;
  final String confidenceLevel;

  const SqlQueryModel({
    required this.id,
    this.functionName,
    required this.queryText,
    this.operationType,
    required this.filePath,
    this.lineNumber,
    required this.referencedTables,
    required this.referencedColumns,
    required this.isDynamic,
    required this.confidenceLevel,
  });

  factory SqlQueryModel.fromJson(Map<String, dynamic> json) {
    return SqlQueryModel(
      id: json['id'] as String,
      functionName: json['function_name'] as String?,
      queryText: json['query_text'] as String,
      operationType: json['operation_type'] as String?,
      filePath: json['file_path'] as String,
      lineNumber: json['line_number'] as int?,
      referencedTables: (json['referenced_tables'] as List? ?? []).map((e) => e.toString()).toList(),
      referencedColumns: (json['referenced_columns'] as List? ?? []).map((e) => e.toString()).toList(),
      isDynamic: json['is_dynamic'] as bool? ?? false,
      confidenceLevel: json['confidence_level'] as String? ?? 'confirmed',
    );
  }
}

class SourceAnalysisModel {
  final String projectId;
  final List<ProjectFileModel> files;
  final List<SourceComponentModel> components;
  final List<SqlQueryModel> queries;

  const SourceAnalysisModel({
    required this.projectId,
    required this.files,
    required this.components,
    required this.queries,
  });

  factory SourceAnalysisModel.fromJson(Map<String, dynamic> json) {
    return SourceAnalysisModel(
      projectId: json['project_id'] as String,
      files: (json['files'] as List? ?? [])
          .map((e) => ProjectFileModel.fromJson(e as Map<String, dynamic>))
          .toList(),
      components: (json['components'] as List? ?? [])
          .map((e) => SourceComponentModel.fromJson(e as Map<String, dynamic>))
          .toList(),
      queries: (json['queries'] as List? ?? [])
          .map((e) => SqlQueryModel.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}

class SourceFileContentModel {
  final ProjectFileModel file;
  final String content;
  final List<SqlQueryModel> queries;

  const SourceFileContentModel({
    required this.file,
    required this.content,
    required this.queries,
  });

  factory SourceFileContentModel.fromJson(Map<String, dynamic> json) {
    return SourceFileContentModel(
      file: ProjectFileModel.fromJson(json['file'] as Map<String, dynamic>),
      content: json['content'] as String? ?? '',
      queries: (json['queries'] as List? ?? [])
          .map((e) => SqlQueryModel.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}
