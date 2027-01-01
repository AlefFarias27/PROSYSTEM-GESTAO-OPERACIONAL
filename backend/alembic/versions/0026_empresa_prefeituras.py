"""Seleção de prefeituras por empresa (ex.: ISS) — monta o checklist de uma ocorrência `checklist_prefeituras`
só com as cidades relevantes para aquela empresa, em vez do cadastro global inteiro.

Revision ID: 0026_empresa_prefeituras
Revises: 0025_drop_conta_tributo
Create Date: 2026-12-31
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0026_empresa_prefeituras"
down_revision: Union[str, None] = "0025_drop_conta_tributo"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gestao_empresa_prefeituras",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("empresa", sa.String(20), nullable=False),
        sa.Column("prefeitura_id", sa.Integer(),
                   sa.ForeignKey("gestao_prefeituras.id", ondelete="CASCADE"), nullable=False),
        sa.UniqueConstraint("empresa", "prefeitura_id"),
    )
    op.create_index("ix_gestao_empresa_prefeituras_empresa", "gestao_empresa_prefeituras", ["empresa"])


def downgrade() -> None:
    op.drop_index("ix_gestao_empresa_prefeituras_empresa", table_name="gestao_empresa_prefeituras")
    op.drop_table("gestao_empresa_prefeituras")
