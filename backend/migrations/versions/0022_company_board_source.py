"""Phase 27: job source "company_board" (companies' own public job boards)

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-29 15:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_BEFORE = "'jsearch', 'manual', 'legacy_sheet', 'linkedin_post'"


def _job_source(values: str) -> None:
    for table in ("jobs", "job_search_runs"):
        op.drop_constraint(op.f(f"ck_{table}_job_source"), table, type_="check")
        op.create_check_constraint(op.f(f"ck_{table}_job_source"), table, f"source IN ({values})")


def upgrade() -> None:
    _job_source(_BEFORE + ", 'company_board'")


def downgrade() -> None:
    # Keep the jobs (applications may point to them); the old code expires unseen JSearch jobs.
    op.execute("UPDATE jobs SET source = 'jsearch' WHERE source = 'company_board'")
    _job_source(_BEFORE)
