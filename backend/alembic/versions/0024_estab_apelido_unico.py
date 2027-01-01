"""Unicidade de (empresa, apelido) em `GestaoEmpresaEstabelecimento` — dois estabelecimentos da mesma empresa
com o mesmo apelido colidem na chave natural usada por `porEstabelecimento` (uma ocorrência nunca é gerada
para um dos dois, silenciosamente).

Revision ID: 0024_estab_apelido_unico
Revises: 0023_prefeituras_checklist
Create Date: 2026-12-31
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0024_estab_apelido_unico"
down_revision: Union[str, None] = "0023_prefeituras_checklist"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_gestao_empresa_estabelecimentos_apelido", "gestao_empresa_estabelecimentos", ["empresa", "apelido"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_gestao_empresa_estabelecimentos_apelido", "gestao_empresa_estabelecimentos", type_="unique")
