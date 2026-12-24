from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import networkx as nx
from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    AnalysisResult,
    MigrationProposal,
    Project,
    RiskFinding,
    SchemaColumn,
    SchemaTable,
    SchemaVersion,
    SqlQuery,
    User,
)
from app.schemas.migration import (
    MigrationAnalysisResponse,
    MigrationHistoryItem,
    MigrationProposalRequest,
    ProjectRiskCenterResponse,
    RiskFindingResponse,
    WhatIfScenarioResult,
    WhatIfSimulationRequest,
    WhatIfSimulationResponse,
)
from app.services.dependency_graph import _build_networkx_graph
from app.services.project_service import get_owned_project_or_404

RISK_RANK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}

DESTRUCTIVE_CHANGES = {"delete_table", "delete_column"}
BREAKING_CHANGES = {"rename_table", "rename_column", "change_column_type", "modify_foreign_key"}


@dataclass
class SchemaSnapshot:
    version: SchemaVersion
    tables: dict[str, SchemaTable] = field(default_factory=dict)
    columns: dict[str, dict[str, SchemaColumn]] = field(default_factory=dict)
    incoming_fks: dict[str, list[dict[str, str]]] = field(default_factory=dict)


def _load_schema_snapshot(db: Session, project_id: str) -> SchemaSnapshot:
    version = db.scalar(
        select(SchemaVersion)
        .where(SchemaVersion.project_id == project_id, SchemaVersion.is_current.is_(True))
        .order_by(SchemaVersion.version_number.desc())
        .limit(1)
    )
    if not version:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No uploaded database schema found for this project. Upload a PostgreSQL .sql schema first.",
        )

    snap = SchemaSnapshot(version=version)
    table_rows = list(
        db.scalars(
            select(SchemaTable).where(SchemaTable.schema_version_id == version.id)
        ).all()
    )
    for tbl in table_rows:
        t_name = tbl.table_name.lower()
        snap.tables[t_name] = tbl
        snap.columns[t_name] = {}
        snap.incoming_fks.setdefault(t_name, [])
        cols = list(db.scalars(select(SchemaColumn).where(SchemaColumn.table_id == tbl.id)).all())
        for col in cols:
            snap.columns[t_name][col.column_name.lower()] = col

    # Build incoming foreign key index (target_table -> list of referencing FKs)
    for tbl in table_rows:
        constraints = tbl.constraints_json or {}
        for fk in constraints.get("foreign_keys", []) if isinstance(constraints, dict) else []:
            tgt_tbl = (fk.get("target_table") or "").lower()
            if tgt_tbl:
                snap.incoming_fks.setdefault(tgt_tbl, []).append(
                    {
                        "source_table": (fk.get("source_table") or tbl.table_name).lower(),
                        "source_column": (fk.get("source_column") or "").lower(),
                        "target_table": tgt_tbl,
                        "target_column": (fk.get("target_column") or "").lower(),
                        "constraint_name": fk.get("constraint_name") or "",
                    }
                )
    return snap


