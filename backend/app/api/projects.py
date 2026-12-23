from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.auth import MessageResponse
from app.schemas.project import (
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdateRequest,
)
from app.services.project_service import (
    create_project,
    delete_project,
    duplicate_project,
    get_project,
    list_projects,
    update_project,
)

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_new_project(
    payload: ProjectCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return create_project(db, current_user, payload)


@router.get("", response_model=ProjectListResponse)
def list_user_projects(
    search: str | None = Query(default=None, max_length=120),
    sort_by: str = Query(default="updated_at", pattern="^(updated_at|created_at|name)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectListResponse:
    return list_projects(db, current_user, search=search, sort_by=sort_by)


@router.post("/{project_id}/duplicate", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def duplicate_user_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return duplicate_project(db, current_user, project_id)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_user_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return get_project(db, current_user, project_id)


@router.put("/{project_id}", response_model=ProjectResponse)
def update_user_project(
    project_id: str,
    payload: ProjectUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return update_project(db, current_user, project_id, payload)


@router.delete("/{project_id}", response_model=MessageResponse)
def delete_user_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    delete_project(db, current_user, project_id)
    return MessageResponse(message="Project deleted successfully.")
