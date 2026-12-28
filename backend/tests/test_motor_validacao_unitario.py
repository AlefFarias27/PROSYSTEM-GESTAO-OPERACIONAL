"""Testes unitários (sem banco) do motor de comprovação fiscal: extração de XML/PDF + avaliação de regras.

Os XML abaixo reproduzem a estrutura real do MIT (raiz `ApuracaoDebitosDctf`) com os valores que o usuário
confirmou nos dois arquivos anexados na especificação (competência 02/2026 com débitos de
PIS=4.163,31/COFINS=19.264,17 somando 23.427,48 em Real Trimestral; competência 01/2026 zerada) — os bytes
originais não ficaram disponíveis neste ambiente de teste, então a estrutura foi recriada fielmente a partir
da própria configuração de extração (mesmas tags/xpaths usados no cadastro do tipo de documento).
"""
import json
from decimal import Decimal

from app.models.gestao_validacao import GestaoRegraValidacao, GestaoTipoDocumentoCampo
from app.services import gestao_extracao_service as extracao
from app.services import gestao_regras_service as regras


def _campo(**kw) -> GestaoTipoDocumentoCampo:
    base = dict(id=1, tipo_documento_id=1, campo="", rotulo="", tipo_dado="texto", xpath="", repeticao_xpath="",
               rotulo_ancora="", captura="", pagina=None, ordem=0)
    base.update(kw)
    return GestaoTipoDocumentoCampo(**base)


CAMPOS_XML = [
    _campo(campo="insc_contrib", tipo_dado="texto", xpath="DadosIdentificadoresContribuinte/inscContrib"),
    _campo(campo="per_apuracao", tipo_dado="texto", xpath="DadosIdentificadoresContribuinte/perApuracao"),
    _campo(campo="ident_efd", tipo_dado="texto", xpath="DadosIdentificadoresContribuinte/identEfd"),
    _campo(campo="ind_zerada", tipo_dado="texto", xpath="DadosIdentificadoresContribuinte/indZerada"),
    _campo(campo="forma_tributacao", tipo_dado="texto", xpath="DadosIdentificadoresApuracaoMit/formaTributacao"),
    _campo(campo="regime_pis_cofins", tipo_dado="texto", xpath="DadosIdentificadoresApuracaoMit/regimePisCofins"),
    _campo(campo="debitos", tipo_dado="lista_registros", repeticao_xpath="DebitosApurados/DebitoApurado"),
]

CAMPOS_PDF = [
    _campo(campo="cnpj", tipo_dado="texto", rotulo_ancora="CNPJ"),
    _campo(campo="identificador", tipo_dado="texto", rotulo_ancora="Identificador"),
    _campo(campo="periodo_apuracao", tipo_dado="texto", rotulo_ancora="Período da Apuração"),
    _campo(campo="data_encerramento", tipo_dado="data_aaaammdd", rotulo_ancora="Encerrada em"),
    _campo(campo="pendencias", tipo_dado="flag_presente", rotulo_ancora="Sem pendências impeditivas"),
    _campo(campo="total_apurado", tipo_dado="decimal", rotulo_ancora="Total Apurado"),
]


def _xml_fevereiro() -> bytes:
    return """<?xml version="1.0" encoding="UTF-8"?>
<ApuracaoDebitosDctf>
  <DadosIdentificadoresContribuinte>
    <inscContrib>55802007000119</inscContrib>
    <perApuracao>022026</perApuracao>
    <identEfd>21371109</identEfd>
    <indConteudo>1</indConteudo>
    <indZerada>0</indZerada>
  </DadosIdentificadoresContribuinte>
  <DadosIdentificadoresApuracaoMit>
    <qualificacaoPj>8</qualificacaoPj>
    <formaTributacao>1</formaTributacao>
    <crvm>2</crvm>
    <regimePisCofins>1</regimePisCofins>
  </DadosIdentificadoresApuracaoMit>
  <DebitosApurados>
    <DebitoApurado><codTrib>691201</codTrib><ctValor>4163.31</ctValor><paDebito>022026</paDebito></DebitoApurado>
    <DebitoApurado><codTrib>585601</codTrib><ctValor>19264.17</ctValor><paDebito>022026</paDebito></DebitoApurado>
  </DebitosApurados>
</ApuracaoDebitosDctf>""".encode("utf-8")