def _validate_and_describe(
    snap: SchemaSnapshot,
    req: MigrationProposalRequest,
) -> tuple[str, str, str, str | None, str]:
    """Validate proposal against immutable schema and return (t_name, c_name, change_summary, orig_ddl, prop_ddl)."""
    t_name = req.target_table.strip().lower()
    if t_name not in snap.tables:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Table '{req.target_table}' does not exist in the current uploaded schema.",
        )

    tbl = snap.tables[t_name]
    tbl_cols = snap.columns[t_name]
    orig_ddl = (tbl.constraints_json or {}).get("raw_sql") if isinstance(tbl.constraints_json, dict) else None

    c_name = req.target_column.strip().lower() if req.target_column else ""
    spec = req.proposed_spec or {}
    ct = req.change_type

    if ct == "rename_table":
        new_name = str(spec.get("new_table_name") or "").strip().lower()
        if not new_name:
            raise HTTPException(status_code=400, detail="rename_table requires proposed_spec.new_table_name.")
        if new_name == t_name:
            raise HTTPException(status_code=400, detail="New table name must differ from the current name.")
        if new_name in snap.tables:
            raise HTTPException(status_code=400, detail=f"Table '{new_name}' already exists in the schema.")
        return t_name, "", f"Rename table {t_name} → {new_name}", orig_ddl, f"ALTER TABLE {t_name} RENAME TO {new_name};"

    if ct == "delete_table":
        return t_name, "", f"Delete table {t_name}", orig_ddl, f"DROP TABLE {t_name};"

    if ct == "add_column":
        new_col = str(spec.get("new_column_name") or c_name).strip().lower()
        dtype = str(spec.get("data_type") or "VARCHAR(255)").strip()
        is_nullable = bool(spec.get("is_nullable", True))
        default_val = spec.get("default_value")
        if not new_col:
            raise HTTPException(status_code=400, detail="add_column requires proposed_spec.new_column_name.")
        if new_col in tbl_cols:
            raise HTTPException(status_code=400, detail=f"Column '{t_name}.{new_col}' already exists.")
        null_sql = "" if is_nullable else " NOT NULL"
        def_sql = f" DEFAULT {default_val}" if default_val else ""
        return (
            t_name,
            new_col,
            f"Add column {t_name}.{new_col} ({dtype}{' NULL' if is_nullable else ' NOT NULL'})",
            orig_ddl,
            f"ALTER TABLE {t_name} ADD COLUMN {new_col} {dtype}{null_sql}{def_sql};",
        )

    # All remaining operations require an existing column (except table-level constraints)
    if ct in ("rename_column", "delete_column", "change_column_type", "modify_nullability", "modify_foreign_key"):
        if not c_name or c_name not in tbl_cols:
            raise HTTPException(
                status_code=400,
                detail=f"Column '{req.target_column or ''}' does not exist in table '{t_name}'.",
            )

    if ct == "rename_column":
        new_col = str(spec.get("new_column_name") or "").strip().lower()
        if not new_col:
            raise HTTPException(status_code=400, detail="rename_column requires proposed_spec.new_column_name.")
        if new_col == c_name:
            raise HTTPException(status_code=400, detail="New column name must differ from the current name.")
        if new_col in tbl_cols:
            raise HTTPException(status_code=400, detail=f"Column '{t_name}.{new_col}' already exists.")
        return (
            t_name,
            c_name,
            f"Rename column {t_name}.{c_name} → {t_name}.{new_col}",
            orig_ddl,
            f"ALTER TABLE {t_name} RENAME COLUMN {c_name} TO {new_col};",
        )

    if ct == "delete_column":
        return t_name, c_name, f"Delete column {t_name}.{c_name}", orig_ddl, f"ALTER TABLE {t_name} DROP COLUMN {c_name};"

    if ct == "change_column_type":
        new_type = str(spec.get("new_data_type") or "").strip()
        if not new_type:
            raise HTTPException(status_code=400, detail="change_column_type requires proposed_spec.new_data_type.")
        old_type = tbl_cols[c_name].data_type
        return (
            t_name,
            c_name,
            f"Change type of {t_name}.{c_name}: {old_type} → {new_type}",
            orig_ddl,
            f"ALTER TABLE {t_name} ALTER COLUMN {c_name} TYPE {new_type};",
        )

    if ct == "modify_nullability":
        target_nullable = bool(spec.get("is_nullable", False))
        old_state = "NULL" if tbl_cols[c_name].is_nullable else "NOT NULL"
        new_state = "NULL" if target_nullable else "NOT NULL"
        action = "DROP NOT NULL" if target_nullable else "SET NOT NULL"
        return (
            t_name,
            c_name,
            f"Change nullability of {t_name}.{c_name}: {old_state} → {new_state}",
            orig_ddl,
            f"ALTER TABLE {t_name} ALTER COLUMN {c_name} {action};",
        )

    if ct == "add_constraint":
        c_type = str(spec.get("constraint_type") or "UNIQUE").strip().upper()
        if c_name and c_name not in tbl_cols:
            raise HTTPException(status_code=400, detail=f"Column '{c_name}' does not exist in table '{t_name}'.")
        if c_type == "NOT NULL":
            if not c_name:
                raise HTTPException(status_code=400, detail="NOT NULL constraint requires target_column.")
            ddl = f"ALTER TABLE {t_name} ALTER COLUMN {c_name} SET NOT NULL;"
        elif c_type == "FOREIGN KEY":
            ref_tbl = str(spec.get("reference_table") or "").strip().lower()
            ref_col = str(spec.get("reference_column") or "id").strip().lower()
            if not ref_tbl or ref_tbl not in snap.tables:
                raise HTTPException(status_code=400, detail=f"Referenced table '{ref_tbl}' not found in schema.")
            ddl = f"ALTER TABLE {t_name} ADD CONSTRAINT fk_{t_name}_{c_name} FOREIGN KEY ({c_name}) REFERENCES {ref_tbl}({ref_col});"
        elif c_type == "CHECK":
            expr = str(spec.get("expression") or f"{c_name} IS NOT NULL").strip()
            ddl = f"ALTER TABLE {t_name} ADD CONSTRAINT chk_{t_name}_{c_name or 'rule'} CHECK ({expr});"
        else:
            ddl = f"ALTER TABLE {t_name} ADD CONSTRAINT uq_{t_name}_{c_name or 'col'} UNIQUE ({c_name});"
        target_label = f"{t_name}.{c_name}" if c_name else t_name
        return t_name, c_name, f"Add {c_type} constraint on {target_label}", orig_ddl, ddl

    if ct == "remove_constraint":
        c_type = str(spec.get("constraint_type") or "UNIQUE").strip().upper()
        c_label = str(spec.get("constraint_name") or f"constraint_{c_name or t_name}").strip()
        target_label = f"{t_name}.{c_name}" if c_name else t_name
        if c_type == "NOT NULL" and c_name:
            ddl = f"ALTER TABLE {t_name} ALTER COLUMN {c_name} DROP NOT NULL;"
        else:
            ddl = f"ALTER TABLE {t_name} DROP CONSTRAINT {c_label};"
        return t_name, c_name, f"Remove {c_type} constraint from {target_label}", orig_ddl, ddl

    if ct == "modify_foreign_key":
        ref_tbl = str(spec.get("reference_table") or "").strip().lower()
        ref_col = str(spec.get("reference_column") or "id").strip().lower()
        if not ref_tbl or ref_tbl not in snap.tables:
            raise HTTPException(status_code=400, detail=f"Target foreign key table '{ref_tbl}' does not exist in schema.")
        ddl = (
            f"ALTER TABLE {t_name} DROP CONSTRAINT IF EXISTS fk_{t_name}_{c_name};\n"
            f"ALTER TABLE {t_name} ADD CONSTRAINT fk_{t_name}_{c_name} FOREIGN KEY ({c_name}) REFERENCES {ref_tbl}({ref_col});"
        )
        return (
            t_name,
            c_name,
            f"Modify foreign key {t_name}.{c_name} → {ref_tbl}.{ref_col}",
            orig_ddl,
            ddl,
        )

    raise HTTPException(status_code=400, detail=f"Unsupported migration type: {ct}")


