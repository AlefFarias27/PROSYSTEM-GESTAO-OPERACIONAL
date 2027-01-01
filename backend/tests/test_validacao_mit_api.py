"""Motor de comprovação fiscal (Fase 6) de ponta a ponta via API: anexar XML + PDF numa evidência, rodar a
validação, bloqueio de conclusão enquanto a última execução estiver reprovada, e liberação de exceção pelo
gestor. As regras e os tipos de documento usados aqui são um recorte mínimo (não o seed completo do MIT em
`0015_mit_seed.py`, que exige migração do Alembic — os testes só rodam `Base.metadata.create_all`) — o
suficiente para exercitar o fluxo real ponta a ponta; a cobertura de cada operação do motor já está em
`test_motor_validacao_unitario.py`.
"""
import json
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.gestao_planejamento import GestaoOcorrencia
from app.models.gestao_validacao import GestaoRegraValidacao, GestaoTipoDocumento, GestaoTipoDocumentoCampo
from app.schemas import SessionUser
from app.schemas_gestao import EmpresaGestao
from app.security.session import SESSION_COOKIE, assinar_sessao
from app.services import focco_service
from app.services import gestao_extracao_service as extracao
from app.services import gestao_service as svc

B = "/api/gestao"
PL = "/api/gestao/planejamento"
OC = "/api/gestao/ocorrencias"

_XML_COM_DEBITO = """<?xml version="1.0" encoding="UTF-8"?>
<ApuracaoDebitosDctf>
  <DadosIdentificadoresContribuinte><perApuracao>022026</perApuracao></DadosIdentificadoresContribuinte>
  <DebitosApurados>
    <DebitoApurado><codTrib>691201</codTrib><ctValor>4163.31</ctValor></DebitoApurado>
    <DebitoApurado><codTrib>585601</codTrib><ctValor>19264.17</ctValor></DebitoApurado>
  </DebitosApurados>
</ApuracaoDebitosDctf>""".encode("utf-8")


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


@pytest.fixture(scope="module")
def pessoas(cliente):
    permissoes_gestora = {t: "editar" for t in ("gestao", "utilitarios/gestao/cadastros", "utilitarios/gestao/catalogo",
                                                "utilitarios/gestao/perfis", "gestao/planejamento", "gestao/ocorrencias")}
    permissoes_comum = {"gestao/ocorrencias": "editar"}
    _dados(cliente.put("/api/acesso/usuarios/jessica-mit", json={"nome": "Jéssica", "modo": "tela", "permissoes": permissoes_gestora}))
    _dados(cliente.put("/api/acesso/usuarios/sandy-mit", json={"nome": "Sandy", "modo": "tela", "permissoes": permissoes_comum}))
    return {"jessica": _cliente("jessica-mit"), "sandy": _cliente("sandy-mit")}


def _config_motor_teste(modelo_id: int, codigo: str) -> None:
    """Cadastra um recorte mínimo de tipos de documento + 1 regra (soma do XML == total do PDF) para o
    modelo informado — equivalente reduzido do que `0015_mit_seed.py` faz de verdade em produção.
    `codigo` do tipo de documento é único globalmente (mesma regra de `gestao_tipo_documento.codigo` na
    migration 0014), daí o prefixo por teste."""
    with SessionLocal() as db:
        tipo_xml = GestaoTipoDocumento(modelo_id=modelo_id, codigo=f"mit_xml_{codigo}", nome="XML do MIT", formato="xml", obrigatorio=True, ativo=True)
        tipo_pdf = GestaoTipoDocumento(modelo_id=modelo_id, codigo=f"mit_pdf_{codigo}", nome="PDF do MIT", formato="pdf", obrigatorio=True, ativo=True)
        db.add_all([tipo_xml, tipo_pdf])
        db.flush()
        db.add_all([
            GestaoTipoDocumentoCampo(tipo_documento_id=tipo_xml.id, campo="debitos", tipo_dado="lista_registros",
                                     repeticao_xpath="DebitosApurados/DebitoApurado"),
            GestaoTipoDocumentoCampo(tipo_documento_id=tipo_pdf.id, campo="total_apurado", tipo_dado="decimal",
                                     rotulo_ancora="Total Apurado"),
        ])
        db.add(GestaoRegraValidacao(
            modelo_id=modelo_id, codigo="C1", categoria="C", descricao="Soma dos débitos confere com o total do PDF",
            severidade="erro", operacao="soma_igual", parametros_json=json.dumps({
                "somaDe": {"listaRef": {"documento": f"mit_xml_{codigo}", "campo": "debitos"}, "subcampo": "ctValor"},
                "igual": {"documento": f"mit_pdf_{codigo}", "campo": "total_apurado"},
            }), ordem=0, ativo=True,
        ))
        db.commit()


