"""customer stage

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-01 13:17:50.396592
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


STAGE = postgresql.ENUM("new", "booked", "existing", name="customer_stage")


def upgrade() -> None:
    STAGE.create(op.get_bind(), checkfirst=True)
    op.add_column("customers", sa.Column(
        "stage", postgresql.ENUM(name="customer_stage", create_type=False), server_default="new", nullable=False))
    op.create_index(op.f("ix_customers_stage"), "customers", ["stage"], unique=False)
    # customers who already have a car are existing customers (ลูกค้าเก่า); everyone else stays new
    op.execute("UPDATE customers SET stage = 'existing' WHERE id IN (SELECT customer_id FROM vehicles)")


def downgrade() -> None:
    op.drop_index(op.f("ix_customers_stage"), table_name="customers")
    op.drop_column("customers", "stage")
    STAGE.drop(op.get_bind(), checkfirst=True)
