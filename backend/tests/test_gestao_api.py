"""Gestão Operacional: visão do gestor (todos os registros, cadastros) e do responsável comum (só os seus),
recorrência das atividades fiscais, histórico de conclusões, validações e o fechamento do balancete (árvore do
plano, prazo em dia útil e responsável com vigência, marcação). Dados fictícios só aqui."""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.gestao import GestaoCalendario, GestaoCalendarioDia
from app.schemas import SessionUser
from app.schemas_gestao import ContaFoccoPlano, EmpresaConta, EmpresaGestao
from app.security.session import SESSION_COOKIE, assinar_sessao
from app.services import focco_service
from app.services import gestao_balancete_service as bal
from app.services import gestao_service as svc

B = "/api/gestao"
BAL = "/api/gestao/balancete"
EMPRESAS = [EmpresaGestao(chave="9001", nome="INDUSTRIA EXEMPLO LTDA", cnpj="00.000.000/0001-00", empresas=[9001, 9002]),
            EmpresaGestao(chave="9020", nome="ENGENHARIA EXEMPLO LTDA", cnpj="11.111.111/0001-11", empresas=[9020])]


def _conta(conta: str, descricao: str, nivel: int, empresas: tuple[int, ...] = (), ativa: bool = True) -> ContaFoccoPlano:
    return ContaFoccoPlano(conta=conta, descricao=descricao, reduzido=conta[-3:] if nivel == 5 else "", nivel=nivel, ativa=ativa,
                           empresas=[EmpresaConta(empresa=e) for e in empresas])


PLANO = [
    _conta("1", "ATIVO", 1), _conta("11", "ATIVO CIRCULANTE", 2), _conta("1101", "DISPONIBILIDADE", 3),
    _conta("110102", "BANCO", 4),
    _conta("1101020001", "BANCO EXEMPLO CC", 5, (9001, 9020)),
    _conta("1101020002", "BANCO EXEMPLO APLICACAO", 5, (9001,)),
    _conta("1101020009", "BANCO ENCERRADO", 5, (9001,), ativa=False),
    _conta("1102", "CONTAS A RECEBER", 3), _conta("110201", "CLIENTES", 4),
    _conta("1102010001", "CLIENTES NACIONAIS", 5, (9001,)),
    _conta("2", "PASSIVO", 1), _conta("21", "PASSIVO CIRCULANTE", 2), _conta("2101", "FORNECEDORES", 3),
    _conta("210101", "FORNECEDORES NACIONAIS", 4),
    _conta("2101010001", "FORNECEDORES NACIONAIS DIVERSOS", 5, (9001,)),
]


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
    monkeypatch.setattr(focco_service, "plano", lambda atualizar=False: PLANO)
    for campo, valor in (("focco_host", "oracle-teste"), ("focco_service_name", "teste"),
                         ("focco_username", "consulta"), ("focco_password", "segredo")):
        monkeypatch.setattr(settings, campo, valor)


@pytest.fixture(scope="module")
def pessoas(cliente):
    """Jéssica (gestora: edita os cadastros), Sandy e Jonathan (responsáveis comuns, editam as telas operacionais)."""
    operacional = {t: "editar" for t in ("gestao", "gestao/certificados", "gestao/contabeis", "gestao/fiscais",
                                         "gestao/tramita", "gestao/intimacoes")}
    _dados(cliente.put("/api/acesso/usuarios/jessica", json={"nome": "Jéssica", "modo": "tela",
                                                              "permissoes": {**operacional, "utilitarios/gestao/cadastros": "editar",
                                                                             "utilitarios/gestao/calendario": "editar"}}))
    for login, nome in (("sandy", "Sandy"), ("jonathan", "Jonathan")):
        _dados(cliente.put(f"/api/acesso/usuarios/{login}", json={"nome": nome, "modo": "tela", "permissoes": operacional}))
    with SessionLocal() as db:
        db.add(GestaoCalendario(id="cal-teste", nome="Calendário de teste", inicio="2026-01", fim="2030-12"))
        db.add(GestaoCalendarioDia(calendario_id="cal-teste", data="2026-11-02", descricao="Finados"))
        db.commit()
    return {"jessica": _cliente("jessica"), "sandy": _cliente("sandy"), "jonathan": _cliente("jonathan")}


