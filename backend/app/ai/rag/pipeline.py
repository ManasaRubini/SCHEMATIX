from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.ai.embeddings.embedder import (
    cosine_similarity,
    embed_text,
    get_embedding_backend_name,
)
from app.models import (
    AnalysisResult,
    DocumentEmbedding,
    Project,
    ProjectFile,
    RiskFinding,
    SchemaColumn,
    SchemaTable,
    SchemaVersion,
    SourceComponent,
    SqlQuery,
)


def _chunk_source_lines(content: str, max_lines: int = 35, overlap: int = 5) -> list[tuple[int, int, str]]:
    lines = content.splitlines()
    if not lines:
        return []
    chunks: list[tuple[int, int, str]] = []
    start = 0
    while start < len(lines):
        end = min(len(lines), start + max_lines)
        snippet = "\n".join(lines[start:end]).strip()
        if snippet:
            chunks.append((start + 1, end, snippet))
        if end >= len(lines):
            break
        start = max(start + 1, end - overlap)
    return chunks


def index_project_documents(db: Session, project: Project) -> dict[str, Any]:
    """Collect schema tables, SQL queries, functions, source snippets, and verified findings into document_embeddings."""
    db.execute(delete(DocumentEmbedding).where(DocumentEmbedding.project_id == project.id))

    counts: dict[str, int] = {
        "schema_table": 0,
        "sql_query": 0,
        "source_component": 0,
        "source_code": 0,
        "risk_finding": 0,
    }

    # 1. Current schema tables & columns
    current_version = db.scalar(
        select(SchemaVersion)
        .where(SchemaVersion.project_id == project.id, SchemaVersion.is_current.is_(True))
        .order_by(SchemaVersion.version_number.desc())
        .limit(1)
    )
    if current_version:
        tables = list(
            db.scalars(
                select(SchemaTable).where(SchemaTable.schema_version_id == current_version.id)
            ).all()
        )
        for tbl in tables:
            cols = list(
                db.scalars(select(SchemaColumn).where(SchemaColumn.table_id == tbl.id)).all()
            )
            col_desc = ", ".join(
                f"{c.column_name} {c.data_type}"
                f"{' PK' if c.is_primary_key else ''}"
                f"{' NOT NULL' if not c.is_nullable else ''}"
                f"{f' FK->{c.foreign_key_ref}' if c.foreign_key_ref else ''}"
                for c in cols
            )
            text = f"PostgreSQL Table {tbl.schema_name}.{tbl.table_name}: columns [{col_desc}]"
            db.add(
                DocumentEmbedding(
                    project_id=project.id,
                    source_file="schema.sql",
                    chunk_type="schema_table",
                    content=text,
                    metadata_json={
                        "table_name": tbl.table_name,
                        "schema_version": current_version.version_number,
                    },
                    embedding_json=embed_text(text),
                )
            )
            counts["schema_table"] += 1

    # 2. Source components (functions/methods/classes)
    components = list(
        db.scalars(select(SourceComponent).where(SourceComponent.project_id == project.id)).all()
    )
    comp_map = {c.id: c.name for c in components}
    for comp in components:
        text = (
            f"{comp.language} {comp.component_type} {comp.name} in {comp.file_path} "
            f"(lines {comp.start_line}-{comp.end_line}): {comp.signature or comp.name}"
        )
        db.add(
            DocumentEmbedding(
                project_id=project.id,
                source_file=comp.file_path,
                chunk_type="source_component",
                content=text,
                start_line=comp.start_line,
                end_line=comp.end_line,
                metadata_json={"name": comp.name, "component_type": comp.component_type},
                embedding_json=embed_text(text),
            )
        )
        counts["source_component"] += 1

    # 3. Extracted SQL queries
    queries = list(db.scalars(select(SqlQuery).where(SqlQuery.project_id == project.id)).all())
    for q in queries:
        fn_name = comp_map.get(q.source_component_id) if q.source_component_id else None
        dyn_label = "DYNAMIC/UNCERTAIN" if q.is_dynamic else "CONFIRMED"
        text = (
            f"SQL {q.operation_type or 'QUERY'} [{dyn_label}] in {q.file_path}:{q.line_number or '?'}"
            f"{f' function {fn_name}' if fn_name else ''} "
            f"tables={q.referenced_tables or []} columns={q.referenced_columns or []}: {q.query_text}"
        )
        db.add(
            DocumentEmbedding(
                project_id=project.id,
                source_file=q.file_path,
                chunk_type="sql_query",
                content=text,
                start_line=q.line_number,
                end_line=q.line_number,
                metadata_json={
                    "operation_type": q.operation_type,
                    "function_name": fn_name,
                    "is_dynamic": q.is_dynamic,
                    "referenced_tables": q.referenced_tables or [],
                    "referenced_columns": q.referenced_columns or [],
                },
                embedding_json=embed_text(text),
            )
        )
        counts["sql_query"] += 1

    # 4. Source file line-range chunks (preserving exact line references)
    source_files = list(
        db.scalars(
            select(ProjectFile).where(
                ProjectFile.project_id == project.id, ProjectFile.file_category == "source"
            )
        ).all()
    )
    for pf in source_files:
        path = Path(pf.storage_path)
        if not path.exists():
            continue
        content = path.read_text(encoding="utf-8", errors="replace")
        for start_line, end_line, snippet in _chunk_source_lines(content):
            db.add(
                DocumentEmbedding(
                    project_id=project.id,
                    source_file=pf.relative_path,
                    chunk_type="source_code",
                    content=snippet,
                    start_line=start_line,
                    end_line=end_line,
                    metadata_json={"extension": pf.file_extension},
                    embedding_json=embed_text(snippet),
                )
            )
            counts["source_code"] += 1

    # 5. Verified previous risk findings
    analysis_ids = select(AnalysisResult.id).where(AnalysisResult.project_id == project.id)
    findings = list(
        db.scalars(select(RiskFinding).where(RiskFinding.analysis_id.in_(analysis_ids))).all()
    )
    for f in findings:
        text = (
            f"Finding [{f.risk_level}/{f.confidence_level}] on {f.affected_object} "
            f"for '{f.proposed_change}' at {f.source_file or 'schema'}:{f.line_number or '?'}: "
            f"{f.explanation}"
        )
        db.add(
            DocumentEmbedding(
                project_id=project.id,
                source_file=f.source_file,
                chunk_type="risk_finding",
                content=text,
                start_line=f.line_number,
                end_line=f.line_number,
                metadata_json={"risk_level": f.risk_level, "confidence_level": f.confidence_level},
                embedding_json=embed_text(text),
            )
        )
        counts["risk_finding"] += 1

    db.commit()
    total = sum(counts.values())
    return {
        "project_id": project.id,
        "total_chunks": total,
        "counts_by_type": counts,
        "embedding_backend": get_embedding_backend_name(),
    }


