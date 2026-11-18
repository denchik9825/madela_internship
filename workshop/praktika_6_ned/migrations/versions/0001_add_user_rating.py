from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("rating", sa.String(length=20), nullable=True))
    op.execute(
        """
        UPDATE users u
        SET rating = CASE
            WHEN (SELECT COUNT(*) FROM orders o WHERE o.user_id = u.id) >= 3 THEN 'gold'
            WHEN (SELECT COUNT(*) FROM orders o WHERE o.user_id = u.id) >= 1 THEN 'silver'
            ELSE 'new'
        END
        """
    )
    op.alter_column(
        "users",
        "rating",
        existing_type=sa.String(length=20),
        nullable=False,
        server_default="new",
    )


def downgrade() -> None:
    op.drop_column("users", "rating")