def _xml_janeiro_zerado() -> bytes:
    return """<?xml version="1.0" encoding="UTF-8"?>
<ApuracaoDebitosDctf>
  <DadosIdentificadoresContribuinte>
    <inscContrib>55802007000119</inscContrib>
    <perApuracao>012026</perApuracao>
    <identEfd>20875177</identEfd>
    <indConteudo>0</indConteudo>
    <indZerada>1</indZerada>
  </DadosIdentificadoresContribuinte>
  <DadosIdentificadoresApuracaoMit>
    <qualificacaoPj>8</qualificacaoPj>
    <formaTributacao>1</formaTributacao>
    <crvm>2</crvm>
    <regimePisCofins>1</regimePisCofins>
  </DadosIdentificadoresApuracaoMit>
  <DebitosApurados/>
</ApuracaoDebitosDctf>""".encode("utf-8")


def test_extrai_xml_com_debitos():
    saida = extracao.extrair_xml(_xml_fevereiro(), CAMPOS_XML)
    assert saida["per_apuracao"] == "022026"
    assert saida["ident_efd"] == "21371109"
    assert saida["ind_zerada"] == "0"
    assert saida["forma_tributacao"] == "1"
    assert len(saida["debitos"]) == 2
    assert saida["debitos"][0] == {"codTrib": "691201", "ctValor": "4163.31", "paDebito": "022026"}


def test_extrai_xml_zerado():
    saida = extracao.extrair_xml(_xml_janeiro_zerado(), CAMPOS_XML)
    assert saida["ind_zerada"] == "1"
    assert saida["debitos"] == []


def test_xml_corrompido_vira_erro_extracao_nunca_trava():
    try:
        extracao.extrair_xml(b"<nao-fecha>", CAMPOS_XML)
        assert False, "deveria ter levantado ErroExtracao"
    except extracao.ErroExtracao:
        pass


def test_capturar_rotulo_partido_em_duas_linhas():
    texto_bruto = "Total\nApurado:\nR$\n0,00\nSem pendências impeditivas de emissão de certidão"
    normalizado = __import__("re").sub(r"\s+", " ", texto_bruto)
    campo_total = CAMPOS_PDF[5]
    assert extracao._capturar(normalizado, campo_total) == "0,00"
    campo_pendencias = CAMPOS_PDF[4]
    assert extracao._capturar(normalizado, campo_pendencias) == "sim"


def test_texto_para_decimal_pt_br_e_xml():
    assert extracao._texto_para_decimal("23.427,48") == Decimal("23427.48")
    assert extracao._texto_para_decimal("4163.31") == Decimal("4163.31")
    assert extracao._texto_para_decimal("") is None


def _regra(**kw) -> GestaoRegraValidacao:
    base = dict(id=1, modelo_id=1, codigo="X1", categoria="X", descricao="", severidade="erro", operacao="",
               parametros_json="{}", ordem=0, ativo=True)
    base.update(kw)
    r = GestaoRegraValidacao(**base)
    return r


