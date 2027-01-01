"""Execução de ocorrências (Fase 4): transições válidas/inválidas, bloqueio de conclusão por checklist
obrigatório, evidência obrigatória, revisão obrigatória e dependência obrigatória, ciclo de dependência
rejeitado, atraso calculado (nunca persistido) e permissões (responsável/gestor, revisor/gestor).

Usa empresa própria deste arquivo (nunca repetida) pelo mesmo motivo de `test_planejamento_api.py`: o banco
SQLite é compartilhado pela sessão de testes inteira."""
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
OC = "/api/gestao/ocorrencias"


def _dados(r):
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]


def _cliente(username: str) -> TestClient:
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, assinar_sessao(SessionUser(id=9, username=username, nome=username.title(), role="usuario")))
    return c


def _usar_empresa(monkeypatch, chave: str) -> None:
    empresas = [EmpresaGestao(chave=chave, nome=f"EMPRESA TESTE {chave}", cnpj="33.333.333/0001-33", empresas=[int(chave)])]
    monkeypatch.setattr(svc, "empresas_focco", lambda: empresas)
    monkeypatch.setattr(focco_service, "plano", lambda atualizar=False: [])
    for campo, valor in (("focco_host", "oracle-teste"), ("focco_service_name", "teste"),
                         ("focco_username", "consulta"), ("focco_password", "segredo")):
        monkeypatch.setattr(settings, campo, valor)


@pytest.fixture(scope="module")
def pessoas(cliente):
    """Jéssica (gestora), Sandy (responsável) e Jonathan (revisor)."""
    permissoes_gestora = {t: "editar" for t in ("gestao", "utilitarios/gestao/cadastros", "utilitarios/gestao/catalogo",
                                                "utilitarios/gestao/perfis", "gestao/planejamento", "gestao/ocorrencias")}
    permissoes_comum = {"gestao/ocorrencias": "editar"}
    _dados(cliente.put("/api/acesso/usuarios/jessica-oc", json={"nome": "Jéssica", "modo": "tela", "permissoes": permissoes_gestora}))
    _dados(cliente.put("/api/acesso/usuarios/sandy-oc", json={"nome": "Sandy", "modo": "tela", "permissoes": permissoes_comum}))
    _dados(cliente.put("/api/acesso/usuarios/jonathan-oc", json={"nome": "Jonathan", "modo": "tela", "permissoes": permissoes_comum}))
    return {"jessica": _cliente("jessica-oc"), "sandy": _cliente("sandy-oc"), "jonathan": _cliente("jonathan-oc")}


def _cadastrar_e_liberar(jessica, empresa: str, competencia: str, codigo: str, *, checklist=None,
                         evidencia_obrigatoria=False, revisao_obrigatoria=False, responsavel="sandy-oc",
                         revisor="", checklist_prefeituras=False) -> int:
    """Cadastra 1 atividade mensal (prazo interno dia 1, sem deslocamento — cai na própria competência),
    vincula a um perfil próprio, vincula o perfil à empresa, gera a prévia, aprova e libera. Devolve o id
    da ocorrência criada."""
    modelo = _dados(jessica.post(f"{B}/atividades-modelo", json={
        "nome": f"Atividade {codigo}", "descricao": "", "departamento": "", "tipo": "interna", "periodicidade": "mensal",
        "regraInterna": {"tipo": "dia_fixo_mes", "dia": 1, "diaInexistente": "ultimo_dia_mes", "ajuste": "manter"},
        "regraLegal": None, "deslocamentoMesLegal": 0, "deslocamentoMesInterno": 0, "calendarioInternoId": None,
        "calendarioLegalId": None, "responsavelPadrao": responsavel, "revisorPadrao": revisor,
        "revisaoObrigatoria": revisao_obrigatoria, "evidenciaObrigatoria": evidencia_obrigatoria,
        "checklistPrefeituras": checklist_prefeituras,
        "referenciaNormativa": "", "vinculoModuloLegado": "", "vigenciaInicio": "", "vigenciaFim": "", "ativo": True,
        "checklist": checklist or [], "dependencias": [],
    }))
    perfil = _dados(jessica.post(f"{B}/perfis", json={"nome": f"Perfil {codigo}", "descricao": "", "ativo": True}))
    _dados(jessica.put(f"{B}/perfis/{perfil['id']}/atividades", json={"modeloId": modelo["id"]}))
    _dados(jessica.put(f"{B}/empresas/{empresa}/perfis", json={"perfilId": perfil["id"], "vigenciaInicio": "", "vigenciaFim": ""}))
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": competencia}))
    _dados(jessica.post(f"{PL}/{competencia}/submeter"))
    _dados(jessica.post(f"{PL}/{competencia}/aprovar", json={}))
    _dados(jessica.post(f"{PL}/{competencia}/liberar"))
    # Filtra também por modelo_id: outras atividades mensais já vinculadas à mesma empresa (de chamadas
    # anteriores deste helper, no mesmo teste ou noutro) também entram na prévia de qualquer mês.
    with SessionLocal() as db:
        oc = db.query(GestaoOcorrencia).filter(GestaoOcorrencia.empresa == empresa, GestaoOcorrencia.modelo_id == modelo["id"],
                                               GestaoOcorrencia.competencia_referencia == competencia).one()
        return oc.id


