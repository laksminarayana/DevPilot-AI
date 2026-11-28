"""Use an accurate status until vector indexing is implemented.

Revision ID: 0003_repo_status
Revises: 0002_create_repositories
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_repo_status"
down_revision = "0002_create_repositories"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(sa.text("UPDATE repositories SET indexing_status = 'analyzed' WHERE indexing_status = 'indexed'"))


def downgrade() -> None:
    op.execute(sa.text("UPDATE repositories SET indexing_status = 'indexed' WHERE indexing_status = 'analyzed'"))
