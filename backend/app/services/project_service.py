from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    AnalysisResult,
    Dependency,
    Project,
    ProjectFile,
    SchemaTable,
    SchemaVersion,
    SourceComponent,
    SqlQuery,
    User,
)
from app.schemas.project import (
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdateRequest,
)
from app.utils.storage import remove_project_storage


def _compute_health_status(db: Session, project_id: str) -> str:
    latest = db.scalar(
        select(AnalysisResult.overall_risk_level)
        .where(AnalysisResult.project_id == project_id)
        .order_by(AnalysisResult.created_at.desc())
        .limit(1)
    )
    if not latest:
        return "Not Analyzed"
    mapping = {
        "LOW": "Healthy",
        "MEDIUM": "Needs Review",
        "HIGH": "High Risk",
        "CRITICAL": "Critical",
    }
    return mapping.get(latest.upper(), "Needs Review")


def _build_project_response(db: Session, project: Project) -> ProjectResponse:
    file_count = db.scalar(
        select(func.count(ProjectFile.id)).where(ProjectFile.project_id == project.id)
    ) or 0
    schema_version_count = db.scalar(
        select(func.count(SchemaVersion.id)).where(SchemaVersion.project_id == project.id)
    ) or 0
    current_version_id = db.scalar(
        select(SchemaVersion.id)
        .where(SchemaVersion.project_id == project.id, SchemaVersion.is_current.is_(True))
        .order_by(SchemaVersion.version_number.desc())
        .limit(1)
    )
    table_count = (
        db.scalar(
            select(func.count(SchemaTable.id)).where(
                SchemaTable.schema_version_id == current_version_id
            )
        )
        or 0
        if current_version_id
        else 0
    )
    query_count = db.scalar(
        select(func.count(SqlQuery.id)).where(SqlQuery.project_id == project.id)
    ) or 0
    analysis_count = db.scalar(
        select(func.count(AnalysisResult.id)).where(AnalysisResult.project_id == project.id)
    ) or 0
    component_count = db.scalar(
        select(func.count(SourceComponent.id)).where(SourceComponent.project_id == project.id)
    ) or 0
    dependency_count = db.scalar(
        select(func.count(Dependency.id)).where(Dependency.project_id == project.id)
    ) or 0

    return ProjectResponse(
        id=project.id,
        owner_id=project.owner_id,
        name=project.name,
        description=project.description,
        database_type=project.database_type,
        programming_language=project.programming_language,
        application_type=project.application_type,
        status=project.status,
        health_status=_compute_health_status(db, project.id),
        last_analyzed_at=project.last_analyzed_at,
        created_at=project.created_at,
        updated_at=project.updated_at,
        file_count=int(file_count),
        schema_version_count=int(schema_version_count),
        table_count=int(table_count),
        query_count=int(query_count),
        analysis_count=int(analysis_count),
        component_count=int(component_count),
        dependency_count=int(dependency_count),
    )


def get_owned_project_or_404(db: Session, project_id: str, owner: User) -> Project:
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner.id)
    )
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    return project


def create_project(
    db: Session,
    owner: User,
    payload: ProjectCreateRequest,
) -> ProjectResponse:
    cleaned_name = payload.name.strip()
    if len(cleaned_name) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project name must be at least 2 characters long.",
        )

    project = Project(
        owner_id=owner.id,
        name=cleaned_name,
        description=payload.description.strip() if payload.description else None,
        database_type=payload.database_type,
        programming_language=payload.programming_language,
        application_type=payload.application_type,
        status="created",
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return _build_project_response(db, project)


def duplicate_project(
    db: Session,
    owner: User,
    project_id: str,
) -> ProjectResponse:
    source = get_owned_project_or_404(db, project_id, owner)
    copy_name = f"{source.name[:130]} (Copy)"
    project = Project(
        owner_id=owner.id,
        name=copy_name,
        description=source.description,
        database_type=source.database_type,
        programming_language=source.programming_language,
        application_type=source.application_type,
        status="created",
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return _build_project_response(db, project)


def list_projects(
    db: Session,
    owner: User,
    search: str | None = None,
    sort_by: str = "updated_at",
) -> ProjectListResponse:
    stmt = select(Project).where(Project.owner_id == owner.id)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Project.name.ilike(pattern),
                Project.description.ilike(pattern),
                Project.programming_language.ilike(pattern),
            )
        )
    if sort_by == "name":
        stmt = stmt.order_by(Project.name.asc())
    elif sort_by == "created_at":
        stmt = stmt.order_by(Project.created_at.desc())
    else:
        stmt = stmt.order_by(Project.updated_at.desc(), Project.created_at.desc())

    projects = list(db.scalars(stmt).all())
    items = [_build_project_response(db, project) for project in projects]
    return ProjectListResponse(items=items, total=len(items))


def get_project(db: Session, owner: User, project_id: str) -> ProjectResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    return _build_project_response(db, project)


def update_project(
    db: Session,
    owner: User,
    project_id: str,
    payload: ProjectUpdateRequest,
) -> ProjectResponse:
    project = get_owned_project_or_404(db, project_id, owner)

    if payload.name is not None:
        cleaned_name = payload.name.strip()
        if len(cleaned_name) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Project name must be at least 2 characters long.",
            )
        project.name = cleaned_name

    if payload.description is not None:
        cleaned_desc = payload.description.strip()
        project.description = cleaned_desc if cleaned_desc else None

    if payload.database_type is not None:
        project.database_type = payload.database_type

    if payload.programming_language is not None:
        project.programming_language = payload.programming_language

    if payload.application_type is not None:
        project.application_type = payload.application_type

    db.add(project)
    db.commit()
    db.refresh(project)
    return _build_project_response(db, project)


def delete_project(db: Session, owner: User, project_id: str) -> None:
    project = get_owned_project_or_404(db, project_id, owner)
    db.delete(project)
    db.commit()
    remove_project_storage(project_id)
