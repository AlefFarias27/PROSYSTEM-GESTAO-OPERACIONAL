"""Cadastro genérico de valores de lista (combobox com busca e criação inline): criar, reaproveitar nome
duplicado em vez de duplicar, excluir sem uso (remove de verdade), excluir em uso (bloqueia e orienta
inativar), inativar/reativar via PUT, categoria fora do Literal rejeitada, e a regra de acesso por categoria
(`orgao` exige Cadastros; `departamento`/`referencia_normativa` exigem Catálogo/Perfis)."""
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.schemas import SessionUser
from app.schemas_gestao import EmpresaGestao
from app.security.session import SESSION_COOKIE, assinar_sessao
from app.services import focco_service
from app.services import gestao_service as svc

B = "/api/gestao/listas"
EMPRESAS = [EmpresaGestao(chave="9001", nome="INDUSTRIA EXEMPLO LTDA", cnpj="00.000.000/0001-00", empresas=[9001])]


def _dados(r):
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]


def _cliente(username: str) -> TestClient:
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, assinar_sessao(SessionUser(id=9, username=username, nome=username.title(), role="usuario")))
    return c


@pytest.fixture
def focco(monkeypatch):
    monkeypatch.setattr(svc, "empresas_focco", lambda: EMPRESAS)
    monkeypatch.setattr(focco_service, "plano", lambda atualizar=False: [])
    for campo, valor in (("focco_host", "oracle-teste"), ("focco_service_name", "teste"),
                         ("focco_username", "consulta"), ("focco_password", "segredo")):
        monkeypatch.setattr(settings, campo, valor)


@pytest.fixture(scope="module")
def jessica(cliente):
    """Gestora: edita Cadastros, Catálogo e Perfis."""
    permissoes = {t: "editar" for t in ("gestao", "utilitarios/gestao/cadastros", "utilitarios/gestao/catalogo",
                                        "utilitarios/gestao/perfis")}
    _dados(cliente.put("/api/acesso/usuarios/jessica-lst", json={"nome": "Jéssica", "modo": "tela", "permissoes": permissoes}))
    return _cliente("jessica-lst")


@pytest.fixture(scope="module")
def sandy(cliente):
    """Só opera as telas operacionais — sem editar Cadastros nem Catálogo/Perfis."""
    permissoes = {"gestao": "editar"}
    _dados(cliente.put("/api/acesso/usuarios/sandy-lst", json={"nome": "Sandy", "modo": "tela", "permissoes": permissoes}))
    return _cliente("sandy-lst")


def test_criar_valor_e_listar(jessica):
    v = _dados(jessica.post(f"{B}/departamento", json={"valor": "Fiscal LST-1", "ativo": True}))
    assert v["categoria"] == "departamento" and v["valor"] == "Fiscal LST-1" and v["ativo"] is True
    lista = _dados(jessica.get(f"{B}/departamento"))
    assert any(x["id"] == v["id"] for x in lista)


def test_criar_valor_duplicado_case_insensitive_reaproveita(jessica):
    v1 = _dados(jessica.post(f"{B}/departamento", json={"valor": "Societário LST-2", "ativo": True}))
    v2 = _dados(jessica.post(f"{B}/departamento", json={"valor": "SOCIETÁRIO lst-2", "ativo": True}))
    assert v1["id"] == v2["id"]
    lista = _dados(jessica.get(f"{B}/departamento"))
    assert sum(1 for x in lista if x["id"] == v1["id"]) == 1


def test_editar_valor(jessica):
    v = _dados(jessica.post(f"{B}/departamento", json={"valor": "Pessoal LST-3", "ativo": True}))
    editado = _dados(jessica.put(f"{B}/departamento/{v['id']}", json={"valor": "Pessoal LST-3 (DP)", "ativo": True}))
    assert editado["valor"] == "Pessoal LST-3 (DP)"


def test_excluir_sem_uso_remove_de_verdade(jessica):
    v = _dados(jessica.post(f"{B}/departamento", json={"valor": "Nunca Usado LST-4", "ativo": True}))
    assert jessica.delete(f"{B}/departamento/{v['id']}").status_code == 200
    lista = _dados(jessica.get(f"{B}/departamento"))
    assert not any(x["id"] == v["id"] for x in lista)


def test_excluir_em_uso_bloqueia_e_inativar_funciona(jessica, focco):
    v = _dados(jessica.post(f"{B}/departamento", json={"valor": "Em Uso LST-5", "ativo": True}))
    _dados(jessica.post("/api/gestao/atividades-modelo", json={
        "nome": "Atividade LST-5", "descricao": "", "departamento": "Em Uso LST-5", "tipo": "interna",
        "periodicidade": "mensal", "regraInterna": {"tipo": "dia_util_mes", "n": 5, "aPartirDo": "inicio"},
        "regraLegal": None, "deslocamentoMesLegal": 0, "deslocamentoMesInterno": 0, "calendarioInternoId": None,
        "calendarioLegalId": None, "responsavelPadrao": "", "revisorPadrao": "", "revisaoObrigatoria": False,
        "evidenciaObrigatoria": False, "referenciaNormativa": "", "vinculoModuloLegado": "", "vigenciaInicio": "",
        "vigenciaFim": "", "ativo": True, "checklist": [], "dependencias": [],
    }))

    r = jessica.delete(f"{B}/departamento/{v['id']}")
    assert r.status_code == 422 and "inativ" in r.json()["detail"].lower()

    inativado = _dados(jessica.put(f"{B}/departamento/{v['id']}", json={"valor": v["valor"], "ativo": False}))
    assert inativado["ativo"] is False
    reativado = _dados(jessica.put(f"{B}/departamento/{v['id']}", json={"valor": v["valor"], "ativo": True}))
    assert reativado["ativo"] is True


def test_categoria_fora_do_literal_e_422(jessica):
    assert jessica.get(f"{B}/categoria-inexistente").status_code == 422


def test_orgao_exige_cadastros_departamento_exige_catalogo(jessica, sandy):
    # Sandy só edita a tela operacional "gestao" — não tem Cadastros nem Catálogo/Perfis.
    assert sandy.get(f"{B}/orgao").status_code == 403
    assert sandy.get(f"{B}/departamento").status_code == 403
    # Jéssica tem as duas.
    assert jessica.get(f"{B}/orgao").status_code == 200
    assert jessica.get(f"{B}/departamento").status_code == 200
