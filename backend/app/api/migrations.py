from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.auth import MessageResponse
from app.schemas.migration import (
    MigrationAnalysisResponse,
    MigrationHistoryItem,
    MigrationProposalRequest,
    ProjectRiskCenterResponse,
    WhatIfSimulationRequest,
    WhatIfSimulationResponse,
)
from app.services.migration_analyzer import (
    analyze_migration,
    delete_migration_analysis,
    get_migration_analysis,
    get_project_risk_center,
    list_migration_history,
    simulate_what_if,
)

router = APIRouter(prefix="/projects/{project_id}", tags=["Migration Impact & Risk"])


@router.post("/migration/analyze", response_model=MigrationAnalysisResponse, status_code=status.HTTP_201_CREATED)
def run_migration_analysis(
    project_id: str,
    payload: MigrationProposalRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MigrationAnalysisResponse:
    return analyze_migration(db, current_user, project_id, payload)


@router.post("/migration/simulate", response_model=WhatIfSimulationResponse)
def run_what_if_simulation(
    project_id: str,
    payload: WhatIfSimulationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WhatIfSimulationResponse:
    return simulate_what_if(db, current_user, project_id, payload)


@router.get("/migration/history", response_model=list[MigrationHistoryItem])
def get_history(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MigrationHistoryItem]:
    return list_migration_history(db, current_user, project_id)


@router.get("/migration/{analysis_id}", response_model=MigrationAnalysisResponse)
def get_analysis(
    project_id: str,
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MigrationAnalysisResponse:
    return get_migration_analysis(db, current_user, project_id, analysis_id)


@router.delete("/migration/{analysis_id}", response_model=MessageResponse)
def delete_analysis(
    project_id: str,
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    delete_migration_analysis(db, current_user, project_id, analysis_id)
    return MessageResponse(message="Analysis record deleted.")


@router.get("/risks", response_model=ProjectRiskCenterResponse)
def get_risks(
    project_id: str,
    severity: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectRiskCenterResponse:
    return get_project_risk_center(db, current_user, project_id, severity=severity, search=search)