def _recommended_action(change_type: str, target_object: str, spec: dict[str, Any]) -> str:
    if change_type == "rename_column":
        new_col = spec.get("new_column_name", "new_column")
        return (
            f"Use an expand-and-contract migration: add '{new_col}' as nullable, backfill from '{target_object}', "
            f"update this query/function to write both columns, then drop the old column only after verification."
        )
    if change_type == "rename_table":
        new_tbl = spec.get("new_table_name", "new_table")
        return (
            f"Create a compatibility view named '{target_object}' pointing to '{new_tbl}', "
            f"update dependent application queries gradually, then remove the view once verified."
        )
    if change_type == "delete_table":
        return (
            f"Archive data before dropping '{target_object}'. Disable all dependent read/write code paths "
            f"behind a feature flag and confirm zero traffic across a full release cycle before executing DROP TABLE."
        )
    if change_type == "delete_column":
        return (
            f"Remove references to '{target_object}' from this query/function first. "
            f"Deploy the application update before executing ALTER TABLE DROP COLUMN."
        )
    if change_type == "change_column_type":
        new_type = spec.get("new_data_type", "new_type")
        return (
            f"Verify cast safety and application serialization for '{target_object}' → {new_type}. "
            f"Consider adding a shadow column to backfill and validate before switching reads."
        )
    if change_type in ("modify_nullability", "add_constraint"):
        return (
            f"Audit existing rows for constraint violations and verify INSERT/UPDATE queries on '{target_object}' "
            f"always supply valid non-null/unique values before enforcing."
        )
    if change_type == "modify_foreign_key":
        return (
            f"Ensure all existing rows in '{target_object}' match valid parent keys in the new target table "
            f"and update JOIN conditions in dependent queries."
        )
    return f"Review dependent queries and verify compatibility for '{target_object}' with regression tests."