def test_soma_igual_bate_entre_xml_e_pdf():
    ctx = regras.Contexto(
        empresa="9090", empresa_regime="Lucro Real", competencia="2026-02",
        documentos={
            "mit_xml": extracao.extrair_xml(_xml_fevereiro(), CAMPOS_XML),
            "mit_pdf": {"total_apurado": Decimal("23427.48")},
        },
    )
    regra = _regra(operacao="soma_igual", parametros_json=json.dumps({
        "somaDe": {"listaRef": {"documento": "mit_xml", "campo": "debitos"}, "subcampo": "ctValor"},
        "igual": {"documento": "mit_pdf", "campo": "total_apurado"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "ok"


def test_soma_diverge_entre_xml_de_fevereiro_e_pdf_de_janeiro_reprova():
    """Caso 3 dos "testes mínimos" do pedido: XML de fevereiro (com débito) cruzado com o PDF de janeiro
    (zerado) deve reprovar a soma (C1)."""
    ctx = regras.Contexto(
        empresa="9090", empresa_regime="Lucro Real", competencia="2026-02",
        documentos={
            "mit_xml": extracao.extrair_xml(_xml_fevereiro(), CAMPOS_XML),
            "mit_pdf": {"total_apurado": Decimal("0.00")},
        },
    )
    regra = _regra(operacao="soma_igual", severidade="erro", parametros_json=json.dumps({
        "somaDe": {"listaRef": {"documento": "mit_xml", "campo": "debitos"}, "subcampo": "ctValor"},
        "igual": {"documento": "mit_pdf", "campo": "total_apurado"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"


def test_campos_iguais_competencia_diverge_entre_xml_e_pdf():
    """A4: perApuracao do XML (022026) × período do PDF (Janeiro/2026) devem divergir."""
    ctx = regras.Contexto(
        empresa="9090", empresa_regime="Lucro Real", competencia="2026-02",
        documentos={
            "mit_xml": extracao.extrair_xml(_xml_fevereiro(), CAMPOS_XML),
            "mit_pdf": {"periodo_apuracao": "Janeiro/2026"},
        },
    )
    regra = _regra(operacao="campos_iguais", severidade="erro", parametros_json=json.dumps({
        "a": {"documento": "mit_xml", "campo": "per_apuracao"}, "b": {"documento": "mit_pdf", "campo": "periodo_apuracao"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"


def test_campo_igual_cadastro_regime_divergente():
    ctx = regras.Contexto(
        empresa="9090", empresa_regime="Lucro Presumido", competencia="2026-02",
        documentos={"mit_xml": extracao.extrair_xml(_xml_fevereiro(), CAMPOS_XML)},
        codigos={("formaTributacao", "1"): {"significado": "Real Trimestral", "regimeRelacionado": "Lucro Real"}},
    )
    regra = _regra(operacao="campo_igual_cadastro", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "mit_xml", "campo": "forma_tributacao"}, "campoTabela": "formaTributacao",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"
    assert resultado.valor_esperado == "Lucro Real"


def test_comparacao_historica_regime_mudou_no_ano():
    ctx = regras.Contexto(
        empresa="9090", empresa_regime="Lucro Real", competencia="2026-03",
        documentos={"mit_xml": {"forma_tributacao": "2"}},
        execucoes_mesmo_ano=[{"competencia": "2026-01", "documentos": {"mit_xml": {"forma_tributacao": "1"}}},
                             {"competencia": "2026-02", "documentos": {"mit_xml": {"forma_tributacao": "1"}}}],
    )
    regra = _regra(operacao="comparacao_historica", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "mit_xml", "campo": "forma_tributacao"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"
    assert "2026-01" in resultado.orientacao and "2026-02" in resultado.orientacao


def test_versao_menor_bloqueia_retificacao_zerada():
    ctx = regras.Contexto(
        empresa="9090", empresa_regime="Lucro Real", competencia="2026-02",
        documentos={"mit_xml": {"debitos": []}},
        execucao_anterior_documentos={"mit_xml": extracao.extrair_xml(_xml_fevereiro(), CAMPOS_XML)},
        versao_atual=2,
    )
    regra = _regra(operacao="versao_menor_bloqueia", severidade="erro", parametros_json=json.dumps({
        "somaDe": {"listaRef": {"documento": "mit_xml", "campo": "debitos"}, "subcampo": "ctValor"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"


def test_manual_necessario_nunca_vira_ok():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-02")
    regra = _regra(operacao="manual_necessario", parametros_json=json.dumps({
        "mensagem": "Sem fonte de dados no sistema — confira manualmente.",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "nao_verificado"


def test_resultado_geral_prioriza_erro_sobre_alerta():
    ok = regras.Resultado("ok")
    alerta = regras.Resultado("alerta")
    erro = regras.Resultado("erro")
    r1, r2, r3 = _regra(codigo="A"), _regra(codigo="B"), _regra(codigo="C")
    assert regras.resultado_geral([(r1, ok), (r2, alerta)]) == "aprovado_ressalva"
    assert regras.resultado_geral([(r1, ok), (r2, alerta), (r3, erro)]) == "reprovado"
    assert regras.resultado_geral([(r1, ok)]) == "aprovado"
