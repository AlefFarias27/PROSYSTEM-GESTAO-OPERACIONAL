"""Regime tributário e cadastro de empresas (grupo Focco + avulsas), para o Planejamento de Atividades.

Cria `gestao_empresas`: cadastro central de empresas (origem Focco ou avulsa), com regime tributário
cadastrado à mão (Simples Nacional / Lucro Presumido / Lucro Real). Semeia a partir das empresas já
referenciadas hoje (snapshot `empresa`/`empresa_nome` em todas as tabelas legado/Planejamento), sem chamar o
Focco ao vivo — mesmo espírito das migrations anteriores. `gestao_perfis` ganha `regime_tributario` nullable
(um perfil pode ser "o perfil oficial" de um regime; unicidade validada no service, não por constraint).

Revision ID: 0008_regime_e_empresas
Revises: 0007_gestao_vinculo_legado
Create Date: 2026-12-13
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008_regime_e_empresas"
down_revision: Union[str, None] = "0007_gestao_vinculo_legado"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Tabelas com snapshot `empresa` + `empresa_nome`. `gestao_mapeamento_legado` fica de fora: só tem `empresa`
# (sem nome) — tratada à parte abaixo.
_TABELAS_COM_EMPRESA = (
    "gestao_certificados", "gestao_processos", "gestao_intimacoes", "gestao_atividades",
    "gestao_empresa_perfis", "gestao_empresa_ativ_excecoes", "gestao_planejamento_itens", "gestao_ocorrencias",
)
_TABELAS_SO_EMPRESA = ("gestao_mapeamento_legado",)


def upgrade() -> None:
    op.create_table(
        "gestao_empresas",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("chave", sa.String(20), nullable=False, unique=True),
        sa.Column("origem", sa.String(10), nullable=False),
        sa.Column("nome", sa.String(255), nullable=False),
        sa.Column("cnpj", sa.String(18), nullable=False, server_default=""),
        sa.Column("regime_tributario", sa.String(30), nullable=True),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("obs", sa.Text(), nullable=False, server_default=""),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
    )

    # Seed: uma linha por chave de empresa já vista em qualquer tabela legado/Planejamento (snapshot do nome
    # mais recente que achar). Sem acessar o Focco — o primeiro GET /contexto depois do deploy resincroniza
    # nome/cnpj ao vivo e cadastra qualquer empresa do Focco que ainda não apareça aqui.
    conn = op.get_bind()
    linhas: dict[str, str] = {}
    for tabela in _TABELAS_COM_EMPRESA:
        for chave, nome in conn.execute(sa.text(f"SELECT DISTINCT empresa, empresa_nome FROM {tabela}")):
            if chave and chave not in linhas:
                linhas[chave] = nome or ""
    for tabela in _TABELAS_SO_EMPRESA:
        for (chave,) in conn.execute(sa.text(f"SELECT DISTINCT empresa FROM {tabela}")):
            if chave and chave not in linhas:
                linhas[chave] = ""
    if linhas:
        empresas = sa.table(
            "gestao_empresas", sa.column("chave"), sa.column("origem"), sa.column("nome"), sa.column("cnpj"),
        )
        op.bulk_insert(empresas, [{"chave": c, "origem": "focco", "nome": n, "cnpj": ""} for c, n in linhas.items()])

    with op.batch_alter_table("gestao_perfis") as batch:
        batch.add_column(sa.Column("regime_tributario", sa.String(30), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("gestao_perfis") as batch:
        batch.drop_column("regime_tributario")
    op.drop_table("gestao_empresas")
