"""Alembic environment. The database URL comes from RVC_DATABASE_URL (never from alembic.ini)."""

from alembic import context
from sqlalchemy import engine_from_config, pool

from rvc_api import models  # noqa: F401  (registers tables)
from rvc_api.config import get_settings
from rvc_api.db import Base

config = context.config
config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
target_metadata = Base.metadata
MANUAL = {"ix_commits_fts", "ix_entity_versions_fts", "ix_embeddings_hnsw", "embedding"}


def include_object(obj, name, type_, reflected, compare_to):
    return not (reflected and name in MANUAL)


def run_offline() -> None:
    context.configure(url=config.get_main_option("sqlalchemy.url"), target_metadata=target_metadata,
                      literal_binds=True, compare_type=True, include_object=include_object)
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    eng = engine_from_config(config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.",
                             poolclass=pool.NullPool)
    with eng.connect() as conn:
        context.configure(connection=conn, target_metadata=target_metadata, compare_type=True,
                          include_object=include_object)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_offline()
else:
    run_online()
