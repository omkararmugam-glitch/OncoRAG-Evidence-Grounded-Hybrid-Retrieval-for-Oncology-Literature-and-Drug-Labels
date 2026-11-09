"""
Alembic environment.

THE URL COMES FROM THE SERVICE'S OWN SETTINGS, not from alembic.ini. That is
the whole point of this file: a migration run by hand must target the same
database the API is configured for, and `Settings` is the single place that
decides what that is. It also means a credential never appears in a
checked-in file.

SQLite gets `render_as_batch=True`. SQLite cannot ALTER a column, so Alembic
has to rebuild the table; without batch mode a future migration that looks
fine on Postgres fails only in local development, which is the worst place to
discover it.
"""

from __future__ import annotations

import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from service.core.config import Settings  # noqa: E402
from service.db.models import Base  # noqa: E402

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = Settings(_env_file=".env")
config.set_main_option("sqlalchemy.url", settings.database_url)

target_metadata = Base.metadata


# Indexes this project creates by hand in a migration because Alembic's
# autogenerate cannot model them. Without this, every autogenerate run reports
# them as "removed" and proposes a DROP - which would both undo them and make
# the CI model-drift check fail permanently.
HAND_MANAGED_INDEXES = frozenset({
    # Expression index: GIN over to_tsvector('english', title). Autogenerate
    # compares columns, not expressions, so it cannot see this one.
    "ix_document_title_gin",
})


def include_object(obj, name, type_, reflected, compare_to):  # noqa: ANN001, ANN201
    """Exclude hand-managed objects from autogenerate."""
    if type_ == "index" and name in HAND_MANAGED_INDEXES:
        return False
    return True


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=settings.is_sqlite,
            include_object=include_object,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
