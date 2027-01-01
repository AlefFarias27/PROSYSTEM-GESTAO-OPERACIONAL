"""Gestão Operacional › Setores: hierarquia de pessoas (organograma) com vigência, e responsável pela empresa.

Revision ID: 0028_gestao_setores
Revises: 0027_bal_competencia_oculta
Create Date: 2027-01-01
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0028_gestao_setores"
down_revision: Union[str, None] = "0027_bal_competencia_oculta"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gestao_setores",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("nome", sa.String(160), nullable=False, unique=True),
        sa.Column("ativo", sa.Boolean, nullable=False, server_default="1"),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
    )
    op.create_table(
        "gestao_setor_membros",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("setor_id", sa.Integer, sa.ForeignKey("gestao_setores.id", ondelete="CASCADE"), nullable=False),
        sa.Column("usuario", sa.String(255), nullable=False),
        sa.Column("cargo", sa.String(120), nullable=False, server_default=""),
        sa.Column("superior", sa.String(255), nullable=False, server_default=""),
        sa.Column("vigencia_inicio", sa.String(10), nullable=False, server_default=""),
        sa.Column("vigencia_fim", sa.String(10), nullable=False, server_default=""),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
    )
    op.create_index("ix_gestao_setor_membros_setor_id", "gestao_setor_membros", ["setor_id"])
    op.create_index("ix_gestao_setor_membros_usuario", "gestao_setor_membros", ["usuario"])
    op.create_index("ix_gestao_setor_membros_superior", "gestao_setor_membros", ["superior"])
    op.create_table(
        "gestao_empresa_responsaveis",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("empresa", sa.String(20), nullable=False),
        sa.Column("empresa_nome", sa.String(255), nullable=False, server_default=""),
        sa.Column("responsavel", sa.String(255), nullable=False, server_default=""),
        sa.Column("vigencia_inicio", sa.String(10), nullable=False, server_default=""),
        sa.Column("vigencia_fim", sa.String(10), nullable=False, server_default=""),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("empresa", "vigencia_inicio", name="uq_gestao_empresa_responsaveis"),
    )
    op.create_index("ix_gestao_empresa_responsaveis_empresa", "gestao_empresa_responsaveis", ["empresa"])


def downgrade() -> None:
    op.drop_table("gestao_empresa_responsaveis")
    op.drop_table("gestao_setor_membros")
    op.drop_table("gestao_setores")
