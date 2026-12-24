class RiskFindingModel {
  final String? id;
  final String? analysisId;
  final String affectedObject;
  final String proposedChange;
  final String? affectedQuery;
  final String? sourceFile;
  final String? functionName;
  final int? lineNumber;
  final String explanation;
  final String riskLevel;
  final String confidenceLevel;
  final Map<String, dynamic> evidence;
  final String? recommendedAction;

  const RiskFindingModel({
    this.id,
    this.analysisId,
    required this.affectedObject,
    required this.proposedChange,
    this.affectedQuery,
    this.sourceFile,
    this.functionName,
    this.lineNumber,
    required this.explanation,
    required this.riskLevel,
    required this.confidenceLevel,
    required this.evidence,
    this.recommendedAction,
  });

  factory RiskFindingModel.fromJson(Map<String, dynamic> json) {
    return RiskFindingModel(
      id: json['id'] as String?,
      analysisId: json['analysis_id'] as String?,
      affectedObject: json['affected_object'] as String? ?? '',
      proposedChange: json['proposed_change'] as String? ?? '',
      affectedQuery: json['affected_query'] as String?,
      sourceFile: json['source_file'] as String?,
      functionName: json['function_name'] as String?,
      lineNumber: json['line_number'] as int?,
      explanation: json['explanation'] as String? ?? '',
      riskLevel: json['risk_level'] as String? ?? 'LOW',
      confidenceLevel: json['confidence_level'] as String? ?? 'confirmed',
      evidence: Map<String, dynamic>.from(json['evidence'] as Map? ?? {}),
      recommendedAction: json['recommended_action'] as String?,
    );
  }
}

class MigrationAnalysisModel {
  final String id;
  final String projectId;
  final String changeType;
  final String targetTable;
  final String? targetColumn;
  final String changeSummary;
  final String? originalDdl;
  final String? proposedDdl;
  final String overallRiskLevel;
  final String readinessStatus;
  final String ruleExplanation;
  final int affectedComponentsCount;
  final int confirmedFindingsCount;
  final int uncertainFindingsCount;
  final String summary;
  final List<RiskFindingModel> findings;

  const MigrationAnalysisModel({
    required this.id,
    required this.projectId,
    required this.changeType,
    required this.targetTable,
    this.targetColumn,
    required this.changeSummary,
    this.originalDdl,
    this.proposedDdl,
    required this.overallRiskLevel,
    required this.readinessStatus,
    required this.ruleExplanation,
    required this.affectedComponentsCount,
    required this.confirmedFindingsCount,
    required this.uncertainFindingsCount,
    required this.summary,
    required this.findings,
  });

  factory MigrationAnalysisModel.fromJson(Map<String, dynamic> json) {
    return MigrationAnalysisModel(
      id: json['id'] as String,
      projectId: json['project_id'] as String,
      changeType: json['change_type'] as String? ?? '',
      targetTable: json['target_table'] as String? ?? '',
      targetColumn: json['target_column'] as String?,
      changeSummary: json['change_summary'] as String? ?? '',
      originalDdl: json['original_ddl'] as String?,
      proposedDdl: json['proposed_ddl'] as String?,
      overallRiskLevel: json['overall_risk_level'] as String? ?? 'LOW',
      readinessStatus: json['readiness_status'] as String? ?? 'Ready for Review',
      ruleExplanation: json['rule_explanation'] as String? ?? '',
      affectedComponentsCount: json['affected_components_count'] as int? ?? 0,
      confirmedFindingsCount: json['confirmed_findings_count'] as int? ?? 0,
      uncertainFindingsCount: json['uncertain_findings_count'] as int? ?? 0,
      summary: json['summary'] as String? ?? '',
      findings: (json['findings'] as List? ?? [])
          .map((e) => RiskFindingModel.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
    );
  }
}

class WhatIfScenarioResultModel {
  final String label;
  final String changeType;
  final String targetTable;
  final String? targetColumn;
  final String changeSummary;
  final String overallRiskLevel;
  final String readinessStatus;
  final int affectedComponentsCount;
  final int confirmedFindingsCount;
  final int uncertainFindingsCount;
  final String? proposedDdl;
  final String summary;
  final String topRecommendation;

  const WhatIfScenarioResultModel({
    required this.label,
    required this.changeType,
    required this.targetTable,
    this.targetColumn,
    required this.changeSummary,
    required this.overallRiskLevel,
    required this.readinessStatus,
    required this.affectedComponentsCount,
    required this.confirmedFindingsCount,
    required this.uncertainFindingsCount,
    this.proposedDdl,
    required this.summary,
    required this.topRecommendation,
  });

  factory WhatIfScenarioResultModel.fromJson(Map<String, dynamic> json) {
    return WhatIfScenarioResultModel(
      label: json['label'] as String? ?? 'Scenario',
      changeType: json['change_type'] as String? ?? '',
      targetTable: json['target_table'] as String? ?? '',
      targetColumn: json['target_column'] as String?,
      changeSummary: json['change_summary'] as String? ?? '',
      overallRiskLevel: json['overall_risk_level'] as String? ?? 'LOW',
      readinessStatus: json['readiness_status'] as String? ?? '',
      affectedComponentsCount: json['affected_components_count'] as int? ?? 0,
      confirmedFindingsCount: json['confirmed_findings_count'] as int? ?? 0,
      uncertainFindingsCount: json['uncertain_findings_count'] as int? ?? 0,
      proposedDdl: json['proposed_ddl'] as String?,
      summary: json['summary'] as String? ?? '',
      topRecommendation: json['top_recommendation'] as String? ?? '',
    );
  }
}

class ProjectRiskCenterModel {
  final String projectId;
  final int totalFindings;
  final Map<String, int> countsBySeverity;
  final List<RiskFindingModel> findings;

  const ProjectRiskCenterModel({
    required this.projectId,
    required this.totalFindings,
    required this.countsBySeverity,
    required this.findings,
  });

  factory ProjectRiskCenterModel.fromJson(Map<String, dynamic> json) {
    final rawCounts = json['counts_by_severity'] as Map<String, dynamic>? ?? {};
    return ProjectRiskCenterModel(
      projectId: json['project_id'] as String,
      totalFindings: json['total_findings'] as int? ?? 0,
      countsBySeverity: {
        'LOW': rawCounts['LOW'] as int? ?? 0,
        'MEDIUM': rawCounts['MEDIUM'] as int? ?? 0,
        'HIGH': rawCounts['HIGH'] as int? ?? 0,
        'CRITICAL': rawCounts['CRITICAL'] as int? ?? 0,
      },
      findings: (json['findings'] as List? ?? [])
          .map((e) => RiskFindingModel.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
    );
  }
}
