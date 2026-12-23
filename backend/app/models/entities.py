from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin, new_uuid


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    projects: Mapped[list["Project"]] = relationship(
        "Project",
        back_populates="owner",
        cascade="all, delete-orphan",
    )


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Project(Base, TimestampMixin):
    __tablename__ = "projects"
    __table_args__ = (
        Index("ix_projects_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    database_type: Mapped[str] = mapped_column(String(40), default="postgresql", nullable=False)
    programming_language: Mapped[str] = mapped_column(String(40), default="python", nullable=False)
    application_type: Mapped[str] = mapped_column(String(60), default="backend_api", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="created", nullable=False)
    last_analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    owner: Mapped["User"] = relationship("User", back_populates="projects")
    files: Mapped[list["ProjectFile"]] = relationship(
        "ProjectFile", back_populates="project", cascade="all, delete-orphan"
    )
    schema_versions: Mapped[list["SchemaVersion"]] = relationship(
        "SchemaVersion", back_populates="project", cascade="all, delete-orphan"
    )
    source_components: Mapped[list["SourceComponent"]] = relationship(
        "SourceComponent", back_populates="project", cascade="all, delete-orphan"
    )
    analysis_results: Mapped[list["AnalysisResult"]] = relationship(
        "AnalysisResult", back_populates="project", cascade="all, delete-orphan"
    )


class ProjectFile(Base, TimestampMixin):
    __tablename__ = "project_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_category: Mapped[str] = mapped_column(String(32), nullable=False)  # schema | source
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    relative_path: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_extension: Mapped[str] = mapped_column(String(16), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sha256_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    project: Mapped["Project"] = relationship("Project", back_populates="files")


class SchemaVersion(Base, TimestampMixin):
    __tablename__ = "schema_versions"
    __table_args__ = (
        UniqueConstraint("project_id", "version_number", name="uq_project_schema_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_file_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("project_files.id", ondelete="SET NULL"), nullable=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    dialect: Mapped[str] = mapped_column(String(40), nullable=False, default="postgresql")
    raw_sql: Mapped[str | None] = mapped_column(Text, nullable=True)
    parse_warnings: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    project: Mapped["Project"] = relationship("Project", back_populates="schema_versions")
    tables: Mapped[list["SchemaTable"]] = relationship(
        "SchemaTable", back_populates="schema_version", cascade="all, delete-orphan"
    )


class SchemaTable(Base, TimestampMixin):
    __tablename__ = "schema_tables"
    __table_args__ = (
        UniqueConstraint("schema_version_id", "table_name", name="uq_schema_version_table"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    schema_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("schema_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    schema_name: Mapped[str] = mapped_column(String(120), nullable=False, default="public")
    table_name: Mapped[str] = mapped_column(String(200), nullable=False)
    constraints_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    indexes_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)

    schema_version: Mapped["SchemaVersion"] = relationship("SchemaVersion", back_populates="tables")
    columns: Mapped[list["SchemaColumn"]] = relationship(
        "SchemaColumn", back_populates="table", cascade="all, delete-orphan"
    )


class SchemaColumn(Base, TimestampMixin):
    __tablename__ = "schema_columns"
    __table_args__ = (
        UniqueConstraint("table_id", "column_name", name="uq_table_column"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    table_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("schema_tables.id", ondelete="CASCADE"), nullable=False, index=True
    )
    column_name: Mapped[str] = mapped_column(String(200), nullable=False)
    data_type: Mapped[str] = mapped_column(String(120), nullable=False)
    is_primary_key: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_nullable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_unique: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    default_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    foreign_key_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)

    table: Mapped["SchemaTable"] = relationship("SchemaTable", back_populates="columns")


class SourceComponent(Base, TimestampMixin):
    __tablename__ = "source_components"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("project_files.id", ondelete="SET NULL"), nullable=True
    )
    component_type: Mapped[str] = mapped_column(String(40), nullable=False)  # function | method | class | file
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    start_line: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_line: Mapped[int | None] = mapped_column(Integer, nullable=True)
    signature: Mapped[str | None] = mapped_column(Text, nullable=True)

    project: Mapped["Project"] = relationship("Project", back_populates="source_components")


class SqlQuery(Base, TimestampMixin):
    __tablename__ = "sql_queries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_component_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("source_components.id", ondelete="SET NULL"), nullable=True
    )
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    operation_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    line_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    referenced_tables: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    referenced_columns: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    is_dynamic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(24), default="confirmed", nullable=False)


class Dependency(Base, TimestampMixin):
    __tablename__ = "dependencies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_node_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    source_node_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_node_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    target_node_type: Mapped[str] = mapped_column(String(40), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(60), nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(24), default="confirmed", nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)


class MigrationProposal(Base, TimestampMixin):
    __tablename__ = "migration_proposals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    schema_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("schema_versions.id", ondelete="SET NULL"), nullable=True
    )
    change_type: Mapped[str] = mapped_column(String(60), nullable=False)
    target_table: Mapped[str] = mapped_column(String(200), nullable=False)
    target_column: Mapped[str | None] = mapped_column(String(200), nullable=True)
    proposed_spec: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class AnalysisResult(Base, TimestampMixin):
    __tablename__ = "analysis_results"
    __table_args__ = (
        Index("ix_analysis_results_project_risk", "project_id", "overall_risk_level"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proposal_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("migration_proposals.id", ondelete="SET NULL"), nullable=True
    )
    schema_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("schema_versions.id", ondelete="SET NULL"), nullable=True
    )
    overall_risk_level: Mapped[str] = mapped_column(String(20), nullable=False, default="LOW")
    affected_components_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    details_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    project: Mapped["Project"] = relationship("Project", back_populates="analysis_results")
    risk_findings: Mapped[list["RiskFinding"]] = relationship(
        "RiskFinding", back_populates="analysis", cascade="all, delete-orphan"
    )


class RiskFinding(Base, TimestampMixin):
    __tablename__ = "risk_findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    analysis_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("analysis_results.id", ondelete="CASCADE"), nullable=False, index=True
    )
    affected_object: Mapped[str] = mapped_column(String(255), nullable=False)
    proposed_change: Mapped[str] = mapped_column(Text, nullable=False)
    affected_query: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_file: Mapped[str | None] = mapped_column(String(500), nullable=True)
    function_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    line_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False, default="LOW")
    confidence_level: Mapped[str] = mapped_column(String(24), nullable=False, default="confirmed")
    evidence_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    recommended_action: Mapped[str | None] = mapped_column(Text, nullable=True)

    analysis: Mapped["AnalysisResult"] = relationship("AnalysisResult", back_populates="risk_findings")


class AIRecommendation(Base, TimestampMixin):
    __tablename__ = "ai_recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("analysis_results.id", ondelete="CASCADE"), nullable=True
    )
    provider: Mapped[str | None] = mapped_column(String(80), nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    recommendation_type: Mapped[str] = mapped_column(String(60), nullable=False, default="general")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_sources: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    confidence_label: Mapped[str] = mapped_column(String(32), nullable=False, default="ai_suggestion")


class TestRecommendation(Base, TimestampMixin):
    __tablename__ = "test_recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("analysis_results.id", ondelete="CASCADE"), nullable=True
    )
    test_name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    affected_component: Mapped[str | None] = mapped_column(String(255), nullable=True)
    expected_behavior: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="MEDIUM")
    verification_steps: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    source_status: Mapped[str] = mapped_column(String(24), nullable=False, default="generated")


class TestExecutionResult(Base, TimestampMixin):
    __tablename__ = "test_execution_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    test_recommendation_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("test_recommendations.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)  # passed | failed | error | skipped
    duration_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    expected_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    actual_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    environment_info: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)


class AnalysisReport(Base, TimestampMixin):
    __tablename__ = "analysis_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("analysis_results.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    report_format: Mapped[str] = mapped_column(String(16), nullable=False, default="json")
    report_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)


class DocumentEmbedding(Base, TimestampMixin):
    __tablename__ = "document_embeddings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_file: Mapped[str | None] = mapped_column(String(500), nullable=True)
    chunk_type: Mapped[str] = mapped_column(String(40), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    start_line: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_line: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    # Stored as JSON array in Phase 1; upgraded to pgvector Vector(dim) when pgvector is enabled in Phase 5.
    embedding_json: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
