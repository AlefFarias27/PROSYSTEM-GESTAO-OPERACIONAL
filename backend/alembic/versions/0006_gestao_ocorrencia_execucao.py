"""Planejamento de Atividades — Fase 4: execução de ocorrências. `ALTER TABLE gestao_ocorrencias` aditivo
(revisão, conclusão, observação) + dependências entre ocorrências, checklist instanciado do modelo e
evidências (referência textual, sem upload de arquivo). Sem carga de dados.

Revision ID: 0006_gestao_ocorrencia_execucao
Revises: 0005_gestao_planejamento_mensal
Create Date: 2026-11-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006_gestao_ocorrencia_execucao"
down_revision: Union[str, None] = "0005_gestao_planejamento_mensal"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("gestao_ocorrencias") as batch:
        batch.add_column(sa.Column("revisao_status", sa.String(20), nullable=False, server_default=""))
        batch.add_column(sa.Column("concluida_em", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("concluida_por", sa.String(255), nullable=False, server_default=""))
        batch.add_column(sa.Column("observacao", sa.Text(), nullable=False, server_default=""))

    op.create_table(
        "gestao_ocorrencia_dependencias",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("ocorrencia_id", sa.Integer(), sa.ForeignKey("gestao_ocorrencias.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("predecessora_ocorrencia_id", sa.Integer(), sa.ForeignKey("gestao_ocorrencias.id", ondelete="CASCADE"), nullable=False),
        sa.Column("obrigatoria", sa.Boolean(), nullable=False, server_default="1"),
        sa.UniqueConstraint("ocorrencia_id", "predecessora_ocorrencia_id", name="uq_gestao_ocorrencia_dependencias"),
    )
    op.create_table(
        "gestao_ocorrencia_checklist",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("ocorrencia_id", sa.Integer(), sa.ForeignKey("gestao_ocorrencias.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("modelo_item_id", sa.Integer(), sa.ForeignKey("gestao_ativ_checklist_itens.id"), nullable=True),
        sa.Column("ordem", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("texto", sa.String(300), nullable=False),
        sa.Column("obrigatorio", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("concluido", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("concluido_por", sa.String(255), nullable=False, server_default=""),
        sa.Column("concluido_em", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "gestao_evidencias",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("ocorrencia_id", sa.Integer(), sa.ForeignKey("gestao_ocorrencias.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("descricao", sa.String(300), nullable=False),
        sa.Column("referencia", sa.String(500), nullable=False, server_default=""),
        sa.Column("enviado_por", sa.String(255), nullable=False, server_default=""),
        sa.Column("enviado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    for t in ("gestao_evidencias", "gestao_ocorrencia_checklist", "gestao_ocorrencia_dependencias"):
        op.drop_table(t)
    with op.batch_alter_table("gestao_ocorrencias") as batch:
        batch.drop_column("observacao")
        batch.drop_column("concluida_por")
        batch.drop_column("concluida_em")
        batch.drop_column("revisao_status")
