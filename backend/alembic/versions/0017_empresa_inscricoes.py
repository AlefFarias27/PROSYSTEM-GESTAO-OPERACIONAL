"""Inscrição estadual da empresa, uma linha por UF (GIA-ST e outras obrigações estaduais).

Revision ID: 0017_empresa_inscricoes
Revises: 0016_campo_area_relativa
Create Date: 2026-12-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0017_empresa_inscricoes"
down_revision: Union[str, None] = "0016_campo_area_relativa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gestao_empresa_inscricoes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("empresa", sa.String(20), nullable=False),
        sa.Column("uf", sa.String(2), nullable=False),
        sa.Column("inscricao", sa.String(30), nullable=False),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("empresa", "uf", name="uq_gestao_empresa_inscricoes"),
    )


def downgrade() -> None:
    op.drop_table("gestao_empresa_inscricoes")
