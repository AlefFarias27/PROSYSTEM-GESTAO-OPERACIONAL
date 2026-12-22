"""Planejamento de Atividades › Catálogo, Perfis e Exceções: herança de campo não sobrescrito, distinção entre
«não informado» (herda) e «explicitamente vazio» (`{"tipo": "nenhum"}`), conflito entre perfis divergentes
sinalizado (não resolvido silenciosamente), exceção de empresa desempatando o conflito, dependência circular
rejeitada e pré-visualização do motor de vencimento ponta a ponta.

Ninguém digita código: é gerado a partir do nome (slug único, sufixo automático em caso de nome repetido) e
nunca muda na edição — os testes conferem isso, não enviam `codigo` no payload."""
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
    _dados(cliente.put("/api/acesso/usuarios/jessica-cat", json={"nome": "Jéssica", "modo": "tela", "permissoes": permissoes}))
    return _cliente("jessica-cat")


REGRA_5_UTIL = {"tipo": "dia_util_mes", "n": 5, "aPartirDo": "inicio"}
REGRA_10_UTIL = {"tipo": "dia_util_mes", "n": 10, "aPartirDo": "inicio"}
REGRA_FIXO_20 = {"tipo": "dia_fixo_mes", "dia": 20, "diaInexistente": "ultimo_dia_mes", "ajuste": "manter"}


def _modelo_base(**over):
    base = {"nome": "EFD ICMS/IPI", "descricao": "", "departamento": "", "tipo": "legal", "periodicidade": "mensal",
            "regraInterna": REGRA_5_UTIL, "regraLegal": None, "deslocamentoMesLegal": 0, "deslocamentoMesInterno": 0,
            "calendarioInternoId": None, "calendarioLegalId": None, "responsavelPadrao": "", "revisorPadrao": "",
            "revisaoObrigatoria": False, "evidenciaObrigatoria": False, "referenciaNormativa": "", "vinculoModuloLegado": "",
            "vigenciaInicio": "", "vigenciaFim": "", "ativo": True, "checklist": [], "dependencias": []}
    return {**base, **over}


def test_codigo_e_gerado_do_nome_nao_colide_e_nao_muda_ao_editar(jessica, focco):
    m = _dados(jessica.post(f"{B}/atividades-modelo", json=_modelo_base()))
    assert m["codigo"] and m["regraInterna"] == REGRA_5_UTIL and m["regraLegal"] is None

    # Marcar explicitamente "sem prazo legal" é diferente de não informar; editar não muda o código.
    m2 = _dados(jessica.put(f"{B}/atividades-modelo/{m['id']}", json=_modelo_base(regraLegal={"tipo": "nenhum"})))
    assert m2["regraLegal"] == {"tipo": "nenhum"} and m2["codigo"] == m["codigo"]

    # Nome repetido não é erro: o código ganha sufixo automático, nunca colide.
    m3 = _dados(jessica.post(f"{B}/atividades-modelo", json=_modelo_base()))
    assert m3["codigo"] != m["codigo"]

    assert jessica.delete(f"{B}/atividades-modelo/{m['id']}").status_code == 200
    assert jessica.delete(f"{B}/atividades-modelo/{m3['id']}").status_code == 200


def test_checklist_dependencia_e_ciclo_rejeitado(jessica, focco):
    a = _dados(jessica.post(f"{B}/atividades-modelo", json=_modelo_base(
        nome="Atividade DEP-A", checklist=[{"ordem": 1, "texto": "Conferir saldo", "obrigatorio": True}])))
    assert a["checklist"] == [{"id": a["checklist"][0]["id"], "ordem": 1, "texto": "Conferir saldo", "obrigatorio": True}]

    b = _dados(jessica.post(f"{B}/atividades-modelo", json=_modelo_base(nome="Atividade DEP-B")))
    c = _dados(jessica.post(f"{B}/atividades-modelo", json=_modelo_base(
        nome="Atividade DEP-C", dependencias=[{"dependeDeModeloId": b["id"], "obrigatoria": True}])))
    assert c["dependencias"] == [b["id"]]

    # C depende de B; fazer B depender de C fecharia o ciclo
    assert jessica.put(f"{B}/atividades-modelo/{b['id']}", json=_modelo_base(
        nome="Atividade DEP-B", dependencias=[{"dependeDeModeloId": c["id"]}])).status_code == 422


