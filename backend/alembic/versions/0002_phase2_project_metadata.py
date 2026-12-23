"""Add programming_language and application_type to projects

Revision ID: 0002_phase2_project_metadata
Revises: 0001_initial_schema
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_phase2_project_metadata"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "projects",
        sa.Column(
            "programming_language",
            sa.String(length=40),
            nullable=False,
            server_default="python",
        ),
    )
    op.add_column(
        "projects",
        sa.Column(
            "application_type",
            sa.String(length=60),
            nullable=False,
            server_default="backend_api",
        ),
    )


def downgrade() -> None:
    op.drop_column("projects", "application_type")
    op.drop_column("projects", "programming_language")
