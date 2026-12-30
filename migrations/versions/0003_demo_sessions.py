"""Keep existing orders unassigned and private."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.add_column("orders", sa.Column("demo_id", sa.Uuid(), nullable=True))
    op.create_index("ix_orders_demo_page", "orders", ["demo_id", "created_at", "id"])


def downgrade() -> None:
    op.drop_index("ix_orders_demo_page", table_name="orders")
    op.drop_column("orders", "demo_id")