def _evaluate_migration(
    db: Session,
    project: Project,
    snap: SchemaSnapshot,
    req: MigrationProposalRequest,
) -> dict[str, Any]:
    """Run deterministic impact & rule-based risk analysis without modifying the schema."""
    t_name, c_name, change_summary, orig_ddl, prop_ddl = _validate_and_describe(snap, req)
    ct = req.change_type
    spec = req.proposed_spec or {}
    target_object = f"{t_name}.{c_name}" if c_name else t_name
    graph = _build_networkx_graph(db, project)
    rev = graph.reverse(copy=False)

    findings: list[RiskFindingResponse] = []
    seen_finding_keys: set[tuple[str, str, str | None]] = set()
    affected_files: set[str] = set()
    affected_functions: set[str] = set()
    affected_tables: set[str] = set()

    # Determine starting graph node(s)
    seed_nodes: list[str] = []
    if c_name and ct != "add_column":
        col_node = f"col:{t_name}.{c_name}"
        if col_node in graph:
            seed_nodes.append(col_node)
    elif ct in ("rename_table", "delete_table"):
        tbl_node = f"table:{t_name}"
        if tbl_node in graph:
            seed_nodes.append(tbl_node)

    # 1. Check incoming foreign key references (schema-level cascade impact)
    incoming_fks = snap.incoming_fks.get(t_name, [])
    relevant_fks = [
        fk
        for fk in incoming_fks
        if (not c_name) or fk["target_column"] == c_name
    ]
    if ct in ("delete_table", "rename_table", "delete_column", "change_column_type", "modify_foreign_key"):
        for fk in relevant_fks:
            affected_tables.add(fk["source_table"])
            fk_severity = "CRITICAL" if ct in DESTRUCTIVE_CHANGES else "HIGH"
            key = ("fk", f"{fk['source_table']}.{fk['source_column']}", None)
            if key not in seen_finding_keys:
                seen_finding_keys.add(key)
                findings.append(
                    RiskFindingResponse(
                        affected_object=f"{fk['source_table']}.{fk['source_column']}",
                        proposed_change=change_summary,
                        affected_query=None,
                        source_file="schema.sql",
                        function_name=fk["constraint_name"] or "FOREIGN KEY",
                        line_number=None,
                        explanation=(
                            f"Foreign key '{fk['source_table']}.{fk['source_column']}' references "
                            f"'{t_name}.{fk['target_column']}'. Executing '{change_summary}' may break referential integrity."
                        ),
                        risk_level=fk_severity,
                        confidence_level="confirmed",
                        evidence={"rule_id": "R-FK-01", "foreign_key": fk},
                        recommended_action=(
                            f"Update or drop the foreign key on '{fk['source_table']}.{fk['source_column']}' before applying this change."
                        ),
                    )
                )

    # 2. Traverse NetworkX reverse graph for query & function dependents
    query_hits: dict[str, dict[str, Any]] = {}
    for seed in seed_nodes:
        # Reverse BFS from seed
        visited = {seed}
        queue = [(seed, 0, [seed])]
        while queue:
            cur, depth, path = queue.pop(0)
            if depth >= 3:
                continue
            for pred in sorted(rev.successors(cur)):
                if pred in visited:
                    continue
                visited.add(pred)
                new_path = [*path, pred]
                attrs = graph.nodes[pred]
                if attrs.get("node_type") == "query":
                    query_hits.setdefault(pred, {"attrs": attrs, "path": list(reversed(new_path))})
                queue.append((pred, depth + 1, new_path))

    # Also catch dynamic SQL queries mentioning target table even if column wasn't statically resolved
    all_project_queries = list(
        db.scalars(select(SqlQuery).where(SqlQuery.project_id == project.id)).all()
    )
    dynamic_table_queries = [
        q
        for q in all_project_queries
        if q.is_dynamic and t_name in [t.lower() for t in (q.referenced_tables or [])]
    ]

    for q_node_id, info in query_hits.items():
        q_attrs = info["attrs"]
        meta = q_attrs.get("metadata", {})
        is_dynamic = bool(meta.get("is_dynamic", False))
        file_path = meta.get("file_path")
        line_no = meta.get("line_number")
        query_text = meta.get("query_text")
        op_type = meta.get("operation_type") or "SQL"

        # Find enclosing function node along the graph path
        fn_name = None
        for node_in_path in info["path"]:
            n_attrs = graph.nodes.get(node_in_path, {})
            if n_attrs.get("node_type") == "function":
                fn_name = n_attrs.get("label")
                break

        if file_path:
            affected_files.add(file_path)
        if fn_name:
            affected_functions.add(fn_name)
        for t_ref in meta.get("referenced_tables") or []:
            affected_tables.add(t_ref)

        # Rule-based finding severity
        if ct == "add_column":
            is_nullable_new = bool(spec.get("is_nullable", True))
            has_default = bool(spec.get("default_value"))
            f_risk = "LOW" if is_nullable_new or has_default else "MEDIUM"
            f_expl = (
                f"Query executes {op_type} on '{t_name}'. Additive nullable/default columns are generally safe, "
                f"though positional INSERT statements should be checked."
            )
            rule_id = "R-ADD-01"
        elif ct == "modify_nullability" and bool(spec.get("is_nullable", False)):
            f_risk = "LOW"
            f_expl = f"Relaxing NOT NULL on '{target_object}' is backward-compatible for writes; verify NULL handling in reads."
            rule_id = "R-NULL-RELAX"
        elif ct == "remove_constraint":
            f_risk = "MEDIUM"
            f_expl = f"Removing a constraint on '{target_object}' may allow unexpected values or duplicates in '{fn_name or file_path}'."
            rule_id = "R-CONSTRAINT-REM"
        elif is_dynamic:
            f_risk = "MEDIUM"
            f_expl = (
                f"Dynamic SQL query in '{fn_name or file_path}' references '{t_name}' and cannot be statically verified. "
                f"Manual review is required before applying '{change_summary}'."
            )
            rule_id = "R-DYN-01"
        elif ct in DESTRUCTIVE_CHANGES:
            f_risk = "HIGH"
            f_expl = f"Confirmed {op_type} query in '{fn_name or file_path}' depends on '{target_object}', which is being deleted."
            rule_id = "R-DEL-01"
        elif ct in BREAKING_CHANGES:
            f_risk = "HIGH"
            f_expl = f"Confirmed {op_type} query in '{fn_name or file_path}' references '{target_object}', which will change signature or name."
            rule_id = "R-BRK-01"
        else:
            f_risk = "MEDIUM"
            f_expl = f"Query in '{fn_name or file_path}' may need validation against '{change_summary}'."
            rule_id = "R-CHK-01"

        key = ("query", q_node_id, file_path)
        if key not in seen_finding_keys:
            seen_finding_keys.add(key)
            findings.append(
                RiskFindingResponse(
                    affected_object=target_object,
                    proposed_change=change_summary,
                    affected_query=query_text,
                    source_file=file_path,
                    function_name=fn_name,
                    line_number=line_no,
                    explanation=f_expl,
                    risk_level=f_risk,
                    confidence_level="uncertain" if is_dynamic else "confirmed",
                    evidence={
                        "rule_id": rule_id,
                        "operation_type": op_type,
                        "dependency_path": info["path"],
                    },
                    recommended_action=_recommended_action(ct, target_object, spec),
                )
            )

    # Surface dynamic SQL queries referencing the table not already captured via column node
    for dq in dynamic_table_queries:
        dq_id = f"query:{dq.id}"
        if dq_id in query_hits:
            continue
        affected_files.add(dq.file_path)
        key = ("query", dq_id, dq.file_path)
        if key not in seen_finding_keys:
            seen_finding_keys.add(key)
            findings.append(
                RiskFindingResponse(
                    affected_object=target_object,
                    proposed_change=change_summary,
                    affected_query=dq.query_text,
                    source_file=dq.file_path,
                    function_name=None,
                    line_number=dq.line_number,
                    explanation=(
                        f"Dynamic SQL pattern references table '{t_name}'. Static analysis cannot confirm whether "
                        f"'{target_object}' is accessed at runtime — manual review required."
                    ),
                    risk_level="MEDIUM",
                    confidence_level="uncertain",
                    evidence={"rule_id": "R-DYN-TBL", "is_dynamic": True},
                    recommended_action=f"Manually inspect dynamic query at {dq.file_path}:{dq.line_number or '?'}.",
                )
            )

    # 3. Special rule for additive NOT NULL column without default
    if ct == "add_column" and not bool(spec.get("is_nullable", True)) and not spec.get("default_value"):
        findings.append(
            RiskFindingResponse(
                affected_object=target_object,
                proposed_change=change_summary,
                affected_query=None,
                source_file="schema.sql",
                function_name="SCHEMA CONSTRAINT",
                line_number=None,
                explanation=(
                    f"Adding NOT NULL column '{target_object}' without a DEFAULT will fail on non-empty tables "
                    f"and break existing INSERT statements that omit it."
                ),
                risk_level="HIGH",
                confidence_level="confirmed",
                evidence={"rule_id": "R-ADD-NOTNULL"},
                recommended_action="Add the column as nullable first, backfill values, update INSERT queries, then SET NOT NULL.",
            )
        )

    # 4. Compute deterministic overall risk classification
    confirmed_count = sum(1 for f in findings if f.confidence_level == "confirmed")
    uncertain_count = sum(1 for f in findings if f.confidence_level == "uncertain")
    affected_components_count = len(affected_functions) + len(
        [f for f in findings if f.confidence_level == "confirmed" and f.source_file != "schema.sql"]
    )
    # Count unique affected source queries/functions accurately
    unique_query_hits = {
        (f.source_file, f.line_number, f.function_name)
        for f in findings
        if f.source_file and f.source_file != "schema.sql"
    }
    affected_components_count = len(unique_query_hits) + len(relevant_fks)

    highest_finding = max((f.risk_level for f in findings), default="LOW", key=lambda r: RISK_RANK.get(r, 0))
    if ct == "delete_table" and (confirmed_count > 0 or len(relevant_fks) > 0):
        overall_risk = "CRITICAL"
        rule_explanation = "Rule R-CRIT-DEL: Destructive DROP TABLE with confirmed query or foreign-key dependents."
    elif highest_finding == "CRITICAL":
        overall_risk = "CRITICAL"
        rule_explanation = "Rule R-CRIT-FK: Change impacts active foreign-key integrity or critical schema references."
    elif confirmed_count >= 3 or (len(affected_files) >= 2 and ct in DESTRUCTIVE_CHANGES | BREAKING_CHANGES):
        overall_risk = "CRITICAL"
        rule_explanation = (
            f"Rule R-CRIT-MULTI: Confirmed breaking impact spans {len(affected_files)} source files "
            f"and {confirmed_count} confirmed references."
        )
    elif confirmed_count >= 1 and ct in DESTRUCTIVE_CHANGES | BREAKING_CHANGES:
        overall_risk = "HIGH"
        rule_explanation = f"Rule R-HIGH-DEP: {confirmed_count} confirmed query/function reference(s) depend on '{target_object}'."
    elif highest_finding == "HIGH":
        overall_risk = "HIGH"
        rule_explanation = "Rule R-HIGH-SCHEMA: Schema change introduces a confirmed breaking risk (e.g., NOT NULL without default)."
    elif uncertain_count >= 1 or highest_finding == "MEDIUM":
        overall_risk = "MEDIUM"
        rule_explanation = (
            f"Rule R-MED-CHK: {uncertain_count} dynamic/uncertain reference(s) or compatibility checks require review."
        )
    else:
        overall_risk = "LOW"
        rule_explanation = "Rule R-LOW-SAFE: No confirmed breaking dependencies were identified."

    if overall_risk == "CRITICAL":
        readiness_status = "Blocked by Critical Findings"
    elif overall_risk in ("HIGH", "MEDIUM"):
        readiness_status = "Needs Changes"
    else:
        readiness_status = "Ready for Review"

    summary = (
        f"{change_summary}: {overall_risk} risk ({confirmed_count} confirmed, {uncertain_count} uncertain "
        f"finding(s) across {len(affected_files)} file(s), {len(relevant_fks)} FK link(s))."
    )

    return {
        "t_name": t_name,
        "c_name": c_name or None,
        "change_summary": change_summary,
        "original_ddl": orig_ddl,
        "proposed_ddl": prop_ddl,
        "overall_risk_level": overall_risk,
        "readiness_status": readiness_status,
        "rule_explanation": rule_explanation,
        "affected_components_count": affected_components_count,
        "confirmed_findings_count": confirmed_count,
        "uncertain_findings_count": uncertain_count,
        "affected_tables_count": len(affected_tables),
        "summary": summary,
        "findings": findings,
        "top_recommendation": _recommended_action(ct, target_object, spec),
    }


