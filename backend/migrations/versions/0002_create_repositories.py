"""Create repository records and indexing metadata.

Revision ID: 0002_create_repositories
Revises: 0001_create_users
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_create_repositories"
down_revision = "0001_create_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("github_access_token_encrypted", sa.String(length=2048), nullable=True))
    op.create_table(
        "repositories",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("full_name", sa.String(length=300), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("default_branch", sa.String(length=255), nullable=False),
        sa.Column("language", sa.String(length=80), nullable=True),
        sa.Column("languages", sa.JSON(), nullable=False),
        sa.Column("frameworks", sa.JSON(), nullable=False),
        sa.Column("indexing_status", sa.String(length=30), nullable=False),
        sa.Column("file_count", sa.Integer(), nullable=False),
        sa.Column("storage_path", sa.String(length=1024), nullable=False),
        sa.Column("github_html_url", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner_id", "full_name", name="uq_repositories_owner_full_name"),
    )
    op.create_index("ix_repositories_owner_id", "repositories", ["owner_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_repositories_owner_id", table_name="repositories")
    op.drop_table("repositories")
    op.drop_column("users", "github_access_token_encrypted")
