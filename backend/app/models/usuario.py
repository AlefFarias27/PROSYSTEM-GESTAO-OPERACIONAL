"""Usuário local — espelho do usuário do portal (SSO é a única forma de entrar).

O `exchange` do SSO devolve {id, username, nome, role} da Central; fazemos upsert
por e-mail nesta tabela para preservar relações locais (FKs de outras entidades da
app). Não há senha local: `senha_hash` guarda um marcador inutilizável ('!sso').
"""
from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    nome: Mapped[str] = mapped_column(String(255))
    senha_hash: Mapped[str] = mapped_column(String(255), default="!sso")
    # Referência ao id do usuário no portal corporativo (não é FK — só rastreio).
    portal_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
