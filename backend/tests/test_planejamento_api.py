"""Planejamento mensal · De Acordo (Fase 2): geração idempotente da prévia, mês correto com deslocamento,
validações bloqueantes antes da aprovação, ciclo completo submeter → aprovar → liberar (criando as
ocorrências só na liberação), devolver → em_ajuste → nova submissão, e versão complementar pós-aprovação.

Cada teste usa uma empresa fictícia PRÓPRIA (nunca repetida neste arquivo nem usada em test_catalogo_api.py):
o banco SQLite é compartilhado por toda a sessão de testes, e atividades mensais cadastradas noutro teste
(ou noutro arquivo) se aplicariam a qualquer mês de qualquer empresa que já tiveram vinculada — isolar por
empresa evita que a contagem de itens da prévia dependa da ordem de execução dos testes.
"""
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.gestao_planejamento import GestaoOcorrencia
from app.schemas import SessionUser
from app.schemas_gestao import EmpresaGestao
from app.security.session import SESSION_COOKIE, assinar_sessao
from app.services import focco_service
from app.services import gestao_service as svc

B = "/api/gestao"
PL = "/api/gestao/planejamento"


def _dados(r):
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]


def _cliente(username: str) -> TestClient:
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, assinar_sessao(SessionUser(id=9, username=username, nome=username.title(), role="usuario")))
    return c


def _usar_empresa(monkeypatch, chave: str) -> None:
    empresas = [EmpresaGestao(chave=chave, nome=f"EMPRESA TESTE {chave}", cnpj="22.222.222/0001-22", empresas=[int(chave)])]
    monkeypatch.setattr(svc, "empresas_focco", lambda: empresas)
    monkeypatch.setattr(focco_service, "plano", lambda atualizar=False: [])
    for campo, valor in (("focco_host", "oracle-teste"), ("focco_service_name", "teste"),
                         ("focco_username", "consulta"), ("focco_password", "segredo")):
        monkeypatch.setattr(settings, campo, valor)


@pytest.fixture(scope="module")
def jessica(cliente):
    permissoes = {t: "editar" for t in ("gestao", "utilitarios/gestao/cadastros", "utilitarios/gestao/catalogo",
                                        "utilitarios/gestao/perfis", "gestao/planejamento")}
    _dados(cliente.put("/api/acesso/usuarios/jessica-plan", json={"nome": "Jéssica", "modo": "tela", "permissoes": permissoes}))
    return _cliente("jessica-plan")


REGRA_DIA_10 = {"tipo": "dia_fixo_mes", "dia": 10, "diaInexistente": "ultimo_dia_mes", "ajuste": "manter"}


def _cadastrar_atividade_vinculada(jessica, empresa: str, codigo: str, responsavel_padrao: str = "") -> tuple[int, int]:
    """Atividade mensal, prazo interno dia 10 do mês SEGUINTE à competência; perfil vinculado à `empresa`
    (sem vigência = vale sempre). `codigo` aqui só compõe o NOME (único) — o código de verdade é gerado pelo
    backend a partir do nome. Devolve (modeloId, perfilId)."""
    modelo = _dados(jessica.post(f"{B}/atividades-modelo", json={
        "nome": f"Atividade {codigo}", "descricao": "", "departamento": "Fiscal", "tipo": "interna",
        "periodicidade": "mensal", "regraInterna": REGRA_DIA_10, "regraLegal": None,
        "deslocamentoMesLegal": 0, "deslocamentoMesInterno": 1, "calendarioInternoId": None, "calendarioLegalId": None,
        "responsavelPadrao": responsavel_padrao, "revisorPadrao": "", "revisaoObrigatoria": False, "evidenciaObrigatoria": False,
        "referenciaNormativa": "", "vinculoModuloLegado": "", "vigenciaInicio": "", "vigenciaFim": "", "ativo": True,
        "checklist": [], "dependencias": [],
    }))
    perfil = _dados(jessica.post(f"{B}/perfis", json={"nome": f"Perfil {codigo}", "descricao": "", "ativo": True}))
    _dados(jessica.put(f"{B}/perfis/{perfil['id']}/atividades", json={"modeloId": modelo["id"]}))
    _dados(jessica.put(f"{B}/empresas/{empresa}/perfis", json={"perfilId": perfil["id"], "vigenciaInicio": "", "vigenciaFim": ""}))
    return modelo["id"], perfil["id"]