def _cadastrar_mit(jessica, empresa: str, competencia: str, codigo: str) -> int:
    modelo = _dados(jessica.post(f"{B}/atividades-modelo", json={
        "nome": f"MIT {codigo}", "descricao": "", "departamento": "", "tipo": "legal", "periodicidade": "mensal",
        "regraInterna": {"tipo": "dia_fixo_mes", "dia": 1, "diaInexistente": "ultimo_dia_mes", "ajuste": "manter"},
        "regraLegal": None, "deslocamentoMesLegal": 0, "deslocamentoMesInterno": 0, "calendarioInternoId": None,
        "calendarioLegalId": None, "responsavelPadrao": "sandy-mit", "revisorPadrao": "",
        "revisaoObrigatoria": False, "evidenciaObrigatoria": True,
        "referenciaNormativa": "", "vinculoModuloLegado": "", "vigenciaInicio": "", "vigenciaFim": "", "ativo": True,
        "checklist": [], "dependencias": [],
    }))
    _config_motor_teste(modelo["id"], codigo)
    perfil = _dados(jessica.post(f"{B}/perfis", json={"nome": f"Perfil {codigo}", "descricao": "", "ativo": True}))
    _dados(jessica.put(f"{B}/perfis/{perfil['id']}/atividades", json={"modeloId": modelo["id"]}))
    _dados(jessica.put(f"{B}/empresas/{empresa}/perfis", json={"perfilId": perfil["id"], "vigenciaInicio": "", "vigenciaFim": ""}))
    _dados(jessica.post(f"{PL}/gerar", params={"competencia": competencia}))
    _dados(jessica.post(f"{PL}/{competencia}/submeter"))
    _dados(jessica.post(f"{PL}/{competencia}/aprovar", json={}))
    _dados(jessica.post(f"{PL}/{competencia}/liberar"))
    with SessionLocal() as db:
        oc = db.query(GestaoOcorrencia).filter(GestaoOcorrencia.empresa == empresa, GestaoOcorrencia.modelo_id == modelo["id"],
                                               GestaoOcorrencia.competencia_referencia == competencia).one()
        return oc.id


def _anexar(cliente, oid: int, eid: int, *, tipo: str, conteudo: bytes, nome: str):
    return _dados(cliente.post(f"{OC}/{oid}/evidencias/{eid}/anexos", files={"arquivo": (nome, conteudo, "application/octet-stream")},
                               data={"tipoDocumentoCodigo": tipo}))


