"""Gestão Operacional › comentários (balancete, atividades, ocorrências) — substitui o campo único `obs` do
fechamento do balancete.

Revision ID: 0029_bal_comentarios
Revises: 0028_gestao_setores
Create Date: 2027-01-01
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0029_bal_comentarios"
down_revision: Union[str, None] = "0028_gestao_setores"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gestao_comentarios",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("modulo", sa.String(20), nullable=False),
        sa.Column("chave", sa.String(80), nullable=False),
        sa.Column("autor", sa.String(255), nullable=False),
        sa.Column("texto", sa.Text, nullable=False),
        sa.Column("resposta_a", sa.Integer, sa.ForeignKey("gestao_comentarios.id", ondelete="SET NULL"), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("editado_em", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_gestao_comentarios_modulo", "gestao_comentarios", ["modulo"])
    op.create_index("ix_gestao_comentarios_chave", "gestao_comentarios", ["chave"])

    # Migra o que já existia em `obs` (situação do balancete marcada com observação) para um comentário, antes
    # de apagar a coluna.
    bind = op.get_bind()
    situacoes = sa.table(
        "gestao_bal_situacoes",
        sa.column("id", sa.Integer), sa.column("empresa", sa.String), sa.column("competencia", sa.String),
        sa.column("conta", sa.String), sa.column("obs", sa.Text), sa.column("alterado_por", sa.String),
        sa.column("alterado_em", sa.DateTime(timezone=True)),
    )
    comentarios = sa.table(
        "gestao_comentarios",
        sa.column("modulo", sa.String), sa.column("chave", sa.String), sa.column("autor", sa.String),
        sa.column("texto", sa.Text), sa.column("criado_em", sa.DateTime(timezone=True)),
    )
    for row in bind.execute(sa.select(situacoes).where(situacoes.c.obs != "")).fetchall():
        bind.execute(comentarios.insert().values(
            modulo="balancete", chave=f"{row.empresa}|{row.competencia}|{row.conta}",
            autor=row.alterado_por or "", texto=row.obs, criado_em=row.alterado_em,
        ))
    op.drop_column("gestao_bal_situacoes", "obs")


def downgrade() -> None:
    op.add_column("gestao_bal_situacoes", sa.Column("obs", sa.Text, nullable=False, server_default=""))
    op.drop_table("gestao_comentarios")
