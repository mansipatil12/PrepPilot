"""record where a topic's weightage came from

Revision ID: a1c4e7b90d12
Revises: f30d545522c0
Create Date: 2026-10-18 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a1c4e7b90d12"
down_revision: str | Sequence[str] | None = "f30d545522c0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # NULL means the student entered it (or it is unknown); otherwise how it was estimated.
    op.add_column("topics", sa.Column("weightage_source", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("topics", "weightage_source")
