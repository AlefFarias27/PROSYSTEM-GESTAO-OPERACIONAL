"""Gestão Operacional › Setores: hierarquia de pessoas (organograma), com vigência por vínculo, e responsável
pela empresa (pessoa, também com vigência).

`GestaoSetorMembro` não tem `UniqueConstraint` em `(usuario, vigencia_inicio)` de propósito: permitir mais de
um vínculo vigente ao mesmo tempo para o mesmo `usuario` é como as "exceções" de subordinação múltipla
funcionam (uma pessoa com dois superiores ao mesmo tempo), sem precisar de uma entidade separada. Trocar de
cargo ou de superior nunca edita a linha antiga: fecha `vigencia_fim` e cria uma linha nova (mesmo padrão de
`gravar_responsavel` em `gestao_balancete_service.py`). A visibilidade cascateia sempre pela hierarquia vigente
HOJE (`gestao_setor_service.subordinados_de`), nunca pela competência do registro sendo olhado.
"""
from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.gestao import _Auditoria


class GestaoSetor(_Auditoria, Base):
    """Setor/departamento — só um agrupador nomeado; a hierarquia em si mora em `GestaoSetorMembro`."""
    __tablename__ = "gestao_setores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(160), unique=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class GestaoSetorMembro(_Auditoria, Base):
    """Um vínculo de `usuario` num `setor`, com `cargo` (texto livre) e `superior` (username, vazio no topo da
    hierarquia) — vigente entre `vigencia_inicio` e `vigencia_fim` ("" = sem data de término)."""
    __tablename__ = "gestao_setor_membros"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    setor_id: Mapped[int] = mapped_column(ForeignKey("gestao_setores.id", ondelete="CASCADE"), index=True)
    usuario: Mapped[str] = mapped_column(String(255), index=True)
    cargo: Mapped[str] = mapped_column(String(120), default="", server_default="")
    superior: Mapped[str] = mapped_column(String(255), default="", server_default="", index=True)
    vigencia_inicio: Mapped[str] = mapped_column(String(10), default="", server_default="")
    vigencia_fim: Mapped[str] = mapped_column(String(10), default="", server_default="")


class GestaoEmpresaResponsavel(_Auditoria, Base):
    """Responsável por uma empresa inteira (pessoa, não cargo), com vigência — mesmo padrão de
    `gestao_bal_responsaveis`, sem a dimensão de conta."""
    __tablename__ = "gestao_empresa_responsaveis"
    __table_args__ = (UniqueConstraint("empresa", "vigencia_inicio", name="uq_gestao_empresa_responsaveis"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    responsavel: Mapped[str] = mapped_column(String(255), default="", server_default="")
    vigencia_inicio: Mapped[str] = mapped_column(String(10), default="", server_default="")
    vigencia_fim: Mapped[str] = mapped_column(String(10), default="", server_default="")
