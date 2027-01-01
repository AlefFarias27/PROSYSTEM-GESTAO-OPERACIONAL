"""Competência marcada como "não gerada" no fechamento do balancete — enquanto oculta, a árvore, o resumo e a
Visão Geral mostram a competência como vazia, mesmo a árvore do Focco continuando a existir.

Revision ID: 0027_bal_competencia_oculta
Revises: 0026_empresa_prefeituras
Create Date: 2026-12-31
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0027_bal_competencia_oculta"
down_revision: Union[str, None] = "0026_empresa_prefeituras"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gestao_bal_competencias_ocultas",
        sa.Column("competencia", sa.String(7), primary_key=True),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_table("gestao_bal_competencias_ocultas")
