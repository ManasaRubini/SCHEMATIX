from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ProjectFileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    file_category: str
    original_filename: str
    relative_path: str
    file_extension: str
    file_size_bytes: int
    sha256_hash: str | None = None
    created_at: datetime


class SchemaColumnResponse(BaseModel):
    id: str
    column_name: str
    data_type: str
    is_primary_key: bool
    is_nullable: bool
    is_unique: bool
    default_value: str | None = None
    foreign_key_ref: str | None = None


class SchemaRelationshipResponse(BaseModel):
    constraint_name: str | None = None
    source_table: str
    source_column: str
    target_table: str
    target_column: str


class SchemaTableResponse(BaseModel):
    id: str
    schema_name: str
    table_name: str
    columns: list[SchemaColumnResponse]
    constraints: dict[str, Any]
    indexes: list[dict[str, Any]]
    raw_sql: str | None = None


class SchemaVersionSummary(BaseModel):
    id: str
    version_number: int
    dialect: str
    is_current: bool
    table_count: int
    created_at: datetime


class SchemaDetailResponse(BaseModel):
    project_id: str
    schema_version_id: str | None = None
    version_number: int | None = None
    dialect: str = "postgresql"
    raw_sql: str | None = None
    tables: list[SchemaTableResponse] = []
    relationships: list[SchemaRelationshipResponse] = []
    warnings: list[str] = []
    versions: list[SchemaVersionSummary] = []


class SchemaUploadResponse(BaseModel):
    file: ProjectFileResponse
    schema_data: SchemaDetailResponse
    warnings: list[str] = []


class SourceComponentResponse(BaseModel):
    id: str
    file_id: str | None = None
    component_type: str
    name: str
    language: str
    file_path: str
    start_line: int | None = None
    end_line: int | None = None
    signature: str | None = None


class SqlQueryResponse(BaseModel):
    id: str
    source_component_id: str | None = None
    function_name: str | None = None
    query_text: str
    operation_type: str | None = None
    file_path: str
    line_number: int | None = None
    referenced_tables: list[str] = []
    referenced_columns: list[str] = []
    is_dynamic: bool = False
    confidence_level: str = "confirmed"


class SourceAnalysisResponse(BaseModel):
    project_id: str
    files: list[ProjectFileResponse] = []
    components: list[SourceComponentResponse] = []
    queries: list[SqlQueryResponse] = []
    warnings: list[str] = []


class SourceUploadResponse(BaseModel):
    uploaded_files: list[ProjectFileResponse]
    extracted_components_count: int
    extracted_queries_count: int
    warnings: list[str] = []
    skipped_files: list[str] = []


class SourceFileContentResponse(BaseModel):
    file: ProjectFileResponse
    content: str
    queries: list[SqlQueryResponse] = []
    components: list[SourceComponentResponse] = []
