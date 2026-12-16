import logging
import threading

logging.getLogger("alembic").setLevel(logging.WARNING)

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from pathlib import Path
from typing import Self

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import (
    Engine,
    create_engine,
    event,
    func,
    inspect,
    literal,
    make_url,
    select,
)
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool, StaticPool

from action_platform.core.exception import ConfigError
from action_platform.runtime.options import DatabaseConfig

MIGRATIONS = Path(__file__).parent / "migrations"
FIRST_REVISION = "0001"
LOCK_KEY = 7_788_001
WEB_MANAGED_TABLE = "user"
POOLER_PORT = 6432
POOLER_HOSTS = ("pgbouncer", "pooler")
MODULE_SCHEMAS = (
    "governance",
    "context",
    "hub",
    "services",
    "agents",
    "events",
    "live",
)
log = logging.getLogger("action_platform.db")

Sessions = Callable[[], AbstractContextManager[Session]]


def after_commit(session: Session, action: Callable[[], None]) -> None:
    """Run `action` once `session` commits; nothing when it rolls back."""
    event.listen(session, "after_commit", lambda _: action(), once=True)


def within(session: Session) -> Sessions:
    """Every step on the one session a request already holds."""
    return lambda: nullcontext(session)


def normalize_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]

    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]

    if url.startswith("mysql://"):
        return "mysql+pymysql://" + url[len("mysql://") :]

    return url


def behind_pgbouncer(url: str, options: DatabaseConfig) -> bool:
    """Whether a PostgreSQL URL goes through a transaction pooler, where psycopg must not prepare statements: the setting when given, else port 6432 or a host naming pgbouncer or a pooler."""
    parsed = make_url(url)

    if parsed.get_backend_name() != "postgresql":
        return False

    if options.pgbouncer is not None:
        return options.pgbouncer

    host = (parsed.host or "").lower()

    return parsed.port == POOLER_PORT or any(word in host for word in POOLER_HOSTS)


def unschemed(engine: Engine) -> Engine:
    translate: dict[str | None, str | None] = {
        schema: None for schema in MODULE_SCHEMAS
    }

    return engine.execution_options(schema_translate_map=translate)


class Database:
    def __init__(self, url: str, options: DatabaseConfig | None = None) -> None:
        if not url:
            raise ConfigError("AP_DATABASE_URL is empty")

        self.url = normalize_url(url)
        self.options = options or DatabaseConfig()
        self.engine = self._engine(self.url, self.options)
        self._locks: Engine | None = None
        self._locks_guard = threading.Lock()
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)
        self._head: str | None = None
        self._head_read = False

    @classmethod
    def of(cls, options: DatabaseConfig) -> Self:
        return cls(options.url, options)

    @staticmethod
    def _engine(url: str, options: DatabaseConfig) -> Engine:
        """PostgreSQL keeps each module's tables in its own schema; SQLite and MySQL keep them in the one database, the schema translated away."""
        if url.startswith("sqlite"):
            memory = url in ("sqlite://", "sqlite:///:memory:")
            engine = create_engine(
                url,
                connect_args={"check_same_thread": False},
                poolclass=StaticPool if memory else None,
            )

            @event.listens_for(engine, "connect")
            def _foreign_keys(connection, _):
                connection.execute("PRAGMA foreign_keys=ON")

            return unschemed(engine)

        engine = create_engine(
            url,
            pool_size=options.pool_size,
            max_overflow=options.max_overflow,
            pool_recycle=options.pool_recycle,
            pool_pre_ping=True,
            connect_args=(
                {"prepare_threshold": None} if behind_pgbouncer(url, options) else {}
            ),
        )

        return engine if engine.dialect.name == "postgresql" else unschemed(engine)

    @property
    def lock_engine(self) -> Engine:
        """Unpooled connections for locks held across a job, so a held lock never takes a pool slot the work needs; SQLite shares the one engine."""
        if self.dialect == "sqlite":
            return self.engine

        with self._locks_guard:
            if self._locks is None:
                self._locks = create_engine(
                    self.url,
                    poolclass=NullPool,
                    connect_args=(
                        {"prepare_threshold": None}
                        if behind_pgbouncer(self.url, self.options)
                        else {}
                    ),
                )

        return self._locks

    @property
    def dialect(self) -> str:
        return self.engine.dialect.name

    def config(self) -> Config:
        config = Config()
        config.set_main_option("script_location", str(MIGRATIONS))
        config.set_main_option("sqlalchemy.url", self.url)
        config.attributes["engine"] = self.engine

        return config

    def current_revision(self) -> str | None:
        with self.engine.connect() as connection:
            return MigrationContext.configure(connection).get_current_revision()

    def head_revision(self) -> str | None:
        """The newest migration; the scripts ship with the code, so it is read once per process."""
        if not self._head_read:
            self._head = ScriptDirectory.from_config(self.config()).get_current_head()
            self._head_read = True

        return self._head

    def adopted_from_web(self) -> bool:
        return self.current_revision() is None and inspect(self.engine).has_table(
            WEB_MANAGED_TABLE
        )

    def reachable(self) -> bool:
        with self.engine.connect() as connection:
            connection.execute(select(literal(1)))

        return True

    def behind(self) -> bool:
        """Whether migrations are pending — what a process checks when it is not the one migrating."""
        return self.current_revision() != self.head_revision()

    def migrate(self) -> str | None:
        """Bring the schema to head. On PostgreSQL an advisory lock serializes replicas that start together; the others find nothing left to do."""
        config = self.config()

        with self._migration_lock():
            if self.adopted_from_web():
                command.stamp(config, FIRST_REVISION)

            if self.behind():
                command.upgrade(config, "head")

        revision = self.current_revision()
        log.info("database %s at revision %s", self.dialect, revision)

        return revision

    @contextmanager
    def _migration_lock(self) -> Iterator[None]:
        if self.dialect != "postgresql":
            yield

            return

        with self.engine.connect().execution_options(
            isolation_level="AUTOCOMMIT"
        ) as connection:
            connection.execute(select(func.pg_advisory_lock(LOCK_KEY)))

            try:
                yield
            finally:
                connection.execute(select(func.pg_advisory_unlock(LOCK_KEY)))

    @contextmanager
    def session(self) -> Iterator[Session]:
        with self.sessions() as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    def dispose(self) -> None:
        self.engine.dispose()

        if self._locks is not None:
            self._locks.dispose()
