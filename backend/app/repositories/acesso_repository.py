"""Acesso a dados da Central de Acesso (SQLAlchemy ORM, portável SQLite/Postgres)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.acesso import AcessoPerfil, AcessoUsuario


def perfis(db: Session) -> list[AcessoPerfil]:
    return list(db.execute(select(AcessoPerfil).order_by(AcessoPerfil.sistema.desc(), AcessoPerfil.nome)).scalars())


def perfil(db: Session, pid: int) -> AcessoPerfil | None:
    return db.get(AcessoPerfil, pid)


def perfil_por_nome(db: Session, nome: str) -> AcessoPerfil | None:
    return db.execute(select(AcessoPerfil).where(func.lower(AcessoPerfil.nome) == nome.lower())).scalar_one_or_none()


def usuarios_por_perfil(db: Session) -> dict[int, int]:
    stmt = select(AcessoUsuario.perfil_id, func.count()).where(AcessoUsuario.perfil_id.is_not(None)).group_by(AcessoUsuario.perfil_id)
    return {int(pid): int(n) for pid, n in db.execute(stmt)}


def usuarios(db: Session) -> list[AcessoUsuario]:
    # Pendentes primeiro (pedidos de acesso), depois por nome.
    ordem_situacao = func.coalesce(func.nullif(AcessoUsuario.situacao, "pendente"), "")
    return list(db.execute(select(AcessoUsuario).order_by(ordem_situacao, AcessoUsuario.nome, AcessoUsuario.username)).scalars())


def usuario(db: Session, username: str) -> AcessoUsuario | None:
    return db.get(AcessoUsuario, username)
