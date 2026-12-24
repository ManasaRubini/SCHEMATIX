from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ChangeType = Literal[
    "rename_table",
    "delete_table",
    "rename_column",
    "delete_column",
    "add_column",
    "change_column_type",
    "add_constraint",
    "remove_constraint",
    "modify_nullability",
    "modify_foreign_key",
]

RiskLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class MigrationProposalRequest(BaseModel):
    change_type: ChangeType
    target_table: str = Field(..., min_length=1, max_length=200)
    target_column: str | None = Field(default=None, max_length=200)
    proposed_spec: dict[str, Any] = Field(default_factory=dict)
    description: str | None = Field(default=None, max_length=1000)


class WhatIfSimulationRequest(BaseModel):
    scenarios: list[MigrationProposalRequest] = Field(..., min_length=1, max_length=6)


class RiskFindingResponse(BaseModel):
    id: str | None = None
    analysis_id: str | None = None
    affected_object: str
    proposed_change: str
    affected_query: str | None = None
    source_file: str | None = None
    function_name: str | None = None
    line_number: int | None = None
    explanation: str
    risk_level: str
    confidence_level: str
    evidence: dict[str, Any] = {}
    recommended_action: str | None = None


class MigrationAnalysisResponse(BaseModel):
    id: str
    project_id: str
    proposal_id: str | None = None
    schema_version_id: str | None = None
    change_type: str
    target_table: str
    target_column: str | None = None
    proposed_spec: dict[str, Any] = {}
    change_summary: str
    original_ddl: str | None = None
    proposed_ddl: str | None = None
    overall_risk_level: str
    readiness_status: str
    rule_explanation: str
    affected_components_count: int
    confirmed_findings_count: int
    uncertain_findings_count: int
    affected_tables_count: int
    summary: str
    status: str = "completed"
    findings: list[RiskFindingResponse] = []
    created_at: datetime


class MigrationHistoryItem(BaseModel):
    id: str
    project_id: str
    change_type: str
    target_table: str
    target_column: str | None = None
    change_summary: str
    overall_risk_level: str
    affected_components_count: int
    summary: str | None = None
    status: str
    created_at: datetime


class WhatIfScenarioResult(BaseModel):
    label: str
    change_type: str
    target_table: str
    target_column: str | None = None
    change_summary: str
    overall_risk_level: str
    readiness_status: str
    affected_components_count: int
    confirmed_findings_count: int
    uncertain_findings_count: int
    proposed_ddl: str | None = None
    summary: str
    top_recommendation: str


class WhatIfSimulationResponse(BaseModel):
    project_id: str
    results: list[WhatIfScenarioResult]


class ProjectRiskCenterResponse(BaseModel):
    project_id: str
    total_findings: int = 0
    counts_by_severity: dict[str, int] = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    findings: list[RiskFindingResponse] = []
