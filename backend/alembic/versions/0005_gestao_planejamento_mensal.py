"""Planejamento de Atividades — Fase 2: planejamento mensal (um por competência, cobre todas as empresas),
versões (snapshot de cada transição de estado), itens da prévia (mutáveis, pré-aprovação) e ocorrências
(criadas só na liberação). Sem carga de dados.

Revision ID: 0005_gestao_planejamento_mensal
Revises: 0004_gestao_catalogo_atividades
Create Date: 2026-11-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_gestao_planejamento_mensal"
down_revision: Union[str, None] = "0004_gestao_catalogo_atividades"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _auditoria() -> list[sa.Column]:
    return [
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
    ]


def _empresa() -> list[sa.Column]:
    return [
        sa.Column("empresa", sa.String(20), nullable=False, index=True),
        sa.Column("empresa_nome", sa.String(255), nullable=False, server_default=""),
    ]


def upgrade() -> None:
    op.create_table(
        "gestao_planejamentos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("competencia", sa.String(7), nullable=False, unique=True),
        sa.Column("situacao", sa.String(20), nullable=False, server_default="em_elaboracao"),
        sa.Column("versao_atual", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("gerado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("gerado_por", sa.String(255), nullable=False, server_default=""),
        sa.Column("submetido_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submetido_por", sa.String(255), nullable=False, server_default=""),
        sa.Column("aprovado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("aprovado_por", sa.String(255), nullable=False, server_default=""),
        sa.Column("liberado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("liberado_por", sa.String(255), nullable=False, server_default=""),
        sa.Column("observacao", sa.Text(), nullable=False, server_default=""),
    )
    op.create_table(
        "gestao_planejamento_versoes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("planejamento_id", sa.Integer(), sa.ForeignKey("gestao_planejamentos.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("versao", sa.Integer(), nullable=False),
        sa.Column("situacao_resultante", sa.String(20), nullable=False),
        sa.Column("motivo", sa.Text(), nullable=False, server_default=""),
        sa.Column("snapshot_json", sa.Text(), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("criado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("planejamento_id", "versao", name="uq_gestao_planejamento_versoes"),
    )
    op.create_table(
        "gestao_planejamento_itens",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("planejamento_id", sa.Integer(), sa.ForeignKey("gestao_planejamentos.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("modelo_id", sa.Integer(), sa.ForeignKey("gestao_ativ_modelos.id"), nullable=False, index=True),
        *_empresa(),
        sa.Column("competencia_referencia", sa.String(7), nullable=False),
        sa.Column("prazo_legal_nominal", sa.String(10), nullable=False, server_default=""),
        sa.Column("prazo_legal_efetivo", sa.String(10), nullable=False, server_default=""),
        sa.Column("prazo_interno_nominal", sa.String(10), nullable=False),
        sa.Column("prazo_interno_efetivo", sa.String(10), nullable=False),
        sa.Column("origem_regra_json", sa.Text(), nullable=False, server_default=""),
        sa.Column("responsavel", sa.String(255), nullable=False, server_default=""),
        sa.Column("revisor", sa.String(255), nullable=False, server_default=""),
        sa.Column("conflito", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("conflito_detalhe", sa.Text(), nullable=False, server_default=""),
        sa.Column("duplicado_de_item_id", sa.Integer(), sa.ForeignKey("gestao_planejamento_itens.id"), nullable=True),
        sa.Column("excecao_pontual_json", sa.Text(), nullable=True),
        sa.Column("ajuste_manual", sa.Boolean(), nullable=False, server_default="0"),
        *_auditoria(),
        sa.UniqueConstraint("planejamento_id", "modelo_id", "empresa", "competencia_referencia", name="uq_gestao_planejamento_itens"),
    )
    op.create_table(
        "gestao_ocorrencias",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("planejamento_item_id", sa.Integer(), sa.ForeignKey("gestao_planejamento_itens.id"), nullable=False, unique=True),
        sa.Column("modelo_id", sa.Integer(), sa.ForeignKey("gestao_ativ_modelos.id"), nullable=False, index=True),
        *_empresa(),
        sa.Column("competencia_referencia", sa.String(7), nullable=False),
        sa.Column("prazo_legal_efetivo", sa.String(10), nullable=False, server_default=""),
        sa.Column("prazo_interno_efetivo", sa.String(10), nullable=False),
        sa.Column("responsavel", sa.String(255), nullable=False, server_default="", index=True),
        sa.Column("revisor", sa.String(255), nullable=False, server_default=""),
        sa.Column("situacao", sa.String(20), nullable=False, server_default="pendente"),
        *_auditoria(),
    )
    op.create_table(
        "gestao_historico_eventos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("entidade_tipo", sa.String(30), nullable=False, index=True),
        sa.Column("entidade_id", sa.Integer(), nullable=False, index=True),
        sa.Column("evento", sa.String(60), nullable=False),
        sa.Column("detalhe", sa.Text(), nullable=False, server_default=""),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("criado_por", sa.String(255), nullable=False, server_default=""),
    )


def downgrade() -> None:
    for t in ("gestao_historico_eventos", "gestao_ocorrencias", "gestao_planejamento_itens",
              "gestao_planejamento_versoes", "gestao_planejamentos"):
        op.drop_table(t)