def analyze_migration(
    db: Session,
    owner: User,
    project_id: str,
    req: MigrationProposalRequest,
) -> MigrationAnalysisResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    snap = _load_schema_snapshot(db, project.id)
    ev = _evaluate_migration(db, project, snap, req)

    proposal = MigrationProposal(
        project_id=project.id,
        schema_version_id=snap.version.id,
        change_type=req.change_type,
        target_table=ev["t_name"],
        target_column=ev["c_name"],
        proposed_spec=req.proposed_spec,
        description=req.description or ev["change_summary"],
    )
    db.add(proposal)
    db.flush()

    analysis = AnalysisResult(
        project_id=project.id,
        proposal_id=proposal.id,
        schema_version_id=snap.version.id,
        overall_risk_level=ev["overall_risk_level"],
        affected_components_count=ev["affected_components_count"],
        summary=ev["summary"],
        status="completed",
        details_json={
            "change_type": req.change_type,
            "target_table": ev["t_name"],
            "target_column": ev["c_name"],
            "proposed_spec": req.proposed_spec,
            "change_summary": ev["change_summary"],
            "original_ddl": ev["original_ddl"],
            "proposed_ddl": ev["proposed_ddl"],
            "readiness_status": ev["readiness_status"],
            "rule_explanation": ev["rule_explanation"],
            "confirmed_findings_count": ev["confirmed_findings_count"],
            "uncertain_findings_count": ev["uncertain_findings_count"],
            "affected_tables_count": ev["affected_tables_count"],
        },
    )
    db.add(analysis)
    db.flush()

    saved_findings: list[RiskFindingResponse] = []
    for f in ev["findings"]:
        row = RiskFinding(
            analysis_id=analysis.id,
            affected_object=f.affected_object,
            proposed_change=f.proposed_change,
            affected_query=f.affected_query,
            source_file=f.source_file,
            function_name=f.function_name,
            line_number=f.line_number,
            explanation=f.explanation,
            risk_level=f.risk_level,
            confidence_level=f.confidence_level,
            evidence_json=f.evidence,
            recommended_action=f.recommended_action,
        )
        db.add(row)
        db.flush()
        saved_findings.append(
            RiskFindingResponse(
                id=row.id,
                analysis_id=analysis.id,
                affected_object=row.affected_object,
                proposed_change=row.proposed_change,
                affected_query=row.affected_query,
                source_file=row.source_file,
                function_name=row.function_name,
                line_number=row.line_number,
                explanation=row.explanation,
                risk_level=row.risk_level,
                confidence_level=row.confidence_level,
                evidence=row.evidence_json or {},
                recommended_action=row.recommended_action,
            )
        )

    project.last_analyzed_at = datetime.now(timezone.utc)
    project.status = "analyzed"
    db.add(project)
    db.commit()
    db.refresh(analysis)

    return MigrationAnalysisResponse(
        id=analysis.id,
        project_id=project.id,
        proposal_id=proposal.id,
        schema_version_id=snap.version.id,
        change_type=req.change_type,
        target_table=ev["t_name"],
        target_column=ev["c_name"],
        proposed_spec=req.proposed_spec,
        change_summary=ev["change_summary"],
        original_ddl=ev["original_ddl"],
        proposed_ddl=ev["proposed_ddl"],
        overall_risk_level=ev["overall_risk_level"],
        readiness_status=ev["readiness_status"],
        rule_explanation=ev["rule_explanation"],
        affected_components_count=ev["affected_components_count"],
        confirmed_findings_count=ev["confirmed_findings_count"],
        uncertain_findings_count=ev["uncertain_findings_count"],
        affected_tables_count=ev["affected_tables_count"],
        summary=ev["summary"],
        status=analysis.status,
        findings=saved_findings,
        created_at=analysis.created_at,
    )


