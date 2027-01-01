"""Vínculo por estabelecimento: modelo marca `por_estabelecimento`, item/ocorrência guardam o apelido do
estabelecimento gerador (snapshot, nunca FK — mesmo padrão de `empresa_nome`).

Revision ID: 0019_estabelecimento_por_modelo
Revises: 0018_empresa_estabelecimentos
Create Date: 2026-12-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0019_estabelecimento_por_modelo"
down_revision: Union[str, None] = "0018_empresa_estabelecimentos"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("gestao_ativ_modelos",
                   sa.Column("por_estabelecimento", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("gestao_planejamento_itens",
                   sa.Column("estabelecimento_apelido", sa.String(60), nullable=False, server_default=""))
    op.add_column("gestao_ocorrencias",
                   sa.Column("estabelecimento_apelido", sa.String(60), nullable=False, server_default=""))

    op.drop_constraint("uq_gestao_planejamento_itens", "gestao_planejamento_itens", type_="unique")
    op.create_unique_constraint(
        "uq_gestao_planejamento_itens", "gestao_planejamento_itens",
        ["planejamento_id", "modelo_id", "empresa", "competencia_referencia", "estabelecimento_apelido"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_gestao_planejamento_itens", "gestao_planejamento_itens", type_="unique")
    op.create_unique_constraint(
        "uq_gestao_planejamento_itens", "gestao_planejamento_itens",
        ["planejamento_id", "modelo_id", "empresa", "competencia_referencia"],
    )

    op.drop_column("gestao_ocorrencias", "estabelecimento_apelido")
    op.drop_column("gestao_planejamento_itens", "estabelecimento_apelido")
    op.drop_column("gestao_ativ_modelos", "por_estabelecimento")