def test_validacao_aprovada_libera_conclusao(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9097")
    monkeypatch.setattr(extracao, "extrair_pdf", lambda conteudo, campos: {"total_apurado": Decimal("23427.48")})
    oid = _cadastrar_mit(pessoas["jessica"], "9097", "2031-05", "OK")
    ev = _dados(pessoas["sandy"].post(f"{OC}/{oid}/evidencias", json={"descricao": "MIT competência", "referencia": ""}))
    eid = ev["evidencias"][-1]["id"]

    r = pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"})
    assert r.status_code == 422 and "validação" in r.json()["detail"].lower()

    _anexar(pessoas["sandy"], oid, eid, tipo="mit_xml_OK", conteudo=_XML_COM_DEBITO, nome="mit.xml")
    _anexar(pessoas["sandy"], oid, eid, tipo="mit_pdf_OK", conteudo=b"pdf-fake", nome="mit.pdf")

    execucao = _dados(pessoas["sandy"].post(f"{OC}/{oid}/evidencias/{eid}/validar"))
    assert execucao["resultadoGeral"] == "aprovado"
    assert execucao["itens"][0]["codigo"] == "C1" and execucao["itens"][0]["status"] == "ok"

    concluida = _dados(pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"}))
    assert concluida["situacao"] == "concluida"


def test_validacao_reprovada_fica_pendente_liberacao_ate_gestor_aprovar(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9098")
    monkeypatch.setattr(extracao, "extrair_pdf", lambda conteudo, campos: {"total_apurado": Decimal("0.00")})
    oid = _cadastrar_mit(pessoas["jessica"], "9098", "2031-06", "REPROVA")
    ev = _dados(pessoas["sandy"].post(f"{OC}/{oid}/evidencias", json={"descricao": "MIT competência", "referencia": ""}))
    eid = ev["evidencias"][-1]["id"]
    _anexar(pessoas["sandy"], oid, eid, tipo="mit_xml_REPROVA", conteudo=_XML_COM_DEBITO, nome="mit.xml")
    _anexar(pessoas["sandy"], oid, eid, tipo="mit_pdf_REPROVA", conteudo=b"pdf-fake", nome="mit.pdf")

    execucao = _dados(pessoas["sandy"].post(f"{OC}/{oid}/evidencias/{eid}/validar"))
    assert execucao["resultadoGeral"] == "reprovado"
    assert execucao["itens"][0]["status"] == "erro"

    # Tentar concluir não bloqueia mais — fica pendente de liberação do gestor.
    pendente = _dados(pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"}))
    assert pendente["situacao"] == "pendente_liberacao" and pendente["concluidaPor"] == "sandy-mit"

    # Só o gestor libera a exceção.
    assert pessoas["sandy"].post(f"{OC}/{oid}/evidencias/{eid}/validacoes/{execucao['id']}/liberar",
                                 json={"motivo": "Confirmado com o cliente"}).status_code == 403
    liberada = _dados(pessoas["jessica"].post(f"{OC}/{oid}/evidencias/{eid}/validacoes/{execucao['id']}/liberar",
                                              json={"motivo": "Confirmado com o cliente"}))
    assert liberada["liberadoPor"] == "jessica-mit" and liberada["liberadoMotivo"] == "Confirmado com o cliente"

    # Aprovar já conclui de fato — com a ressalva marcada.
    concluida = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    assert concluida["situacao"] == "concluida" and concluida["concluidaPor"] == "sandy-mit"
    assert concluida["concluidaComRessalva"] is True


def test_validacao_reprovada_gestor_recusa_volta_pendente(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9100")
    monkeypatch.setattr(extracao, "extrair_pdf", lambda conteudo, campos: {"total_apurado": Decimal("0.00")})
    oid = _cadastrar_mit(pessoas["jessica"], "9100", "2031-08", "RECUSA")
    ev = _dados(pessoas["sandy"].post(f"{OC}/{oid}/evidencias", json={"descricao": "MIT competência", "referencia": ""}))
    eid = ev["evidencias"][-1]["id"]
    _anexar(pessoas["sandy"], oid, eid, tipo="mit_xml_RECUSA", conteudo=_XML_COM_DEBITO, nome="mit.xml")
    _anexar(pessoas["sandy"], oid, eid, tipo="mit_pdf_RECUSA", conteudo=b"pdf-fake", nome="mit.pdf")

    execucao = _dados(pessoas["sandy"].post(f"{OC}/{oid}/evidencias/{eid}/validar"))
    assert execucao["resultadoGeral"] == "reprovado"

    pendente = _dados(pessoas["sandy"].put(f"{OC}/{oid}/status", json={"situacao": "concluida"}))
    assert pendente["situacao"] == "pendente_liberacao"

    assert pessoas["sandy"].post(f"{OC}/{oid}/evidencias/{eid}/validacoes/{execucao['id']}/recusar",
                                 json={"motivo": "Documento não confere"}).status_code == 403
    recusada = _dados(pessoas["jessica"].post(f"{OC}/{oid}/evidencias/{eid}/validacoes/{execucao['id']}/recusar",
                                              json={"motivo": "Documento não confere"}))
    assert recusada["liberadoPor"] == ""

    voltou = _dados(pessoas["sandy"].get(f"{OC}/{oid}"))
    assert voltou["situacao"] == "pendente" and voltou["concluidaComRessalva"] is False
    assert "Documento não confere" in voltou["observacao"]


def test_xml_corrompido_nao_trava_vira_nao_verificado(pessoas, monkeypatch):
    _usar_empresa(monkeypatch, "9099")
    monkeypatch.setattr(extracao, "extrair_pdf", lambda conteudo, campos: {"total_apurado": Decimal("0.00")})
    oid = _cadastrar_mit(pessoas["jessica"], "9099", "2031-07", "CORROMPIDO")
    ev = _dados(pessoas["sandy"].post(f"{OC}/{oid}/evidencias", json={"descricao": "MIT competência", "referencia": ""}))
    eid = ev["evidencias"][-1]["id"]
    _anexar(pessoas["sandy"], oid, eid, tipo="mit_xml_CORROMPIDO", conteudo=b"<nao-fecha", nome="mit.xml")
    _anexar(pessoas["sandy"], oid, eid, tipo="mit_pdf_CORROMPIDO", conteudo=b"pdf-fake", nome="mit.pdf")

    execucao = _dados(pessoas["sandy"].post(f"{OC}/{oid}/evidencias/{eid}/validar"))
    assert execucao["resultadoGeral"] == "aprovado_ressalva"
    assert execucao["itens"][0]["status"] == "nao_verificado"
    assert "xml" in execucao["itens"][0]["descricao"].lower() or "corrompido" in execucao["itens"][0]["descricao"].lower()