def simulate_what_if(
    db: Session,
    owner: User,
    project_id: str,
    req: WhatIfSimulationRequest,
) -> WhatIfSimulationResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    snap = _load_schema_snapshot(db, project.id)
    results: list[WhatIfScenarioResult] = []
    for idx, scenario in enumerate(req.scenarios, start=1):
        ev = _evaluate_migration(db, project, snap, scenario)
        results.append(
            WhatIfScenarioResult(
                label=f"Scenario {chr(64 + idx)}",
                change_type=scenario.change_type,
                target_table=ev["t_name"],
                target_column=ev["c_name"],
                change_summary=ev["change_summary"],
                overall_risk_level=ev["overall_risk_level"],
                readiness_status=ev["readiness_status"],
                affected_components_count=ev["affected_components_count"],
                confirmed_findings_count=ev["confirmed_findings_count"],
                uncertain_findings_count=ev["uncertain_findings_count"],
                proposed_ddl=ev["proposed_ddl"],
                summary=ev["summary"],
                top_recommendation=ev["top_recommendation"],
            )
        )
    return WhatIfSimulationResponse(project_id=project.id, results=results)


def list_migration_history(
    db: Session,
    owner: User,
    project_id: str,
) -> list[MigrationHistoryItem]:
    project = get_owned_project_or_404(db, project_id, owner)
    rows = list(
        db.scalars(
            select(AnalysisResult)
            .where(AnalysisResult.project_id == project.id)
            .order_by(AnalysisResult.created_at.desc())
        ).all()
    )
    items: list[MigrationHistoryItem] = []
    for row in rows:
        d = row.details_json or {}
        items.append(
            MigrationHistoryItem(
                id=row.id,
                project_id=row.project_id,
                change_type=d.get("change_type", "unknown"),
                target_table=d.get("target_table", ""),
                target_column=d.get("target_column"),
                change_summary=d.get("change_summary", row.summary or ""),
                overall_risk_level=row.overall_risk_level,
                affected_components_count=row.affected_components_count,
                summary=row.summary,
                status=row.status,
                created_at=row.created_at,
            )
        )
    return items


