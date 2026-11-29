"""Conexão com o banco (SQLAlchemy 2.0, síncrono via psycopg3).

Mantemos tudo síncrono por simplicidade e robustez: os handlers do FastAPI
declarados com `def` rodam num threadpool, então não bloqueiam o event loop.
"""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings


def _opcoes_engine(url: str) -> dict:
    # SQLite (testes em memória): uma única conexão compartilhada entre as threads.
    if url.startswith("sqlite"):
        return {"poolclass": StaticPool, "connect_args": {"check_same_thread": False}}
    return {"pool_pre_ping": True}


engine = create_engine(settings.database_url, **_opcoes_engine(settings.database_url))
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base declarativa dos modelos ORM. Alembic descobre as tabelas por ela."""


def get_db() -> Iterator[Session]:
    """Dependency do FastAPI: injeta uma sessão de banco e a fecha ao final."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
