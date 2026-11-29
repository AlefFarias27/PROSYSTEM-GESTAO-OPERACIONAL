"""Central de Acesso: cobertura das regras por rota, perfis, usuários e a trava de permissão."""
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.acesso import AcessoPerfil
from app.schemas import SessionUser
from app.security.session import SESSION_COOKIE, assinar_sessao
from app.services.acesso_telas import IDS_TELAS, ROTAS

A = "/api/acesso"


def _dados(r):
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]


def _cliente(username: str, role: str = "usuario") -> TestClient:
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, assinar_sessao(SessionUser(id=9, username=username, nome=username.title(), role=role)))
    return c


def test_toda_rota_da_api_tem_regra_e_toda_regra_tem_rota():
    rotas = set()
    for r in app.routes:
        caminho = getattr(r, "path", "")
        if not caminho.startswith("/api/") or caminho.startswith("/api/auth/"):
            continue
        rotas.update(f"{m} {caminho}" for m in getattr(r, "methods", ()) if m != "HEAD")
    assert sorted(rotas - set(ROTAS)) == [], "rota sem regra em services/acesso_telas.ROTAS"
    assert sorted(set(ROTAS) - rotas) == [], "regra para rota que não existe"
    for chave, (telas, nivel) in ROTAS.items():
        assert nivel in ("ver", "editar"), chave
        if not callable(telas):
            assert set(telas) <= IDS_TELAS, chave


@pytest.fixture(scope="module")
def perfil_sistema():
    with SessionLocal() as db:
        p = AcessoPerfil(nome="Administrador", descricao="", permissoes_json='{"acesso": "editar"}', sistema=True)
        db.add(p)
        db.commit()
        return p.id


def test_admin_do_sso_ve_tudo(cliente):
    me = _dados(cliente.get(f"{A}/me"))
    assert me["admin"] is True and me["situacao"] == "ativo" and set(me["permissoes"]) == IDS_TELAS
    assert len(_dados(cliente.get(f"{A}/telas"))) == len(IDS_TELAS)


def test_sem_cadastro_fica_pendente_e_sem_acesso(cliente):
    maria = _cliente("Maria.Silva")
    r = maria.get("/api/gestao/contexto")
    assert r.status_code == 403 and "Central de Acesso" in r.json()["detail"]
    me = _dados(maria.get(f"{A}/me"))
    assert me == {"username": "maria.silva", "nome": "Maria.Silva", "admin": False, "situacao": "pendente",
                  "perfil": None, "permissoes": {}}
    assert maria.get(f"{A}/usuarios").status_code == 403
    pendentes = [u for u in _dados(cliente.get(f"{A}/usuarios")) if u["situacao"] == "pendente"]
    assert [u["username"] for u in pendentes] == ["maria.silva"] and pendentes[0]["ultimoAcesso"]
    assert maria.get("/api/gestao/registros").status_code == 403


def test_perfil_e_por_tela(cliente, perfil_sistema):
    perfis = _dados(cliente.post(f"{A}/perfis", json={"nome": "Leitura das intimações", "permissoes": {"gestao/intimacoes": "ver"}}))
    pid = next(p["id"] for p in perfis if p["nome"] == "Leitura das intimações")
    assert cliente.post(f"{A}/perfis", json={"nome": "leitura das INTIMAÇÕES"}).status_code == 422
    assert cliente.post(f"{A}/perfis", json={"nome": "X", "permissoes": {"tela-inventada": "ver"}}).status_code == 422

    usuarios = _dados(cliente.put(f"{A}/usuarios/joana", json={"nome": "Joana", "modo": "perfil", "perfilId": pid}))
    joana_u = next(u for u in usuarios if u["username"] == "joana")
    assert joana_u["perfil"] == "Leitura das intimações" and joana_u["situacao"] == "ativo"
    joana = _cliente("joana")
    assert joana.get("/api/gestao/registros").status_code == 200
    r = joana.put("/api/gestao/intimacoes/1/acompanhamento", json={"situacao": "Em análise"})
    assert r.status_code == 403 and "só pode visualizar" in r.json()["detail"]
    assert joana.get("/api/gestao/calendarios").status_code == 403

    # Por tela: editar as intimações e ver o fechamento contábil.
    _dados(cliente.put(f"{A}/usuarios/joana", json={"nome": "Joana", "modo": "tela",
                                                     "permissoes": {"gestao/intimacoes": "editar", "gestao/contabeis": "ver"}}))
    assert joana.put("/api/gestao/intimacoes/777/acompanhamento", json={"situacao": "Em análise"}).status_code == 404  # passou na trava
    assert joana.post("/api/gestao/obrigacoes", json={"nome": "X", "esfera": "Federal"}).status_code == 403
    assert joana.get("/api/gestao/balancete", params={"empresa": "1", "competencia": "2026-10"}).status_code == 503  # sem Oracle no teste
    me = _dados(joana.get(f"{A}/me"))
    assert me["permissoes"] == {"gestao/intimacoes": "editar", "gestao/contabeis": "ver"} and me["perfil"] is None

    _dados(cliente.put(f"{A}/usuarios/joana", json={"situacao": "inativo", "modo": "tela", "permissoes": {"gestao/intimacoes": "editar"}}))
    assert joana.get("/api/gestao/registros").status_code == 403
    assert cliente.put(f"{A}/usuarios/joana", json={"modo": "perfil"}).status_code == 422  # perfil obrigatório

    # Perfil em uso não sai; de fábrica não sai e não perde a Central.
    _dados(cliente.put(f"{A}/usuarios/joana", json={"modo": "perfil", "perfilId": pid}))
    assert cliente.delete(f"{A}/perfis/{pid}").status_code == 422
    assert cliente.delete(f"{A}/perfis/{perfil_sistema}").status_code == 422
    perfis = _dados(cliente.put(f"{A}/perfis/{perfil_sistema}", json={"nome": "Administrador", "permissoes": {}}))
    assert next(p for p in perfis if p["id"] == perfil_sistema)["permissoes"] == {"acesso": "editar"}
    _dados(cliente.delete(f"{A}/usuarios/joana"))
    assert all(p["usuarios"] == 0 for p in _dados(cliente.get(f"{A}/perfis")) if p["id"] == pid)
    _dados(cliente.delete(f"{A}/perfis/{pid}"))


def test_login_de_admin_por_configuracao(monkeypatch):
    monkeypatch.setattr(settings, "acesso_admins", "Joao, outro")
    assert _dados(_cliente("joao").get(f"{A}/me"))["admin"] is True
    assert _cliente("pedro").get(f"{A}/usuarios").status_code == 403
