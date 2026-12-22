"""Integração das ocorrências com o legado (Fase 3): liberação bloqueada sem mapeamento cadastrado, vínculo
criado na liberação, hook síncrono refletindo a conclusão da atividade fiscal legada na ocorrência, ocorrência
sem vínculo não afetada, e reconciliação idempotente (2x não diverge nem duplica).

Usa empresa própria deste arquivo (nunca repetida), pelo mesmo motivo dos demais arquivos desta fase: o
banco SQLite é compartilhado pela sessão de testes inteira."""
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
VI = "/api/gestao/vinculos"


def _dados(r):
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]


def _cliente(username: str) -> TestClient:
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, assinar_sessao(SessionUser(id=9, username=username, nome=username.title(), role="usuario")))
    return c


def _usar_empresa(monkeypatch, chave: str) -> None:
    empresas = [EmpresaGestao(chave=chave, nome=f"EMPRESA TESTE {chave}", cnpj="44.444.444/0001-44", empresas=[int(chave)])]
    monkeypatch.setattr(svc, "empresas_focco", lambda: empresas)
    monkeypatch.setattr(focco_service, "plano", lambda atualizar=False: [])
    for campo, valor in (("focco_host", "oracle-teste"), ("focco_service_name", "teste"),
                         ("focco_username", "consulta"), ("focco_password", "segredo")):
        monkeypatch.setattr(settings, campo, valor)


@pytest.fixture(scope="module")
def jessica(cliente):
    permissoes = {t: "editar" for t in ("gestao", "utilitarios/gestao/cadastros", "utilitarios/gestao/catalogo",
                                        "utilitarios/gestao/perfis", "utilitarios/gestao/vinculos",
                                        "gestao/planejamento", "gestao/ocorrencias", "gestao/fiscais")}
    _dados(cliente.put("/api/acesso/usuarios/jessica-vinc", json={"nome": "Jéssica", "modo": "tela", "permissoes": permissoes}))
    return _cliente("jessica-vinc")


def _cadastrar_catalogo_vinculado(jessica, empresa: str, competencia: str, codigo: str, responsavel="jessica-vinc") -> int:
    """Atividade mensal (prazo interno dia 1, sem deslocamento — cai na própria competência), marcada para
    vínculo com `atividade_fiscal`, vinculada a um perfil próprio e à empresa. Devolve o modeloId."""
    modelo = _dados(jessica.post(f"{B}/atividades-modelo", json={
        "nome": f"Atividade {codigo}", "descricao": "", "departamento": "", "tipo": "legal", "periodicidade": "mensal",
        "regraInterna": {"tipo": "dia_fixo_mes", "dia": 1, "diaInexistente": "ultimo_dia_mes", "ajuste": "manter"},
        "regraLegal": None, "deslocamentoMesLegal": 0, "deslocamentoMesInterno": 0, "calendarioInternoId": None,
        "calendarioLegalId": None, "responsavelPadrao": responsavel, "revisorPadrao": "",
        "revisaoObrigatoria": False, "evidenciaObrigatoria": False, "referenciaNormativa": "",
        "vinculoModuloLegado": "atividade_fiscal", "vigenciaInicio": "", "vigenciaFim": "", "ativo": True,
        "checklist": [], "dependencias": [],
    }))
    perfil = _dados(jessica.post(f"{B}/perfis", json={"nome": f"Perfil {codigo}", "descricao": "", "ativo": True}))
    _dados(jessica.put(f"{B}/perfis/{perfil['id']}/atividades", json={"modeloId": modelo["id"]}))
    _dados(jessica.put(f"{B}/empresas/{empresa}/perfis", json={"perfilId": perfil["id"], "vigenciaInicio": "", "vigenciaFim": ""}))
    return modelo["id"]


def _cadastrar_atividade_legada(jessica, empresa: str, competencia: str, codigo: str, responsavel="jessica-vinc") -> int:
    obrigacao = _dados(jessica.post(f"{B}/obrigacoes", json={"nome": f"Obrigação {codigo}", "esfera": "Federal"}))
    atividade = _dados(jessica.post(f"{B}/atividades", json={
        "empresa": empresa, "descricao": f"Atividade legada {codigo}", "obrigacaoId": obrigacao["id"],
        "responsavel": responsavel, "periodicidade": "Mensal", "primeiroVencimento": f"{competencia}-01", "obs": "",
    }))
    return atividade["id"]


