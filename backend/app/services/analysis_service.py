from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.analyzers.source_code_analyzer import analyze_source_file
from app.analyzers.sql_schema_parser import parse_postgresql_schema
from app.models import (
    Project,
    ProjectFile,
    SchemaColumn,
    SchemaTable,
    SchemaVersion,
    SourceComponent,
    SqlQuery,
    User,
)
from app.schemas.analysis import (
    ProjectFileResponse,
    SchemaColumnResponse,
    SchemaDetailResponse,
    SchemaRelationshipResponse,
    SchemaTableResponse,
    SchemaUploadResponse,
    SchemaVersionSummary,
    SourceAnalysisResponse,
    SourceComponentResponse,
    SourceFileContentResponse,
    SourceUploadResponse,
    SqlQueryResponse,
)
from app.services.project_service import get_owned_project_or_404
from app.utils.storage import save_schema_upload, save_source_upload


def _build_schema_detail(db: Session, project: Project, version_id: str | None = None) -> SchemaDetailResponse:
    versions = list(
        db.scalars(
            select(SchemaVersion)
            .where(SchemaVersion.project_id == project.id)
            .order_by(SchemaVersion.version_number.desc())
        ).all()
    )
    if not versions:
        return SchemaDetailResponse(project_id=project.id)

    selected = next((v for v in versions if v.id == version_id), None) if version_id else None
    if selected is None:
        selected = next((v for v in versions if v.is_current), versions[0])

    version_summaries: list[SchemaVersionSummary] = []
    for v in versions:
        tbl_count = db.scalar(
            select(func.count(SchemaTable.id)).where(SchemaTable.schema_version_id == v.id)
        ) or 0
        version_summaries.append(
            SchemaVersionSummary(
                id=v.id,
                version_number=v.version_number,
                dialect=v.dialect,
                is_current=v.is_current,
                table_count=int(tbl_count),
                created_at=v.created_at,
            )
        )

    tables_rows = list(
        db.scalars(
            select(SchemaTable)
            .where(SchemaTable.schema_version_id == selected.id)
            .order_by(SchemaTable.table_name.asc())
        ).all()
    )

    tables_out: list[SchemaTableResponse] = []
    relationships: list[SchemaRelationshipResponse] = []
    seen_rels: set[tuple[str, str, str, str]] = set()

    for tbl in tables_rows:
        cols_rows = list(
            db.scalars(
                select(SchemaColumn)
                .where(SchemaColumn.table_id == tbl.id)
                .order_by(SchemaColumn.is_primary_key.desc(), SchemaColumn.column_name.asc())
            ).all()
        )
        constraints = tbl.constraints_json or {}
        raw_sql = constraints.get("raw_sql") if isinstance(constraints, dict) else None
        for fk in constraints.get("foreign_keys", []) if isinstance(constraints, dict) else []:
            key = (
                fk.get("source_table") or tbl.table_name,
                fk.get("source_column") or "",
                fk.get("target_table") or "",
                fk.get("target_column") or "id",
            )
            if key not in seen_rels and key[2]:
                seen_rels.add(key)
                relationships.append(
                    SchemaRelationshipResponse(
                        constraint_name=fk.get("constraint_name"),
                        source_table=key[0],
                        source_column=key[1],
                        target_table=key[2],
                        target_column=key[3],
                    )
                )

        tables_out.append(
            SchemaTableResponse(
                id=tbl.id,
                schema_name=tbl.schema_name,
                table_name=tbl.table_name,
                columns=[
                    SchemaColumnResponse(
                        id=c.id,
                        column_name=c.column_name,
                        data_type=c.data_type,
                        is_primary_key=c.is_primary_key,
                        is_nullable=c.is_nullable,
                        is_unique=c.is_unique,
                        default_value=c.default_value,
                        foreign_key_ref=c.foreign_key_ref,
                    )
                    for c in cols_rows
                ],
                constraints={
                    k: v for k, v in constraints.items() if k != "raw_sql"
                } if isinstance(constraints, dict) else {},
                indexes=tbl.indexes_json or [],
                raw_sql=raw_sql,
            )
        )

    return SchemaDetailResponse(
        project_id=project.id,
        schema_version_id=selected.id,
        version_number=selected.version_number,
        dialect=selected.dialect,
        raw_sql=selected.raw_sql,
        tables=tables_out,
        relationships=relationships,
        warnings=selected.parse_warnings or [],
        versions=version_summaries,
    )


