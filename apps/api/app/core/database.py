"""SQLAlchemy engine, session factory, and declarative base.

No business models are defined yet. Feature model modules will import `Base`
from here and be registered on `Base.metadata` for Alembic autogenerate.
"""
import uuid
from collections.abc import Generator

from sqlalchemy import MetaData, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# GUC read by the Postgres RLS policies (see the RLS migration). Set per request
# from the authenticated user's tenant, cleared when the connection is released.
RLS_TENANT_GUC = "app.tenant_id"

# Deterministic names for indexes/constraints so Alembic autogenerate and
# downgrades are stable across runs.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    echo=settings.SQL_ECHO,
    future=True,
)

SessionLocal = sessionmaker(
    bind=engine, autoflush=False, autocommit=False, future=True
)


class Base(DeclarativeBase):
    """Base class for all ORM models."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


_RLS_ACTIVE = settings.DB_RLS_ENABLED and engine.dialect.name == "postgresql"


def set_request_tenant(db: Session, tenant_id: uuid.UUID | None) -> None:
    """Bind the request's tenant to the DB session so RLS policies can enforce it.

    No-op unless RLS is enabled and the backend is Postgres. Uses session-level
    `set_config` (not SET LOCAL) so it survives the multiple commits a request may
    perform; `get_db` clears it before returning the connection to the pool."""
    if not _RLS_ACTIVE or tenant_id is None:
        return
    db.execute(
        text("SELECT set_config(:k, :v, false)"),
        {"k": RLS_TENANT_GUC, "v": str(tenant_id)},
    )


def _clear_request_tenant(db: Session) -> None:
    if not _RLS_ACTIVE:
        return
    try:
        db.execute(text("SELECT set_config(:k, '', false)"), {"k": RLS_TENANT_GUC})
        db.commit()
    except Exception:
        db.rollback()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        # Clear tenant context so a pooled connection never carries it into an
        # unrelated request.
        _clear_request_tenant(db)
        db.close()