def test_heranca_modelo_perfil_e_exceção_de_empresa(jessica, focco):
    modelo = _dados(jessica.post(f"{B}/atividades-modelo", json=_modelo_base(nome="Atividade HER-1", regraLegal=REGRA_FIXO_20)))
    perfil = _dados(jessica.post(f"{B}/perfis", json={"nome": "Simples Nacional – Comércio", "descricao": "", "ativo": True}))

    # Vínculo sem sobrescrita: herda tudo do modelo
    _dados(jessica.put(f"{B}/perfis/{perfil['id']}/atividades", json={"modeloId": modelo["id"]}))
    pre = _dados(jessica.get(f"{B}/atividades-modelo/{modelo['id']}/pre-visualizar",
                             params={"empresa": "9001", "competencia": "2026-12"}))
    assert pre["origemRegraInterna"] == "modelo" and pre["prazoInternoEfetivo"] == "2026-12-07"  # 5º dia útil
    assert pre["prazoLegalEfetivo"] == "2026-12-20" and pre["origemRegraLegal"] == "modelo"

    # Vincula a empresa ao perfil: nada muda ainda (perfil não sobrescreveu nada)
    _dados(jessica.put(f"{B}/empresas/9001/perfis", json={"perfilId": perfil["id"], "vigenciaInicio": "", "vigenciaFim": ""}))
    pre2 = _dados(jessica.get(f"{B}/atividades-modelo/{modelo['id']}/pre-visualizar",
                              params={"empresa": "9001", "competencia": "2026-12"}))
    assert pre2["origemRegraInterna"] == "modelo"

    # Perfil sobrescreve o prazo interno: passa a valer isso para a empresa
    _dados(jessica.put(f"{B}/perfis/{perfil['id']}/atividades",
                       json={"modeloId": modelo["id"], "regraInterna": REGRA_10_UTIL}))
    pre3 = _dados(jessica.get(f"{B}/atividades-modelo/{modelo['id']}/pre-visualizar",
                              params={"empresa": "9001", "competencia": "2026-12"}))
    assert pre3["origemRegraInterna"] == "perfil" and pre3["prazoInternoEfetivo"] == "2026-12-14"  # 10º dia útil

    # Exceção da própria empresa tem prioridade máxima, acima do perfil
    _dados(jessica.put(f"{B}/empresas/9001/excecoes",
                       json={"modeloId": modelo["id"], "regraInterna": REGRA_5_UTIL, "motivo": "pedido do cliente",
                             "vigenciaInicio": "", "vigenciaFim": ""}))
    pre4 = _dados(jessica.get(f"{B}/atividades-modelo/{modelo['id']}/pre-visualizar",
                              params={"empresa": "9001", "competencia": "2026-12"}))
    assert pre4["origemRegraInterna"] == "empresa" and pre4["prazoInternoEfetivo"] == "2026-12-07"


def test_conflito_entre_perfis_e_sinalizado_nao_decidido_silenciosamente(jessica, focco):
    modelo = _dados(jessica.post(f"{B}/atividades-modelo", json=_modelo_base(nome="Atividade CONF-1")))
    p1 = _dados(jessica.post(f"{B}/perfis", json={"nome": "Perfil 1", "descricao": "", "ativo": True}))
    p2 = _dados(jessica.post(f"{B}/perfis", json={"nome": "Perfil 2", "descricao": "", "ativo": True}))
    _dados(jessica.put(f"{B}/perfis/{p1['id']}/atividades", json={"modeloId": modelo["id"], "regraInterna": REGRA_5_UTIL}))
    _dados(jessica.put(f"{B}/perfis/{p2['id']}/atividades", json={"modeloId": modelo["id"], "regraInterna": REGRA_10_UTIL}))
    _dados(jessica.put(f"{B}/empresas/9001/perfis", json={"perfilId": p1["id"], "vigenciaInicio": "", "vigenciaFim": ""}))
    _dados(jessica.put(f"{B}/empresas/9001/perfis", json={"perfilId": p2["id"], "vigenciaInicio": "", "vigenciaFim": ""}))

    pre = _dados(jessica.get(f"{B}/atividades-modelo/{modelo['id']}/pre-visualizar",
                             params={"empresa": "9001", "competencia": "2026-12"}))
    assert pre["origemRegraInterna"] == "modelo"  # conflito: cai no modelo, não escolhe um dos dois por acaso
    assert len(pre["conflitos"]) == 1 and pre["conflitos"][0]["campo"] == "regraInterna"

    # Regras equivalentes (mesmo conteúdo) não geram conflito, mesmo vindas de perfis diferentes
    _dados(jessica.put(f"{B}/perfis/{p2['id']}/atividades", json={"modeloId": modelo["id"], "regraInterna": REGRA_5_UTIL}))
    pre2 = _dados(jessica.get(f"{B}/atividades-modelo/{modelo['id']}/pre-visualizar",
                              params={"empresa": "9001", "competencia": "2026-12"}))
    assert pre2["conflitos"] == [] and pre2["origemRegraInterna"] == "perfil"


def test_excluir_atividade_vinculada_a_perfil_e_bloqueado(jessica, focco):
    modelo = _dados(jessica.post(f"{B}/atividades-modelo", json=_modelo_base(nome="Atividade EXC-1")))
    perfil = _dados(jessica.post(f"{B}/perfis", json={"nome": "Perfil exclusão", "descricao": "", "ativo": True}))
    _dados(jessica.put(f"{B}/perfis/{perfil['id']}/atividades", json={"modeloId": modelo["id"]}))
    assert jessica.delete(f"{B}/atividades-modelo/{modelo['id']}").status_code == 422


def test_perfil_duplicado_no_mesmo_regime_tributario_e_bloqueado(jessica, focco):
    p1 = _dados(jessica.post(f"{B}/perfis", json={"nome": "Simples Nacional - Comércio REG-1", "descricao": "", "ativo": True,
                                                  "regimeTributario": "Simples Nacional"}))
    assert p1["regimeTributario"] == "Simples Nacional"
    r = jessica.post(f"{B}/perfis", json={"nome": "Simples Nacional - Serviço REG-1", "descricao": "", "ativo": True,
                                          "regimeTributario": "Simples Nacional"})
    assert r.status_code == 422

    # Editar o mesmo perfil mantendo o regime dele não deve se bloquear sozinho.
    editado = _dados(jessica.put(f"{B}/perfis/{p1['id']}", json={"nome": p1["nome"], "descricao": "atualizado", "ativo": True,
                                                                 "regimeTributario": "Simples Nacional"}))
    assert editado["descricao"] == "atualizado"
