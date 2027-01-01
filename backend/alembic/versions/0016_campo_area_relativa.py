"""Campo de tipo de documento mapeado por seleção de quadro (rótulo + valor em várias linhas,
`captura="area"`): a área do valor fica como deslocamento relativo à posição do rótulo, não como
tolerância de distância fixa.

Revision ID: 0016_campo_area_relativa
Revises: 0015_mit_seed
Create Date: 2026-12-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0016_campo_area_relativa"
down_revision: Union[str, None] = "0015_mit_seed"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "gestao_tipo_documento_campos",
        sa.Column("area_relativa_json", sa.Text(), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("gestao_tipo_documento_campos", "area_relativa_json")
