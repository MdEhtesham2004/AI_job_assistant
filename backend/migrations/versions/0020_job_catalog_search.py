"""Phase 25: full-text search over the shared job catalog (jobs.search_tsv + GIN index)

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-25 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Same expression as app.models.jobs.SEARCH_TSV (kept literal: migrations must not drift).
SEARCH_TSV = (
    "setweight(to_tsvector('english'::regconfig, coalesce(title, '')), 'A') || "
    "setweight(to_tsvector('english'::regconfig, coalesce(description, '')), 'B')"
)


def upgrade() -> None:
    op.add_column(
        "jobs",
        sa.Column(
            "search_tsv",
            postgresql.TSVECTOR(),
            sa.Computed(SEARCH_TSV, persisted=True),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_jobs_search_tsv", "jobs", ["search_tsv"], unique=False, postgresql_using="gin"
    )


def downgrade() -> None:
    op.drop_index("ix_jobs_search_tsv", table_name="jobs", postgresql_using="gin")
    op.drop_column("jobs", "search_tsv")
