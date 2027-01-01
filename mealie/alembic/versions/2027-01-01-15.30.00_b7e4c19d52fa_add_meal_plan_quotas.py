"""add meal plan quotas

Revision ID: b7e4c19d52fa
Revises: e6f7a8b9c0d1
Create Date: 2027-01-01 15:30:00.000000

"""

import sqlalchemy as sa
from alembic import op

import mealie.db.migration_types

# revision identifiers, used by Alembic.
revision = "b7e4c19d52fa"
down_revision: str | None = "e6f7a8b9c0d1"
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None


def upgrade() -> None:
    op.create_table(
        "meal_plan_quotas",
        sa.Column("id", mealie.db.migration_types.GUID(), nullable=False),
        sa.Column("group_id", mealie.db.migration_types.GUID(), nullable=False),
        sa.Column("household_id", mealie.db.migration_types.GUID(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("entry_type", sa.String(), nullable=False),
        sa.Column("query_filter_string", sa.String(), nullable=False),
        sa.Column("min_count", sa.Integer(), nullable=True),
        sa.Column("max_count", sa.Integer(), nullable=True),
        sa.Column("created_at", mealie.db.migration_types.NaiveDateTime(), nullable=True),
        sa.Column("update_at", mealie.db.migration_types.NaiveDateTime(), nullable=True),
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"]),
        sa.ForeignKeyConstraint(["household_id"], ["households.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("meal_plan_quotas") as batch_op:
        batch_op.create_index(batch_op.f("ix_meal_plan_quotas_created_at"), ["created_at"], unique=False)
        batch_op.create_index(batch_op.f("ix_meal_plan_quotas_group_id"), ["group_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_meal_plan_quotas_household_id"), ["household_id"], unique=False)


def downgrade() -> None:
    op.drop_table("meal_plan_quotas")
