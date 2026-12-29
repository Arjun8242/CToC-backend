"""Record keyed creates and their original order snapshots."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.create_table(
        "create_requests",
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("key", sa.String(128), nullable=False),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("payload", JSONB(), nullable=False),
        sa.Column("response", JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("store_id", "key", name="pk_create_requests_store_key"),
    )


def downgrade() -> None:
    op.drop_table("create_requests")
