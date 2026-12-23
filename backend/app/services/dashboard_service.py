from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AnalysisResult, Project, ProjectFile, User
from app.schemas.dashboard import (
    DashboardSummaryResponse,
    RecentAnalysisItem,
    RecentProjectItem,
    RiskDistribution,
)


def get_dashboard_summary(db: Session, owner: User) -> DashboardSummaryResponse:
    user_project_ids = select(Project.id).where(Project.owner_id == owner.id)

    total_projects = db.scalar(
        select(func.count(Project.id)).where(Project.owner_id == owner.id)
    ) or 0

    total_schema_analyses = db.scalar(
        select(func.count(AnalysisResult.id)).where(
            AnalysisResult.project_id.in_(user_project_ids)
        )
    ) or 0

    risk_counts_rows = db.execute(
        select(AnalysisResult.overall_risk_level, func.count(AnalysisResult.id))
        .where(AnalysisResult.project_id.in_(user_project_ids))
        .group_by(AnalysisResult.overall_risk_level)
    ).all()

    risk_map = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    for level, count in risk_counts_rows:
        if level in risk_map:
            risk_map[level] = int(count)

    total_affected_components = db.scalar(
        select(func.coalesce(func.sum(AnalysisResult.affected_components_count), 0)).where(
            AnalysisResult.project_id.in_(user_project_ids)
        )
    ) or 0

    recent_project_rows = list(
        db.scalars(
            select(Project)
            .where(Project.owner_id == owner.id)
            .order_by(Project.updated_at.desc(), Project.created_at.desc())
            .limit(5)
        ).all()
    )

    recent_projects: list[RecentProjectItem] = []
    for project in recent_project_rows:
        file_count = db.scalar(
            select(func.count(ProjectFile.id)).where(ProjectFile.project_id == project.id)
        ) or 0
        analysis_count = db.scalar(
            select(func.count(AnalysisResult.id)).where(AnalysisResult.project_id == project.id)
        ) or 0
        recent_projects.append(
            RecentProjectItem(
                id=project.id,
                name=project.name,
                database_type=project.database_type,
                status=project.status,
                created_at=project.created_at,
                updated_at=project.updated_at,
                file_count=int(file_count),
                analysis_count=int(analysis_count),
            )
        )

    analysis_rows = db.execute(
        select(AnalysisResult, Project.name)
        .join(Project, Project.id == AnalysisResult.project_id)
        .where(Project.owner_id == owner.id)
        .order_by(AnalysisResult.created_at.desc())
        .limit(10)
    ).all()

    history_items = [
        RecentAnalysisItem(
            id=analysis.id,
            project_id=analysis.project_id,
            project_name=project_name,
            overall_risk_level=analysis.overall_risk_level,
            affected_components_count=analysis.affected_components_count,
            status=analysis.status,
            summary=analysis.summary,
            created_at=analysis.created_at,
        )
        for analysis, project_name in analysis_rows
    ]

    return DashboardSummaryResponse(
        total_projects=int(total_projects),
        total_schema_analyses=int(total_schema_analyses),
        high_risk_changes=risk_map["HIGH"],
        critical_risk_changes=risk_map["CRITICAL"],
        total_affected_components=int(total_affected_components),
        risk_distribution=RiskDistribution(**risk_map),
        recent_projects=recent_projects,
        recent_analyses=history_items[:5],
        analysis_history=history_items,
    )
