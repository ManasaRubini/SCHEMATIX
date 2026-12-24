from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.llm_provider import call_configured_llm, get_llm_status, try_parse_json_object
from app.ai.rag.pipeline import retrieve_relevant_context
from app.models import (
    AIRecommendation,
    AnalysisResult,
    Project,
    RiskFinding,
    SchemaColumn,
    SchemaTable,
    SchemaVersion,
    TestRecommendation,
)


class AgentWorkflowState(TypedDict, total=False):
    project_id: str
    analysis_id: str
    change_type: str
    target_table: str
    target_column: str | None
    change_summary: str
    overall_risk_level: str
    readiness_status: str
    rule_explanation: str
    proposed_ddl: str | None
    schema_context: dict[str, Any]
    verified_findings: list[dict[str, Any]]
    uncertain_findings: list[dict[str, Any]]
    retrieved_chunks: list[dict[str, Any]]
    risk_rationale: str
    recommendations: list[dict[str, Any]]
    regression_tests: list[dict[str, Any]]
    agent_trace: list[str]
    provider_warning: str | None
    llm_mode: str


def _suggest_sql_fix(change_type: str, target_table: str, target_column: str | None, query_text: str | None, spec: dict[str, Any]) -> str:
    if not query_text:
        return ""
    if change_type == "rename_column" and target_column and spec.get("new_column_name"):
        new_col = str(spec["new_column_name"])
        return query_text.replace(target_column, new_col)
    if change_type == "rename_table" and spec.get("new_table_name"):
        new_tbl = str(spec["new_table_name"])
        return query_text.replace(target_table, new_tbl)
    return query_text


