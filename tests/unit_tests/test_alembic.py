import pathlib
from datetime import date

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from pydantic import BaseModel

from tests.utils.alembic_reader import ALEMBIC_MIGRATIONS, import_file


class AlembicMigration(BaseModel):
    path: pathlib.Path
    revision: str
    down_revisions: tuple[str, ...]


def test_alembic_revisions_are_in_order() -> None:
    """
    Upstream keeps a strictly linear history. This fork adds its own branch and joins it with merge
    revisions, so check that every parent comes first and that exactly one head is left.
    """
    migrations: list[AlembicMigration] = []

    for path in sorted(ALEMBIC_MIGRATIONS.glob("*.py")):
        mod = import_file("alembic_version", path)
        parents = getattr(mod, "down_revision", None) or ()

        migrations.append(
            AlembicMigration(
                path=path,
                revision=mod.revision,
                down_revisions=(parents,) if isinstance(parents, str) else parents,
            )
        )

    seen: set[str] = set()
    heads: set[str] = set()
    for migration in migrations:
        assert migration.revision not in seen, f"duplicate revision {migration.revision} in {migration.path}"
        assert migration.down_revisions or not seen, f"second root revision in {migration.path}"

        for parent in migration.down_revisions:
            assert parent in seen, f"{parent} must come before {migration.path}"

        heads.difference_update(migration.down_revisions)
        heads.add(migration.revision)
        seen.add(migration.revision)

    assert heads == {migrations[-1].revision}


def test_mealplan_history_backfill() -> None:
    revision = next(ALEMBIC_MIGRATIONS.glob("*_1ec494ebe151_*.py"))
    migration = import_file("alembic_version", revision)
    column = "mealplan_auto_timeline_events"
    metadata = sa.MetaData()
    preferences = sa.Table("household_preferences", metadata, sa.Column("household_id", sa.Integer, primary_key=True))
    users = sa.Table(
        "users",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("household_id", sa.Integer),
        sa.Column("group_id", sa.Integer),
    )
    meal_plans = sa.Table(
        "group_meal_plans",
        metadata,
        sa.Column("user_id", sa.Integer),
        sa.Column("group_id", sa.Integer),
        sa.Column("date", sa.Date),
    )
    engine = sa.create_engine("sqlite://", poolclass=sa.pool.NullPool)
    with engine.begin() as connection:
        metadata.create_all(connection)
        connection.execute(preferences.insert(), [{"household_id": 1}, {"household_id": 2}])
        connection.execute(
            users.insert(), [{"id": 1, "household_id": 1, "group_id": 1}, {"id": 2, "household_id": 2, "group_id": 1}]
        )
        connection.execute(meal_plans.insert().values(user_id=1, group_id=1, date=date(2020, 1, 1)))

        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()

        connection.execute(preferences.insert().values(household_id=3))
        upgraded = sa.Table("household_preferences", sa.MetaData(), autoload_with=connection)
        assert connection.execute(
            sa.select(upgraded.c.household_id, upgraded.c[column]).order_by(upgraded.c.household_id)
        ).all() == [(1, True), (2, False), (3, False)]
