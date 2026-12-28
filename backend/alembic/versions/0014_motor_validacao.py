"""Motor genérico de comprovação fiscal (Fase 6): tipos de documento esperados por uma atividade-modelo (com
os campos a extrair de um XML/PDF), regras de validação que cruzam esses campos, e o histórico de execuções
(uma por rodada de validação). Também os cadastros de apoio do MIT (códigos, conta×tributo, prazos) — a
primeira configuração deste motor (dado semeado em `0015_mit_seed.py`).

Revision ID: 0014_motor_validacao
Revises: 0013_anexos
Create Date: 2026-12-23
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0014_motor_validacao"
down_revision: Union[str, None] = "0013_anexos"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gestao_tipo_documento",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("modelo_id", sa.Integer(), sa.ForeignKey("gestao_ativ_modelos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("codigo", sa.String(40), nullable=False),
        sa.Column("nome", sa.String(160), nullable=False),
        sa.Column("formato", sa.String(10), nullable=False),
        sa.Column("obrigatorio", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("codigo", name="uq_gestao_tipo_documento_codigo"),
    )
    op.create_index("ix_gestao_tipo_documento_modelo_id", "gestao_tipo_documento", ["modelo_id"])

    op.create_table(
        "gestao_tipo_documento_campos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tipo_documento_id", sa.Integer(), sa.ForeignKey("gestao_tipo_documento.id", ondelete="CASCADE"), nullable=False),
        sa.Column("campo", sa.String(60), nullable=False),
        sa.Column("rotulo", sa.String(160), nullable=False, server_default=""),
        sa.Column("tipo_dado", sa.String(20), nullable=False),
        sa.Column("xpath", sa.String(300), nullable=False, server_default=""),
        sa.Column("repeticao_xpath", sa.String(300), nullable=False, server_default=""),
        sa.Column("rotulo_ancora", sa.String(160), nullable=False, server_default=""),
        sa.Column("captura", sa.String(20), nullable=False, server_default=""),
        sa.Column("pagina", sa.Integer(), nullable=True),
        sa.Column("ordem", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("tipo_documento_id", "campo", name="uq_gestao_tipo_documento_campos"),
    )
    op.create_index("ix_gestao_tipo_documento_campos_tipo_documento_id", "gestao_tipo_documento_campos", ["tipo_documento_id"])

    op.create_table(
        "gestao_regras_validacao",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("modelo_id", sa.Integer(), sa.ForeignKey("gestao_ativ_modelos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("codigo", sa.String(10), nullable=False),
        sa.Column("categoria", sa.String(10), nullable=False, server_default=""),
        sa.Column("descricao", sa.Text(), nullable=False, server_default=""),
        sa.Column("severidade", sa.String(10), nullable=False),
        sa.Column("operacao", sa.String(40), nullable=False),
        sa.Column("parametros_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("ordem", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("modelo_id", "codigo", name="uq_gestao_regras_validacao"),
    )
    op.create_index("ix_gestao_regras_validacao_modelo_id", "gestao_regras_validacao", ["modelo_id"])

    op.create_table(
        "gestao_validacao_execucoes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("evidencia_id", sa.Integer(), sa.ForeignKey("gestao_evidencias.id", ondelete="CASCADE"), nullable=False),
        sa.Column("versao", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("resultado_geral", sa.String(20), nullable=False),
        sa.Column("executado_por", sa.String(255), nullable=False, server_default=""),
        sa.Column("executado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("liberado_por", sa.String(255), nullable=False, server_default=""),
        sa.Column("liberado_motivo", sa.Text(), nullable=False, server_default=""),
        sa.Column("liberado_em", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_gestao_validacao_execucoes_evidencia_id", "gestao_validacao_execucoes", ["evidencia_id"])

    op.create_table(
        "gestao_validacao_itens",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("execucao_id", sa.Integer(), sa.ForeignKey("gestao_validacao_execucoes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("codigo", sa.String(10), nullable=False),
        sa.Column("categoria", sa.String(10), nullable=False, server_default=""),
        sa.Column("severidade", sa.String(10), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("descricao", sa.Text(), nullable=False, server_default=""),
        sa.Column("valor_esperado", sa.String(500), nullable=False, server_default=""),
        sa.Column("valor_encontrado", sa.String(500), nullable=False, server_default=""),
        sa.Column("origem", sa.String(300), nullable=False, server_default=""),
        sa.Column("orientacao", sa.Text(), nullable=False, server_default=""),
        sa.Column("ordem", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_gestao_validacao_itens_execucao_id", "gestao_validacao_itens", ["execucao_id"])

    op.create_table(
        "gestao_mit_codigos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("campo", sa.String(30), nullable=False),
        sa.Column("codigo", sa.String(20), nullable=False),
        sa.Column("significado", sa.String(255), nullable=False),
        sa.Column("regime_relacionado", sa.String(30), nullable=False, server_default=""),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("campo", "codigo", name="uq_gestao_mit_codigos"),
    )

    op.create_table(
        "gestao_mit_conta_tributo",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("empresa", sa.String(20), nullable=False, server_default=""),
        sa.Column("tributo", sa.String(30), nullable=False),
        sa.Column("conta", sa.String(20), nullable=False),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("empresa", "tributo", name="uq_gestao_mit_conta_tributo"),
    )

    op.create_table(
        "gestao_mit_prazos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("competencia", sa.String(7), nullable=False),
        sa.Column("dia_limite_interno", sa.Integer(), nullable=True),
        sa.Column("dia_limite_legal", sa.Integer(), nullable=True),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("competencia", name="uq_gestao_mit_prazos"),
    )


def downgrade() -> None:
    op.drop_table("gestao_mit_prazos")
    op.drop_table("gestao_mit_conta_tributo")
    op.drop_table("gestao_mit_codigos")
    op.drop_index("ix_gestao_validacao_itens_execucao_id", table_name="gestao_validacao_itens")
    op.drop_table("gestao_validacao_itens")
    op.drop_index("ix_gestao_validacao_execucoes_evidencia_id", table_name="gestao_validacao_execucoes")
    op.drop_table("gestao_validacao_execucoes")
    op.drop_index("ix_gestao_regras_validacao_modelo_id", table_name="gestao_regras_validacao")
    op.drop_table("gestao_regras_validacao")
    op.drop_index("ix_gestao_tipo_documento_campos_tipo_documento_id", table_name="gestao_tipo_documento_campos")
    op.drop_table("gestao_tipo_documento_campos")
    op.drop_index("ix_gestao_tipo_documento_modelo_id", table_name="gestao_tipo_documento")
    op.drop_table("gestao_tipo_documento")
