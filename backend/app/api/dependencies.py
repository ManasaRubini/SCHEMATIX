from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.dependency import DependencyGraphResponse, DependencyTraceResponse
from app.services.dependency_graph import (
    build_and_persist_dependencies,
    get_project_dependencies,
    trace_node_dependencies,
)

router = APIRouter(prefix="/projects/{project_id}/dependencies", tags=["Dependency Graph"])


@router.post("/build", response_model=DependencyGraphResponse)
def build_dependencies(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DependencyGraphResponse:
    return build_and_persist_dependencies(db, current_user, project_id)


@router.get("", response_model=DependencyGraphResponse)
def list_dependencies(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DependencyGraphResponse:
    return get_project_dependencies(db, current_user, project_id)


@router.get("/trace", response_model=DependencyTraceResponse)
def trace_dependencies(
    project_id: str,
    node_id: str = Query(..., min_length=1, max_length=255),
    algorithm: Literal["bfs", "dfs"] = Query(default="bfs"),
    max_depth: int = Query(default=5, ge=1, le=8),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DependencyTraceResponse:
    return trace_node_dependencies(
        db,
        current_user,
        project_id,
        node_id=node_id,
        algorithm=algorithm,
        max_depth=max_depth,
    )
