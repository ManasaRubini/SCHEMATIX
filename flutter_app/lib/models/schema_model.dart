class SchemaColumnModel {
  final String id;
  final String columnName;
  final String dataType;
  final bool isPrimaryKey;
  final bool isNullable;
  final bool isUnique;
  final String? defaultValue;
  final String? foreignKeyRef;

  const SchemaColumnModel({
    required this.id,
    required this.columnName,
    required this.dataType,
    required this.isPrimaryKey,
    required this.isNullable,
    required this.isUnique,
    this.defaultValue,
    this.foreignKeyRef,
  });

  factory SchemaColumnModel.fromJson(Map<String, dynamic> json) {
    return SchemaColumnModel(
      id: json['id'] as String,
      columnName: json['column_name'] as String,
      dataType: json['data_type'] as String,
      isPrimaryKey: json['is_primary_key'] as bool? ?? false,
      isNullable: json['is_nullable'] as bool? ?? true,
      isUnique: json['is_unique'] as bool? ?? false,
      defaultValue: json['default_value'] as String?,
      foreignKeyRef: json['foreign_key_ref'] as String?,
    );
  }
}

class SchemaRelationshipModel {
  final String? constraintName;
  final String sourceTable;
  final String sourceColumn;
  final String targetTable;
  final String targetColumn;

  const SchemaRelationshipModel({
    this.constraintName,
    required this.sourceTable,
    required this.sourceColumn,
    required this.targetTable,
    required this.targetColumn,
  });

  factory SchemaRelationshipModel.fromJson(Map<String, dynamic> json) {
    return SchemaRelationshipModel(
      constraintName: json['constraint_name'] as String?,
      sourceTable: json['source_table'] as String,
      sourceColumn: json['source_column'] as String,
      targetTable: json['target_table'] as String,
      targetColumn: json['target_column'] as String,
    );
  }
}

class SchemaTableModel {
  final String id;
  final String schemaName;
  final String tableName;
  final List<SchemaColumnModel> columns;
  final List<Map<String, dynamic>> indexes;
  final String? rawSql;

  const SchemaTableModel({
    required this.id,
    required this.schemaName,
    required this.tableName,
    required this.columns,
    required this.indexes,
    this.rawSql,
  });

  factory SchemaTableModel.fromJson(Map<String, dynamic> json) {
    return SchemaTableModel(
      id: json['id'] as String,
      schemaName: json['schema_name'] as String? ?? 'public',
      tableName: json['table_name'] as String,
      columns: (json['columns'] as List? ?? [])
          .map((e) => SchemaColumnModel.fromJson(e as Map<String, dynamic>))
          .toList(),
      indexes: (json['indexes'] as List? ?? [])
          .map((e) => Map<String, dynamic>.from(e as Map))
          .toList(),
      rawSql: json['raw_sql'] as String?,
    );
  }
}

class SchemaVersionSummary {
  final String id;
  final int versionNumber;
  final int tableCount;

  const SchemaVersionSummary({
    required this.id,
    required this.versionNumber,
    required this.tableCount,
  });

  factory SchemaVersionSummary.fromJson(Map<String, dynamic> json) {
    return SchemaVersionSummary(
      id: json['id'] as String,
      versionNumber: json['version_number'] as int,
      tableCount: json['table_count'] as int? ?? 0,
    );
  }
}

class SchemaDetailModel {
  final String projectId;
  final String? schemaVersionId;
  final int? versionNumber;
  final String? rawSql;
  final List<SchemaTableModel> tables;
  final List<SchemaRelationshipModel> relationships;
  final List<String> warnings;
  final List<SchemaVersionSummary> versions;

  const SchemaDetailModel({
    required this.projectId,
    this.schemaVersionId,
    this.versionNumber,
    this.rawSql,
    required this.tables,
    required this.relationships,
    required this.warnings,
    required this.versions,
  });

  factory SchemaDetailModel.fromJson(Map<String, dynamic> json) {
    return SchemaDetailModel(
      projectId: json['project_id'] as String,
      schemaVersionId: json['schema_version_id'] as String?,
      versionNumber: json['version_number'] as int?,
      rawSql: json['raw_sql'] as String?,
      tables: (json['tables'] as List? ?? [])
          .map((e) => SchemaTableModel.fromJson(e as Map<String, dynamic>))
          .toList(),
      relationships: (json['relationships'] as List? ?? [])
          .map((e) => SchemaRelationshipModel.fromJson(e as Map<String, dynamic>))
          .toList(),
      warnings: (json['warnings'] as List? ?? []).map((e) => e.toString()).toList(),
      versions: (json['versions'] as List? ?? [])
          .map((e) => SchemaVersionSummary.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}