def test_avancar_respeita_o_dia_e_a_periodicidade():
    assert svc.avancar("2026-01-31", "Mensal", 31) == "2026-02-28"
    assert svc.avancar("2026-02-28", "Mensal", 31) == "2026-03-31"
    assert svc.avancar("2026-11-30", "Bimestral", 30) == "2027-01-30"
    assert svc.avancar("2026-12-15", "Trimestral", 15) == "2027-03-15"
    assert svc.avancar("2026-08-31", "Semestral", 31) == "2027-02-28"
    assert svc.avancar("2024-02-29", "Anual", 29) == "2025-02-28"
    assert svc.avancar("2026-11-27", "Semanal", 27) == "2026-12-04"
    assert svc.programado("2026-01-31", "Mensal", 3) == "2026-04-30"


def test_dia_util_do_mes_seguinte():
    assert bal.mes_seguinte("2026-10") == "2026-11" and bal.mes_seguinte("2026-12") == "2027-01"
    feriado = {"2026-11-02"}
    assert bal.dia_util("2026-11", 1, feriado) == "2026-11-03"   # 01/11 é domingo e 02/11 é feriado
    assert bal.dia_util("2026-11", 5, feriado) == "2026-11-09"   # pula o fim de semana
    assert bal.dia_util("2026-11", 1, set()) == "2026-11-02"
    assert bal.dia_util("2026-11", 30, feriado) == "2026-11-30"  # além do último: fica no último


@pytest.mark.parametrize("data", ["0202-11-20", "2026-02-31", "2026-13-01", "26-11-20", "2026-11-20T00:00", "2300-01-01"])
def test_data_impossivel_ou_pela_metade_e_recusada(cliente, pessoas, focco, data):
    r = pessoas["jessica"].post(f"{B}/certificados", json={
        "empresa": "9001", "nome": "e-CNPJ", "tipo": "A1", "validade": data, "responsavel": "sandy"})
    assert r.status_code == 422, r.text
    r = pessoas["jessica"].post(f"{B}/processos", json={
        "empresa": "9001", "numero": "EXEMPLO-X", "assunto": "Teste", "prazo": data, "situacao": "Em andamento", "responsavel": "sandy"})
    assert r.status_code == 422, r.text


def test_contexto_gestor_e_responsavel(cliente, pessoas, focco):
    adm = _dados(cliente.get(f"{B}/contexto"))
    assert adm["gestor"] is True and adm["aviso"] == ""
    assert {"username": "sandy", "nome": "Sandy"} in adm["usuarios"]
    assert [e["chave"] for e in adm["empresas"]] == ["9001", "9020"]
    assert _dados(pessoas["jessica"].get(f"{B}/contexto"))["gestor"] is True
    sandy = _dados(pessoas["sandy"].get(f"{B}/contexto"))
    assert sandy["gestor"] is False and sandy["usuario"] == "sandy"


def test_sem_focco_o_contexto_avisa_e_segue(cliente, pessoas):
    d = _dados(cliente.get(f"{B}/contexto"))
    assert d["empresas"] == [] and "Focco" in d["aviso"]


