"""Cadastro de empresas (grupo Focco + avulsas) com regime tributário: edição de uma empresa do Focco não
grava nome/cnpj (só regime/ativo/obs), exclusão bloqueada para origem Focco ou em uso, e a automação do
vínculo com o Planejamento de Atividades — mudar o regime de uma empresa fecha a vigência do perfil "dono" do
regime antigo e abre o vínculo com o perfil do regime novo (sem duplicar nem mexer em perfis sem regime)."""
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.schemas import SessionUser
from app.schemas_gestao import EmpresaGestao
from app.security.session import SESSION_COOKIE, assinar_sessao
from app.services import focco_service, topmanager_service
from app.services import gestao_service as svc

B = "/api/gestao"
EMPRESAS = [EmpresaGestao(chave="9001", nome="INDUSTRIA EXEMPLO LTDA", cnpj="00.000.000/0001-00", empresas=[9001])]
TOPMANAGER_EMPRESAS = [
    # Raiz de CNPJ diferente da do Focco acima: é uma empresa "nova", deve aparecer.
    EmpresaGestao(chave="8000000024", nome="TRIPLE 3 ENGENHARIA", cnpj="11.111.111/0001-11", empresas=[], origem="topmanager"),
    # Mesma raiz de CNPJ da empresa do Focco acima ("00000000"): é a mesma empresa, não deve duplicar.
    EmpresaGestao(chave="8000000002", nome="INDUSTRIA EXEMPLO FILIAL", cnpj="00.000.000/0002-81", empresas=[], origem="topmanager"),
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
    monkeypatch.setattr(focco_service, "plano", lambda atualizar=False: [])
    for campo, valor in (("focco_host", "oracle-teste"), ("focco_service_name", "teste"),
                         ("focco_username", "consulta"), ("focco_password", "segredo")):
        monkeypatch.setattr(settings, campo, valor)


@pytest.fixture
def topmanager(monkeypatch):
    monkeypatch.setattr(topmanager_service, "empresas", lambda atualizar=False: TOPMANAGER_EMPRESAS)


@pytest.fixture(scope="module")
def jessica(cliente):
    """Gestora: edita Cadastros, Catálogo, Perfis e Planejamento mensal."""
    permissoes = {t: "editar" for t in ("gestao", "utilitarios/gestao/cadastros", "utilitarios/gestao/catalogo",
                                        "utilitarios/gestao/perfis", "gestao/planejamento")}
    _dados(cliente.put("/api/acesso/usuarios/jessica-emp", json={"nome": "Jéssica", "modo": "tela", "permissoes": permissoes}))
    return _cliente("jessica-emp")


def _empresa_in(**over):
    base = {"nome": "Cliente Externo Ltda", "cnpj": "", "regimeTributario": None, "ativo": True, "obs": ""}
    return {**base, **over}


def test_cadastro_de_empresa_avulsa_aparece_no_contexto(jessica, focco):
    e = _dados(jessica.post(f"{B}/empresas", json=_empresa_in(nome="Cliente Avulso CAD-1")))
    assert e["origem"] == "avulsa" and e["chave"].isdigit() and int(e["chave"]) >= 9_000_000_000

    ctx = _dados(jessica.get(f"{B}/contexto"))
    assert e["chave"] in [x["chave"] for x in ctx["empresas"]]


def test_editar_empresa_focco_ignora_nome_e_cnpj(jessica, focco):
    foc = next(x for x in _dados(jessica.get(f"{B}/empresas")) if x["chave"] == "9001")
    editada = _dados(jessica.put(f"{B}/empresas/{foc['id']}", json=_empresa_in(
        nome="NOME QUE NAO DEVERIA GRAVAR", cnpj="99.999.999/9999-99", regimeTributario="Lucro Real", obs="nota")))
    assert editada["nome"] == "INDUSTRIA EXEMPLO LTDA" and editada["cnpj"] == "00.000.000/0001-00"
    assert editada["regimeTributario"] == "Lucro Real" and editada["obs"] == "nota"


def test_excluir_empresa_focco_e_bloqueado(jessica, focco):
    foc = next(x for x in _dados(jessica.get(f"{B}/empresas")) if x["chave"] == "9001")
    assert jessica.delete(f"{B}/empresas/{foc['id']}").status_code == 422


def test_excluir_empresa_avulsa_em_uso_e_bloqueado(jessica, focco):
    e = _dados(jessica.post(f"{B}/empresas", json=_empresa_in(nome="Em Uso CAD-2")))
    _dados(jessica.post(f"{B}/certificados", json={"empresa": e["chave"], "nome": "e-CNPJ", "tipo": "A1",
                                                    "validade": "2027-01-10", "responsavel": "jessica-emp"}))
    assert jessica.delete(f"{B}/empresas/{e['id']}").status_code == 422


def test_excluir_empresa_avulsa_sem_uso_funciona(jessica, focco):
    e = _dados(jessica.post(f"{B}/empresas", json=_empresa_in(nome="Sem Uso CAD-3")))
    assert jessica.delete(f"{B}/empresas/{e['id']}").status_code == 200


def test_mudar_regime_sem_perfil_cadastrado_nao_quebra(jessica, focco):
    # "Lucro Presumido" ainda não tem perfil dono nenhum nesta suíte — mudar pra ele não deve quebrar nada.
    e = _dados(jessica.post(f"{B}/empresas", json=_empresa_in(nome="Sem Perfil CAD-5", regimeTributario="Lucro Presumido")))
    assert _dados(jessica.get(f"{B}/empresas/{e['chave']}/perfis")) == []


def test_regime_cria_pendencia_confirma_e_revincula_ao_mudar_de_novo(jessica, focco):
    """Os 3 regimes são globais (só um perfil "dono" de cada em toda a suíte) — este teste cobre, numa única
    sequência com "Lucro Real"/"Lucro Presumido": vinculação automática nasce PENDENTE (não confirmada direto),
    confirmar a pendência ativa de fato o vínculo, e trocar de regime depois de confirmado fecha a vigência
    (preserva histórico) em vez de apagar — diferente de uma pendência nunca confirmada (ver próximo teste)."""
    # Empresa cadastrada ANTES de existir um perfil "Lucro Real": fica sem vínculo por enquanto.
    e = _dados(jessica.post(f"{B}/empresas", json=_empresa_in(nome="Empresa Regime CAD-4", regimeTributario="Lucro Real")))
    assert _dados(jessica.get(f"{B}/empresas/{e['chave']}/perfis")) == []

    real = _dados(jessica.post(f"{B}/perfis", json={"nome": "Perfil Real CAD-4", "descricao": "", "ativo": True,
                                                    "regimeTributario": "Lucro Real"}))
    vinculos = _dados(jessica.get(f"{B}/empresas/{e['chave']}/perfis"))
    assert len(vinculos) == 1 and vinculos[0]["perfilId"] == real["id"] and vinculos[0]["status"] == "pendente"

    rid = vinculos[0]["id"]
    confirmados = _dados(jessica.put(f"{B}/empresas/{e['chave']}/perfis/{rid}/decisao", json={"status": "vinculada"}))
    assert confirmados[0]["status"] == "vinculada"

    presumido = _dados(jessica.post(f"{B}/perfis", json={"nome": "Perfil Presumido CAD-4", "descricao": "", "ativo": True,
                                                         "regimeTributario": "Lucro Presumido"}))
    _dados(jessica.put(f"{B}/empresas/{e['id']}", json=_empresa_in(nome="Empresa Regime CAD-4", regimeTributario="Lucro Presumido")))
    vinculos2 = _dados(jessica.get(f"{B}/empresas/{e['chave']}/perfis"))
    pendentes = [v for v in vinculos2 if v["status"] == "pendente"]
    assert len(pendentes) == 1 and pendentes[0]["perfilId"] == presumido["id"]
    fechado = next(v for v in vinculos2 if v["perfilId"] == real["id"])
    assert fechado["status"] == "vinculada" and fechado["vigenciaFim"] != ""


def test_pendencia_nunca_confirmada_e_removida_ao_mudar_de_regime(jessica, focco):
    """Reaproveita o perfil "Lucro Real" já criado no teste anterior (regimes são globais na suíte). Uma
    pendência nunca confirmada não vira histórico: ao mudar o regime de novo, ela é removida (nunca teve
    efeito real), diferente do caso já confirmado."""
    e = _dados(jessica.post(f"{B}/empresas", json=_empresa_in(nome="Empresa Pendente CAD-7", regimeTributario="Lucro Real")))
    vinculos = _dados(jessica.get(f"{B}/empresas/{e['chave']}/perfis"))
    assert len(vinculos) == 1 and vinculos[0]["status"] == "pendente"

    _dados(jessica.put(f"{B}/empresas/{e['id']}", json=_empresa_in(nome="Empresa Pendente CAD-7", regimeTributario="Lucro Presumido")))
    vinculos2 = _dados(jessica.get(f"{B}/empresas/{e['chave']}/perfis"))
    assert len(vinculos2) == 1  # a pendência do regime antigo não ficou (foi removida, não fechada)
    assert vinculos2[0]["status"] == "pendente"  # só a nova pendência (Presumido) existe


def test_decisao_nao_aplica_e_permanente(jessica, focco):
    """Reaproveita o perfil "Lucro Presumido" já criado acima. Rejeitar uma pendência é definitivo: mudar de
    regime e voltar não recria a sugestão."""
    e = _dados(jessica.post(f"{B}/empresas", json=_empresa_in(nome="Empresa Rejeita CAD-8", regimeTributario="Lucro Presumido")))
    vinculos = _dados(jessica.get(f"{B}/empresas/{e['chave']}/perfis"))
    assert len(vinculos) == 1 and vinculos[0]["status"] == "pendente"
    rid = vinculos[0]["id"]
    rejeitado = _dados(jessica.put(f"{B}/empresas/{e['chave']}/perfis/{rid}/decisao", json={"status": "nao_aplica"}))
    assert rejeitado[0]["status"] == "nao_aplica"

    _dados(jessica.put(f"{B}/empresas/{e['id']}", json=_empresa_in(nome="Empresa Rejeita CAD-8", regimeTributario="Lucro Real")))
    _dados(jessica.put(f"{B}/empresas/{e['id']}", json=_empresa_in(nome="Empresa Rejeita CAD-8", regimeTributario="Lucro Presumido")))
    vinculos2 = _dados(jessica.get(f"{B}/empresas/{e['chave']}/perfis"))
    assert not any(v["status"] == "pendente" for v in vinculos2)


def test_vinculo_manual_nasce_vinculada(jessica, focco):
    e = _dados(jessica.post(f"{B}/empresas", json=_empresa_in(nome="Empresa Manual CAD-9")))
    perfil = _dados(jessica.post(f"{B}/perfis", json={"nome": "Perfil Genérico CAD-9", "descricao": "", "ativo": True}))
    vinculos = _dados(jessica.put(f"{B}/empresas/{e['chave']}/perfis",
                                   json={"perfilId": perfil["id"], "vigenciaInicio": "", "vigenciaFim": ""}))
    assert vinculos[0]["status"] == "vinculada"


def test_pendencia_nao_entra_na_previa_ate_confirmar(jessica, focco):
    """Ponta a ponta: reaproveita o perfil "Lucro Real" já criado acima (regimes são globais na suíte), vincula
    uma atividade a ele, e confirma que uma empresa nova com esse regime só entra na geração da prévia depois
    de confirmada a pendência."""
    perfis = _dados(jessica.get(f"{B}/perfis"))
    perfil_real = next(p for p in perfis if p["regimeTributario"] == "Lucro Real")
    corpo_modelo = {
        "nome": "Atividade CAD-10", "descricao": "", "departamento": "", "tipo": "interna", "periodicidade": "mensal",
        "regraInterna": {"tipo": "dia_fixo_mes", "dia": 10, "diaInexistente": "ultimo_dia_mes", "ajuste": "manter"},
        "regraLegal": None, "deslocamentoMesLegal": 0, "deslocamentoMesInterno": 0, "calendarioInternoId": None,
        "calendarioLegalId": None, "responsavelPadrao": "jessica-emp", "revisorPadrao": "", "revisaoObrigatoria": False,
        "evidenciaObrigatoria": False, "referenciaNormativa": "", "vinculoModuloLegado": "", "vigenciaInicio": "",
        "vigenciaFim": "", "ativo": True, "checklist": [], "dependencias": [],
    }
    modelo = _dados(jessica.post(f"{B}/atividades-modelo", json=corpo_modelo))
    _dados(jessica.put(f"{B}/perfis/{perfil_real['id']}/atividades", json={"modeloId": modelo["id"]}))

    empresa = _dados(jessica.post(f"{B}/empresas", json=_empresa_in(nome="Empresa Prévia CAD-10", regimeTributario="Lucro Real")))
    _dados(jessica.post(f"{B}/planejamento/gerar", params={"competencia": "2030-01"}))
    itens = _dados(jessica.get(f"{B}/planejamento/2030-01/itens"))
    assert not any(i["empresa"] == empresa["chave"] for i in itens)  # pendente: ainda não entra

    vinculos = _dados(jessica.get(f"{B}/empresas/{empresa['chave']}/perfis"))
    rid = next(v["id"] for v in vinculos if v["perfilId"] == perfil_real["id"])
    _dados(jessica.put(f"{B}/empresas/{empresa['chave']}/perfis/{rid}/decisao", json={"status": "vinculada"}))
    _dados(jessica.post(f"{B}/planejamento/gerar", params={"competencia": "2030-01"}))
    itens2 = _dados(jessica.get(f"{B}/planejamento/2030-01/itens"))
    assert any(i["empresa"] == empresa["chave"] for i in itens2)  # confirmado: agora entra

    # Inativa o modelo para não "vazar" em gerações de prévia de outros testes (sem vigência restritiva, uma
    # atividade mensal ativa entraria em qualquer competência gerada depois deste teste na mesma suíte).
    _dados(jessica.put(f"{B}/atividades-modelo/{modelo['id']}", json={**corpo_modelo, "ativo": False}))


def test_empresa_topmanager_aparece_e_nao_duplica_a_do_focco(jessica, focco, topmanager):
    empresas = _dados(jessica.get(f"{B}/empresas"))
    chaves = {e["chave"]: e for e in empresas}
    assert "8000000024" in chaves and chaves["8000000024"]["origem"] == "topmanager"
    assert "8000000002" not in chaves  # mesma raiz de CNPJ da empresa 9001 do Focco: não duplica


def test_editar_empresa_topmanager_ignora_nome_e_cnpj(jessica, focco, topmanager):
    tm = next(x for x in _dados(jessica.get(f"{B}/empresas")) if x["chave"] == "8000000024")
    editada = _dados(jessica.put(f"{B}/empresas/{tm['id']}", json=_empresa_in(
        nome="NOME QUE NAO DEVERIA GRAVAR", cnpj="99.999.999/9999-99", regimeTributario="Lucro Presumido", obs="nota")))
    assert editada["nome"] == "TRIPLE 3 ENGENHARIA" and editada["cnpj"] == "11.111.111/0001-11"
    assert editada["regimeTributario"] == "Lucro Presumido" and editada["obs"] == "nota"


def test_excluir_empresa_topmanager_e_bloqueado(jessica, focco, topmanager):
    tm = next(x for x in _dados(jessica.get(f"{B}/empresas")) if x["chave"] == "8000000024")
    assert jessica.delete(f"{B}/empresas/{tm['id']}").status_code == 422
