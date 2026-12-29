"""Phase 26: years of experience a job asks for (jobs, user_jobs), read from the text

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-29 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.domain.jobs import asked_years

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BATCH = 500


def upgrade() -> None:
    op.add_column("jobs", sa.Column("years_min", sa.SmallInteger(), nullable=True))
    op.add_column("jobs", sa.Column("years_max", sa.SmallInteger(), nullable=True))
    op.add_column("user_jobs", sa.Column("years_min", sa.SmallInteger(), nullable=True))

    # Fill in the jobs that already exist (the rule is Python, so not a plain UPDATE).
    bind = op.get_bind()
    ids = bind.scalars(sa.text("SELECT id FROM jobs")).all()
    for start in range(0, len(ids), BATCH):
        rows = bind.execute(
            sa.text("SELECT id, title, description FROM jobs WHERE id = ANY(:ids)"),
            {"ids": ids[start : start + BATCH]},
        ).all()
        found = [(row.id, *asked_years(row.title, row.description)) for row in rows]
        values = [{"id": i, "low": low, "high": high} for i, low, high in found if low is not None]
        if values:
            bind.execute(
                sa.text("UPDATE jobs SET years_min = :low, years_max = :high WHERE id = :id"),
                values,
            )
    pasted = bind.execute(
        sa.text(
            "SELECT uj.id, j.title, uj.description_override FROM user_jobs uj "
            "JOIN jobs j ON j.id = uj.job_id WHERE uj.description_override IS NOT NULL"
        )
    ).all()
    for row in pasted:
        bind.execute(
            sa.text("UPDATE user_jobs SET years_min = :low WHERE id = :id"),
            {"id": row.id, "low": asked_years(row.title, row.description_override)[0]},
        )


def downgrade() -> None:
    op.drop_column("user_jobs", "years_min")
    op.drop_column("jobs", "years_max")
    op.drop_column("jobs", "years_min")
