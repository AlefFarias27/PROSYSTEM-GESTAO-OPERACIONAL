"""Tabelas da Central de Acesso: perfis de permissão e usuários do sistema.

O login continua sendo o SSO da Central de Acessos (gate de sessão); aqui fica só O QUE cada
login pode ver ou editar no ProSystem · Gestão Operacional. Permissões em JSON
`{"<tela>": "ver" | "editar"}`, com as telas de `services/acesso_telas.py`.
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AcessoPerfil(Base):
    __tablename__ = "acesso_perfis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(80), unique=True)
    descricao: Mapped[str] = mapped_column(Text, default="", server_default="")
    permissoes_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    # Perfil de fábrica (Administrador): não pode ser excluído nem perder a Central de Acesso.
    sistema: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    alterado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    alterado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")


class AcessoUsuario(Base):
    """Um login do SSO. `situacao` pendente = tentou entrar sem cadastro (aguarda liberação)."""
    __tablename__ = "acesso_usuarios"

    username: Mapped[str] = mapped_column(String(255), primary_key=True)
    nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    email: Mapped[str] = mapped_column(String(255), default="", server_default="")
    situacao: Mapped[str] = mapped_column(String(20), default="pendente", server_default="pendente")
    # perfil = permissões do perfil; tela = permissões próprias do usuário.
    modo: Mapped[str] = mapped_column(String(10), default="perfil", server_default="perfil")
    perfil_id: Mapped[int | None] = mapped_column(ForeignKey("acesso_perfis.id", ondelete="SET NULL"), nullable=True)
    permissoes_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    ultimo_acesso: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    alterado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    alterado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
