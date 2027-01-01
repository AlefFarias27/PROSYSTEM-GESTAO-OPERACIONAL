"""Estabelecimento (CNPJ completo) de uma empresa, para obrigações entregues por filial (ex.: SPED ICMS/IPI).

Revision ID: 0018_empresa_estabelecimentos
Revises: 0017_empresa_inscricoes
Create Date: 2026-12-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0018_empresa_estabelecimentos"
down_revision: Union[str, None] = "0017_empresa_inscricoes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gestao_empresa_estabelecimentos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("empresa", sa.String(20), nullable=False),
        sa.Column("cnpj", sa.String(18), nullable=False),
        sa.Column("uf", sa.String(2), nullable=False, server_default=""),
        sa.Column("apelido", sa.String(60), nullable=False, server_default=""),
        sa.Column("focco_empresa_id", sa.Integer(), nullable=True),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("empresa", "cnpj", name="uq_gestao_empresa_estabelecimentos"),
    )


def downgrade() -> None:
    op.drop_table("gestao_empresa_estabelecimentos")