def test_liberacao_bloqueada_sem_mapeamento_e_liberada_apos_cadastrar(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9091")
    modelo_id = _cadastrar_catalogo_vinculado(jessica, "9091", "2028-01", "VINC-1")
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2028-01"}))
    _dados(jessica.post(f"{PL}/2028-01/submeter"))
    _dados(jessica.post(f"{PL}/2028-01/aprovar", json={}))

    r = jessica.post(f"{PL}/2028-01/liberar")
    assert r.status_code == 422 and "mapeamento" in r.json()["detail"].lower()

    legado_id = _cadastrar_atividade_legada(jessica, "9091", "2028-01", "VINC-1")
    _dados(jessica.put(f"{VI}/mapeamento", params={"empresa": "9091"},
                       json={"modeloId": modelo_id, "moduloLegado": "atividade_fiscal", "registroLegadoId": str(legado_id)}))

    liberado = _dados(jessica.post(f"{PL}/2028-01/liberar"))
    assert liberado["situacao"] == "liberado"

    vinculos = _dados(jessica.get(VI, params={"empresa": "9091"}))
    assert len(vinculos) == 1 and vinculos[0]["moduloLegado"] == "atividade_fiscal" and vinculos[0]["registroLegadoId"] == str(legado_id)

    ocorrencias = _dados(jessica.get(OC, params={"escopo": "todos"}))
    oc = next(o for o in ocorrencias if o["empresa"] == "9091")
    assert oc["situacao"] == "pendente"

    # Concluir a atividade LEGADA reflete na ocorrência vinculada (hook síncrono).
    _dados(jessica.post(f"{B}/atividades/{legado_id}/concluir", json={"obs": "feito"}))
    oc2 = _dados(jessica.get(f"{OC}/{oc['id']}"))
    assert oc2["situacao"] == "concluida"

    # Desfazer no legado reabre a ocorrência.
    _dados(jessica.post(f"{B}/atividades/{legado_id}/desfazer"))
    oc3 = _dados(jessica.get(f"{OC}/{oc['id']}"))
    assert oc3["situacao"] == "pendente"


def test_ocorrencia_sem_vinculo_nao_e_afetada(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9092")
    modelo = _dados(jessica.post(f"{B}/atividades-modelo", json={
        "nome": "Atividade VINC-2", "descricao": "", "departamento": "", "tipo": "interna", "periodicidade": "mensal",
        "regraInterna": {"tipo": "dia_fixo_mes", "dia": 1, "diaInexistente": "ultimo_dia_mes", "ajuste": "manter"},
        "regraLegal": None, "deslocamentoMesLegal": 0, "deslocamentoMesInterno": 0, "calendarioInternoId": None,
        "calendarioLegalId": None, "responsavelPadrao": "jessica-vinc", "revisorPadrao": "", "revisaoObrigatoria": False,
        "evidenciaObrigatoria": False, "referenciaNormativa": "", "vinculoModuloLegado": "", "vigenciaInicio": "",
        "vigenciaFim": "", "ativo": True, "checklist": [], "dependencias": [],
    }))
    perfil = _dados(jessica.post(f"{B}/perfis", json={"nome": "Perfil VINC-2", "descricao": "", "ativo": True}))
    _dados(jessica.put(f"{B}/perfis/{perfil['id']}/atividades", json={"modeloId": modelo["id"]}))
    _dados(jessica.put(f"{B}/empresas/9092/perfis", json={"perfilId": perfil["id"], "vigenciaInicio": "", "vigenciaFim": ""}))
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2028-02"}))
    _dados(jessica.post(f"{PL}/2028-02/submeter"))
    _dados(jessica.post(f"{PL}/2028-02/aprovar", json={}))
    liberado = _dados(jessica.post(f"{PL}/2028-02/liberar"))  # sem vinculoModuloLegado: não bloqueia
    assert liberado["situacao"] == "liberado"

    atualizados, total = _dados(jessica.post(f"{VI}/reconciliar", params={"empresa": "9092"})), None
    assert atualizados["atualizados"] == 0 and atualizados["total"] == 0  # nenhum vínculo criado para esta empresa


def test_reconciliar_e_idempotente(jessica, monkeypatch):
    _usar_empresa(monkeypatch, "9093")
    modelo_id = _cadastrar_catalogo_vinculado(jessica, "9093", "2028-03", "VINC-3")
    legado_id = _cadastrar_atividade_legada(jessica, "9093", "2028-03", "VINC-3")
    _dados(jessica.put(f"{VI}/mapeamento", params={"empresa": "9093"},
                       json={"modeloId": modelo_id, "moduloLegado": "atividade_fiscal", "registroLegadoId": str(legado_id)}))
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": "2028-03"}))
    _dados(jessica.post(f"{PL}/2028-03/submeter"))
    _dados(jessica.post(f"{PL}/2028-03/aprovar", json={}))
    _dados(jessica.post(f"{PL}/2028-03/liberar"))

    _dados(jessica.post(f"{B}/atividades/{legado_id}/concluir", json={}))
    r1 = _dados(jessica.post(f"{VI}/reconciliar", params={"empresa": "9093"}))
    r2 = _dados(jessica.post(f"{VI}/reconciliar", params={"empresa": "9093"}))
    assert r1["total"] == 1 and r2["total"] == 1
    assert r2["atualizados"] == 0  # já estava sincronizado pelo hook; reconciliar de novo não "atualiza" de novo

    vinculos = _dados(jessica.get(VI, params={"empresa": "9093"}))
    assert len(vinculos) == 1  # idempotente: nunca duplica
