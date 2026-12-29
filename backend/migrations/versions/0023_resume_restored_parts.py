"""Phase 29: what the truth check put back in a tailored resume (resume_versions.restored)

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-29 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("resume_versions", sa.Column("restored", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("resume_versions", "restored")
