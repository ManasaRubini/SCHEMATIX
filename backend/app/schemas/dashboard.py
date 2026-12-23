from datetime import datetime

from pydantic import BaseModel


class RiskDistribution(BaseModel):
    LOW: int = 0
    MEDIUM: int = 0
    HIGH: int = 0
    CRITICAL: int = 0


class RecentProjectItem(BaseModel):
    id: str
    name: str
    database_type: str
    status: str
    updated_at: datetime
    created_at: datetime
    file_count: int = 0
    analysis_count: int = 0


class RecentAnalysisItem(BaseModel):
    id: str
    project_id: str
    project_name: str
    overall_risk_level: str
    affected_components_count: int
    status: str
    summary: str | None = None
    created_at: datetime


class DashboardSummaryResponse(BaseModel):
    total_projects: int = 0
    total_schema_analyses: int = 0
    high_risk_changes: int = 0
    critical_risk_changes: int = 0
    total_affected_components: int = 0
    risk_distribution: RiskDistribution
    recent_projects: list[RecentProjectItem]
    recent_analyses: list[RecentAnalysisItem]
    analysis_history: list[RecentAnalysisItem]
