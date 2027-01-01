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
from app.models.gestao_planejamento import GestaoOcorrencia, GestaoPlanejamento, GestaoPlanejamentoItem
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
                                        "utilitarios/gestao/perfis", "gestao/planejamento", "gestao/ocorrencias")}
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


MODELO_BASE = {
    "descricao": "", "departamento": "Fiscal", "tipo": "interna", "periodicidade": "mensal",
    "regraInterna": REGRA_DIA_10, "regraLegal": None, "deslocamentoMesLegal": 0, "deslocamentoMesInterno": 1,
    "calendarioInternoId": None, "calendarioLegalId": None, "revisorPadrao": "", "revisaoObrigatoria": False,
    "evidenciaObrigatoria": False, "referenciaNormativa": "", "vinculoModuloLegado": "", "vigenciaInicio": "",
    "vigenciaFim": "", "ativo": True, "checklist": [], "dependencias": [],
}


def test_modelo_por_estabelecimento_gera_um_item_por_estabelecimento(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9078")
    modelo = _dados(jessica.post(f"{B}/atividades-modelo", json={
        **MODELO_BASE, "nome": "Atividade GER-8 por estabelecimento", "responsavelPadrao": "sandy", "porEstabelecimento": True,
    }))
    perfil = _dados(jessica.post(f"{B}/perfis", json={"nome": "Perfil GER-8", "descricao": "", "ativo": True}))
    _dados(jessica.put(f"{B}/perfis/{perfil['id']}/atividades", json={"modeloId": modelo["id"]}))
    _dados(jessica.put(f"{B}/empresas/9078/perfis", json={"perfilId": perfil["id"], "vigenciaInicio": "", "vigenciaFim": ""}))

    # Sem nenhum estabelecimento cadastrado: nenhum item para este modelo.
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2029-03"}))
    itens = _dados(jessica.get(f"{PL}/2029-03/itens"))
    assert not any(i["modeloId"] == modelo["id"] for i in itens)

    _dados(jessica.put(f"{B}/empresas/9078/estabelecimentos",
                       json={"cnpj": "11111111000101", "uf": "CE", "apelido": "Matriz", "foccoEmpresaId": None}))
    _dados(jessica.put(f"{B}/empresas/9078/estabelecimentos",
                       json={"cnpj": "11111111000202", "uf": "MA", "apelido": "Filial", "foccoEmpresaId": None}))
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2029-03"}))
    itens2 = _dados(jessica.get(f"{PL}/2029-03/itens"))
    desta = [i for i in itens2 if i["modeloId"] == modelo["id"]]
    assert len(desta) == 2
    assert {i["estabelecimentoApelido"] for i in desta} == {"Matriz", "Filial"}


def test_gerar_complementar_cria_so_o_que_falta_e_preserva_concluida(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9079")
    _cadastrar_atividade_vinculada(jessica, "9079", "GER-9", responsavel_padrao="sandy")
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2029-04"}))
    _dados(jessica.post(f"{PL}/2029-04/submeter"))
    _dados(jessica.post(f"{PL}/2029-04/aprovar", json={"observacao": ""}))
    liberado = _dados(jessica.post(f"{PL}/2029-04/liberar"))
    assert liberado["situacao"] == "liberado"
    oid = next(o["id"] for o in _dados(jessica.get(f"{B}/ocorrencias")) if o["empresa"] == "9079")
    _dados(jessica.put(f"{B}/ocorrencias/{oid}/status", json={"situacao": "concluida", "observacao": ""}))

    # Vincula uma atividade nova à mesma empresa DEPOIS do mês já liberado — o ciclo normal não pegaria mais isso.
    _cadastrar_atividade_vinculada(jessica, "9079", "GER-9b", responsavel_padrao="sandy")
    complementar = _dados(jessica.post(f"{PL}/2029-04/gerar-complementar", json={}))
    assert complementar["situacao"] == "liberado"
    itens_9079 = [i for i in _dados(jessica.get(f"{PL}/2029-04/itens")) if i["empresa"] == "9079"]
    assert len(itens_9079) == 2
    ocs = [o for o in _dados(jessica.get(f"{B}/ocorrencias")) if o["empresa"] == "9079"]
    assert len(ocs) == 2
    assert next(o for o in ocs if o["id"] == oid)["situacao"] == "concluida"  # não foi tocada

    # Rodar de novo não duplica nem recria a concluída.
    _dados(jessica.post(f"{PL}/2029-04/gerar-complementar", json={}))
    assert len([i for i in _dados(jessica.get(f"{PL}/2029-04/itens")) if i["empresa"] == "9079"]) == 2


def test_gerar_complementar_atualiza_pendente_e_preserva_outras_situacoes(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9080")
    modelo_id, _ = _cadastrar_atividade_vinculada(jessica, "9080", "GER-10", responsavel_padrao="sandy")
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2029-05"}))
    _dados(jessica.post(f"{PL}/2029-05/submeter"))
    _dados(jessica.post(f"{PL}/2029-05/aprovar", json={"observacao": ""}))
    _dados(jessica.post(f"{PL}/2029-05/liberar"))
    oc = next(o for o in _dados(jessica.get(f"{B}/ocorrencias")) if o["empresa"] == "9080")
    assert oc["situacao"] == "pendente" and oc["responsavel"] == "sandy"

    # "pendente": gerar-complementar atualiza no lugar (mesmo id) quando o catálogo muda.
    _dados(jessica.put(f"{B}/atividades-modelo/{modelo_id}",
                       json={**MODELO_BASE, "nome": "Atividade GER-10", "responsavelPadrao": "jonathan"}))
    _dados(jessica.post(f"{PL}/2029-05/gerar-complementar", json={}))
    oc2 = _dados(jessica.get(f"{B}/ocorrencias/{oc['id']}"))
    assert oc2["id"] == oc["id"] and oc2["responsavel"] == "jonathan"

    # "em_andamento": gerar-complementar nunca mexe (mesmo id, não recria).
    _dados(jessica.put(f"{B}/ocorrencias/{oc['id']}/status", json={"situacao": "em_andamento", "observacao": ""}))
    _dados(jessica.post(f"{PL}/2029-05/gerar-complementar", json={}))
    ocs_9080 = [o for o in _dados(jessica.get(f"{B}/ocorrencias")) if o["empresa"] == "9080"]
    assert len(ocs_9080) == 1
    nova = ocs_9080[0]
    assert nova["id"] == oc["id"] and nova["situacao"] == "em_andamento"

    # "concluida": gerar-complementar nunca mexe.
    _dados(jessica.put(f"{B}/ocorrencias/{nova['id']}/status", json={"situacao": "concluida", "observacao": ""}))
    _dados(jessica.post(f"{PL}/2029-05/gerar-complementar", json={}))
    ocs_final = [o for o in _dados(jessica.get(f"{B}/ocorrencias")) if o["empresa"] == "9080"]
    assert len(ocs_final) == 1 and ocs_final[0]["id"] == nova["id"] and ocs_final[0]["situacao"] == "concluida"


def test_gerar_complementar_remove_item_pendente_que_deixou_de_se_aplicar(jessica, monkeypatch):
    """Mesma limpeza de `gerar_previa` (itens que saíram de candidatura), só que depois de liberado: uma
    exceção pontual zera a candidatura da atividade pra esta empresa — a ocorrência "pendente" e o item viram
    lixo e devem sumir sozinhos na próxima `gerar-complementar`, sem precisar de faxina manual."""
    _usar_empresa(monkeypatch, "9101")
    modelo_id, _ = _cadastrar_atividade_vinculada(jessica, "9101", "GER-11", responsavel_padrao="sandy")
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2029-06"}))
    _dados(jessica.post(f"{PL}/2029-06/submeter"))
    _dados(jessica.post(f"{PL}/2029-06/aprovar", json={"observacao": ""}))
    _dados(jessica.post(f"{PL}/2029-06/liberar"))
    oc = next(o for o in _dados(jessica.get(f"{B}/ocorrencias")) if o["empresa"] == "9101")
    assert oc["situacao"] == "pendente"

    _dados(jessica.put(f"{B}/empresas/9101/excecoes", json={"modeloId": modelo_id, "aplicavel": False, "motivo": "isenta",
                                                            "vigenciaInicio": "", "vigenciaFim": ""}))
    _dados(jessica.post(f"{PL}/2029-06/gerar-complementar", json={}))
    assert not any(o["empresa"] == "9101" for o in _dados(jessica.get(f"{B}/ocorrencias")))
    assert not any(i["empresa"] == "9101" for i in _dados(jessica.get(f"{PL}/2029-06/itens")))


def test_gerar_complementar_preserva_ocorrencia_em_andamento_que_deixou_de_se_aplicar(jessica, monkeypatch):
    """Trabalho real já registrado (em andamento, concluída, ...) nunca é apagado, mesmo a atividade tendo
    deixado de se aplicar — só "pendente" (ou sem ocorrência) é seguro remover sozinho."""
    _usar_empresa(monkeypatch, "9102")
    modelo_id, _ = _cadastrar_atividade_vinculada(jessica, "9102", "GER-12", responsavel_padrao="sandy")
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2029-07"}))
    _dados(jessica.post(f"{PL}/2029-07/submeter"))
    _dados(jessica.post(f"{PL}/2029-07/aprovar", json={"observacao": ""}))
    _dados(jessica.post(f"{PL}/2029-07/liberar"))
    oc = next(o for o in _dados(jessica.get(f"{B}/ocorrencias")) if o["empresa"] == "9102")
    _dados(jessica.put(f"{B}/ocorrencias/{oc['id']}/status", json={"situacao": "em_andamento", "observacao": ""}))

    _dados(jessica.put(f"{B}/empresas/9102/excecoes", json={"modeloId": modelo_id, "aplicavel": False, "motivo": "isenta",
                                                            "vigenciaInicio": "", "vigenciaFim": ""}))
    _dados(jessica.post(f"{PL}/2029-07/gerar-complementar", json={}))
    ocs = [o for o in _dados(jessica.get(f"{B}/ocorrencias")) if o["empresa"] == "9102"]
    assert len(ocs) == 1 and ocs[0]["id"] == oc["id"] and ocs[0]["situacao"] == "em_andamento"
    assert any(i["empresa"] == "9102" for i in _dados(jessica.get(f"{PL}/2029-07/itens")))


def test_excluir_planejamento_apaga_competencia_e_bloqueia_com_trabalho_real(jessica, monkeypatch):
    """"Apagar competência" remove prévia (sem ocorrência ainda) e, depois de liberado, prévia + ocorrências —
    sempre que tudo ainda está "pendente"; com qualquer trabalho real registrado, bloqueia e não apaga nada.
    Não assume ser a única empresa da competência: outras avulsas deste arquivo entram em toda geração — as
    contagens comparam com o estado real do planejamento no banco, não um valor fixo."""
    _usar_empresa(monkeypatch, "9104")
    _cadastrar_atividade_vinculada(jessica, "9104", "GER-13", responsavel_padrao="sandy")

    def _contagem() -> tuple[int, int]:
        with SessionLocal() as db:
            pl = db.query(GestaoPlanejamento).filter(GestaoPlanejamento.competencia == "2030-03").first()
            if pl is None:
                return 0, 0
            itens = db.query(GestaoPlanejamentoItem).filter(GestaoPlanejamentoItem.planejamento_id == pl.id).all()
            item_ids = [i.id for i in itens]
            ocs = db.query(GestaoOcorrencia).filter(GestaoOcorrencia.planejamento_item_id.in_(item_ids)).all() if item_ids else []
            return len(itens), len(ocs)

    # Só prévia (nunca liberado) — sem ocorrência pra bloquear, apaga de cara.
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2030-03"}))
    n_itens, n_ocs = _contagem()
    assert n_itens >= 1 and n_ocs == 0
    apagado = _dados(jessica.delete(f"{PL}/2030-03"))
    assert apagado == {"ocorrenciasRemovidas": 0, "itensRemovidos": n_itens}
    assert jessica.get(f"{PL}/2030-03").status_code == 404
    assert _contagem() == (0, 0)

    # Regenera do zero — a competência apagada não deixou resíduo.
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2030-03"}))
    n_itens2, _ = _contagem()
    assert n_itens2 == n_itens

    # Libera (cria as ocorrências "pendente") e apaga de novo — ainda sem trabalho registrado.
    _dados(jessica.post(f"{PL}/2030-03/submeter"))
    _dados(jessica.post(f"{PL}/2030-03/aprovar", json={"observacao": ""}))
    _dados(jessica.post(f"{PL}/2030-03/liberar"))
    n_itens3, n_ocs3 = _contagem()
    assert n_ocs3 == n_itens3 > 0
    apagado2 = _dados(jessica.delete(f"{PL}/2030-03"))
    assert apagado2 == {"ocorrenciasRemovidas": n_ocs3, "itensRemovidos": n_itens3}
    assert jessica.get(f"{PL}/2030-03").status_code == 404
    assert _contagem() == (0, 0)
    assert not any(o["empresa"] == "9104" for o in _dados(jessica.get(f"{B}/ocorrencias")))

    # Libera de novo e registra trabalho real numa ocorrência da 9104 — agora bloqueia, sem apagar nada.
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2030-03"}))
    _dados(jessica.post(f"{PL}/2030-03/submeter"))
    _dados(jessica.post(f"{PL}/2030-03/aprovar", json={"observacao": ""}))
    _dados(jessica.post(f"{PL}/2030-03/liberar"))
    oc = next(o for o in _dados(jessica.get(f"{B}/ocorrencias")) if o["empresa"] == "9104")
    _dados(jessica.put(f"{B}/ocorrencias/{oc['id']}/status", json={"situacao": "em_andamento", "observacao": ""}))

    n_itens4, n_ocs4 = _contagem()
    r = jessica.delete(f"{PL}/2030-03")
    assert r.status_code == 422 and "trabalho" in r.json()["detail"].lower()
    assert jessica.get(f"{PL}/2030-03").status_code == 200
    assert _contagem() == (n_itens4, n_ocs4)
    assert any(o["id"] == oc["id"] for o in _dados(jessica.get(f"{B}/ocorrencias")))


