"""Cadastro genérico de valores de lista (combobox com busca e criação inline): departamento e referência
normativa do Catálogo de Atividades, órgão das Intimações fiscais. Uma tabela só serve as três categorias (e
qualquer candidato futuro) sem precisar de nova migration. Sem carga de dados externa — semeia com os valores já
gravados hoje nesses três campos.

Revision ID: 0009_valores_lista
Revises: 0008_regime_e_empresas
Create Date: 2026-12-13
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009_valores_lista"
down_revision: Union[str, None] = "0008_regime_e_empresas"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (categoria, tabela, coluna) — usado só para o seed abaixo.
_ORIGENS = (
    ("departamento", "gestao_ativ_modelos", "departamento"),
    ("referencia_normativa", "gestao_ativ_modelos", "referencia_normativa"),
    ("orgao", "gestao_intimacoes", "orgao"),
)


def upgrade() -> None:
    op.create_table(
        "gestao_valores_lista",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("categoria", sa.String(30), nullable=False),
        sa.Column("valor", sa.String(255), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
    )

    conn = op.get_bind()
    linhas: list[dict] = []
    for categoria, tabela, coluna in _ORIGENS:
        vistos: set[str] = set()
        for (valor,) in conn.execute(sa.text(f"SELECT DISTINCT {coluna} FROM {tabela}")):
            v = (valor or "").strip()
            if v and v.lower() not in vistos:
                vistos.add(v.lower())
                linhas.append({"categoria": categoria, "valor": v})
    if linhas:
        valores_lista = sa.table("gestao_valores_lista", sa.column("categoria"), sa.column("valor"))
        op.bulk_insert(valores_lista, linhas)


def downgrade() -> None:
    op.drop_table("gestao_valores_lista")
