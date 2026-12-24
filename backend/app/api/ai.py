from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.agents.workflow import run_agentic_workflow
from app.ai.llm_provider import call_configured_llm, get_llm_status
from app.ai.rag.pipeline import (
    get_rag_status,
    index_project_documents,
    retrieve_relevant_context,
)
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import (
    AIRecommendation,
    AnalysisResult,
    RiskFinding,
    TestRecommendation,
    User,
)
from app.schemas.ai import (
    AskQuestionRequest,
    AskQuestionResponse,
    RagIndexResponse,
    RagStatusResponse,
    RecommendationsRequest,
)
from app.services.project_service import get_owned_project_or_404

router = APIRouter(prefix="/projects/{project_id}", tags=["RAG & Agentic AI"])


@router.post("/rag/index", response_model=RagIndexResponse)
def index_rag(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RagIndexResponse:
    project = get_owned_project_or_404(db, project_id, current_user)
    result = index_project_documents(db, project)
    return RagIndexResponse(**result)


@router.get("/rag/status", response_model=RagStatusResponse)
def rag_status(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RagStatusResponse:
    project = get_owned_project_or_404(db, project_id, current_user)
    info = get_rag_status(db, project)
    return RagStatusResponse(**info, llm_status=get_llm_status())


@router.post("/recommendations")
def generate_recommendations(
    project_id: str,
    payload: RecommendationsRequest = RecommendationsRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    project = get_owned_project_or_404(db, project_id, current_user)
    if payload.analysis_id:
        analysis = db.scalar(
            select(AnalysisResult).where(
                AnalysisResult.id == payload.analysis_id,
                AnalysisResult.project_id == project.id,
            )
        )
    else:
        analysis = db.scalar(
            select(AnalysisResult)
            .where(AnalysisResult.project_id == project.id)
            .order_by(AnalysisResult.created_at.desc())
            .limit(1)
        )
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No migration analysis found for this project. Run an analysis in Migration Analyzer first.",
        )
    return run_agentic_workflow(db, project, analysis)


@router.get("/recommendations")
def list_recommendations(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    project = get_owned_project_or_404(db, project_id, current_user)
    recs = list(
        db.scalars(
            select(AIRecommendation)
            .where(AIRecommendation.project_id == project.id)
            .order_by(AIRecommendation.created_at.desc())
            .limit(40)
        ).all()
    )
    tests = list(
        db.scalars(
            select(TestRecommendation)
            .where(TestRecommendation.project_id == project.id)
            .order_by(TestRecommendation.created_at.desc())
            .limit(40)
        ).all()
    )
    return {
        "project_id": project.id,
        "llm_status": get_llm_status(),
        "recommendations": [
            {
                "id": r.id,
                "analysis_id": r.analysis_id,
                "recommendation_type": r.recommendation_type,
                "title": r.title,
                "content": r.content,
                "supporting_sources": r.supporting_sources or [],
                "confidence_label": r.confidence_label,
                "provider": r.provider,
                "model_name": r.model_name,
            }
            for r in recs
        ],
        "regression_tests": [
            {
                "id": t.id,
                "analysis_id": t.analysis_id,
                "test_name": t.test_name,
                "category": t.category,
                "purpose": t.purpose,
                "affected_component": t.affected_component,
                "expected_behavior": t.expected_behavior,
                "priority": t.priority,
                "verification_steps": t.verification_steps or [],
                "source_status": t.source_status,
            }
            for t in tests
        ],
    }


@router.post("/ai/ask", response_model=AskQuestionResponse)
def ask_schematix(
    project_id: str,
    payload: AskQuestionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AskQuestionResponse:
    project = get_owned_project_or_404(db, project_id, current_user)
    sources = retrieve_relevant_context(db, project, payload.question, top_k=5)
    llm_info = get_llm_status()

    if not sources:
        return AskQuestionResponse(
            project_id=project.id,
            question=payload.question,
            answer=(
                "Insufficient indexed context in this project to answer accurately. "
                "Upload a PostgreSQL schema, source code files, and run a migration analysis, "
                "then click Index Project Context."
            ),
            grounded=False,
            llm_status=llm_info,
            sources=[],
        )

    # Optional explicitly-approved external LLM
    if llm_info["external_ai_enabled"]:
        ctx_text = "\n\n".join(
            f"[{s['source_file']}:{s['start_line'] or '?'} | {s['chunk_type']}]\n{s['content']}"
            for s in sources
        )
        raw, err = call_configured_llm(
            "You are SchemaTix. Answer strictly using the provided project context. "
            "Separate verified facts from suggestions. If context is insufficient, state that clearly.",
            f"Question: {payload.question}\n\nContext:\n{ctx_text}",
        )
        if raw:
            return AskQuestionResponse(
                project_id=project.id,
                question=payload.question,
                answer=raw,
                grounded=True,
                llm_status=llm_info,
                sources=sources,
            )

    # Deterministic evidence-grounded answer using latest findings & top retrieved chunks
    q_lower = payload.question.lower()
    latest_analysis = db.scalar(
        select(AnalysisResult)
        .where(AnalysisResult.project_id == project.id)
        .order_by(AnalysisResult.created_at.desc())
        .limit(1)
    )

    lines: list[str] = ["Based on your project's indexed context and verified analysis findings:"]
    if latest_analysis and any(k in q_lower for k in ("risk", "high", "critical", "why", "safe", "migration", "test")):
        lines.append(
            f"\n• Latest Analysis Risk: {latest_analysis.overall_risk_level} — {latest_analysis.summary}"
        )
        top_findings = list(
            db.scalars(
                select(RiskFinding)
                .where(RiskFinding.analysis_id == latest_analysis.id)
                .limit(4)
            ).all()
        )
        for tf in top_findings:
            loc = f"{tf.source_file or 'schema'}:{tf.line_number or '?'}"
            lines.append(
                f"• [{tf.risk_level} / {tf.confidence_level}] {loc} — {tf.explanation}"
            )
            if "safer" in q_lower or "fix" in q_lower or "suggest" in q_lower or "approach" in q_lower:
                if tf.recommended_action:
                    lines.append(f"  Suggested action: {tf.recommended_action}")

    lines.append("\nTop Supporting Project References:")
    for s in sources[:3]:
        loc = f"{s['source_file']}:{s['start_line']}" if s.get("start_line") else s["source_file"]
        preview = s["content"].replace("\n", " ")[:180]
        lines.append(f"• ({s['chunk_type']}, score {s['score']}) {loc} — {preview}")

    lines.append(
        "\nNote: Generated in local safe mode (no source code sent to external AI). "
        "Verified findings are labeled separately from suggestions."
    )

    return AskQuestionResponse(
        project_id=project.id,
        question=payload.question,
        answer="\n".join(lines),
        grounded=True,
        llm_status=llm_info,
        sources=sources,
    )
