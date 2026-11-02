"""payment fields for orders

Revision ID: a7b8c9d0e1f2
Revises: 27d2f4896597
Create Date: 2026-11-02 14:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'a7b8c9d0e1f2'
down_revision: Union[str, Sequence[str], None] = '27d2f4896597'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        'orders', 'payment',
        new_column_name='provider_payment_id',
        existing_type=sa.String(length=50),
        type_=sa.String(length=128),
        existing_nullable=True,
    )
    op.add_column('orders', sa.Column('payment_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column('orders', sa.Column('payment_status', sa.String(length=32), server_default='none', nullable=False))
    op.add_column('orders', sa.Column('payment_provider', sa.String(length=32), server_default='sandbox', nullable=False))
    op.add_column('orders', sa.Column('payment_error', sa.String(length=500), nullable=True))
    op.add_column('orders', sa.Column('currency', sa.String(length=3), server_default='RUB', nullable=False))
    op.add_column('orders', sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('orders', sa.Column('refund_id', sa.String(length=128), nullable=True))
    op.add_column('orders', sa.Column('refunded_at', sa.DateTime(timezone=True), nullable=True))

    op.create_unique_constraint('uq_orders_payment_id', 'orders', ['payment_id'])
    op.create_index('ix_orders_provider_payment_id', 'orders', ['provider_payment_id'])
    op.create_check_constraint(
        'ck_orders_payment_status', 'orders',
        "payment_status IN ('none', 'pending', 'succeeded', 'failed', 'refunded')",
    )


def downgrade() -> None:
    op.drop_constraint('ck_orders_payment_status', 'orders', type_='check')
    op.drop_index('ix_orders_provider_payment_id', table_name='orders')
    op.drop_constraint('uq_orders_payment_id', 'orders', type_='unique')
    op.drop_column('orders', 'refunded_at')
    op.drop_column('orders', 'refund_id')
    op.drop_column('orders', 'paid_at')
    op.drop_column('orders', 'currency')
    op.drop_column('orders', 'payment_error')
    op.drop_column('orders', 'payment_provider')
    op.drop_column('orders', 'payment_status')
    op.drop_column('orders', 'payment_id')
    op.alter_column(
        'orders', 'provider_payment_id',
        new_column_name='payment',
        existing_type=sa.String(length=128),
        type_=sa.String(length=50),
        existing_nullable=True,
    )
