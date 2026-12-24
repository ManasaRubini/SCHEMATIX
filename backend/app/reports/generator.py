from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    AIRecommendation,
    AnalysisReport,
    AnalysisResult,
    Project,
    RiskFinding,
    SchemaTable,
    SchemaVersion,
    TestExecutionResult,
    TestRecommendation,
)


def _get_reports_dir(project_id: str) -> Path:
    base = (settings.upload_path.parent / "reports").resolve()
    target = (base / project_id).resolve()
    target.mkdir(parents=True, exist_ok=True)
    return target


def _safe_text(val: Any) -> str:
    return (
        str(val or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def generate_impact_report(
    db: Session,
    project: Project,
    analysis: AnalysisResult | None = None,
) -> AnalysisReport:
    if analysis is None:
        analysis = db.scalar(
            select(AnalysisResult)
            .where(AnalysisResult.project_id == project.id)
            .order_by(AnalysisResult.created_at.desc())
            .limit(1)
        )

    schema_ver = None
    tables_summary: list[dict[str, Any]] = []
    if analysis and analysis.schema_version_id:
        schema_ver = db.scalar(select(SchemaVersion).where(SchemaVersion.id == analysis.schema_version_id))
    if schema_ver is None:
        schema_ver = db.scalar(
            select(SchemaVersion)
            .where(SchemaVersion.project_id == project.id, SchemaVersion.is_current.is_(True))
            .order_by(SchemaVersion.version_number.desc())
            .limit(1)
        )
    if schema_ver:
        for t in db.scalars(select(SchemaTable).where(SchemaTable.schema_version_id == schema_ver.id)).all():
            tables_summary.append({"schema": t.schema_name, "table": t.table_name})

    findings = (
        list(db.scalars(select(RiskFinding).where(RiskFinding.analysis_id == analysis.id)).all())
        if analysis
        else []
    )
    recs = list(
        db.scalars(
            select(AIRecommendation)
            .where(AIRecommendation.project_id == project.id)
            .order_by(AIRecommendation.created_at.desc())
            .limit(20)
        ).all()
    )
    test_recs = list(
        db.scalars(
            select(TestRecommendation)
            .where(TestRecommendation.project_id == project.id)
            .order_by(TestRecommendation.created_at.desc())
            .limit(20)
        ).all()
    )
    test_results = list(
        db.scalars(
            select(TestExecutionResult)
            .where(TestExecutionResult.project_id == project.id)
            .order_by(TestExecutionResult.created_at.desc())
            .limit(20)
        ).all()
    )

    details = (analysis.details_json or {}) if analysis else {}
    now_iso = datetime.now(timezone.utc).isoformat()

    payload: dict[str, Any] = {
        "report_title": f"SchemaTix Migration Impact Report — {project.name}",
        "generated_at": now_iso,
        "project": {
            "id": project.id,
            "name": project.name,
            "database_type": project.database_type,
            "programming_language": project.programming_language,
            "application_type": project.application_type,
        },
        "original_schema_summary": {
            "version_number": schema_ver.version_number if schema_ver else None,
            "table_count": len(tables_summary),
            "tables": tables_summary,
        },
        "proposed_schema_change": {
            "change_type": details.get("change_type"),
            "change_summary": details.get("change_summary") or "No migration proposal recorded yet.",
            "proposed_ddl": details.get("proposed_ddl"),
        },
        "risk_assessment": {
            "overall_risk_level": analysis.overall_risk_level if analysis else "LOW",
            "readiness_status": details.get("readiness_status", "Ready for Review"),
            "rule_explanation": details.get("rule_explanation", "Deterministic rule-based risk evaluation."),
            "affected_components_count": analysis.affected_components_count if analysis else 0,
            "confirmed_findings_count": details.get("confirmed_findings_count", 0),
            "uncertain_findings_count": details.get("uncertain_findings_count", 0),
        },
        "verified_and_uncertain_findings": [
            {
                "affected_object": f.affected_object,
                "proposed_change": f.proposed_change,
                "source_file": f.source_file,
                "function_name": f.function_name,
                "line_number": f.line_number,
                "affected_query": f.affected_query,
                "risk_level": f.risk_level,
                "confidence_level": f.confidence_level,
                "explanation": f.explanation,
                "recommended_action": f.recommended_action,
            }
            for f in findings
        ],
        "ai_and_grounded_recommendations": [
            {
                "title": r.title,
                "type": r.recommendation_type,
                "label": r.confidence_label,
                "content": r.content,
                "supporting_sources": r.supporting_sources or [],
            }
            for r in recs
        ],
        "suggested_regression_tests": [
            {
                "test_name": t.test_name,
                "category": t.category,
                "priority": t.priority,
                "purpose": t.purpose,
                "status_label": t.source_status,
            }
            for t in test_recs
        ],
        "executed_test_results": [
            {
                "status": tr.status,
                "duration_ms": tr.duration_ms,
                "actual_output": tr.actual_output,
                "environment": tr.environment_info or {},
            }
            for tr in test_results
        ],
        "analysis_limitations": [
            "Static analysis cannot guarantee runtime resolution of dynamically assembled SQL strings (flagged as Needs Manual Review).",
            "Uploaded source code is never executed on the host system.",
            "Rule-based risk scores are deterministic heuristics, not machine-learning predictions.",
            "SchemaTix never connects to or modifies production databases.",
        ],
        "final_summary": analysis.summary if analysis else "Baseline report generated without an active migration proposal.",
    }

    report = AnalysisReport(
        project_id=project.id,
        analysis_id=analysis.id if analysis else None,
        title=f"Impact Report: {details.get('change_summary') or project.name}"[:250],
        report_format="pdf+json",
        report_payload=payload,
    )
    db.add(report)
    db.flush()

    pdf_file = _get_reports_dir(project.id) / f"schematix_report_{report.id[:8]}.pdf"
    _render_pdf(pdf_file, payload)
    report.pdf_path = str(pdf_file)
    db.commit()
    db.refresh(report)
    return report


def _render_pdf(output_path: Path, payload: dict[str, Any]) -> None:
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        topMargin=42,
        bottomMargin=42,
        leftMargin=40,
        rightMargin=40,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "STitle",
        parent=styles["Title"],
        fontSize=18,
        textColor=colors.HexColor("#1E3A8A"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "SH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=14,
        spaceAfter=6,
    )
    body = ParagraphStyle("SBody", parent=styles["Normal"], fontSize=9, leading=13)
    mono = ParagraphStyle("SMono", parent=styles["Code"], fontSize=8, leading=11)

    story: list[Any] = [
        Paragraph(_safe_text(payload["report_title"]), title_style),
        Paragraph(
            f"Generated: {_safe_text(payload['generated_at'])}  |  Tagline: Predict the Impact. Protect the Code.",
            body,
        ),
        Spacer(1, 10),
    ]

    # Executive Summary Table
    risk = payload["risk_assessment"]
    proj = payload["project"]
    summary_rows = [
        ["Project", proj["name"], "Database", proj["database_type"].upper()],
        ["Overall Risk", risk["overall_risk_level"], "Readiness", risk["readiness_status"]],
        ["Confirmed Findings", str(risk["confirmed_findings_count"]), "Uncertain Findings", str(risk["uncertain_findings_count"])],
        ["Affected Components", str(risk["affected_components_count"]), "Schema Tables", str(payload["original_schema_summary"]["table_count"])],
    ]
    tbl = Table(summary_rows, colWidths=[115, 155, 115, 145])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EFF6FF")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#EFF6FF")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(tbl)

    # Proposed Change
    prop = payload["proposed_schema_change"]
    story.append(Paragraph("Proposed Schema Change", h2_style))
    story.append(Paragraph(_safe_text(prop["change_summary"]), body))
    if prop.get("proposed_ddl"):
        story.append(Spacer(1, 4))
        story.append(Paragraph(_safe_text(prop["proposed_ddl"]), mono))

    # Verified & Uncertain Findings
    story.append(Paragraph("Detected Dependencies & Risk Findings (Rule-Based)", h2_style))
    findings = payload["verified_and_uncertain_findings"]
    if not findings:
        story.append(Paragraph("No confirmed or uncertain findings recorded.", body))
    else:
        for f in findings[:25]:
            loc = f"{f.get('source_file') or 'schema'}:{f.get('line_number') or '?'}"
            story.append(
                Paragraph(
                    f"<b>[{_safe_text(f['risk_level'])} / {_safe_text(f['confidence_level'])}]</b> "
                    f"{_safe_text(loc)} — {_safe_text(f['explanation'])}",
                    body,
                )
            )
            story.append(Spacer(1, 4))

    # AI / Grounded Recommendations
    story.append(Paragraph("Recommendations & Safer Migration Guidance (Suggestions)", h2_style))
    recs = payload["ai_and_grounded_recommendations"]
    if not recs:
        story.append(Paragraph("No recommendations generated yet.", body))
    else:
        for r in recs[:12]:
            story.append(
                Paragraph(
                    f"<b>{_safe_text(r['title'])}</b> [{_safe_text(r['label'])}]<br/>{_safe_text(r['content'][:400])}",
                    body,
                )
            )
            story.append(Spacer(1, 4))

    # Regression Tests & Results
    story.append(Paragraph("Suggested Regression Tests", h2_style))
    for t in payload["suggested_regression_tests"][:12]:
        story.append(
            Paragraph(
                f"• <b>{_safe_text(t['test_name'])}</b> [{_safe_text(t['priority'])} | {_safe_text(t['status_label'])}] — {_safe_text(t['purpose'])}",
                body,
            )
        )

    # Limitations
    story.append(Paragraph("Analysis Limitations & Safety Notice", h2_style))
    for lim in payload["analysis_limitations"]:
        story.append(Paragraph(f"• {_safe_text(lim)}", body))

    doc.build(story)
