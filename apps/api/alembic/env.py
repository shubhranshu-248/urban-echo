"""Alembic environment: the database URL comes from app settings (UE_DATABASE_URL)."""

from logging.config import fileConfig

from sqlalchemy import create_engine, pool

from alembic import context
from urban_echo.core.config import get_settings
from urban_echo.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def include_object(obj, name, type_, reflected, compare_to):  # type: ignore[no-untyped-def]
    """Only compare objects this app owns.

    PostGIS images ship extra tables (spatial_ref_sys, tiger geocoder, topology) that are
    not in our models; autogenerate must never propose dropping them.
    """
    if type_ == "table" and reflected and compare_to is None:
        return False
    if type_ == "index" and reflected and compare_to is None:
        table = getattr(obj, "table", None)
        return table is not None and table.name in target_metadata.tables
    return True


def run_migrations_offline() -> None:
    context.configure(
        url=get_settings().sqlalchemy_url,
        target_metadata=target_metadata,
        literal_binds=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(get_settings().sqlalchemy_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata, include_object=include_object
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