def get_migration_analysis(
    db: Session,
    owner: User,
    project_id: str,
    analysis_id: str,
) -> MigrationAnalysisResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    row = db.scalar(
        select(AnalysisResult).where(
            AnalysisResult.id == analysis_id,
            AnalysisResult.project_id == project.id,
        )
    )
    if not row:
        raise HTTPException(status_code=404, detail="Migration analysis not found.")

    findings_rows = list(
        db.scalars(
            select(RiskFinding).where(RiskFinding.analysis_id == row.id)
        ).all()
    )
    d = row.details_json or {}
    return MigrationAnalysisResponse(
        id=row.id,
        project_id=row.project_id,
        proposal_id=row.proposal_id,
        schema_version_id=row.schema_version_id,
        change_type=d.get("change_type", "unknown"),
        target_table=d.get("target_table", ""),
        target_column=d.get("target_column"),
        proposed_spec=d.get("proposed_spec", {}),
        change_summary=d.get("change_summary", row.summary or ""),
        original_ddl=d.get("original_ddl"),
        proposed_ddl=d.get("proposed_ddl"),
        overall_risk_level=row.overall_risk_level,
        readiness_status=d.get("readiness_status", "Needs Changes"),
        rule_explanation=d.get("rule_explanation", "Rule-based assessment."),
        affected_components_count=row.affected_components_count,
        confirmed_findings_count=d.get("confirmed_findings_count", 0),
        uncertain_findings_count=d.get("uncertain_findings_count", 0),
        affected_tables_count=d.get("affected_tables_count", 0),
        summary=row.summary or "",
        status=row.status,
        findings=[
            RiskFindingResponse(
                id=f.id,
                analysis_id=f.analysis_id,
                affected_object=f.affected_object,
                proposed_change=f.proposed_change,
                affected_query=f.affected_query,
                source_file=f.source_file,
                function_name=f.function_name,
                line_number=f.line_number,
                explanation=f.explanation,
                risk_level=f.risk_level,
                confidence_level=f.confidence_level,
                evidence=f.evidence_json or {},
                recommended_action=f.recommended_action,
            )
            for f in findings_rows
        ],
        created_at=row.created_at,
    )