def test_cadastros_e_visao_por_responsavel(cliente, pessoas, focco):
    jessica, sandy, jonathan = pessoas["jessica"], pessoas["sandy"], pessoas["jonathan"]
    efd = _dados(jessica.post(f"{B}/obrigacoes", json={"nome": "EFD ICMS/IPI", "esfera": "Estadual"}))
    assert jessica.post(f"{B}/obrigacoes", json={"nome": "efd icms/ipi", "esfera": "Estadual"}).status_code == 422
    dctf = _dados(jessica.post(f"{B}/obrigacoes", json={"nome": "DCTFWeb", "esfera": "Federal"}))
    cert = _dados(jessica.post(f"{B}/certificados", json={
        "empresa": "9001", "nome": "e-CNPJ Matriz", "tipo": "A1", "validade": "2027-01-10", "responsavel": "Sandy"}))
    assert cert["empresaNome"] == "INDUSTRIA EXEMPLO LTDA" and cert["responsavel"] == "sandy" and cert["alteradoPor"] == "jessica"
    base = {"empresa": "9001", "descricao": "Fechar a folha e transmitir", "obrigacaoId": dctf["id"], "responsavel": "sandy",
            "periodicidade": "Mensal", "primeiroVencimento": "2026-01-31"}
    folha = _dados(jessica.post(f"{B}/atividades", json=base))
    assert folha["obrigacaoNome"] == "DCTFWeb" and folha["proximoVencimento"] == "2026-01-31" and folha["conclusoes"] == 0
    fiscal = _dados(jessica.post(f"{B}/atividades", json={
        "empresa": "9020", "descricao": "Transmitir EFD", "obrigacaoId": efd["id"], "responsavel": "jonathan",
        "periodicidade": "Mensal", "primeiroVencimento": "2026-11-20"}))
    assert fiscal["obrigacaoNome"] == "EFD ICMS/IPI"
    proc = _dados(jessica.post(f"{B}/processos", json={
        "empresa": "9001", "numero": "EXEMPLO-001", "assunto": "Consulta de regime especial", "prazo": "2026-12-01",
        "situacao": "Em andamento", "responsavel": "sandy"}))
    intim = _dados(jessica.post(f"{B}/intimacoes", json={
        "empresa": "9020", "orgao": "SEFAZ", "numero": "EXEMPLO-002", "assunto": "Documentação fiscal", "ciencia": "2026-11-10",
        "prazo": "2026-11-25", "situacao": "Em análise", "responsavel": "jonathan"}))

    # Validações do cadastro
    sem_obrigacao = {k: v for k, v in base.items() if k != "obrigacaoId"}
    assert jessica.post(f"{B}/atividades", json=sem_obrigacao).status_code == 422
    assert jessica.post(f"{B}/atividades", json={**base, "obrigacaoId": 999}).status_code == 422
    assert jessica.post(f"{B}/atividades", json={**base, "responsavel": "ninguem"}).status_code == 422
    assert jessica.post(f"{B}/atividades", json={**base, "tipo": "contabil"}).status_code == 422   # contábil saiu
    assert jessica.post(f"{B}/intimacoes", json={
        "empresa": "9020", "orgao": "SEFAZ", "numero": "X", "assunto": "X", "ciencia": "2026-11-10", "prazo": "2026-11-01",
        "situacao": "Em análise", "responsavel": "jonathan"}).status_code == 422                     # prazo antes da ciência
    assert jessica.delete(f"{B}/obrigacoes/{efd['id']}").status_code == 422                           # em uso

    # Gestor: todos ou só os seus; responsável: só os seus (a escolha «todos» não vale para ele)
    todos = _dados(jessica.get(f"{B}/registros", params={"escopo": "todos"}))
    assert todos["escopo"] == "todos" and len(todos["atividades"]) == 2
    assert {o["nome"]: o["atividades"] for o in todos["obrigacoes"]} == {"DCTFWeb": 1, "EFD ICMS/IPI": 1}
    assert _dados(jessica.get(f"{B}/registros", params={"escopo": "meus"}))["atividades"] == []
    meus = _dados(sandy.get(f"{B}/registros", params={"escopo": "todos"}))
    assert meus["escopo"] == "meus"
    assert [a["id"] for a in meus["atividades"]] == [folha["id"]] and [c["id"] for c in meus["certificados"]] == [cert["id"]]
    assert [p["id"] for p in meus["processos"]] == [proc["id"]] and meus["intimacoes"] == []
    assert [i["id"] for i in _dados(jonathan.get(f"{B}/registros"))["intimacoes"]] == [intim["id"]]

    # Responsável comum não cadastra nem abre o que não é dele
    assert sandy.post(f"{B}/obrigacoes", json={"nome": "ECD", "esfera": "Federal"}).status_code == 403
    assert sandy.get(f"{B}/atividades/{fiscal['id']}/conclusoes").status_code == 404
    assert sandy.post(f"{B}/atividades/{fiscal['id']}/concluir", json={}).status_code == 404
    assert sandy.put(f"{B}/intimacoes/{intim['id']}/acompanhamento", json={"situacao": "Respondida"}).status_code == 404

    # Concluir: grava o vencimento original, quem e quando; o próximo anda pela periodicidade (dia âncora 31)
    a = _dados(sandy.post(f"{B}/atividades/{folha['id']}/concluir", json={"obs": "recibo arquivado"}))
    assert a["proximoVencimento"] == "2026-02-28" and a["conclusoes"] == 1
    assert a["ultimaConclusao"]["vencimento"] == "2026-01-31" and a["ultimaConclusao"]["concluidoPor"] == "sandy"
    a = _dados(sandy.post(f"{B}/atividades/{folha['id']}/concluir", json={}))
    assert a["proximoVencimento"] == "2026-03-31"
    hist = _dados(sandy.get(f"{B}/atividades/{folha['id']}/conclusoes"))
    assert [h["vencimento"] for h in hist] == ["2026-02-28", "2026-01-31"] and hist[1]["obs"] == "recibo arquivado"
    a = _dados(sandy.post(f"{B}/atividades/{folha['id']}/desfazer"))
    assert a["proximoVencimento"] == "2026-02-28" and a["conclusoes"] == 1

    # Editar a agenda: o próximo é o primeiro vencimento avançado pelas conclusões feitas
    a = _dados(jessica.put(f"{B}/atividades/{folha['id']}", json={**base, "periodicidade": "Trimestral",
                                                                   "primeiroVencimento": "2026-03-31"}))
    assert a["proximoVencimento"] == "2026-06-30" and a["periodicidade"] == "Trimestral"

    # Acompanhamento do processo pelo responsável
    p = _dados(sandy.put(f"{B}/processos/{proc['id']}/acompanhamento", json={
        "situacao": "Aguardando retorno", "prazo": "2026-12-15", "obs": "protocolado"}))
    assert (p["situacao"], p["prazo"], p["obs"], p["alteradoPor"]) == ("Aguardando retorno", "2026-12-15", "protocolado", "sandy")

    # Excluir a atividade leva o histórico junto
    _dados(jessica.delete(f"{B}/atividades/{folha['id']}"))
    assert jessica.get(f"{B}/atividades/{folha['id']}/conclusoes").status_code == 404


