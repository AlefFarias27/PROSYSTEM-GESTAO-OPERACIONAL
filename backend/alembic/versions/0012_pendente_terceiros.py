"""Nova situação "Pendente de terceiros" no fechamento do balancete: `gestao_bal_situacoes.situacao` precisa de
mais espaço (o valor "pendente_terceiros" tem 19 caracteres) e ganha `pendencia_resolvida_em`, marcado quando a
conta sai dessa situação para qualquer outra (o motivo da pendência usa o `obs` que já existia). ALTER aditivo,
sem tocar dados existentes (mesmo padrão de `0011_checklist_inicio.py`).

Revision ID: 0012_pendente_terceiros
Revises: 0011_checklist_inicio
Create Date: 2026-12-23
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0012_pendente_terceiros"
down_revision: Union[str, None] = "0011_checklist_inicio"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("gestao_bal_situacoes") as batch:
        batch.alter_column("situacao", existing_type=sa.String(12), type_=sa.String(20))
        batch.add_column(sa.Column("pendencia_resolvida_em", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("gestao_bal_situacoes") as batch:
        batch.drop_column("pendencia_resolvida_em")
        batch.alter_column("situacao", existing_type=sa.String(20), type_=sa.String(12))
