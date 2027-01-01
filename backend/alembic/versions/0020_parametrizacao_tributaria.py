"""Parametrização tributária por empresa e exercício: regime (tributação do lucro/PIS-COFINS, mesmo domínio
oficial do campo `DadosIniciais` do MIT) com histórico por vigência, catálogo global de código de receita
esperado por tributo/regime (checagem secundária do motor de validação) e exceção pontual por empresa.

Revision ID: 0020_parametrizacao_tributaria
Revises: 0019_estabelecimento_por_modelo
Create Date: 2026-12-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0020_parametrizacao_tributaria"
down_revision: Union[str, None] = "0019_estabelecimento_por_modelo"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (tributo, tributacao_lucro, enquadramento, momento_apuracao, codigo)
_CODIGOS_IRPJ_CSLL = [
    ("IRPJ", "1", "obrigatorio", "estimativa_mensal", "2362"),
    ("CSLL", "1", "obrigatorio", "estimativa_mensal", "2484"),
    ("IRPJ", "1", "opcao", "estimativa_mensal", "5993"),
    ("CSLL", "1", "opcao", "estimativa_mensal", "2484"),
    ("IRPJ", "1", "obrigatorio", "ajuste_anual", "2430"),
    ("CSLL", "1", "obrigatorio", "ajuste_anual", "6773"),
    ("IRPJ", "1", "opcao", "ajuste_anual", "2456"),
    ("CSLL", "1", "opcao", "ajuste_anual", "6773"),
    ("IRPJ", "2", "obrigatorio", "", "0220"),
    ("CSLL", "2", "obrigatorio", "", "6012"),
    ("IRPJ", "2", "opcao", "", "3373"),
    ("CSLL", "2", "opcao", "", "6012"),
    ("IRPJ", "3", "", "", "2089"),
    ("CSLL", "3", "", "", "2372"),
]
# (tributo, regime_pis_cofins, codigo)
_CODIGOS_PIS_COFINS = [
    ("PIS", "1", "691201"),
    ("COFINS", "1", "585601"),
    ("PIS", "2", "8109"),
    ("COFINS", "2", "2172"),
]


def upgrade() -> None:
    op.create_table(
        "gestao_empresa_parametrizacao_tributaria",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("empresa", sa.String(20), nullable=False),
        sa.Column("empresa_nome", sa.String(255), nullable=False, server_default=""),
        sa.Column("cnpj", sa.String(20), nullable=False, server_default=""),
        sa.Column("ano_calendario", sa.Integer(), nullable=False),
        sa.Column("tributacao_lucro", sa.String(2), nullable=False),
        sa.Column("enquadramento_lucro_real", sa.String(20), nullable=False, server_default=""),
        sa.Column("regime_pis_cofins", sa.String(2), nullable=False),
        sa.Column("vigencia_inicio", sa.String(7), nullable=False),
        sa.Column("vigencia_fim", sa.String(7), nullable=False, server_default=""),
        sa.Column("observacoes", sa.Text(), nullable=False, server_default=""),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("empresa", "vigencia_inicio", name="uq_gestao_empresa_parametrizacao_tributaria"),
    )
    op.create_index(
        "ix_gestao_empresa_parametrizacao_tributaria_empresa",
        "gestao_empresa_parametrizacao_tributaria", ["empresa"],
    )

    op.create_table(
        "gestao_codigos_receita",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tributo", sa.String(10), nullable=False),
        sa.Column("tributacao_lucro", sa.String(2), nullable=False, server_default=""),
        sa.Column("enquadramento_lucro_real", sa.String(20), nullable=False, server_default=""),
        sa.Column("momento_apuracao", sa.String(20), nullable=False, server_default=""),
        sa.Column("regime_pis_cofins", sa.String(2), nullable=False, server_default=""),
        sa.Column("codigo", sa.String(20), nullable=False),
        sa.Column("vigencia_inicio", sa.String(7), nullable=False, server_default=""),
        sa.Column("vigencia_fim", sa.String(7), nullable=False, server_default=""),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint(
            "tributo", "tributacao_lucro", "enquadramento_lucro_real", "momento_apuracao", "regime_pis_cofins",
            "vigencia_inicio", name="uq_gestao_codigos_receita",
        ),
    )

    op.create_table(
        "gestao_empresa_codigo_receita_excecoes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("empresa", sa.String(20), nullable=False),
        sa.Column("empresa_nome", sa.String(255), nullable=False, server_default=""),
        sa.Column("tributo", sa.String(10), nullable=False),
        sa.Column("codigo", sa.String(20), nullable=False),
        sa.Column("vigencia_inicio", sa.String(7), nullable=False, server_default=""),
        sa.Column("vigencia_fim", sa.String(7), nullable=False, server_default=""),
        sa.Column("motivo", sa.Text(), nullable=False),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint("empresa", "tributo", "vigencia_inicio", name="uq_gestao_empresa_codigo_receita_excecoes"),
    )
    op.create_index(
        "ix_gestao_empresa_codigo_receita_excecoes_empresa",
        "gestao_empresa_codigo_receita_excecoes", ["empresa"],
    )

    codigos = sa.table(
        "gestao_codigos_receita", sa.column("tributo"), sa.column("tributacao_lucro"),
        sa.column("enquadramento_lucro_real"), sa.column("momento_apuracao"), sa.column("regime_pis_cofins"),
        sa.column("codigo"), sa.column("vigencia_inicio"), sa.column("ativo"), sa.column("alterado_por"),
    )
    op.bulk_insert(codigos, [
        {"tributo": tributo, "tributacao_lucro": tl, "enquadramento_lucro_real": enq, "momento_apuracao": momento,
         "regime_pis_cofins": "", "codigo": codigo, "vigencia_inicio": "2025-01", "ativo": True,
         "alterado_por": "(instalação)"}
        for tributo, tl, enq, momento, codigo in _CODIGOS_IRPJ_CSLL
    ] + [
        {"tributo": tributo, "tributacao_lucro": "", "enquadramento_lucro_real": "", "momento_apuracao": "",
         "regime_pis_cofins": rpc, "codigo": codigo, "vigencia_inicio": "2025-01", "ativo": True,
         "alterado_por": "(instalação)"}
        for tributo, rpc, codigo in _CODIGOS_PIS_COFINS
    ])


def downgrade() -> None:
    op.drop_table("gestao_empresa_codigo_receita_excecoes")
    op.drop_table("gestao_codigos_receita")
    op.drop_table("gestao_empresa_parametrizacao_tributaria")