def get_rag_status(db: Session, project: Project) -> dict[str, Any]:
    total = db.scalar(
        select(func.count(DocumentEmbedding.id)).where(DocumentEmbedding.project_id == project.id)
    ) or 0
    return {
        "project_id": project.id,
        "indexed_chunks": int(total),
        "embedding_backend": get_embedding_backend_name(),
    }


def retrieve_relevant_context(
    db: Session,
    project: Project,
    query: str,
    top_k: int = 6,
    min_score: float = 0.05,
) -> list[dict[str, Any]]:
    """Retrieve top-K semantically similar chunks from stored document_embeddings."""
    rows = list(
        db.scalars(
            select(DocumentEmbedding).where(DocumentEmbedding.project_id == project.id)
        ).all()
    )
    if not rows:
        # Automatically index once if project has data but wasn't indexed yet
        index_project_documents(db, project)
        rows = list(
            db.scalars(
                select(DocumentEmbedding).where(DocumentEmbedding.project_id == project.id)
            ).all()
        )
    if not rows:
        return []

    query_vec = embed_text(query)
    scored: list[tuple[float, DocumentEmbedding]] = []
    for row in rows:
        score = cosine_similarity(query_vec, row.embedding_json)
        if score >= min_score:
            scored.append((score, row))

    scored.sort(key=lambda item: item[0], reverse=True)
    results: list[dict[str, Any]] = []
    for score, row in scored[:top_k]:
        results.append(
            {
                "id": row.id,
                "source_file": row.source_file or "schema",
                "chunk_type": row.chunk_type,
                "start_line": row.start_line,
                "end_line": row.end_line,
                "content": row.content[:600],
                "score": round(float(score), 4),
                "metadata": row.metadata_json or {},
            }
        )
    return results
