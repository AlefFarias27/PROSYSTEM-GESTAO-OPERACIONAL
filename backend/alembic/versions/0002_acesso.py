"""acesso: Central de Acesso (perfis e usuários)

- acesso_perfis / acesso_usuarios: o que cada login do SSO vê ou edita. Carga: quatro perfis
  (Administrador de fábrica + Consulta, Gestor e Operacional). Quem não tem cadastro fica sem acesso;
  papéis/logins de ACESSO_PAPEIS_ADMIN e ACESSO_ADMINS entram como administrador.
- Gestor da Gestão Operacional = quem EDITA a tela de Cadastros (`utilitarios/gestao/cadastros`): vê todos
  os registros e cadastra; os demais veem só os registros em que são o responsável.

Revision ID: 0002_acesso
Revises: 0001_init
Create Date: 2026-11-24
"""
import json
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_acesso"
down_revision: Union[str, None] = "0001_init"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Congelado aqui (migração não importa o código da app): telas de services/acesso_telas.py em 11/2026.
OPERACIONAIS = ["gestao", "gestao/contabeis", "gestao/certificados", "gestao/fiscais", "gestao/tramita", "gestao/intimacoes"]
CADASTROS = ["utilitarios/gestao/cadastros", "utilitarios/gestao/calendario"]
TELAS = OPERACIONAIS + CADASTROS + ["acesso"]
_SEM_ACESSO = [t for t in TELAS if t != "acesso"]
PERFIS = [
    ("Administrador", "Tudo, inclusive a Central de Acesso.", {t: "editar" for t in TELAS}, True),
    ("Consulta", "Visualiza todas as telas, sem alterar nada.", {t: "ver" for t in _SEM_ACESSO}, False),
    ("Gestor", "Gestor da Gestão Operacional: vê todos os registros, cadastra e mantém as regras.",
     {t: "editar" for t in _SEM_ACESSO}, False),
    ("Operacional", "Responsável: vê e atualiza só os registros e as contas em que é o responsável.",
     {t: "editar" for t in OPERACIONAIS}, False),
]


def upgrade() -> None:
    perfis = op.create_table(
        "acesso_perfis",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("nome", sa.String(80), nullable=False, unique=True),
        sa.Column("descricao", sa.Text(), nullable=False, server_default=""),
        sa.Column("permissoes_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("sistema", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
    )
    op.create_table(
        "acesso_usuarios",
        sa.Column("username", sa.String(255), primary_key=True),
        sa.Column("nome", sa.String(255), nullable=False, server_default=""),
        sa.Column("email", sa.String(255), nullable=False, server_default=""),
        sa.Column("situacao", sa.String(20), nullable=False, server_default="pendente"),
        sa.Column("modo", sa.String(10), nullable=False, server_default="perfil"),
        sa.Column("perfil_id", sa.Integer(), sa.ForeignKey("acesso_perfis.id", ondelete="SET NULL"), nullable=True),
        sa.Column("permissoes_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("ultimo_acesso", sa.DateTime(timezone=True), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("alterado_por", sa.String(255), nullable=False, server_default=""),
    )
    op.bulk_insert(perfis, [
        {"nome": n, "descricao": d, "permissoes_json": json.dumps(p), "sistema": s, "alterado_por": "(instalação)"}
        for n, d, p, s in PERFIS
    ])


def downgrade() -> None:
    op.drop_table("acesso_usuarios")
    op.drop_table("acesso_perfis")
