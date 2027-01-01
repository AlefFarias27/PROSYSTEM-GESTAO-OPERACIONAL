"""Cadastro global de prefeituras e flag no modelo para o checklist da ocorrência ser montado a partir dele
(ex.: Encerramento de ISS — todo mês, marcar manualmente quais prefeituras tiveram movimento).

Revision ID: 0023_prefeituras_checklist
Revises: 0022_empresa_parcelamentos
Create Date: 2026-12-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0023_prefeituras_checklist"
down_revision: Union[str, None] = "0022_empresa_parcelamentos"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gestao_prefeituras",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("nome", sa.String(150), nullable=False),
        sa.Column("uf", sa.String(2), nullable=False, server_default=""),
        sa.Column("ativa", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
    )
    op.add_column("gestao_ativ_modelos",
                   sa.Column("checklist_prefeituras", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column("gestao_ativ_modelos", "checklist_prefeituras")
    op.drop_table("gestao_prefeituras")
