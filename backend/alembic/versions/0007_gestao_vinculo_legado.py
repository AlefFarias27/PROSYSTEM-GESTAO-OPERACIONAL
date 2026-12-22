"""Planejamento de Atividades — Fase 3: integração das ocorrências com o legado. Mapeamento manual
(empresa+atividade → registro legado) e vínculo por ocorrência (criado na liberação do planejamento). Sem
carga de dados.

Revision ID: 0007_gestao_vinculo_legado
Revises: 0006_gestao_ocorrencia_execucao
Create Date: 2026-11-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007_gestao_vinculo_legado"
down_revision: Union[str, None] = "0006_gestao_ocorrencia_execucao"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gestao_mapeamento_legado",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("empresa", sa.String(20), nullable=False, index=True),
        sa.Column("modelo_id", sa.Integer(), sa.ForeignKey("gestao_ativ_modelos.id"), nullable=False, index=True),
        sa.Column("modulo_legado", sa.String(30), nullable=False),
        sa.Column("registro_legado_id", sa.String(40), nullable=False),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("empresa", "modelo_id", name="uq_gestao_mapeamento_legado"),
    )
    op.create_table(
        "gestao_vinculos_legado",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("ocorrencia_id", sa.Integer(), sa.ForeignKey("gestao_ocorrencias.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("modulo_legado", sa.String(30), nullable=False),
        sa.Column("registro_legado_id", sa.String(40), nullable=False),
        sa.Column("chave_logica", sa.String(300), nullable=False),
        sa.Column("sincronizado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("situacao_legado_snapshot", sa.String(60), nullable=False, server_default=""),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("modulo_legado", "registro_legado_id", "chave_logica", name="uq_gestao_vinculos_legado"),
    )


def downgrade() -> None:
    op.drop_table("gestao_vinculos_legado")
    op.drop_table("gestao_mapeamento_legado")