def upload_and_parse_schema(
    db: Session,
    owner: User,
    project_id: str,
    filename: str,
    data: bytes,
) -> SchemaUploadResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    stored = save_schema_upload(project.id, filename, data)
    raw_sql = stored.content_bytes.decode("utf-8", errors="replace")

    parsed = parse_postgresql_schema(raw_sql)

    project_file = ProjectFile(
        project_id=project.id,
        file_category="schema",
        original_filename=stored.original_filename,
        relative_path=stored.relative_path,
        storage_path=stored.storage_path,
        file_extension=stored.file_extension,
        file_size_bytes=stored.file_size_bytes,
        sha256_hash=stored.sha256_hash,
    )
    db.add(project_file)
    db.flush()

    max_ver = db.scalar(
        select(func.coalesce(func.max(SchemaVersion.version_number), 0)).where(
            SchemaVersion.project_id == project.id
        )
    ) or 0

    # Mark previous versions as non-current
    for existing_ver in db.scalars(
        select(SchemaVersion).where(SchemaVersion.project_id == project.id, SchemaVersion.is_current.is_(True))
    ).all():
        existing_ver.is_current = False

    schema_version = SchemaVersion(
        project_id=project.id,
        source_file_id=project_file.id,
        version_number=int(max_ver) + 1,
        dialect="postgresql",
        raw_sql=raw_sql,
        parse_warnings=parsed.warnings,
        is_current=True,
    )
    db.add(schema_version)
    db.flush()

    for p_table in parsed.tables:
        tbl_row = SchemaTable(
            schema_version_id=schema_version.id,
            schema_name=p_table.schema_name,
            table_name=p_table.table_name,
            constraints_json={
                "primary_keys": p_table.primary_keys,
                "unique_constraints": p_table.unique_constraints,
                "foreign_keys": p_table.foreign_keys,
                "check_constraints": p_table.check_constraints,
                "raw_sql": p_table.raw_sql,
            },
            indexes_json=[
                {
                    "index_name": idx.index_name,
                    "columns": idx.columns,
                    "is_unique": idx.is_unique,
                }
                for idx in p_table.indexes
            ],
        )
        db.add(tbl_row)
        db.flush()

        for p_col in p_table.columns.values():
            db.add(
                SchemaColumn(
                    table_id=tbl_row.id,
                    column_name=p_col.column_name,
                    data_type=p_col.data_type,
                    is_primary_key=p_col.is_primary_key,
                    is_nullable=p_col.is_nullable,
                    is_unique=p_col.is_unique,
                    default_value=p_col.default_value,
                    foreign_key_ref=p_col.foreign_key_ref,
                )
            )

    project.status = "schema_uploaded"
    db.add(project)
    db.commit()
    db.refresh(project_file)

    schema_data = _build_schema_detail(db, project, version_id=schema_version.id)
    return SchemaUploadResponse(
        file=ProjectFileResponse.model_validate(project_file),
        schema_data=schema_data,
        warnings=parsed.warnings,
    )


def get_project_schema(
    db: Session,
    owner: User,
    project_id: str,
    version_id: str | None = None,
) -> SchemaDetailResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    return _build_schema_detail(db, project, version_id=version_id)


def upload_and_analyze_source(
    db: Session,
    owner: User,
    project_id: str,
    filename: str,
    data: bytes,
) -> SourceUploadResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    stored_files, skipped = save_source_upload(project.id, filename, data)

    uploaded_records: list[ProjectFile] = []
    warnings: list[str] = []
    total_components = 0
    total_queries = 0

    for sf in stored_files:
        # Replace previous record for the exact same relative path in this project to keep analysis clean
        existing_file = db.scalar(
            select(ProjectFile).where(
                ProjectFile.project_id == project.id,
                ProjectFile.file_category == "source",
                ProjectFile.relative_path == sf.relative_path,
            )
        )
        if existing_file:
            db.execute(
                delete(SqlQuery).where(
                    SqlQuery.project_id == project.id,
                    SqlQuery.file_path == sf.relative_path,
                )
            )
            db.execute(
                delete(SourceComponent).where(
                    SourceComponent.project_id == project.id,
                    SourceComponent.file_id == existing_file.id,
                )
            )
            existing_file.original_filename = sf.original_filename
            existing_file.storage_path = sf.storage_path
            existing_file.file_extension = sf.file_extension
            existing_file.file_size_bytes = sf.file_size_bytes
            existing_file.sha256_hash = sf.sha256_hash
            project_file = existing_file
        else:
            project_file = ProjectFile(
                project_id=project.id,
                file_category="source",
                original_filename=sf.original_filename,
                relative_path=sf.relative_path,
                storage_path=sf.storage_path,
                file_extension=sf.file_extension,
                file_size_bytes=sf.file_size_bytes,
                sha256_hash=sf.sha256_hash,
            )
            db.add(project_file)
        db.flush()

        analysis = analyze_source_file(sf.relative_path, sf.content_bytes, sf.file_extension)
        warnings.extend(analysis.warnings)

        comp_by_name: dict[str, SourceComponent] = {}
        for comp in analysis.components:
            comp_row = SourceComponent(
                project_id=project.id,
                file_id=project_file.id,
                component_type=comp.component_type,
                name=comp.name,
                language=comp.language,
                file_path=comp.file_path,
                start_line=comp.start_line,
                end_line=comp.end_line,
                signature=comp.signature,
            )
            db.add(comp_row)
            db.flush()
            comp_by_name[comp.name] = comp_row
            total_components += 1

        for q in analysis.queries:
            linked_comp = comp_by_name.get(q.function_name) if q.function_name else None
            db.add(
                SqlQuery(
                    project_id=project.id,
                    source_component_id=linked_comp.id if linked_comp else None,
                    query_text=q.query_text,
                    operation_type=q.operation_type,
                    file_path=q.file_path,
                    line_number=q.line_number,
                    referenced_tables=q.referenced_tables,
                    referenced_columns=q.referenced_columns,
                    is_dynamic=q.is_dynamic,
                    confidence_level=q.confidence_level,
                )
            )
            total_queries += 1

        uploaded_records.append(project_file)

    project.status = "source_analyzed"
    db.add(project)
    db.commit()
    for pf in uploaded_records:
        db.refresh(pf)

    return SourceUploadResponse(
        uploaded_files=[ProjectFileResponse.model_validate(pf) for pf in uploaded_records],
        extracted_components_count=total_components,
        extracted_queries_count=total_queries,
        warnings=warnings,
        skipped_files=skipped,
    )


