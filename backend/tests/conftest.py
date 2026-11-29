"""Fixtures dos testes: SQLite em memória + cliente já autenticado.

O DATABASE_URL precisa estar definido ANTES de importar `app` (o engine é criado
no import). As tabelas são criadas direto do metadata (sem Alembic).
"""
import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ.setdefault("SESSION_SECRET", "segredo-so-para-testes")

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401  (registra as tabelas em Base.metadata)
from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas import SessionUser  # noqa: E402
from app.security.session import SESSION_COOKIE, assinar_sessao  # noqa: E402

Base.metadata.create_all(engine)

FIXTURES = Path(__file__).parent / "fixtures"
USUARIO_TESTE = SessionUser(id=1, username="tester", nome="Testador", role="admin")


@pytest.fixture(scope="session")
def cliente() -> TestClient:
    """Cliente com cookie de sessão válido (passa pelo gate)."""
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, assinar_sessao(USUARIO_TESTE))
    return c


@pytest.fixture
def cliente_sem_sessao() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="session")
def amostra_view() -> Path:
    """Saída da view do Focco para os testes: {colunas: FIELDS, linhas: [[...], ...]}."""
    return FIXTURES / "movimento_amostra.json"
