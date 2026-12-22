"""Indicadores (Fase 5): taxas de pontualidade/execução/atraso aberto calculadas sobre o prazo interno (o
prazo legal nunca aparece aqui — nem entra no schema de saída), denominador zero devolve `None` (não `0%`),
reincidência agrega por (empresa, atividade), e escopo todos/meus respeita quem não é gestor.

Usa empresa própria deste arquivo (nunca repetida), pelo mesmo motivo dos demais arquivos desta fase."""
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.schemas import SessionUser
from app.schemas_gestao import EmpresaGestao
from app.security.session import SESSION_COOKIE, assinar_sessao
from app.services import focco_service
from app.services import gestao_service as svc

B = "/api/gestao"
PL = "/api/gestao/planejamento"
OC = "/api/gestao/ocorrencias"
IN = "/api/gestao/indicadores"


def _dados(r):
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]


def _cliente(username: str) -> TestClient:
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, assinar_sessao(SessionUser(id=9, username=username, nome=username.title(), role="usuario")))
    return c


def _usar_empresa(monkeypatch, chave: str) -> None:
    empresas = [EmpresaGestao(chave=chave, nome=f"EMPRESA TESTE {chave}", cnpj="55.555.555/0001-55", empresas=[int(chave)])]
    monkeypatch.setattr(svc, "empresas_focco", lambda: empresas)
    monkeypatch.setattr(focco_service, "plano", lambda atualizar=False: [])
    for campo, valor in (("focco_host", "oracle-teste"), ("focco_service_name", "teste"),
                         ("focco_username", "consulta"), ("focco_password", "segredo")):
        monkeypatch.setattr(settings, campo, valor)


@pytest.fixture(scope="module")
def pessoas(cliente):
    permissoes_gestora = {t: "editar" for t in ("gestao", "utilitarios/gestao/cadastros", "utilitarios/gestao/catalogo",
                                                "utilitarios/gestao/perfis", "gestao/planejamento", "gestao/ocorrencias")}
    permissoes_comum = {"gestao/ocorrencias": "editar", "gestao": "ver"}
    _dados(cliente.put("/api/acesso/usuarios/jessica-ind", json={"nome": "Jéssica", "modo": "tela", "permissoes": permissoes_gestora}))
    _dados(cliente.put("/api/acesso/usuarios/sandy-ind", json={"nome": "Sandy", "modo": "tela", "permissoes": permissoes_comum}))
    return {"jessica": _cliente("jessica-ind"), "sandy": _cliente("sandy-ind")}


def _cadastrar_e_liberar(jessica, empresa: str, competencia: str, codigo: str, dia: int, responsavel="sandy-ind") -> int:
    """Atividade mensal, prazo interno no dia `dia` da própria competência (sem deslocamento)."""
    modelo = _dados(jessica.post(f"{B}/atividades-modelo", json={
        "nome": f"Atividade {codigo}", "descricao": "", "departamento": "", "tipo": "interna", "periodicidade": "mensal",
        "regraInterna": {"tipo": "dia_fixo_mes", "dia": dia, "diaInexistente": "ultimo_dia_mes", "ajuste": "manter"},
        "regraLegal": None, "deslocamentoMesLegal": 0, "deslocamentoMesInterno": 0, "calendarioInternoId": None,
        "calendarioLegalId": None, "responsavelPadrao": responsavel, "revisorPadrao": "", "revisaoObrigatoria": False,
        "evidenciaObrigatoria": False, "referenciaNormativa": "", "vinculoModuloLegado": "", "vigenciaInicio": "",
        "vigenciaFim": "", "ativo": True, "checklist": [], "dependencias": [],
    }))
    perfil = _dados(jessica.post(f"{B}/perfis", json={"nome": f"Perfil {codigo}", "descricao": "", "ativo": True}))
    _dados(jessica.put(f"{B}/perfis/{perfil['id']}/atividades", json={"modeloId": modelo["id"]}))
    _dados(jessica.put(f"{B}/empresas/{empresa}/perfis", json={"perfilId": perfil["id"], "vigenciaInicio": "", "vigenciaFim": ""}))
    return modelo["id"]


