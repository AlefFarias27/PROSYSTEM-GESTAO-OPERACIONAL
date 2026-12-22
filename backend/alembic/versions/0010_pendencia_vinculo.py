"""Fila de pendência de decisão: `gestao_empresa_perfis` ganha `status` (pendente/vinculada/nao_aplica). A
sincronização automática por regime tributário passa a criar vínculos "pendente" em vez de já aplicados; vínculos
manuais e todos os já existentes ficam "vinculada" (default), preservando o comportamento atual.

Revision ID: 0010_pendencia_vinculo
Revises: 0009_valores_lista
Create Date: 2026-12-13
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010_pendencia_vinculo"
down_revision: Union[str, None] = "0009_valores_lista"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("gestao_empresa_perfis") as batch:
        batch.add_column(sa.Column("status", sa.String(15), nullable=False, server_default="vinculada"))


def downgrade() -> None:
    with op.batch_alter_table("gestao_empresa_perfis") as batch:
        batch.drop_column("status")