def _folhas(bal_json) -> dict[str, dict]:
    return {c["conta"]: c for c in bal_json["contas"] if c["nivel"] == 5}


def test_fechamento_do_balancete(cliente, pessoas, focco):
    jessica, sandy, jonathan = pessoas["jessica"], pessoas["sandy"], pessoas["jonathan"]

    # Regras (gestor): prazo geral, exceção por grupo e «herdar» a partir de dezembro
    geral = _dados(jessica.put(f"{BAL}/prazos", json={"competencia": "2026-01", "diaUtil": 5, "calendario": "cal-teste"}))
    assert geral["conta"] == "" and geral["calendario"] == "cal-teste"
    banco = _dados(jessica.put(f"{BAL}/prazos", json={"conta": "110102", "competencia": "2026-01", "diaUtil": 3}))
    assert banco["contaNome"] == "BANCO" and banco["calendario"] == ""
    herda = _dados(jessica.put(f"{BAL}/prazos", json={"conta": "110102", "competencia": "2026-12", "diaUtil": None}))
    assert jessica.put(f"{BAL}/prazos", json={"competencia": "2026-01"}).status_code == 422             # geral sem dia
    assert jessica.put(f"{BAL}/prazos", json={"conta": "999", "competencia": "2026-01", "diaUtil": 2}).status_code == 422
    assert jessica.put(f"{BAL}/prazos", json={"competencia": "2026-01", "diaUtil": 5, "calendario": "nao-existe"}).status_code == 422
    assert jessica.put(f"{BAL}/prazos", json={"competencia": "0026-01", "diaUtil": 5}).status_code == 422

    # Responsáveis: por grupo para todas as empresas; o banco da 9001 muda de mão a partir de outubro
    _dados(jessica.put(f"{BAL}/responsaveis", json={"conta": "11", "competencia": "2026-01", "responsavel": "sandy"}))
    _dados(jessica.put(f"{BAL}/responsaveis", json={"empresa": "9001", "conta": "110102", "competencia": "2026-10",
                                                     "responsavel": "jonathan"}))
    _dados(jessica.put(f"{BAL}/responsaveis", json={"conta": "2", "competencia": "2026-01", "responsavel": "jonathan"}))
    assert jessica.put(f"{BAL}/responsaveis", json={"conta": "2", "competencia": "2026-01", "responsavel": "ninguem"}).status_code == 422
    assert jessica.put(f"{BAL}/responsaveis", json={"empresa": "1234", "conta": "2", "competencia": "2026-01",
                                                    "responsavel": "sandy"}).status_code == 422
    assert sandy.put(f"{BAL}/responsaveis", json={"conta": "2", "competencia": "2026-01", "responsavel": "sandy"}).status_code == 403

    # Árvore da 9001 em outubro (gestor, todos): sintéticas só acima de analíticas; inativa fica fora
    out = _dados(jessica.get(BAL, params={"empresa": "9001", "competencia": "2026-10", "escopo": "todos"}))
    assert out["escopo"] == "todos" and out["diaUtilGeral"] == 5 and out["prazoGeral"] == "2026-11-09"
    assert out["calendario"] == "Calendário de teste"
    assert [c["conta"] for c in out["contas"]] == [
        "1", "11", "1101", "110102", "1101020001", "1101020002", "1102", "110201", "1102010001",
        "2", "21", "2101", "210101", "2101010001"]
    f = _folhas(out)
    assert (f["1101020001"]["responsavel"], f["1101020001"]["origemResponsavel"]) == ("jonathan", "grupo")
    assert (f["1101020001"]["diaUtil"], f["1101020001"]["prazo"], f["1101020001"]["origemPrazo"]) == (3, "2026-11-05", "grupo")
    assert (f["1102010001"]["responsavel"], f["1102010001"]["prazo"], f["1102010001"]["origemPrazo"]) == ("sandy", "2026-11-09", "geral")
    assert f["2101010001"]["responsavel"] == "jonathan" and f["1102010001"]["situacao"] == ""

    # Mês a mês: em setembro o banco ainda era da Sandy; em dezembro o banco volta ao prazo geral
    assert _folhas(_dados(jessica.get(BAL, params={"empresa": "9001", "competencia": "2026-09"})))["1101020001"]["responsavel"] == "sandy"
    dez = _folhas(_dados(jessica.get(BAL, params={"empresa": "9001", "competencia": "2026-12"})))
    assert (dez["1101020001"]["prazo"], dez["1101020001"]["origemPrazo"]) == ("2027-01-07", "geral")
    # A troca de responsável foi só na 9001
    assert _folhas(_dados(jessica.get(BAL, params={"empresa": "9020", "competencia": "2026-10"})))["1101020001"]["responsavel"] == "sandy"

    # Responsável comum vê só as suas contas (e as de cima delas)
    so_sandy = _dados(sandy.get(BAL, params={"empresa": "9001", "competencia": "2026-10", "escopo": "todos"}))
    assert so_sandy["escopo"] == "meus"
    assert [c["conta"] for c in so_sandy["contas"]] == ["1", "11", "1102", "110201", "1102010001"]

    # Marcar: o responsável ou o gestor; só analítica do plano da empresa
    def marca(quem, conta, situacao, obs=""):
        return quem.put(f"{BAL}/situacao", json={"empresa": "9001", "competencia": "2026-10", "conta": conta,
                                                 "situacao": situacao, "obs": obs})
    m = _dados(marca(sandy, "1102010001", "ok"))
    assert (m["situacao"], m["marcadoPor"], m["prazo"]) == ("ok", "sandy", "2026-11-09") and m["marcadoEm"]
    assert marca(sandy, "1101020001", "ok").status_code == 403                 # é do Jonathan em outubro
    assert _dados(marca(jonathan, "1101020001", "andamento", "aguardando extrato"))["obs"] == "aguardando extrato"
    assert _dados(marca(jessica, "2101010001", "na"))["marcadoPor"] == "jessica"
    assert marca(jessica, "110102", "ok").status_code == 422                   # sintética
    assert marca(jessica, "1101020009", "ok").status_code == 422               # inativa
    assert jessica.put(f"{BAL}/situacao", json={"empresa": "9001", "competencia": "2026-10", "conta": "1101020002",
                                                "situacao": "feito"}).status_code == 422
    f = _folhas(_dados(jessica.get(BAL, params={"empresa": "9001", "competencia": "2026-10"})))
    assert {k: v["situacao"] for k, v in f.items()} == {
        "1101020001": "andamento", "1101020002": "", "1102010001": "ok", "2101010001": "na"}
    assert _dados(marca(sandy, "1102010001", ""))["situacao"] == ""            # volta a pendente

    # Pendente de terceiros: motivo obrigatório; resolvida ao sair dessa situação para outra
    assert marca(sandy, "1102010001", "pendente_terceiros").status_code == 422                     # sem motivo
    m = _dados(marca(sandy, "1102010001", "pendente_terceiros", "aguardando certidão do contador externo"))
    assert (m["situacao"], m["obs"], m["pendenciaResolvidaEm"]) == ("pendente_terceiros", "aguardando certidão do contador externo", None)
    m = _dados(marca(sandy, "1102010001", "ok"))
    assert m["situacao"] == "ok" and m["pendenciaResolvidaEm"]
    assert _dados(marca(sandy, "1102010001", ""))["situacao"] == ""            # volta a pendente (limpa de novo)
    # A marcação é do mês: novembro começa limpo
    assert all(not c["situacao"] for c in _folhas(_dados(jessica.get(BAL, params={"empresa": "9001", "competencia": "2026-11"}))).values())

    # Resumo por empresa e responsável (visão geral)
    hoje = date.today().isoformat()
    res = _dados(jessica.get(f"{BAL}/resumo", params={"competencia": "2026-10"}))
    assert res["prazoGeral"] == "2026-11-09" and [e["empresa"] for e in res["empresas"]] == ["9001", "9020"]
    j = {r["responsavel"]: r for r in res["empresas"][0]["porResponsavel"]}["jonathan"]
    assert (j["total"], j["concluidas"], j["andamento"], j["pendentes"]) == (3, 1, 1, 1)
    assert j["atrasadas"] == sum(1 for p in ("2026-11-05", "2026-11-05") if p < hoje)
    assert j["proximoPrazo"] == "2026-11-05"
    res_sandy = _dados(sandy.get(f"{BAL}/resumo", params={"competencia": "2026-10"}))
    assert res_sandy["escopo"] == "meus"
    assert {(e["empresa"], r["responsavel"]) for e in res_sandy["empresas"] for r in e["porResponsavel"]} == {
        ("9001", "sandy"), ("9020", "sandy")}

    # Regras: lista e exclusão
    regras = _dados(jessica.get(f"{BAL}/regras"))
    assert {(p["conta"], p["competencia"]) for p in regras["prazos"]} == {("", "2026-01"), ("110102", "2026-01"), ("110102", "2026-12")}
    assert any(c["id"] == "cal-teste" for c in regras["calendarios"])
    _dados(jessica.delete(f"{BAL}/prazos/{herda['id']}"))
    dez = _folhas(_dados(jessica.get(BAL, params={"empresa": "9001", "competencia": "2026-12"})))
    assert dez["1101020001"]["origemPrazo"] == "grupo"
    assert jessica.delete(f"{BAL}/prazos/{herda['id']}").status_code == 404


