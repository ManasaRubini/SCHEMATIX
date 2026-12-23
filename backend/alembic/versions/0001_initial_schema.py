"""Initial SchemaGuard AI schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _try_enable_pgvector() -> bool:
    """Enable pgvector extension on PostgreSQL when available on the host server."""
    if op.get_context().as_sql:
        return False
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return False
    available = bind.execute(
        sa.text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
    ).scalar()
    if available:
        bind.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector"))
        return True
    return False


def upgrade() -> None:
    _try_enable_pgvector()

    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "revoked_tokens",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("jti", name="uq_revoked_tokens_jti"),
    )
    op.create_index("ix_revoked_tokens_jti", "revoked_tokens", ["jti"], unique=True)
    op.create_index("ix_revoked_tokens_user_id", "revoked_tokens", ["user_id"])

    op.create_table(
        "projects",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=140), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("database_type", sa.String(length=40), nullable=False, server_default="postgresql"),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="created"),
        sa.Column("last_analyzed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_projects_owner_id", "projects", ["owner_id"])
    op.create_index("ix_projects_owner_created", "projects", ["owner_id", "created_at"])

    op.create_table(
        "project_files",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_category", sa.String(length=32), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("relative_path", sa.String(length=500), nullable=False),
        sa.Column("storage_path", sa.String(length=1000), nullable=False),
        sa.Column("file_extension", sa.String(length=16), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sha256_hash", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_project_files_project_id", "project_files", ["project_id"])

    op.create_table(
        "schema_versions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_file_id", sa.String(length=36), sa.ForeignKey("project_files.id", ondelete="SET NULL"), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("dialect", sa.String(length=40), nullable=False, server_default="postgresql"),
        sa.Column("raw_sql", sa.Text(), nullable=True),
        sa.Column("parse_warnings", sa.JSON(), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("project_id", "version_number", name="uq_project_schema_version"),
    )
    op.create_index("ix_schema_versions_project_id", "schema_versions", ["project_id"])

    op.create_table(
        "schema_tables",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("schema_version_id", sa.String(length=36), sa.ForeignKey("schema_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("schema_name", sa.String(length=120), nullable=False, server_default="public"),
        sa.Column("table_name", sa.String(length=200), nullable=False),
        sa.Column("constraints_json", sa.JSON(), nullable=True),
        sa.Column("indexes_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("schema_version_id", "table_name", name="uq_schema_version_table"),
    )
    op.create_index("ix_schema_tables_schema_version_id", "schema_tables", ["schema_version_id"])

    op.create_table(
        "schema_columns",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("table_id", sa.String(length=36), sa.ForeignKey("schema_tables.id", ondelete="CASCADE"), nullable=False),
        sa.Column("column_name", sa.String(length=200), nullable=False),
        sa.Column("data_type", sa.String(length=120), nullable=False),
        sa.Column("is_primary_key", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_nullable", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_unique", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("default_value", sa.String(length=255), nullable=True),
        sa.Column("foreign_key_ref", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("table_id", "column_name", name="uq_table_column"),
    )
    op.create_index("ix_schema_columns_table_id", "schema_columns", ["table_id"])

    op.create_table(
        "source_components",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_id", sa.String(length=36), sa.ForeignKey("project_files.id", ondelete="SET NULL"), nullable=True),
        sa.Column("component_type", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("start_line", sa.Integer(), nullable=True),
        sa.Column("end_line", sa.Integer(), nullable=True),
        sa.Column("signature", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_source_components_project_id", "source_components", ["project_id"])

    op.create_table(
        "sql_queries",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_component_id", sa.String(length=36), sa.ForeignKey("source_components.id", ondelete="SET NULL"), nullable=True),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("operation_type", sa.String(length=32), nullable=True),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=True),
        sa.Column("referenced_tables", sa.JSON(), nullable=True),
        sa.Column("referenced_columns", sa.JSON(), nullable=True),
        sa.Column("is_dynamic", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("confidence_level", sa.String(length=24), nullable=False, server_default="confirmed"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_sql_queries_project_id", "sql_queries", ["project_id"])

    op.create_table(
        "dependencies",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_node_id", sa.String(length=255), nullable=False),
        sa.Column("source_node_type", sa.String(length=40), nullable=False),
        sa.Column("target_node_id", sa.String(length=255), nullable=False),
        sa.Column("target_node_type", sa.String(length=40), nullable=False),
        sa.Column("relationship_type", sa.String(length=60), nullable=False),
        sa.Column("confidence_level", sa.String(length=24), nullable=False, server_default="confirmed"),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_dependencies_project_id", "dependencies", ["project_id"])
    op.create_index("ix_dependencies_source_node_id", "dependencies", ["source_node_id"])
    op.create_index("ix_dependencies_target_node_id", "dependencies", ["target_node_id"])

    op.create_table(
        "migration_proposals",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("schema_version_id", sa.String(length=36), sa.ForeignKey("schema_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("change_type", sa.String(length=60), nullable=False),
        sa.Column("target_table", sa.String(length=200), nullable=False),
        sa.Column("target_column", sa.String(length=200), nullable=True),
        sa.Column("proposed_spec", sa.JSON(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_migration_proposals_project_id", "migration_proposals", ["project_id"])

    op.create_table(
        "analysis_results",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("proposal_id", sa.String(length=36), sa.ForeignKey("migration_proposals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("schema_version_id", sa.String(length=36), sa.ForeignKey("schema_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("overall_risk_level", sa.String(length=20), nullable=False, server_default="LOW"),
        sa.Column("affected_components_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="completed"),
        sa.Column("details_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_analysis_results_project_id", "analysis_results", ["project_id"])
    op.create_index("ix_analysis_results_project_risk", "analysis_results", ["project_id", "overall_risk_level"])

    op.create_table(
        "risk_findings",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("analysis_id", sa.String(length=36), sa.ForeignKey("analysis_results.id", ondelete="CASCADE"), nullable=False),
        sa.Column("affected_object", sa.String(length=255), nullable=False),
        sa.Column("proposed_change", sa.Text(), nullable=False),
        sa.Column("affected_query", sa.Text(), nullable=True),
        sa.Column("source_file", sa.String(length=500), nullable=True),
        sa.Column("function_name", sa.String(length=255), nullable=True),
        sa.Column("line_number", sa.Integer(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("risk_level", sa.String(length=20), nullable=False, server_default="LOW"),
        sa.Column("confidence_level", sa.String(length=24), nullable=False, server_default="confirmed"),
        sa.Column("evidence_json", sa.JSON(), nullable=True),
        sa.Column("recommended_action", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_risk_findings_analysis_id", "risk_findings", ["analysis_id"])

    op.create_table(
        "ai_recommendations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("analysis_id", sa.String(length=36), sa.ForeignKey("analysis_results.id", ondelete="CASCADE"), nullable=True),
        sa.Column("provider", sa.String(length=80), nullable=True),
        sa.Column("model_name", sa.String(length=120), nullable=True),
        sa.Column("recommendation_type", sa.String(length=60), nullable=False, server_default="general"),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("supporting_sources", sa.JSON(), nullable=True),
        sa.Column("confidence_label", sa.String(length=32), nullable=False, server_default="ai_suggestion"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_ai_recommendations_project_id", "ai_recommendations", ["project_id"])

    op.create_table(
        "test_recommendations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("analysis_id", sa.String(length=36), sa.ForeignKey("analysis_results.id", ondelete="CASCADE"), nullable=True),
        sa.Column("test_name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("affected_component", sa.String(length=255), nullable=True),
        sa.Column("expected_behavior", sa.Text(), nullable=True),
        sa.Column("priority", sa.String(length=20), nullable=False, server_default="MEDIUM"),
        sa.Column("verification_steps", sa.JSON(), nullable=True),
        sa.Column("source_status", sa.String(length=24), nullable=False, server_default="generated"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_test_recommendations_project_id", "test_recommendations", ["project_id"])

    op.create_table(
        "test_execution_results",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("test_recommendation_id", sa.String(length=36), sa.ForeignKey("test_recommendations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("expected_output", sa.Text(), nullable=True),
        sa.Column("actual_output", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("environment_info", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_test_execution_results_project_id", "test_execution_results", ["project_id"])

    op.create_table(
        "analysis_reports",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("analysis_id", sa.String(length=36), sa.ForeignKey("analysis_results.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("report_format", sa.String(length=16), nullable=False, server_default="json"),
        sa.Column("report_payload", sa.JSON(), nullable=True),
        sa.Column("pdf_path", sa.String(length=1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_analysis_reports_project_id", "analysis_reports", ["project_id"])

    op.create_table(
        "document_embeddings",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_file", sa.String(length=500), nullable=True),
        sa.Column("chunk_type", sa.String(length=40), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("start_line", sa.Integer(), nullable=True),
        sa.Column("end_line", sa.Integer(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("embedding_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_document_embeddings_project_id", "document_embeddings", ["project_id"])


def downgrade() -> None:
    op.drop_table("document_embeddings")
    op.drop_table("analysis_reports")
    op.drop_table("test_execution_results")
    op.drop_table("test_recommendations")
    op.drop_table("ai_recommendations")
    op.drop_table("risk_findings")
    op.drop_table("analysis_results")
    op.drop_table("migration_proposals")
    op.drop_table("dependencies")
    op.drop_table("sql_queries")
    op.drop_table("source_components")
    op.drop_table("schema_columns")
    op.drop_table("schema_tables")
    op.drop_table("schema_versions")
    op.drop_table("project_files")
    op.drop_table("projects")
    op.drop_table("revoked_tokens")
    op.drop_table("users")