def run_agentic_workflow(
    db: Session,
    project: Project,
    analysis: AnalysisResult,
) -> dict[str, Any]:
    """Execute the 5-agent LangGraph workflow grounded in verified analysis findings & RAG chunks."""
    details = analysis.details_json or {}
    change_type = str(details.get("change_type") or "unknown")
    target_table = str(details.get("target_table") or "")
    target_column = details.get("target_column")
    proposed_spec = details.get("proposed_spec") or {}
    change_summary = str(details.get("change_summary") or analysis.summary or "")

    # Pre-fetch immutable schema context & verified findings from PostgreSQL/DB
    schema_context: dict[str, Any] = {"tables": [], "target_table_columns": []}
    if analysis.schema_version_id:
        ver = db.scalar(select(SchemaVersion).where(SchemaVersion.id == analysis.schema_version_id))
        if ver:
            tbls = list(db.scalars(select(SchemaTable).where(SchemaTable.schema_version_id == ver.id)).all())
            schema_context["tables"] = [t.table_name for t in tbls]
            target_tbl_row = next((t for t in tbls if t.table_name.lower() == target_table.lower()), None)
            if target_tbl_row:
                cols = list(db.scalars(select(SchemaColumn).where(SchemaColumn.table_id == target_tbl_row.id)).all())
                schema_context["target_table_columns"] = [
                    {"name": c.column_name, "type": c.data_type, "nullable": c.is_nullable, "pk": c.is_primary_key}
                    for c in cols
                ]

    finding_rows = list(db.scalars(select(RiskFinding).where(RiskFinding.analysis_id == analysis.id)).all())
    all_findings = [
        {
            "id": f.id,
            "affected_object": f.affected_object,
            "proposed_change": f.proposed_change,
            "affected_query": f.affected_query,
            "source_file": f.source_file,
            "function_name": f.function_name,
            "line_number": f.line_number,
            "explanation": f.explanation,
            "risk_level": f.risk_level,
            "confidence_level": f.confidence_level,
            "recommended_action": f.recommended_action,
        }
        for f in finding_rows
    ]

    rag_query = f"{change_summary} {target_table} {target_column or ''}"
    retrieved = retrieve_relevant_context(db, project, rag_query, top_k=6)
    llm_info = get_llm_status()

    # Define the 5 specialized LangGraph agent nodes
    def schema_analysis_agent(state: AgentWorkflowState) -> AgentWorkflowState:
        return {
            **state,
            "agent_trace": [*state.get("agent_trace", []), "Schema Analysis Agent"],
        }

    def dependency_analysis_agent(state: AgentWorkflowState) -> AgentWorkflowState:
        verified = [f for f in all_findings if f["confidence_level"] == "confirmed"]
        uncertain = [f for f in all_findings if f["confidence_level"] != "confirmed"]
        return {
            **state,
            "verified_findings": verified,
            "uncertain_findings": uncertain,
            "agent_trace": [*state.get("agent_trace", []), "Dependency Analysis Agent"],
        }

    def risk_assessment_agent(state: AgentWorkflowState) -> AgentWorkflowState:
        # Preserves deterministic rule-based risk level — never overrides it!
        v_count = len(state.get("verified_findings", []))
        u_count = len(state.get("uncertain_findings", []))
        rationale = (
            f"Deterministic Risk Level: {state['overall_risk_level']} ({state['readiness_status']}). "
            f"{state['rule_explanation']} Evidence includes {v_count} confirmed finding(s) and "
            f"{u_count} uncertain item(s) requiring manual verification."
        )
        return {
            **state,
            "risk_rationale": rationale,
            "agent_trace": [*state.get("agent_trace", []), "Risk Assessment Agent"],
        }

    def recommendation_agent(state: AgentWorkflowState) -> AgentWorkflowState:
        recs: list[dict[str, Any]] = []
        warning: str | None = None
        verified = state.get("verified_findings", [])
        uncertain = state.get("uncertain_findings", [])
        sources = [
            f"{c['source_file']}:{c['start_line']}" if c.get("start_line") else c["source_file"]
            for c in state.get("retrieved_chunks", [])
        ]

        # Optional explicitly-approved external LLM synthesis
        if llm_info["external_ai_enabled"]:
            sys_prompt = (
                "You are SchemaTix's migration safety assistant. Answer ONLY from the provided verified findings "
                "and retrieved code context. Never invent tables, columns, or files. Return JSON with key "
                "'recommendations': list of {title, type, content}."
            )
            user_prompt = (
                f"Change: {state['change_summary']}\nRisk: {state['overall_risk_level']}\n"
                f"Verified Findings: {verified}\nUncertain Findings: {uncertain}\n"
                f"Retrieved Context: {state.get('retrieved_chunks', [])[:4]}"
            )
            raw, err = call_configured_llm(sys_prompt, user_prompt)
            warning = err
            parsed = try_parse_json_object(raw)
            if parsed and isinstance(parsed.get("recommendations"), list):
                for item in parsed["recommendations"][:6]:
                    if isinstance(item, dict) and item.get("title") and item.get("content"):
                        recs.append(
                            {
                                "recommendation_type": str(item.get("type") or "ai_guidance"),
                                "title": str(item["title"]),
                                "content": str(item["content"]),
                                "supporting_sources": sources[:5],
                                "confidence_label": "ai_suggestion",
                            }
                        )

        # Deterministic evidence-grounded recommendations (always runs if LLM disabled or unavailable)
        if not recs:
            # 1. Executive migration strategy
            if state["change_type"] in ("delete_table", "delete_column"):
                strategy = (
                    f"Use a staged removal for '{state['change_summary']}': first remove or feature-flag all "
                    f"confirmed references ({len(verified)} found), deploy the application update, verify zero "
                    f"runtime reads/writes, archive affected data, and only then execute `{state.get('proposed_ddl') or 'DROP'}`."
                )
            elif state["change_type"] in ("rename_column", "rename_table"):
                strategy = (
                    f"Apply expand-and-contract instead of an in-place rename for '{state['change_summary']}': "
                    f"create the new schema object (or compatibility view), backfill data, dual-write during rollout, "
                    f"migrate all {len(verified)} confirmed query site(s), then deprecate the old name."
                )
            elif state["overall_risk_level"] == "LOW":
                strategy = (
                    f"No confirmed breaking dependencies were found for '{state['change_summary']}'. "
                    f"Proceed after running basic schema validation and regression tests."
                )
            else:
                strategy = (
                    f"Review all {len(verified)} confirmed and {len(uncertain)} uncertain references "
                    f"against `{state.get('proposed_ddl') or state['change_summary']}` before scheduling rollout."
                )

            recs.append(
                {
                    "recommendation_type": "safer_migration",
                    "title": f"Recommended Rollout Strategy ({state['overall_risk_level']} Risk)",
                    "content": strategy,
                    "supporting_sources": sources[:5],
                    "confidence_label": "deterministic_suggestion",
                }
            )

            # 2. Specific SQL correction suggestions for confirmed query hits
            for vf in verified:
                if vf.get("affected_query"):
                    suggested_sql = _suggest_sql_fix(
                        state["change_type"],
                        state["target_table"],
                        state.get("target_column"),
                        vf.get("affected_query"),
                        proposed_spec,
                    )
                    loc = f"{vf.get('source_file') or 'source'}:{vf.get('line_number') or '?'}"
                    fn = vf.get("function_name") or "unknown function"
                    content = (
                        f"Component: {fn} ({loc})\n"
                        f"Original SQL:\n{vf['affected_query']}\n\n"
                        f"Suggested Update:\n{suggested_sql}"
                        if suggested_sql != vf["affected_query"]
                        else f"Component: {fn} ({loc})\nAction: {vf.get('recommended_action') or vf['explanation']}"
                    )
                    recs.append(
                        {
                            "recommendation_type": "sql_correction",
                            "title": f"Update Query in {fn} ({loc})",
                            "content": content,
                            "supporting_sources": [loc],
                            "confidence_label": "deterministic_suggestion",
                        }
                    )

            # 3. Manual review warning for uncertain dynamic SQL
            for uf in uncertain:
                loc = f"{uf.get('source_file') or 'source'}:{uf.get('line_number') or '?'}"
                recs.append(
                    {
                        "recommendation_type": "manual_review",
                        "title": f"Manual Review Required: Dynamic SQL ({loc})",
                        "content": uf["explanation"],
                        "supporting_sources": [loc],
                        "confidence_label": "uncertain_notice",
                    }
                )

        return {
            **state,
            "recommendations": recs,
            "provider_warning": warning,
            "agent_trace": [*state.get("agent_trace", []), "Recommendation Agent"],
        }

    def regression_test_agent(state: AgentWorkflowState) -> AgentWorkflowState:
        tests: list[dict[str, Any]] = []
        tbl = state["target_table"]
        col = state.get("target_column")
        target_label = f"{tbl}.{col}" if col else tbl

        # 1. Schema validation test
        tests.append(
            {
                "test_name": f"Schema DDL Validation: {target_label}",
                "category": "schema_validation",
                "purpose": f"Verify proposed migration applies cleanly in an isolated temporary PostgreSQL database.",
                "affected_component": target_label,
                "expected_behavior": f"Proposed DDL `{state.get('proposed_ddl') or state['change_summary']}` executes with zero constraint errors.",
                "priority": "HIGH",
                "verification_steps": [
                    "Load baseline schema into temporary PostgreSQL database.",
                    "Apply proposed migration DDL inside the isolated environment.",
                    "Verify table/column metadata matches the expected schema.",
                ],
                "source_status": "generated",
            }
        )

        # 2. Query compatibility tests per confirmed finding
        for vf in state.get("verified_findings", [])[:5]:
            if vf.get("affected_query"):
                fn = vf.get("function_name") or vf.get("source_file") or target_label
                tests.append(
                    {
                        "test_name": f"SQL Compatibility: {fn}",
                        "category": "sql_compatibility",
                        "purpose": f"Confirm SQL query at {vf.get('source_file')}:{vf.get('line_number') or '?'} executes properly after migration.",
                        "affected_component": fn,
                        "expected_behavior": "Updated SQL query runs without missing table/column or type mismatch errors.",
                        "priority": "CRITICAL" if vf.get("risk_level") == "CRITICAL" else "HIGH",
                        "verification_steps": [
                            "Seed sample rows into isolated database.",
                            "Prepare/execute the updated SQL statement.",
                            "Verify returned columns and row counts match contract.",
                        ],
                        "source_status": "generated",
                    }
                )

        # 3. Dynamic SQL check if uncertain findings exist
        if state.get("uncertain_findings"):
            tests.append(
                {
                    "test_name": f"Dynamic SQL Runtime Audit: {tbl}",
                    "category": "manual_verification",
                    "purpose": "Verify dynamically constructed SQL patterns referencing this table at runtime.",
                    "affected_component": tbl,
                    "expected_behavior": "No runtime SQL errors for any dynamically assembled filter or column name.",
                    "priority": "HIGH",
                    "verification_steps": [
                        "Inspect each flagged dynamic SQL snippet.",
                        "Test all permitted filter/column combinations.",
                    ],
                    "source_status": "generated",
                }
            )

        return {
            **state,
            "regression_tests": tests,
            "agent_trace": [*state.get("agent_trace", []), "Regression Test Agent"],
        }

    # Build and compile the LangGraph StateGraph
    builder = StateGraph(AgentWorkflowState)
    builder.add_node("schema_analysis", schema_analysis_agent)
    builder.add_node("dependency_analysis", dependency_analysis_agent)
    builder.add_node("risk_assessment", risk_assessment_agent)
    builder.add_node("recommendation", recommendation_agent)
    builder.add_node("regression_tests", regression_test_agent)

    builder.add_edge(START, "schema_analysis")
    builder.add_edge("schema_analysis", "dependency_analysis")
    builder.add_edge("dependency_analysis", "risk_assessment")
    builder.add_edge("risk_assessment", "recommendation")
    builder.add_edge("recommendation", "regression_tests")
    builder.add_edge("regression_tests", END)

    compiled = builder.compile()

    initial_state: AgentWorkflowState = {
        "project_id": project.id,
        "analysis_id": analysis.id,
        "change_type": change_type,
        "target_table": target_table,
        "target_column": target_column,
        "change_summary": change_summary,
        "overall_risk_level": analysis.overall_risk_level,
        "readiness_status": str(details.get("readiness_status") or "Needs Changes"),
        "rule_explanation": str(details.get("rule_explanation") or "Deterministic rule-based risk evaluation."),
        "proposed_ddl": details.get("proposed_ddl"),
        "schema_context": schema_context,
        "retrieved_chunks": retrieved,
        "agent_trace": [],
        "llm_mode": llm_info["model"],
    }

    final_state = compiled.invoke(initial_state)

    # Persist AI recommendations and regression test candidates for this analysis
    db.execute(delete(AIRecommendation).where(AIRecommendation.analysis_id == analysis.id))
    db.execute(delete(TestRecommendation).where(TestRecommendation.analysis_id == analysis.id))

    saved_recs = []
    for rec in final_state.get("recommendations", []):
        row = AIRecommendation(
            project_id=project.id,
            analysis_id=analysis.id,
            provider=llm_info["provider"],
            model_name=llm_info["model"],
            recommendation_type=rec["recommendation_type"],
            title=rec["title"],
            content=rec["content"],
            supporting_sources=rec.get("supporting_sources", []),
            confidence_label=rec.get("confidence_label", "deterministic_suggestion"),
        )
        db.add(row)
        db.flush()
        saved_recs.append(
            {
                "id": row.id,
                "recommendation_type": row.recommendation_type,
                "title": row.title,
                "content": row.content,
                "supporting_sources": row.supporting_sources or [],
                "confidence_label": row.confidence_label,
                "provider": row.provider,
                "model_name": row.model_name,
            }
        )

    saved_tests = []
    for t in final_state.get("regression_tests", []):
        trow = TestRecommendation(
            project_id=project.id,
            analysis_id=analysis.id,
            test_name=t["test_name"],
            category=t["category"],
            purpose=t["purpose"],
            affected_component=t.get("affected_component"),
            expected_behavior=t.get("expected_behavior"),
            priority=t.get("priority", "MEDIUM"),
            verification_steps=t.get("verification_steps", []),
            source_status="generated",
        )
        db.add(trow)
        db.flush()
        saved_tests.append(
            {
                "id": trow.id,
                "test_name": trow.test_name,
                "category": trow.category,
                "purpose": trow.purpose,
                "affected_component": trow.affected_component,
                "expected_behavior": trow.expected_behavior,
                "priority": trow.priority,
                "verification_steps": trow.verification_steps or [],
                "source_status": trow.source_status,
            }
        )

    db.commit()

    return {
        "project_id": project.id,
        "analysis_id": analysis.id,
        "change_summary": change_summary,
        "overall_risk_level": analysis.overall_risk_level,
        "readiness_status": initial_state["readiness_status"],
        "risk_rationale": final_state.get("risk_rationale", ""),
        "agent_trace": final_state.get("agent_trace", []),
        "llm_status": llm_info,
        "provider_warning": final_state.get("provider_warning"),
        "verified_findings": final_state.get("verified_findings", []),
        "uncertain_findings": final_state.get("uncertain_findings", []),
        "recommendations": saved_recs,
        "regression_tests": saved_tests,
        "retrieved_sources": retrieved,
    }
