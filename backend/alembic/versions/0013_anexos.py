"""Arquivo anexado a uma evidência de ocorrência (Fase 6 — comprovação fiscal): até aqui `gestao_evidencias`
só guardava referência textual/link, sem upload de arquivo. `gestao_anexos` guarda o arquivo em disco (fora
do banco — ver `services/gestao_armazenamento_service.py`), com hash para detectar duplicidade e versão para
reter retificações (um novo envio do mesmo tipo de documento não substitui o anterior).

Revision ID: 0013_anexos
Revises: 0012_pendente_terceiros
Create Date: 2026-12-23
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0013_anexos"
down_revision: Union[str, None] = "0012_pendente_terceiros"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gestao_anexos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("evidencia_id", sa.Integer(), sa.ForeignKey("gestao_evidencias.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tipo_documento_codigo", sa.String(40), nullable=False, server_default=""),
        sa.Column("nome_original", sa.String(255), nullable=False),
        sa.Column("mime_tipo", sa.String(120), nullable=False, server_default=""),
        sa.Column("tamanho_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("hash_sha256", sa.String(64), nullable=False),
        sa.Column("caminho", sa.String(500), nullable=False),
        sa.Column("versao", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("enviado_por", sa.String(255), nullable=False, server_default=""),
        sa.Column("enviado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_gestao_anexos_evidencia_id", "gestao_anexos", ["evidencia_id"])
    op.create_index("ix_gestao_anexos_hash_sha256", "gestao_anexos", ["hash_sha256"])


def downgrade() -> None:
    op.drop_index("ix_gestao_anexos_hash_sha256", table_name="gestao_anexos")
    op.drop_index("ix_gestao_anexos_evidencia_id", table_name="gestao_anexos")
    op.drop_table("gestao_anexos")
