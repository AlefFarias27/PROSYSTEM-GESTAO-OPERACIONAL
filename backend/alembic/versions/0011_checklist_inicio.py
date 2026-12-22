"""Início por etapa do checklist de ocorrência: `gestao_ocorrencia_checklist` ganha `iniciado_em`/`iniciado_por`,
ao lado de `concluido_em`/`concluido_por` já existentes — dá tempo real de execução por etapa, não só o carimbo
de conclusão. ALTER aditivo, sem tocar dados existentes (mesmo padrão de `0006_gestao_ocorrencia_execucao.py`).

Revision ID: 0011_checklist_inicio
Revises: 0010_pendencia_vinculo
Create Date: 2026-12-13
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011_checklist_inicio"
down_revision: Union[str, None] = "0010_pendencia_vinculo"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("gestao_ocorrencia_checklist") as batch:
        batch.add_column(sa.Column("iniciado_por", sa.String(255), nullable=False, server_default=""))
        batch.add_column(sa.Column("iniciado_em", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("gestao_ocorrencia_checklist") as batch:
        batch.drop_column("iniciado_em")
        batch.drop_column("iniciado_por")
