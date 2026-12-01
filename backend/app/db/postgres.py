from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, HTTPException, status
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, get_settings


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for PlacementPrep AI relational tables."""


def is_supabase_configured(settings: Settings) -> bool:
    """Return True when SUPABASE_DB_URL holds a non-placeholder connection string."""
    url = settings.supabase_db_url.strip()
    return (
        bool(url)
        and "your-password" not in url
        and "your-project-ref" not in url
    )


def resolve_database_url(settings: Settings) -> tuple[str, str]:
    """Return (sqlalchemy_url, backend_label) for Supabase PostgreSQL or dev SQLite."""
    if is_supabase_configured(settings):
        raw = settings.supabase_db_url.strip()
        if raw.startswith("postgres://"):
            raw = "postgresql+psycopg://" + raw[len("postgres://") :]
        elif raw.startswith("postgresql://"):
            raw = "postgresql+psycopg://" + raw[len("postgresql://") :]

        if ("supabase.co" in raw or "supabase.com" in raw) and "sslmode=" not in raw:
            separator = "&" if "?" in raw else "?"
            raw = f"{raw}{separator}sslmode=require"
        return raw, "supabase_postgresql"

    if settings.environment.lower() == "production":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="SUPABASE_DB_URL must be configured in production.",
        )

    sqlite_path = Path(settings.local_sqlite_db_path)
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{sqlite_path.as_posix()}", "sqlite_dev_fallback"


@lru_cache(maxsize=4)
def get_engine(sqlalchemy_url: str) -> Engine:
    """Create and cache a SQLAlchemy engine configured for PostgreSQL or SQLite."""
    if sqlalchemy_url.startswith("sqlite"):
        return create_engine(
            sqlalchemy_url,
            connect_args={"check_same_thread": False},
        )
    return create_engine(
        sqlalchemy_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        connect_args={"connect_timeout": 8},
    )


def init_db(settings: Settings) -> str:
    """Create all relational tables if they do not exist and return backend label."""
    # Import ORM models so Base.metadata registers all tables.
    import app.db.models  # noqa: F401

    db_url, backend_label = resolve_database_url(settings)
    engine = get_engine(db_url)
    Base.metadata.create_all(bind=engine)

    if backend_label == "supabase_postgresql":
        with engine.begin() as conn:
            for table_name in (
                "question_bank",
                "interview_sessions",
                "interview_turns",
            ):
                try:
                    conn.execute(
                        text(
                            f"ALTER TABLE public.{table_name} ENABLE ROW LEVEL SECURITY;"
                        )
                    )
                except Exception:
                    pass

    return backend_label


def get_session_factory(settings: Settings) -> sessionmaker[Session]:
    """Return a configured SQLAlchemy sessionmaker for the resolved database."""
    db_url, _ = resolve_database_url(settings)
    engine = get_engine(db_url)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db_session(
    settings: Settings = Depends(get_settings),
) -> Iterator[Session]:
    """FastAPI dependency yielding a scoped database session."""
    init_db(settings)
    session_local = get_session_factory(settings)
    db = session_local()
    try:
        yield db
    finally:
        db.close()