def test_concluir_sem_pendencias(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9081")
    oid = _cadastrar_e_liberar(pessoas["jessica"], "9081", "2026-01", "OC-1")  # competência passada: prazo já vencido
    o = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    assert o["situacao"] == "pendente" and o["atrasada"] is True  # prazo 2026-01-01, já passou
    concluida = _dados(pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida", "observacao": "ok"}))
    assert concluida["situacao"] == "concluida" and concluida["atrasada"] is False and concluida["concluidaPor"] == "sandy-oc"


def test_checklist_obrigatorio_bloqueia_conclusao(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9082")
    oid = _cadastrar_e_liberar(pessoas["jessica"], "9082", "2027-05", "OC-2",
                              checklist=[{"ordem": 1, "texto": "Conferir saldo", "obrigatorio": True}])
    o = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    item_id = o["checklist"][0]["id"]
    r = pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"})
    assert r.status_code == 422 and "checklist" in r.json()["detail"].lower()

    marcado = _dados(pessoas["sandy"].put(f"{OC}/{oid}/checklist/{item_id}", json=None, params={"concluido": True}))
    assert marcado["checklist"][0]["concluido"] is True and marcado["checklist"][0]["concluidoPor"] == "sandy-oc"
    concluida = _dados(pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"}))
    assert concluida["situacao"] == "concluida"


def test_checklist_prefeituras_monta_uma_linha_por_prefeitura_ativa(pessoas, monkeypatch):
    """Modelo `checklistPrefeituras` ignora o template fixo do modelo — o checklist da ocorrência vem das
    prefeituras ativas do cadastro global, nenhuma delas obrigatória (marcação é informativa, não bloqueia)."""
    _usar_empresa(monkeypatch, "9100")
    _dados(pessoas["jessica"].put(f"{B}/prefeituras/0", json={"nome": "Recife", "uf": "PE", "ativa": True}))
    _dados(pessoas["jessica"].put(f"{B}/prefeituras/0", json={"nome": "Olinda", "uf": "PE", "ativa": True}))
    _dados(pessoas["jessica"].put(f"{B}/prefeituras/0", json={"nome": "Prefeitura Inativa 9100", "uf": "PE", "ativa": False}))

    oid = _cadastrar_e_liberar(pessoas["jessica"], "9100", "2032-01", "OC-ISS", checklist_prefeituras=True)
    o = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    assert {c["texto"] for c in o["checklist"]} == {"Recife (PE)", "Olinda (PE)"}
    assert all(c["obrigatorio"] is False for c in o["checklist"])


def test_prefeituras_por_empresa_filtra_checklist_na_criacao_e_no_gerar(pessoas, monkeypatch):
    """Seleção de prefeituras por empresa (Utilitários › Perfis de empresa) restringe o checklist de
    `checklistPrefeituras` só às cidades relevantes para ela, tanto na criação da ocorrência quanto ao
    "gerar" de novo sobre uma já pendente (substitui); ocorrência com trabalho real (em andamento) nunca
    é tocada."""
    _usar_empresa(monkeypatch, "9103")
    todas = _dados(pessoas["jessica"].put(f"{B}/prefeituras/0", json={"nome": "Recife-9103", "uf": "PE", "ativa": True}))
    recife_id = next(p["id"] for p in todas if p["nome"] == "Recife-9103")
    todas = _dados(pessoas["jessica"].put(f"{B}/prefeituras/0", json={"nome": "Olinda-9103", "uf": "PE", "ativa": True}))
    olinda_id = next(p["id"] for p in todas if p["nome"] == "Olinda-9103")

    r = _dados(pessoas["jessica"].put(f"{B}/empresas/9103/prefeituras",
                                      json={"prefeituraIds": [recife_id], "competencia": "2032-02"}))
    assert r["ocorrenciasAtualizadas"] == 0  # ainda não existe nenhuma ocorrência desta empresa
    assert set(_dados(pessoas["jessica"].get(f"{B}/empresas/9103/prefeituras"))) == {recife_id}

    oid = _cadastrar_e_liberar(pessoas["jessica"], "9103", "2032-02", "OC-ISS-9103", checklist_prefeituras=True)
    o = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    assert {c["texto"] for c in o["checklist"]} == {"Recife-9103 (PE)"}  # só a selecionada, não o cadastro inteiro

    r_outra_comp = _dados(pessoas["jessica"].put(f"{B}/empresas/9103/prefeituras",
                                                 json={"prefeituraIds": [olinda_id], "competencia": "2032-03"}))
    assert r_outra_comp["ocorrenciasAtualizadas"] == 0  # nenhuma ocorrência pendente em 2032-03
    o_intocada = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    assert {c["texto"] for c in o_intocada["checklist"]} == {"Recife-9103 (PE)"}  # 2032-02 nunca foi tocada

    r2 = _dados(pessoas["jessica"].put(f"{B}/empresas/9103/prefeituras",
                                       json={"prefeituraIds": [olinda_id], "competencia": "2032-02"}))
    assert r2["ocorrenciasAtualizadas"] == 1
    o2 = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    assert {c["texto"] for c in o2["checklist"]} == {"Olinda-9103 (PE)"}  # substituiu, não somou

    _dados(pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "em_andamento", "observacao": ""}))
    r3 = _dados(pessoas["jessica"].put(f"{B}/empresas/9103/prefeituras",
                                       json={"prefeituraIds": [recife_id], "competencia": "2032-02"}))
    assert r3["ocorrenciasAtualizadas"] == 0
    o3 = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    assert {c["texto"] for c in o3["checklist"]} == {"Olinda-9103 (PE)"}  # trabalho real registrado — nunca mexe

    # Nenhum item obrigatório: concluir não é bloqueado mesmo sem marcar nenhuma prefeitura.
    concluida = _dados(pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"}))
    assert concluida["situacao"] == "concluida"


def test_evidencia_obrigatoria_bloqueia_conclusao(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9083")
    oid = _cadastrar_e_liberar(pessoas["jessica"], "9083", "2027-06", "OC-3", evidencia_obrigatoria=True)
    r = pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"})
    assert r.status_code == 422 and "evidência" in r.json()["detail"].lower()

    _dados(pessoas["sandy"].post(f"{OC}/{oid}/evidencias", json={"descricao": "Recibo de protocolo", "referencia": "https://x"}))
    concluida = _dados(pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"}))
    assert concluida["situacao"] == "concluida" and concluida["evidencias"][0]["descricao"] == "Recibo de protocolo"


def test_revisao_obrigatoria_bloqueia_conclusao(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9084")
    oid = _cadastrar_e_liberar(pessoas["jessica"], "9084", "2027-07", "OC-4", revisao_obrigatoria=True, revisor="jonathan-oc")
    o = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    assert o["revisaoStatus"] == "pendente"

    r = pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"})
    assert r.status_code == 422 and "revisão" in r.json()["detail"].lower()

    # Só o revisor designado (ou gestor) revisa.
    assert pessoas["sandy"].post(f"{OC}/{oid}/revisao", json={"aceita": True}).status_code == 403
    aceita = _dados(pessoas["jonathan"].post(f"{OC}/{oid}/revisao", json={"aceita": True, "observacao": "confere"}))
    assert aceita["revisaoStatus"] == "aceita"
    concluida = _dados(pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"}))
    assert concluida["situacao"] == "concluida"


def test_dependencia_obrigatoria_e_ciclo(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9085")
    # Competências diferentes: cada uma tem seu próprio planejamento mensal (gerar/aprovar/liberar por mês).
    oid_a = _cadastrar_e_liberar(pessoas["jessica"], "9085", "2027-08", "OC-5A")
    oid_b = _cadastrar_e_liberar(pessoas["jessica"], "9085", "2027-09", "OC-5B")

    _dados(pessoas["jessica"].put(f"{OC}/{oid_b}/dependencias", json={"predecessoraOcorrenciaId": oid_a, "obrigatoria": True}))
    r = pessoas["sandy"].put(f"{OC}/{oid_b}/status", json={"situacao": "concluida"})
    assert r.status_code == 422 and "dependência" in r.json()["detail"].lower()

    # Só gestor configura dependências.
    assert pessoas["sandy"].put(f"{OC}/{oid_a}/dependencias",
                                json={"predecessoraOcorrenciaId": oid_b, "obrigatoria": True}).status_code == 403
    # A fecharia o ciclo com B (B depende de A; A não pode depender de B).
    assert pessoas["jessica"].put(f"{OC}/{oid_a}/dependencias",
                                  json={"predecessoraOcorrenciaId": oid_b, "obrigatoria": True}).status_code == 422

    _dados(pessoas["sandy"].put(f"{OC}/{oid_a}/status", json={"situacao": "concluida"}))
    concluida_b = _dados(pessoas["sandy"].put(f"{OC}/{oid_b}/status", json={"situacao": "concluida"}))
    assert concluida_b["situacao"] == "concluida"


def test_reabertura_limpa_conclusao_e_so_responsavel_ou_gestor_muda_status(pessoas, monkeypatch):
    # Planejamento é por competência GLOBAL (cobre todas as empresas) — nenhuma competência deste arquivo
    # pode se repetir entre testes, mesmo usando empresas diferentes.
    _usar_empresa(monkeypatch, "9086")
    oid = _cadastrar_e_liberar(pessoas["jessica"], "9086", "2027-11", "OC-6")
    assert pessoas["jonathan"].put(f"{OC}/{oid}/status", json={"situacao": "em_andamento"}).status_code == 404  # não é dele
    _dados(pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"}))
    reaberta = _dados(pessoas["jessica"].put(f"{OC}/{oid}/status", json={"situacao": "em_andamento", "observacao": "reaberta"}))
    assert reaberta["situacao"] == "em_andamento" and reaberta["concluidaEm"] is None and reaberta["concluidaPor"] == ""


def test_iniciar_checklist_registra_inicio_e_e_idempotente(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9088")
    oid = _cadastrar_e_liberar(pessoas["jessica"], "9088", "2031-02", "OC-8",
                              checklist=[{"ordem": 1, "texto": "Conferir saldo", "obrigatorio": True}])
    o = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    item_id = o["checklist"][0]["id"]
    assert o["checklist"][0]["iniciadoEm"] is None and o["checklist"][0]["iniciadoPor"] == ""

    iniciado = _dados(pessoas["sandy"].post(f"{OC}/{oid}/checklist/{item_id}/iniciar"))
    item = iniciado["checklist"][0]
    assert item["iniciadoEm"] is not None and item["iniciadoPor"] == "sandy-oc"
    primeiro_inicio = item["iniciadoEm"]

    # Idempotente: iniciar de novo não sobrescreve o primeiro timestamp.
    iniciado2 = _dados(pessoas["jessica"].post(f"{OC}/{oid}/checklist/{item_id}/iniciar"))
    assert iniciado2["checklist"][0]["iniciadoEm"] == primeiro_inicio and iniciado2["checklist"][0]["iniciadoPor"] == "sandy-oc"

    concluido = _dados(pessoas["sandy"].put(f"{OC}/{oid}/checklist/{item_id}", json=None, params={"concluido": True}))
    assert concluido["checklist"][0]["iniciadoEm"] == primeiro_inicio  # conclusão não mexe no início já registrado

    desmarcado = _dados(pessoas["sandy"].put(f"{OC}/{oid}/checklist/{item_id}", json=None, params={"concluido": False}))
    item_desmarcado = desmarcado["checklist"][0]
    assert item_desmarcado["concluido"] is False and item_desmarcado["concluidoPor"] == ""
    assert item_desmarcado["iniciadoEm"] == primeiro_inicio and item_desmarcado["iniciadoPor"] == "sandy-oc"  # preservado


def test_concluir_sem_iniciar_captura_inicio_retroativo(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9089")
    oid = _cadastrar_e_liberar(pessoas["jessica"], "9089", "2031-03", "OC-9",
                              checklist=[{"ordem": 1, "texto": "Validar cálculo", "obrigatorio": False}])
    o = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    item_id = o["checklist"][0]["id"]

    concluido = _dados(pessoas["sandy"].put(f"{OC}/{oid}/checklist/{item_id}", json=None, params={"concluido": True}))
    item = concluido["checklist"][0]
    assert item["iniciadoEm"] is not None and item["iniciadoEm"] == item["concluidoEm"]
    assert item["iniciadoPor"] == "sandy-oc" == item["concluidoPor"]


def test_anexar_arquivo_a_evidencia_e_versionar_retificacao(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9090")
    oid = _cadastrar_e_liberar(pessoas["jessica"], "9090", "2031-04", "OC-10", evidencia_obrigatoria=True)
    ev = _dados(pessoas["sandy"].post(f"{OC}/{oid}/evidencias", json={"descricao": "Validação MIT", "referencia": ""}))
    eid = ev["evidencias"][-1]["id"]

    r = pessoas["sandy"].post(f"{OC}/{oid}/evidencias/{eid}/anexos",
                              files={"arquivo": ("apuracao.xml", b"<xml>1</xml>", "application/xml")},
                              data={"tipoDocumentoCodigo": "mit_xml"})
    o = _dados(r)
    anexo = next(a for e in o["evidencias"] if e["id"] == eid for a in e["anexos"])
    assert anexo["nomeOriginal"] == "apuracao.xml" and anexo["versao"] == 1 and anexo["tipoDocumentoCodigo"] == "mit_xml"

    # Retificação: mesmo tipo de documento na mesma evidência vira versão 2, não substitui a anterior.
    o2 = _dados(pessoas["sandy"].post(f"{OC}/{oid}/evidencias/{eid}/anexos",
                                      files={"arquivo": ("apuracao-v2.xml", b"<xml>2</xml>", "application/xml")},
                                      data={"tipoDocumentoCodigo": "mit_xml"}))
    anexos = next(e for e in o2["evidencias"] if e["id"] == eid)["anexos"]
    assert sorted(a["versao"] for a in anexos) == [1, 2]

    baixado = pessoas["sandy"].get(f"{OC}/{oid}/evidencias/{eid}/anexos/{anexo['id']}/arquivo")
    assert baixado.status_code == 200 and baixado.content == b"<xml>1</xml>"

    # Quem não tem acesso à ocorrência não baixa (mesma régua de visibilidade — nunca 403 por existência).
    assert pessoas["jonathan"].get(f"{OC}/{oid}/evidencias/{eid}/anexos/{anexo['id']}/arquivo").status_code == 404


def test_listagem_escopo_todos_e_meus(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9087")
    _cadastrar_e_liberar(pessoas["jessica"], "9087", "2027-10", "OC-7")
    todos = _dados(pessoas["jessica"].get(OC, params={"escopo": "todos"}))
    meus_sandy = _dados(pessoas["sandy"].get(OC, params={"escopo": "todos"}))  # ignorado p/ quem não é gestor
    assert any(o["empresa"] == "9087" for o in todos)
    assert all(o["responsavel"] == "sandy-oc" or o["revisor"] == "sandy-oc" for o in meus_sandy)


def test_comentarios(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9200")
    oid = _cadastrar_e_liberar(pessoas["jessica"], "9200", "2031-10", "OC-10")
    assert pessoas["jonathan"].get(f"{OC}/{oid}/comentarios").status_code == 404  # nem responsável nem revisor

    com = _dados(pessoas["sandy"].post(f"{OC}/{oid}/comentarios", json={"texto": "falta conferir um lançamento"}))
    assert com["autor"] == "sandy-oc" and com["podeEditar"] and com["podeExcluir"]
    resp = _dados(pessoas["jessica"].post(f"{OC}/{oid}/comentarios", json={"texto": "já conferi", "respostaA": com["id"]}))
    assert resp["respostaA"] == com["id"]
    lista = _dados(pessoas["sandy"].get(f"{OC}/{oid}/comentarios"))
    assert [c["texto"] for c in lista] == ["falta conferir um lançamento", "já conferi"]

    assert pessoas["jessica"].put(f"{OC}/{oid}/comentarios/{com['id']}", json={"texto": "x"}).status_code == 403  # não é autor
    assert _dados(pessoas["sandy"].put(f"{OC}/{oid}/comentarios/{com['id']}", json={"texto": "editado"}))["texto"] == "editado"
    assert pessoas["sandy"].delete(f"{OC}/{oid}/comentarios/{resp['id']}").status_code == 403  # nem autor nem gestor
    assert pessoas["jessica"].delete(f"{OC}/{oid}/comentarios/{resp['id']}").status_code == 200  # gestor
