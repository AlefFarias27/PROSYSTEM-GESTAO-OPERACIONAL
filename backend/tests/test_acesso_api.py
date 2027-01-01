"""Central de Acesso: cobertura das regras por rota, perfis, usuários e a trava de permissão."""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.acesso import AcessoPerfil
from app.schemas import SessionUser
from app.security.session import SESSION_COOKIE, assinar_sessao
from app.services.acesso_telas import IDS_TELAS, ROTAS, TELAS

A = "/api/acesso"

# backend/tests/test_acesso_api.py -> backend -> raiz do monorepo (exige montar o repo inteiro no container
# de teste, não só backend/ — ver comando em CLAUDE.md).
_UTILITARIOS_TS = Path(__file__).resolve().parents[2] / "frontend/src/components/layout/utilitarios.ts"


def _abas_do_frontend() -> dict[str, str]:
    """rota -> tela de cada aba declarada em UTILITARIOS (utilitarios.ts) — parsing simples (regex por
    bloco `{ ... }`), não um parser de TypeScript de verdade, mas suficiente pro formato fixo do arquivo."""
    if not _UTILITARIOS_TS.exists():
        pytest.skip(f"{_UTILITARIOS_TS} não encontrado — rode o pytest com o monorepo inteiro montado")
    texto = _UTILITARIOS_TS.read_text(encoding="utf-8")
    abas = {}
    for bloco in re.findall(r"\{\s*rota:.*?\},", texto, re.S):
        rota = re.search(r"rota:\s*'([^']+)'", bloco)
        tela = re.search(r"tela:\s*'([^']+)'", bloco)
        if rota and tela:
            abas[rota.group(1)] = tela.group(1)
    return abas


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


def test_toda_aba_do_frontend_tem_tela_cadastrada_no_backend():
    abas = _abas_do_frontend()
    assert abas, "não achou nenhuma aba em utilitarios.ts — regex desatualizada pro formato do arquivo?"
    for rota, tela in abas.items():
        assert tela in IDS_TELAS, f"aba '{rota}' usa a tela '{tela}', que não existe em acesso_telas.TELAS"


def test_toda_tela_de_utilitario_do_backend_tem_aba_no_frontend():
    """Reproduz o bug do Vínculos: `utilitarios/gestao/vinculos` estava em acesso_telas.TELAS e em ROTAS, mas
    sem aba correspondente em utilitarios.ts — a rota caía no id do módulo (`telaDaRota()`), que não é uma
    tela válida, e ficava bloqueada pra todo mundo, inclusive admin. Cobre qualquer tela nova de Utilitários
    (prefixo "utilitarios/") esquecida no front."""
    telas_com_aba = set(_abas_do_frontend().values())
    for tela_id, nome, _grupo in TELAS:
        if tela_id.startswith("utilitarios/"):
            assert tela_id in telas_com_aba, (
                f"tela '{tela_id}' ({nome}) está em acesso_telas.TELAS mas nenhuma aba de utilitarios.ts "
                "usa esse id — a rota fica bloqueada pra todo mundo (ver telaDaRota() em menu.ts)"
            )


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