def delete_migration_analysis(
    db: Session,
    owner: User,
    project_id: str,
    analysis_id: str,
) -> None:
    project = get_owned_project_or_404(db, project_id, owner)
    row = db.scalar(
        select(AnalysisResult).where(
            AnalysisResult.id == analysis_id,
            AnalysisResult.project_id == project.id,
        )
    )
    if not row:
        raise HTTPException(status_code=404, detail="Migration analysis not found.")
    db.delete(row)
    db.commit()


def get_project_risk_center(
    db: Session,
    owner: User,
    project_id: str,
    severity: str | None = None,
    search: str | None = None,
) -> ProjectRiskCenterResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    analysis_ids = select(AnalysisResult.id).where(AnalysisResult.project_id == project.id)

    counts_rows = db.execute(
        select(RiskFinding.risk_level, func.count(RiskFinding.id))
        .where(RiskFinding.analysis_id.in_(analysis_ids))
        .group_by(RiskFinding.risk_level)
    ).all()
    counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    for lvl, cnt in counts_rows:
        if lvl in counts:
            counts[lvl] = int(cnt)

    stmt = select(RiskFinding).where(RiskFinding.analysis_id.in_(analysis_ids))
    if severity and severity.upper() in counts:
        stmt = stmt.where(RiskFinding.risk_level == severity.upper())
    if search and search.strip():
        pat = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                RiskFinding.affected_object.ilike(pat),
                RiskFinding.explanation.ilike(pat),
                RiskFinding.source_file.ilike(pat),
                RiskFinding.function_name.ilike(pat),
            )
        )
    stmt = stmt.order_by(RiskFinding.created_at.desc()).limit(200)
    rows = list(db.scalars(stmt).all())

    return ProjectRiskCenterResponse(
        project_id=project.id,
        total_findings=sum(counts.values()),
        counts_by_severity=counts,
        findings=[
            RiskFindingResponse(
                id=f.id,
                analysis_id=f.analysis_id,
                affected_object=f.affected_object,
                proposed_change=f.proposed_change,
                affected_query=f.affected_query,
                source_file=f.source_file,
                function_name=f.function_name,
                line_number=f.line_number,
                explanation=f.explanation,
                risk_level=f.risk_level,
                confidence_level=f.confidence_level,
                evidence=f.evidence_json or {},
                recommended_action=f.recommended_action,
            )
            for f in rows
        ],
    )