def test_gerar_previa_e_idempotente_e_calcula_o_mes_certo(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9071")
    _cadastrar_atividade_vinculada(jessica, "9071", "GER-1", responsavel_padrao="sandy")
    gerado = _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2026-12"}))
    assert gerado["competencia"] == "2026-12" and gerado["totalItens"] == 1 and gerado["totalConflitos"] == 0
    itens = _dados(jessica.get(f"{PL}/2026-12/itens"))
    assert len(itens) == 1
    item = itens[0]
    # Prazo interno = dia 10 do mês SEGUINTE à competência de referência; a competência candidata para
    # o planejamento de dezembro é novembro (deslocamento 1): 10/12/2026.
    assert item["competenciaReferencia"] == "2026-11" and item["prazoInternoEfetivo"] == "2026-12-10"
    assert item["responsavel"] == "sandy" and not item["conflito"]

    # Idempotência: gerar de novo não duplica.
    gerado2 = _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2026-12"}))
    assert gerado2["totalItens"] == 1
    assert len(_dados(jessica.get(f"{PL}/2026-12/itens"))) == 1


def test_sem_responsavel_bloqueia_aprovacao_e_depois_libera(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9072")
    _cadastrar_atividade_vinculada(jessica, "9072", "GER-2")  # sem responsável padrão
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2027-01"}))
    item = _dados(jessica.get(f"{PL}/2027-01/itens"))[0]
    assert item["responsavel"] == ""

    _dados(jessica.post(f"{PL}/2027-01/submeter"))
    r = jessica.post(f"{PL}/2027-01/aprovar", json={"observacao": ""})
    assert r.status_code == 422 and "responsável" in r.json()["detail"].lower()

    # Devolve para ajuste (ajustar item exige estar em_elaboracao/em_ajuste, nunca aguardando_aprovacao), corrige
    # o item (exceção pontual aprovada para esta ocorrência específica) e submete de novo.
    _dados(jessica.post(f"{PL}/2027-01/devolver", json={"motivo": "sem responsável"}))
    ajustado = _dados(jessica.put(f"{PL}/2027-01/itens/{item['id']}", json={"responsavel": "sandy"}))
    assert ajustado["responsavel"] == "sandy" and ajustado["ajusteManual"] is True
    _dados(jessica.post(f"{PL}/2027-01/submeter"))

    aprovado = _dados(jessica.post(f"{PL}/2027-01/aprovar", json={"observacao": "ok"}))
    assert aprovado["situacao"] == "aprovado" and aprovado["aprovadoPor"] == "jessica-plan"

    liberado = _dados(jessica.post(f"{PL}/2027-01/liberar"))
    assert liberado["situacao"] == "liberado"
    with SessionLocal() as db:
        ocorrencias = db.query(GestaoOcorrencia).filter(GestaoOcorrencia.empresa == "9072").all()
        assert len(ocorrencias) == 1 and ocorrencias[0].responsavel == "sandy" and ocorrencias[0].situacao == "pendente"

    # Planejamento já liberado: não aceita nova geração de prévia.
    assert jessica.post(f"{PL}/gerar", params={"competencia": "2027-01"}).status_code == 422


def test_devolver_volta_a_em_ajuste_e_permite_nova_submissao(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9073")
    _cadastrar_atividade_vinculada(jessica, "9073", "GER-3", responsavel_padrao="jonathan")
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2027-02"}))
    _dados(jessica.post(f"{PL}/2027-02/submeter"))
    devolvido = _dados(jessica.post(f"{PL}/2027-02/devolver", json={"motivo": "revisar prazo"}))
    assert devolvido["situacao"] == "em_ajuste"
    assert jessica.post(f"{PL}/2027-02/aprovar", json={}).status_code == 422  # não está aguardando aprovação

    # Em ajuste, a prévia pode ser regenerada e submetida de novo.
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2027-02"}))
    resubmetido = _dados(jessica.post(f"{PL}/2027-02/submeter"))
    assert resubmetido["situacao"] == "aguardando_aprovacao"


def test_versao_complementar_pos_aprovacao(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9074")
    _cadastrar_atividade_vinculada(jessica, "9074", "GER-4", responsavel_padrao="sandy")
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2027-03"}))
    _dados(jessica.post(f"{PL}/2027-03/submeter"))  # versão 1
    aprovado = _dados(jessica.post(f"{PL}/2027-03/aprovar", json={}))  # versão 2
    assert aprovado["versaoAtual"] == 2

    assert jessica.post(f"{PL}/2027-03/versao-complementar", json={"motivo": ""}).status_code == 422  # motivo obrigatório
    complementar = _dados(jessica.post(f"{PL}/2027-03/versao-complementar", json={"motivo": "nova obrigação incluída"}))
    assert complementar["versaoAtual"] == 3 and complementar["situacao"] == "aprovado"


def test_planejamento_inexistente_e_404(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9075")
    assert jessica.get(f"{PL}/2099-01").status_code == 404


def test_gerar_previa_inclui_empresa_avulsa(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9076")
    avulsa = _dados(jessica.post(f"{B}/empresas", json={"nome": "Cliente Avulso GER-5", "cnpj": "", "regimeTributario": None,
                                                        "ativo": True, "obs": ""}))
    _cadastrar_atividade_vinculada(jessica, avulsa["chave"], "GER-5", responsavel_padrao="sandy")
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2029-01"}))
    itens = _dados(jessica.get(f"{PL}/2029-01/itens"))
    assert any(i["empresa"] == avulsa["chave"] for i in itens)


def test_excecao_aplicavel_false_remove_atividade_herdada_do_perfil(jessica, monkeypatch):
    # Não assume ser a única empresa da competência: outras empresas avulsas cadastradas em testes deste mesmo
    # arquivo (ex. `test_gerar_previa_inclui_empresa_avulsa`) entram em toda geração, não só na "sua" — a prévia
    # agora cobre o cadastro inteiro de empresas, não um recorte por teste.
    _usar_empresa(monkeypatch, "9077")
    modelo_id, _perfil_id = _cadastrar_atividade_vinculada(jessica, "9077", "GER-6", responsavel_padrao="sandy")
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2029-02"}))
    itens = _dados(jessica.get(f"{PL}/2029-02/itens"))
    assert any(i["empresa"] == "9077" for i in itens)

    _dados(jessica.put(f"{B}/empresas/9077/excecoes", json={"modeloId": modelo_id, "aplicavel": False, "motivo": "isenta",
                                                            "vigenciaInicio": "", "vigenciaFim": ""}))
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2029-02"}))
    itens2 = _dados(jessica.get(f"{PL}/2029-02/itens"))
    assert not any(i["empresa"] == "9077" for i in itens2)