def test_calendario_de_dias_nao_uteis(cliente, pessoas, focco):
    jessica, sandy = pessoas["jessica"], pessoas["sandy"]
    CAL = "/api/gestao/calendarios"
    teste = next(c for c in _dados(jessica.get(CAL)) if c["id"] == "cal-teste")
    assert [d["data"] for d in teste["dias"]] == ["2026-11-02"]

    # Novo calendário copiando os dias; nome repetido e vigência invertida não passam
    lista = _dados(jessica.post(CAL, json={"nome": "Filial Ceará", "inicio": "2027-01", "fim": "2027-12", "copiarDe": "cal-teste"}))
    ce = next(c for c in lista if c["nome"] == "Filial Ceará")
    assert ce["id"] == "filial-ceara" and [d["data"] for d in ce["dias"]] == ["2026-11-02"]
    assert jessica.post(CAL, json={"nome": "filial ceará"}).status_code == 422
    assert jessica.post(CAL, json={"nome": "Outro", "inicio": "2027-12", "fim": "2027-01"}).status_code == 422

    # Dias: inclui, altera, tira; data impossível não entra
    lista = _dados(jessica.put(f"{CAL}/filial-ceara/dias", json={"data": "2027-03-19", "descricao": "São José", "tipo": "Estadual CE"}))
    ce = next(c for c in lista if c["id"] == "filial-ceara")
    assert {d["data"]: d["descricao"] for d in ce["dias"]} == {"2026-11-02": "Finados", "2027-03-19": "São José"}
    assert jessica.put(f"{CAL}/filial-ceara/dias", json={"data": "2027-02-30"}).status_code == 422
    _dados(jessica.delete(f"{CAL}/filial-ceara/dias/2026-11-02"))
    assert jessica.delete(f"{CAL}/filial-ceara/dias/2026-11-02").status_code == 404
    assert sandy.put(f"{CAL}/filial-ceara/dias", json={"data": "2027-04-21"}).status_code == 403

    # Com o prazo geral no calendário da filial, o feriado de 19/03/2027 empurra o 15º dia útil para 22/03.
    # Calendário em uso não pode ser excluído.
    regra = _dados(jessica.put("/api/gestao/balancete/prazos", json={"competencia": "2027-02", "diaUtil": 15, "calendario": "filial-ceara"}))
    out = _dados(jessica.get("/api/gestao/balancete", params={"empresa": "9001", "competencia": "2027-02"}))
    assert out["calendario"] == "Filial Ceará" and out["prazoGeral"] == "2027-03-22"   # 15º dia útil: pula o feriado do dia 19
    assert jessica.delete(f"{CAL}/filial-ceara").status_code == 422
    _dados(jessica.delete(f"/api/gestao/balancete/prazos/{regra['id']}"))
    lista = _dados(jessica.delete(f"{CAL}/filial-ceara"))
    assert all(c["id"] != "filial-ceara" for c in lista)
