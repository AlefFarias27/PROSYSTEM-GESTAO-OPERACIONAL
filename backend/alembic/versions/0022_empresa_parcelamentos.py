"""Parcelamento (ex.: Simples Nacional) de uma empresa — total de parcelas e mês da 1ª, para a tela de
cadastro mostrar quantas já foram pagas e quantas faltam sem precisar atualizar isso todo mês à mão.

Revision ID: 0022_empresa_parcelamentos
Revises: 0021_inscricao_vigencia
Create Date: 2026-12-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0022_empresa_parcelamentos"
down_revision: Union[str, None] = "0021_inscricao_vigencia"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gestao_empresa_parcelamentos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("empresa", sa.String(20), nullable=False),
        sa.Column("empresa_nome", sa.String(255), nullable=False, server_default=""),
        sa.Column("modelo_id", sa.Integer(), sa.ForeignKey("gestao_ativ_modelos.id"), nullable=False),
        sa.Column("numero_parcelamento", sa.String(30), nullable=False, server_default=""),
        sa.Column("total_parcelas", sa.Integer(), nullable=False),
        sa.Column("mes_inicio", sa.String(7), nullable=False),
        sa.Column("observacoes", sa.Text(), nullable=False, server_default=""),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("empresa", "modelo_id", name="uq_gestao_empresa_parcelamentos"),
    )


def downgrade() -> None:
    op.drop_table("gestao_empresa_parcelamentos")
