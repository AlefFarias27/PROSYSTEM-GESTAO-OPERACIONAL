"""Vigência (início/fim) na inscrição estadual — permite histórico quando a inscrição muda, mesmo padrão de
`gestao_empresa_parametrizacao_tributaria`. Troca a constraint única de (empresa, uf) para
(empresa, uf, vigencia_inicio).

Revision ID: 0021_inscricao_vigencia
Revises: 0020_parametrizacao_tributaria
Create Date: 2026-12-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0021_inscricao_vigencia"
down_revision: Union[str, None] = "0020_parametrizacao_tributaria"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "gestao_empresa_inscricoes",
        sa.Column("vigencia_inicio", sa.String(7), nullable=False, server_default=""),
    )
    op.add_column(
        "gestao_empresa_inscricoes",
        sa.Column("vigencia_fim", sa.String(7), nullable=False, server_default=""),
    )
    op.drop_constraint("uq_gestao_empresa_inscricoes", "gestao_empresa_inscricoes", type_="unique")
    op.create_unique_constraint(
        "uq_gestao_empresa_inscricoes", "gestao_empresa_inscricoes", ["empresa", "uf", "vigencia_inicio"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_gestao_empresa_inscricoes", "gestao_empresa_inscricoes", type_="unique")
    op.create_unique_constraint("uq_gestao_empresa_inscricoes", "gestao_empresa_inscricoes", ["empresa", "uf"])
    op.drop_column("gestao_empresa_inscricoes", "vigencia_fim")
    op.drop_column("gestao_empresa_inscricoes", "vigencia_inicio")