def get_project_source_analysis(
    db: Session,
    owner: User,
    project_id: str,
) -> SourceAnalysisResponse:
    project = get_owned_project_or_404(db, project_id, owner)

    files = list(
        db.scalars(
            select(ProjectFile)
            .where(ProjectFile.project_id == project.id, ProjectFile.file_category == "source")
            .order_by(ProjectFile.relative_path.asc())
        ).all()
    )
    components = list(
        db.scalars(
            select(SourceComponent)
            .where(SourceComponent.project_id == project.id)
            .order_by(SourceComponent.file_path.asc(), SourceComponent.start_line.asc())
        ).all()
    )
    comp_names = {c.id: c.name for c in components}

    queries = list(
        db.scalars(
            select(SqlQuery)
            .where(SqlQuery.project_id == project.id)
            .order_by(SqlQuery.file_path.asc(), SqlQuery.line_number.asc())
        ).all()
    )

    return SourceAnalysisResponse(
        project_id=project.id,
        files=[ProjectFileResponse.model_validate(f) for f in files],
        components=[
            SourceComponentResponse(
                id=c.id,
                file_id=c.file_id,
                component_type=c.component_type,
                name=c.name,
                language=c.language,
                file_path=c.file_path,
                start_line=c.start_line,
                end_line=c.end_line,
                signature=c.signature,
            )
            for c in components
        ],
        queries=[
            SqlQueryResponse(
                id=q.id,
                source_component_id=q.source_component_id,
                function_name=comp_names.get(q.source_component_id) if q.source_component_id else None,
                query_text=q.query_text,
                operation_type=q.operation_type,
                file_path=q.file_path,
                line_number=q.line_number,
                referenced_tables=q.referenced_tables or [],
                referenced_columns=q.referenced_columns or [],
                is_dynamic=q.is_dynamic,
                confidence_level=q.confidence_level,
            )
            for q in queries
        ],
    )


def get_source_file_content(
    db: Session,
    owner: User,
    project_id: str,
    file_id: str,
) -> SourceFileContentResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    pf = db.scalar(
        select(ProjectFile).where(ProjectFile.id == file_id, ProjectFile.project_id == project.id)
    )
    if not pf:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source file not found.")

    file_path = Path(pf.storage_path)
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored file content is no longer available on disk.",
        )

    content = file_path.read_text(encoding="utf-8", errors="replace")
    components = list(
        db.scalars(
            select(SourceComponent)
            .where(SourceComponent.project_id == project.id, SourceComponent.file_id == pf.id)
            .order_by(SourceComponent.start_line.asc())
        ).all()
    )
    comp_names = {c.id: c.name for c in components}
    queries = list(
        db.scalars(
            select(SqlQuery)
            .where(SqlQuery.project_id == project.id, SqlQuery.file_path == pf.relative_path)
            .order_by(SqlQuery.line_number.asc())
        ).all()
    )

    return SourceFileContentResponse(
        file=ProjectFileResponse.model_validate(pf),
        content=content,
        components=[
            SourceComponentResponse(
                id=c.id,
                file_id=c.file_id,
                component_type=c.component_type,
                name=c.name,
                language=c.language,
                file_path=c.file_path,
                start_line=c.start_line,
                end_line=c.end_line,
                signature=c.signature,
            )
            for c in components
        ],
        queries=[
            SqlQueryResponse(
                id=q.id,
                source_component_id=q.source_component_id,
                function_name=comp_names.get(q.source_component_id) if q.source_component_id else None,
                query_text=q.query_text,
                operation_type=q.operation_type,
                file_path=q.file_path,
                line_number=q.line_number,
                referenced_tables=q.referenced_tables or [],
                referenced_columns=q.referenced_columns or [],
                is_dynamic=q.is_dynamic,
                confidence_level=q.confidence_level,
            )
            for q in queries
        ],
    )
