from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import (
    AnalysisReport,
    AnalysisResult,
    TestExecutionResult,
    TestRecommendation,
    User,
)
from app.reports.generator import generate_impact_report
from app.services.project_service import get_owned_project_or_404
from app.testing.runner import execute_isolated_tests, is_docker_available, recommend_regression_tests

router = APIRouter(prefix="/projects/{project_id}", tags=["Testing & Reports"])


class ChecklistUpdateRequest(BaseModel):
    status: Literal["generated", "manual_not_started", "manual_in_progress", "manual_passed", "manual_failed"]


class ExecuteTestsRequest(BaseModel):
    test_ids: list[str] | None = None


class GenerateReportRequest(BaseModel):
    analysis_id: str | None = None


@router.post("/tests/recommend")
def create_test_recommendations(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    project = get_owned_project_or_404(db, project_id, current_user)
    rows = recommend_regression_tests(db, project)
    return {
        "project_id": project.id,
        "docker_available": is_docker_available(),
        "items": [_serialize_test_rec(r) for r in rows],
    }


@router.get("/tests/recommendations")
def list_test_recommendations(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    project = get_owned_project_or_404(db, project_id, current_user)
    rows = list(
        db.scalars(
            select(TestRecommendation)
            .where(TestRecommendation.project_id == project.id)
            .order_by(TestRecommendation.created_at.desc())
        ).all()
    )
    return {
        "project_id": project.id,
        "docker_available": is_docker_available(),
        "items": [_serialize_test_rec(r) for r in rows],
    }


@router.put("/tests/recommendations/{test_id}")
def update_test_checklist(
    project_id: str,
    test_id: str,
    payload: ChecklistUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    project = get_owned_project_or_404(db, project_id, current_user)
    row = db.scalar(
        select(TestRecommendation).where(
            TestRecommendation.id == test_id,
            TestRecommendation.project_id == project.id,
        )
    )
    if not row:
        raise HTTPException(status_code=404, detail="Test recommendation not found.")
    row.source_status = payload.status
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_test_rec(row)


@router.post("/tests/execute")
def run_tests(
    project_id: str,
    payload: ExecuteTestsRequest = ExecuteTestsRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    project = get_owned_project_or_404(db, project_id, current_user)
    rows = execute_isolated_tests(db, project, test_ids=payload.test_ids)
    return {
        "project_id": project.id,
        "docker_available": is_docker_available(),
        "results": [_serialize_test_result(r) for r in rows],
    }


@router.get("/tests/results")
def list_test_results(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    project = get_owned_project_or_404(db, project_id, current_user)
    rows = list(
        db.scalars(
            select(TestExecutionResult)
            .where(TestExecutionResult.project_id == project.id)
            .order_by(TestExecutionResult.created_at.desc())
            .limit(50)
        ).all()
    )
    return {
        "project_id": project.id,
        "docker_available": is_docker_available(),
        "results": [_serialize_test_result(r) for r in rows],
    }


@router.post("/reports/generate")
def create_report(
    project_id: str,
    payload: GenerateReportRequest = GenerateReportRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    project = get_owned_project_or_404(db, project_id, current_user)
    analysis = None
    if payload.analysis_id:
        analysis = db.scalar(
            select(AnalysisResult).where(
                AnalysisResult.id == payload.analysis_id,
                AnalysisResult.project_id == project.id,
            )
        )
    report = generate_impact_report(db, project, analysis=analysis)
    return _serialize_report(report)


@router.get("/reports")
def list_reports(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    project = get_owned_project_or_404(db, project_id, current_user)
    rows = list(
        db.scalars(
            select(AnalysisReport)
            .where(AnalysisReport.project_id == project.id)
            .order_by(AnalysisReport.created_at.desc())
        ).all()
    )
    return {"project_id": project.id, "items": [_serialize_report(r) for r in rows]}


@router.get("/reports/{report_id}/json")
def download_report_json(
    project_id: str,
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = get_owned_project_or_404(db, project_id, current_user)
    report = db.scalar(
        select(AnalysisReport).where(
            AnalysisReport.id == report_id,
            AnalysisReport.project_id == project.id,
        )
    )
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    return JSONResponse(
        content=report.report_payload or {},
        headers={"Content-Disposition": f'attachment; filename="schematix_report_{report.id[:8]}.json"'},
    )


@router.get("/reports/{report_id}/pdf")
def download_report_pdf(
    project_id: str,
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = get_owned_project_or_404(db, project_id, current_user)
    report = db.scalar(
        select(AnalysisReport).where(
            AnalysisReport.id == report_id,
            AnalysisReport.project_id == project.id,
        )
    )
    if not report or not report.pdf_path:
        raise HTTPException(status_code=404, detail="PDF report not found.")
    pdf_path = Path(report.pdf_path)
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="PDF file is no longer available on disk.")
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"schematix_report_{report.id[:8]}.pdf",
    )


def _serialize_test_rec(r: TestRecommendation) -> dict:
    return {
        "id": r.id,
        "analysis_id": r.analysis_id,
        "test_name": r.test_name,
        "category": r.category,
        "purpose": r.purpose,
        "affected_component": r.affected_component,
        "expected_behavior": r.expected_behavior,
        "priority": r.priority,
        "verification_steps": r.verification_steps or [],
        "source_status": r.source_status,
    }


def _serialize_test_result(r: TestExecutionResult) -> dict:
    return {
        "id": r.id,
        "test_recommendation_id": r.test_recommendation_id,
        "status": r.status,
        "duration_ms": r.duration_ms,
        "expected_output": r.expected_output,
        "actual_output": r.actual_output,
        "error_message": r.error_message,
        "environment_info": r.environment_info or {},
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def _serialize_report(r: AnalysisReport) -> dict:
    return {
        "id": r.id,
        "analysis_id": r.analysis_id,
        "title": r.title,
        "report_format": r.report_format,
        "has_pdf": bool(r.pdf_path and Path(r.pdf_path).exists()),
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "summary": (r.report_payload or {}).get("risk_assessment", {}),
    }
