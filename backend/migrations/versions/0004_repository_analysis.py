"""Persist Tree-sitter repository analysis.

Revision ID: 0004_repo_analysis
Revises: 0003_repo_status
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_repo_analysis"
down_revision = "0003_repo_status"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("repositories", sa.Column("analysis_summary", sa.Text(), nullable=True))
    op.add_column("repositories", sa.Column("symbols", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("repositories", sa.Column("dependencies", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("repositories", sa.Column("parse_errors", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("repositories", sa.Column("parsed_file_count", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("repositories", "parse_errors")
    op.drop_column("repositories", "parsed_file_count")
    op.drop_column("repositories", "dependencies")
    op.drop_column("repositories", "symbols")
    op.drop_column("repositories", "analysis_summary")