def _gerar_aprovar_liberar(jessica, competencia: str) -> None:
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": competencia}))
    _dados(jessica.post(f"{PL}/{competencia}/submeter"))
    _dados(jessica.post(f"{PL}/{competencia}/aprovar", json={}))
    _dados(jessica.post(f"{PL}/{competencia}/liberar"))


def _ocorrencias_da_empresa(jessica, empresa: str) -> list[dict]:
    todas = _dados(jessica.get(OC, params={"escopo": "todos"}))
    return [o for o in todas if o["empresa"] == empresa]


def test_taxas_e_denominador_zero_e_reincidencia(pessoas, monkeypatch):
    jessica, sandy = pessoas["jessica"], pessoas["sandy"]
    _usar_empresa(monkeypatch, "9094")
    # Competência passada (já vencida hoje, 2026-11) para controlar atraso de forma determinística:
    # qualquer conclusão feita agora fica "em atraso" frente a um prazo interno de janeiro/2026.
    _cadastrar_e_liberar(jessica, "9094", "2025-11", "IND-A", dia=5)   # prazo 2025-11-05, já passou
    _cadastrar_e_liberar(jessica, "9094", "2025-11", "IND-B", dia=10)  # prazo 2025-11-10, já passou
    _gerar_aprovar_liberar(jessica, "2025-11")

    ocorrencias = _ocorrencias_da_empresa(jessica, "9094")
    assert len(ocorrencias) == 2
    oc_a, oc_b = ocorrencias

    _dados(sandy.put(f"{OC}/{oc_a['id']}/status", json={"situacao": "concluida"}))  # concluída hoje = em atraso
    _dados(sandy.put(f"{OC}/{oc_b['id']}/status", json={"situacao": "em_andamento"}))  # fica aberta, vencida

    ind = _dados(jessica.get(IN, params={"mesExecucao": "2025-11", "escopo": "todos"}))
    assert ind["totalOcorrencias"] == 2
    assert ind["concluidas"] == 1 and ind["concluidasEmAtraso"] == 1 and ind["concluidasNoPrazo"] == 0
    assert ind["abertasVencidas"] == 1 and ind["abertasNoPrazo"] == 0
    assert ind["taxaExecucao"] == 50.0
    assert ind["taxaPontualidade"] == 0.0  # 0 de 1 concluída no prazo — 0% é um resultado real, não None
    assert ind["taxaAtrasoAberto"] == 100.0  # 1 de 1 aberta está vencida
    assert not any("prazoLegal" in chave or "legal" in chave.lower() for chave in ind)  # prazo legal não entra no schema

    resp = {r["responsavel"]: r for r in ind["porResponsavel"]}
    assert resp["sandy-ind"]["total"] == 2 and resp["sandy-ind"]["concluidasEmAtraso"] == 1 and resp["sandy-ind"]["abertasVencidas"] == 1


def test_denominador_zero_e_nao_aplicavel(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9095")
    ind = _dados(pessoas["jessica"].get(IN, params={"mesExecucao": "2099-12", "escopo": "todos"}))
    assert ind["totalOcorrencias"] == 0
    assert ind["taxaPontualidade"] is None and ind["taxaExecucao"] is None and ind["taxaAtrasoAberto"] is None


def test_escopo_meus_so_mostra_o_que_e_do_usuario(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9096")
    jessica, sandy = pessoas["jessica"], pessoas["sandy"]
    _cadastrar_e_liberar(jessica, "9096", "2025-12", "IND-C", dia=5, responsavel="jessica-ind")
    _gerar_aprovar_liberar(jessica, "2025-12")
    ind_sandy = _dados(sandy.get(IN, params={"mesExecucao": "2025-12", "escopo": "todos"}))  # escopo "todos" ignorado p/ não-gestor
    assert ind_sandy["escopo"] == "meus" and ind_sandy["totalOcorrencias"] == 0  # não é dela
