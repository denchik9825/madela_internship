"""add user_id to payments

Revision ID: f7a8b9c0d2e3
Revises: e6f7a8b9c0d1
Create Date: 2026-11-03 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'f7a8b9c0d2e3'
down_revision: Union[str, Sequence[str], None] = 'e6f7a8b9c0d1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'payments',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_column('payments', 'user_id')
