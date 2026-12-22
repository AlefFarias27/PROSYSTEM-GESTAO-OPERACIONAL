"""Planejamento de Atividades — Fase 1: catálogo canônico de atividades, perfis de empresa e exceções
pontuais. Estende `gestao_calendarios` com `base_calendario_id`/`jurisdicao` (calendário em camadas). Sem
carga de dados — o catálogo é cadastrado em Utilitários › Gestão Operacional › Catálogo/Perfis.

Revision ID: 0004_gestao_catalogo_atividades
Revises: 0003_gestao_operacional
Create Date: 2026-11-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_gestao_catalogo_atividades"
down_revision: Union[str, None] = "0003_gestao_operacional"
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


def _sobrescrita_tristate() -> list[sa.Column]:
    """Bloco de campos de sobrescrita nullable, comum a `gestao_perfil_atividades`/`gestao_empresa_ativ_excecoes`:
    NULL = não sobrescrito nesta camada (herda); presente = decisão explícita desta camada."""
    return [
        sa.Column("aplicavel", sa.Boolean(), nullable=True),
        sa.Column("periodicidade", sa.String(20), nullable=True),
        sa.Column("regra_interna_json", sa.Text(), nullable=True),
        sa.Column("regra_legal_json", sa.Text(), nullable=True),
        sa.Column("deslocamento_mes_legal", sa.Integer(), nullable=True),
        sa.Column("deslocamento_mes_interno", sa.Integer(), nullable=True),
        sa.Column("calendario_interno_id", sa.String(40), sa.ForeignKey("gestao_calendarios.id"), nullable=True),
        sa.Column("calendario_legal_id", sa.String(40), sa.ForeignKey("gestao_calendarios.id"), nullable=True),
        sa.Column("responsavel_padrao", sa.String(255), nullable=True),
        sa.Column("revisor_padrao", sa.String(255), nullable=True),
        sa.Column("revisao_obrigatoria", sa.Boolean(), nullable=True),
        sa.Column("evidencia_obrigatoria", sa.Boolean(), nullable=True),
    ]


def upgrade() -> None:
    with op.batch_alter_table("gestao_calendarios") as batch:
        batch.add_column(sa.Column("base_calendario_id", sa.String(40), nullable=True))
        batch.add_column(sa.Column("jurisdicao", sa.String(30), nullable=False, server_default=""))
        batch.create_foreign_key("fk_gestao_calendarios_base_calendario_id", "gestao_calendarios",
                                  ["base_calendario_id"], ["id"])

    op.create_table(
        "gestao_ativ_modelos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("codigo", sa.String(40), nullable=False, unique=True),
        sa.Column("nome", sa.String(200), nullable=False),
        sa.Column("descricao", sa.Text(), nullable=False, server_default=""),
        sa.Column("departamento", sa.String(60), nullable=False, server_default=""),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("periodicidade", sa.String(20), nullable=False),
        sa.Column("regra_interna_json", sa.Text(), nullable=True),
        sa.Column("regra_legal_json", sa.Text(), nullable=True),
        sa.Column("deslocamento_mes_legal", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("deslocamento_mes_interno", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("calendario_interno_id", sa.String(40), sa.ForeignKey("gestao_calendarios.id"), nullable=True),
        sa.Column("calendario_legal_id", sa.String(40), sa.ForeignKey("gestao_calendarios.id"), nullable=True),
        sa.Column("responsavel_padrao", sa.String(255), nullable=False, server_default=""),
        sa.Column("revisor_padrao", sa.String(255), nullable=False, server_default=""),
        sa.Column("revisao_obrigatoria", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("evidencia_obrigatoria", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("referencia_normativa", sa.Text(), nullable=False, server_default=""),
        sa.Column("vinculo_modulo_legado", sa.String(30), nullable=False, server_default=""),
        sa.Column("vigencia_inicio", sa.String(10), nullable=False, server_default=""),
        sa.Column("vigencia_fim", sa.String(10), nullable=False, server_default=""),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default="1"),
        *_auditoria(),
    )
    op.create_table(
        "gestao_ativ_checklist_itens",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("modelo_id", sa.Integer(), sa.ForeignKey("gestao_ativ_modelos.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("ordem", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("texto", sa.String(300), nullable=False),
        sa.Column("obrigatorio", sa.Boolean(), nullable=False, server_default="1"),
    )
    op.create_table(
        "gestao_ativ_dependencias",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("modelo_id", sa.Integer(), sa.ForeignKey("gestao_ativ_modelos.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("depende_de_modelo_id", sa.Integer(), sa.ForeignKey("gestao_ativ_modelos.id", ondelete="CASCADE"), nullable=False),
        sa.Column("obrigatoria", sa.Boolean(), nullable=False, server_default="1"),
        sa.UniqueConstraint("modelo_id", "depende_de_modelo_id", name="uq_gestao_ativ_dependencias"),
    )
    op.create_table(
        "gestao_perfis",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("codigo", sa.String(40), nullable=False, unique=True),
        sa.Column("nome", sa.String(160), nullable=False),
        sa.Column("descricao", sa.Text(), nullable=False, server_default=""),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default="1"),
        *_auditoria(),
    )
    op.create_table(
        "gestao_perfil_atividades",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("perfil_id", sa.Integer(), sa.ForeignKey("gestao_perfis.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("modelo_id", sa.Integer(), sa.ForeignKey("gestao_ativ_modelos.id"), nullable=False, index=True),
        *_sobrescrita_tristate(),
        *_auditoria(),
        sa.UniqueConstraint("perfil_id", "modelo_id", name="uq_gestao_perfil_atividades"),
    )
    op.create_table(
        "gestao_empresa_perfis",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        *_empresa(),
        sa.Column("perfil_id", sa.Integer(), sa.ForeignKey("gestao_perfis.id"), nullable=False, index=True),
        sa.Column("vigencia_inicio", sa.String(10), nullable=False, server_default=""),
        sa.Column("vigencia_fim", sa.String(10), nullable=False, server_default=""),
        *_auditoria(),
        sa.UniqueConstraint("empresa", "perfil_id", "vigencia_inicio", name="uq_gestao_empresa_perfis"),
    )
    op.create_table(
        "gestao_empresa_ativ_excecoes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        *_empresa(),
        sa.Column("modelo_id", sa.Integer(), sa.ForeignKey("gestao_ativ_modelos.id"), nullable=False, index=True),
        *_sobrescrita_tristate(),
        sa.Column("vigencia_inicio", sa.String(10), nullable=False, server_default=""),
        sa.Column("vigencia_fim", sa.String(10), nullable=False, server_default=""),
        sa.Column("motivo", sa.Text(), nullable=False, server_default=""),
        *_auditoria(),
        sa.UniqueConstraint("empresa", "modelo_id", "vigencia_inicio", name="uq_gestao_empresa_ativ_excecoes"),
    )


def downgrade() -> None:
    for t in ("gestao_empresa_ativ_excecoes", "gestao_empresa_perfis", "gestao_perfil_atividades", "gestao_perfis",
              "gestao_ativ_dependencias", "gestao_ativ_checklist_itens", "gestao_ativ_modelos"):
        op.drop_table(t)
    with op.batch_alter_table("gestao_calendarios") as batch:
        batch.drop_constraint("fk_gestao_calendarios_base_calendario_id", type_="foreignkey")
        batch.drop_column("jurisdicao")
        batch.drop_column("base_calendario_id")
