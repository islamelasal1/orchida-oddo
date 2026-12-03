"""Database engine / session helpers (SQLite for dev & demo, Postgres-ready)."""
from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def make_engine(database_url: str):
    kwargs: dict = {"pool_pre_ping": True, "future": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    engine = create_engine(database_url, **kwargs)
    if database_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - driver hook
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA busy_timeout=5000")
            cur.close()

    return engine


def make_sessionmaker(engine) -> sessionmaker:
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


def ensure_columns(engine) -> None:
    """Best-effort additive migration for SQLite (demo/dev).

    create_all() adds new tables but not new columns on existing ones; this
    adds any missing nullable/defaulted columns so upgrades keep demo data.
    Production Postgres deployments should use proper migrations (Alembic).
    """
    if not str(engine.url).startswith("sqlite"):
        return
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    tables = set(insp.get_table_names())
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if table.name not in tables:
                continue
            existing = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in existing:
                    continue
                coltype = col.type.compile(engine.dialect)
                ddl = f'ALTER TABLE {table.name} ADD COLUMN {col.name} {coltype}'
                if col.default is not None and getattr(col.default, "is_scalar", False):
                    default = col.default.arg
                    if isinstance(default, str):
                        ddl += f" DEFAULT '{default}'"
                    elif isinstance(default, (int, float)):
                        ddl += f" DEFAULT {default}"
                    elif isinstance(default, bool):
                        ddl += f" DEFAULT {int(default)}"
                conn.execute(text(ddl))
