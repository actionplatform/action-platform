from importlib import import_module

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.db.models import Base

MODELS = (
    "governance.models",
    "context.models",
    "agents.models",
    "hub.models",
    "live.models",
    "services.models",
    "services.models.secrets",
)

for module in MODELS:
    import_module(f"app.modules.{module}")

config = context.config
target_metadata = Base.metadata


def run_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    engine = config.attributes.get("engine") or engine_from_config(
        config.get_section(config.config_ini_section) or {},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with engine.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata, render_as_batch=True
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_offline()
else:
    run_online()
