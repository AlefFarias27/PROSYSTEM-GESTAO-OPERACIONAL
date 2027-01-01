"""Remove o cadastro conta×tributo e a operação `cruzamento_fechamento` — sem tela desde que `ValidacoesPage`
saiu, e a regra sempre devolvia `nao_verificado` (nunca houve fonte real de saldo contábil por conta).

Revision ID: 0025_drop_conta_tributo
Revises: 0024_estab_apelido_unico
Create Date: 2026-12-31
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0025_drop_conta_tributo"
down_revision: Union[str, None] = "0024_estab_apelido_unico"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table("gestao_mit_conta_tributo")


def downgrade() -> None:
    op.create_table(
        "gestao_mit_conta_tributo",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("empresa", sa.String(20), nullable=False, server_default=""),
        sa.Column("tributo", sa.String(30), nullable=False),
        sa.Column("conta", sa.String(20), nullable=False),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("empresa", "tributo", name="uq_gestao_mit_conta_tributo"),
    )
