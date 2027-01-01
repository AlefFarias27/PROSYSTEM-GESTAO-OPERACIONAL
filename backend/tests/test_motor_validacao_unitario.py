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
               rotulo_ancora="", captura="", area_relativa_json="", pagina=None, ordem=0)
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


def test_texto_para_data_br_normaliza_iso_e_mantem_ja_formatada():
    assert extracao._texto_para_data_br("2026-12-01T17:47:45.303") == "01/12/2026"
    assert extracao._texto_para_data_br("2026-12-01") == "01/12/2026"
    assert extracao._texto_para_data_br("01/12/2026") == "01/12/2026"
    assert extracao._texto_para_data_br("lixo") == "lixo"


# XML fiscal real (EFD-Reinf, evento R-4099) com namespace default no elemento raiz — pega o caso em que
# `Element.find()` precisaria de Clark notation ("{uri}tag") sem a limpeza de namespace do extrator.
CAMPOS_REINF = [
    _campo(campo="cnpj_raiz", tipo_dado="texto", xpath="evtRetCons/ideContri/nrInsc"),
    _campo(campo="nr_rec_arq_base", tipo_dado="texto", xpath="evtRetCons/infoRecEv/nrRecArqBase"),
    _campo(campo="dh_recepcao", tipo_dado="data_aaaammdd", xpath="evtRetCons/infoRecEv/dhRecepcao"),
]


def _xml_reinf() -> bytes:
    return """<?xml version="1.0" encoding="utf-8"?>
<Reinf xmlns="http://www.reinf.esocial.gov.br/schemas/evtRetCons/v2_01_02">
  <evtRetCons id="ID9015000000000000000000001010436267">
    <ideContri><tpInsc>1</tpInsc><nrInsc>41632928</nrInsc></ideContri>
    <infoRecEv>
      <nrRecArqBase>6321838-08-4099-2611-6321838</nrRecArqBase>
      <dhRecepcao>2026-12-01T17:47:45.303</dhRecepcao>
    </infoRecEv>
  </evtRetCons>
</Reinf>""".encode("utf-8")


def test_extrai_xml_com_namespace_usando_xpath_sem_prefixo():
    saida = extracao.extrair_xml(_xml_reinf(), CAMPOS_REINF)
    assert saida["cnpj_raiz"] == "41632928"
    assert saida["nr_rec_arq_base"] == "6321838-08-4099-2611-6321838"
    assert saida["dh_recepcao"] == "01/12/2026"


def test_arvore_xml_com_namespace_mostra_tag_sem_prefixo():
    arv = extracao.arvore_xml(_xml_reinf())
    assert arv["tag"] == "Reinf"
    evt = arv["filhos"][0]
    assert evt["tag"] == "evtRetCons" and evt["xpath"] == "evtRetCons"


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


def test_periodo_bate_competencia_ok_com_deslocamento():
    """SPED Contribuições: entregue na competência de novembro, apurando setembro (2 meses antes)."""
    ctx = regras.Contexto(
        empresa="9090", empresa_regime="Lucro Real", competencia="2026-11",
        documentos={"sped_recibo": {"periodo_apuracao_inicio": "01/09/2026"}},
    )
    regra = _regra(operacao="periodo_bate_competencia", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "sped_recibo", "campo": "periodo_apuracao_inicio"}, "deslocamentoMeses": -2,
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "ok"


def test_periodo_bate_competencia_mes_errado_reprova():
    ctx = regras.Contexto(
        empresa="9090", empresa_regime="Lucro Real", competencia="2026-11",
        documentos={"sped_recibo": {"periodo_apuracao_inicio": "01/08/2026"}},
    )
    regra = _regra(operacao="periodo_bate_competencia", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "sped_recibo", "campo": "periodo_apuracao_inicio"}, "deslocamentoMeses": -2,
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"
    assert resultado.valor_esperado == "2026-09"
    assert resultado.valor_encontrado == "2026-08"


def test_periodo_bate_competencia_data_ilegivel_nao_verificado():
    ctx = regras.Contexto(
        empresa="9090", empresa_regime="Lucro Real", competencia="2026-11",
        documentos={"sped_recibo": {"periodo_apuracao_inicio": "não lido"}},
    )
    regra = _regra(operacao="periodo_bate_competencia", parametros_json=json.dumps({
        "ref": {"documento": "sped_recibo", "campo": "periodo_apuracao_inicio"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "nao_verificado"


def test_cnpj_bate_cadastro_ok_ignorando_sufixo_de_filial():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", empresa_cnpj="41.632.928/0001-76", competencia="2026-11",
        documentos={"sped_recibo": {"cnpj": "41.632.928/0002-57"}},
    )
    regra = _regra(operacao="cnpj_bate_cadastro", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "sped_recibo", "campo": "cnpj"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "ok"


def test_cnpj_bate_cadastro_empresa_diferente_reprova():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", empresa_cnpj="41.632.928/0001-76", competencia="2026-11",
        documentos={"sped_recibo": {"cnpj": "38.636.685/0001-30"}},
    )
    regra = _regra(operacao="cnpj_bate_cadastro", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "sped_recibo", "campo": "cnpj"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"
    assert resultado.valor_esperado == "41632928" and resultado.valor_encontrado == "38636685"


def test_cnpj_bate_cadastro_sem_cnpj_no_cadastro_nao_verificado():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", empresa_cnpj="", competencia="2026-11",
        documentos={"sped_recibo": {"cnpj": "41.632.928/0001-76"}},
    )
    regra = _regra(operacao="cnpj_bate_cadastro", parametros_json=json.dumps({
        "ref": {"documento": "sped_recibo", "campo": "cnpj"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "nao_verificado"


def test_inscricao_bate_cadastro_ok():
    ctx = regras.Contexto(
        empresa="1", inscricoes_estaduais={"RN": "20.305.490-3"}, empresa_regime="Lucro Real", competencia="2026-11",
        documentos={"gia_rn": {"inscricao": "203054903"}},
    )
    regra = _regra(operacao="inscricao_bate_cadastro", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "gia_rn", "campo": "inscricao"}, "uf": "RN",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "ok"


def test_inscricao_bate_cadastro_divergente_reprova():
    ctx = regras.Contexto(
        empresa="1", inscricoes_estaduais={"RN": "203054903"}, empresa_regime="Lucro Real", competencia="2026-11",
        documentos={"gia_rn": {"inscricao": "999999999"}},
    )
    regra = _regra(operacao="inscricao_bate_cadastro", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "gia_rn", "campo": "inscricao"}, "uf": "RN",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"


def test_inscricao_bate_cadastro_sem_cadastro_para_a_uf_nao_verificado():
    ctx = regras.Contexto(
        empresa="1", inscricoes_estaduais={}, empresa_regime="Lucro Real", competencia="2026-11",
        documentos={"gia_rn": {"inscricao": "203054903"}},
    )
    regra = _regra(operacao="inscricao_bate_cadastro", parametros_json=json.dumps({
        "ref": {"documento": "gia_rn", "campo": "inscricao"}, "uf": "RN",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "nao_verificado"


def test_referencia_bate_competencia_ok():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-11",
        documentos={"gia_rn": {"referencia": "11/2026"}},
    )
    regra = _regra(operacao="referencia_bate_competencia", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "gia_rn", "campo": "referencia"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "ok"


def test_referencia_bate_competencia_mes_errado_reprova():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-11",
        documentos={"gia_rn": {"referencia": "10/2026"}},
    )
    regra = _regra(operacao="referencia_bate_competencia", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "gia_rn", "campo": "referencia"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"
    assert resultado.valor_esperado == "2026-11" and resultado.valor_encontrado == "2026-10"


def test_dentro_do_prazo_ocorrencia_ok():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-11", prazo_ocorrencia="2026-12-10",
        documentos={"gia_rn": {"data_envio": "04/12/2026"}},
    )
    regra = _regra(operacao="dentro_do_prazo_ocorrencia", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "gia_rn", "campo": "data_envio"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "ok"


def test_dentro_do_prazo_ocorrencia_atrasado_reprova():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-11", prazo_ocorrencia="2026-12-01",
        documentos={"gia_rn": {"data_envio": "04/12/2026"}},
    )
    regra = _regra(operacao="dentro_do_prazo_ocorrencia", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "gia_rn", "campo": "data_envio"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"


def test_cnpj_completo_bate_estabelecimento_ok():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-11",
        estabelecimentos={"filial maranhão": "41632928000761"},
        documentos={"sped_icms_ma": {"cnpj": "41.632.928/0007-61"}},
    )
    regra = _regra(operacao="cnpj_completo_bate_estabelecimento", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "sped_icms_ma", "campo": "cnpj"}, "apelido": "Filial Maranhão",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "ok"


def test_cnpj_completo_bate_estabelecimento_filial_errada_reprova():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-11",
        estabelecimentos={"filial maranhão": "41632928000761"},
        documentos={"sped_icms_ma": {"cnpj": "41.632.928/0001-76"}},  # anexou o recibo da matriz
    )
    regra = _regra(operacao="cnpj_completo_bate_estabelecimento", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "sped_icms_ma", "campo": "cnpj"}, "apelido": "Filial Maranhão",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"
    assert resultado.valor_esperado == "41632928000761" and resultado.valor_encontrado == "41632928000176"


def test_cnpj_completo_bate_estabelecimento_sem_cadastro_nao_verificado():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-11",
        documentos={"sped_icms_ma": {"cnpj": "41.632.928/0007-61"}},
    )
    regra = _regra(operacao="cnpj_completo_bate_estabelecimento", parametros_json=json.dumps({
        "ref": {"documento": "sped_icms_ma", "campo": "cnpj"}, "apelido": "Filial Maranhão",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "nao_verificado"


def test_cnpj_completo_bate_estabelecimento_sem_apelido_usa_o_da_propria_ocorrencia():
    """1 modelo cobrindo N estabelecimentos: a regra não fixa o apelido — usa o da ocorrência atual
    (`ctx.estabelecimento_atual`), o que permite a mesma regra validar matriz ou qualquer filial."""
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-11",
        estabelecimentos={"filial maranhão": "41632928000761", "matriz": "41632928000176"},
        estabelecimento_atual="Filial Maranhão",
        documentos={"sped_icms_ma": {"cnpj": "41.632.928/0007-61"}},
    )
    regra = _regra(operacao="cnpj_completo_bate_estabelecimento", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "sped_icms_ma", "campo": "cnpj"},
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "ok"


_APURACAO_TEXTO = (
    "Valor total dos débitos por saídas e prestações com débito do imposto R$ 1.943.943,22 "
    "Valor total dos créditos por entradas e aquisições com crédito do imposto R$ 762.975,55 "
    "Valor total do ICMS a recolher R$ 309.875,09 "
    "Valor total do saldo credor a transportar para o período seguinte R$ 0,00 "
    "Valor recolhidos ou a recolher, extra-apuração R$ 0,00"
)


def test_apuracao_icms_bate_focco_ok():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-11",
        apuracao_icms_focco={"matriz": {"debito": 1943943.22, "credito": 762975.55, "recolher": 309875.09, "saldo_credor": 0.0}},
        documentos={"sped_icms_matriz": {"apuracao_icms": _APURACAO_TEXTO}},
    )
    regra = _regra(operacao="apuracao_icms_bate_focco", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "sped_icms_matriz", "campo": "apuracao_icms"}, "apelido": "Matriz",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "ok"


def test_apuracao_icms_bate_focco_divergencia_reprova():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-11",
        apuracao_icms_focco={"filial maranhão": {"debito": 0.0, "credito": 0.0, "recolher": 0.0, "saldo_credor": 21.25}},
        documentos={"sped_icms_ma": {"apuracao_icms": (
            "Valor total dos débitos por saídas e prestações com débito do imposto R$ 0,00 "
            "Valor total dos créditos por entradas e aquisições com crédito do imposto R$ 0,00 "
            "Valor total do ICMS a recolher R$ 0,00 "
            "Valor total do saldo credor a transportar para o período seguinte R$ 0,00 "
            "Valor recolhidos ou a recolher, extra-apuração R$ 0,00"
        )}},
    )
    regra = _regra(operacao="apuracao_icms_bate_focco", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "sped_icms_ma", "campo": "apuracao_icms"}, "apelido": "Filial Maranhão",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"
    assert "saldo credor" in resultado.descricao


def test_apuracao_icms_bate_focco_sem_dados_do_focco_nao_verificado():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-11",
        documentos={"sped_icms_matriz": {"apuracao_icms": _APURACAO_TEXTO}},
    )
    regra = _regra(operacao="apuracao_icms_bate_focco", parametros_json=json.dumps({
        "ref": {"documento": "sped_icms_matriz", "campo": "apuracao_icms"}, "apelido": "Matriz",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "nao_verificado"


_APURACAO_IPI_TEXTO = (
    "Valor total dos débitos de IPI R$ 349,55 "
    "Valor total dos créditos de IPI R$ 1.161,60 "
    "Valor total do saldo credor apurado R$ 812,05 "
    "Valor do saldo devedor de IPI a recolher R$ 0,00"
)


def test_apuracao_ipi_bate_focco_ok():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-10",
        apuracao_ipi_focco={"filial atacadista": {"debito": 349.55, "credito": 1161.60, "recolher": 0.0, "saldo_credor": 812.05}},
        documentos={"sped_icms_atacadista": {"apuracao_ipi": _APURACAO_IPI_TEXTO}},
    )
    regra = _regra(operacao="apuracao_ipi_bate_focco", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "sped_icms_atacadista", "campo": "apuracao_ipi"}, "apelido": "Filial Atacadista",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "ok"


def test_apuracao_ipi_bate_focco_divergencia_reprova():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-10",
        apuracao_ipi_focco={"filial atacadista": {"debito": 349.55, "credito": 2000.00, "recolher": 0.0, "saldo_credor": 1650.45}},
        documentos={"sped_icms_atacadista": {"apuracao_ipi": _APURACAO_IPI_TEXTO}},
    )
    regra = _regra(operacao="apuracao_ipi_bate_focco", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "sped_icms_atacadista", "campo": "apuracao_ipi"}, "apelido": "Filial Atacadista",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"
    assert "crédito" in resultado.descricao


def test_apuracao_ipi_bate_focco_sem_dados_do_focco_nao_verificado():
    ctx = regras.Contexto(
        empresa="1", empresa_regime="Lucro Real", competencia="2026-10",
        documentos={"sped_icms_atacadista": {"apuracao_ipi": _APURACAO_IPI_TEXTO}},
    )
    regra = _regra(operacao="apuracao_ipi_bate_focco", parametros_json=json.dumps({
        "ref": {"documento": "sped_icms_atacadista", "campo": "apuracao_ipi"}, "apelido": "Filial Atacadista",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "nao_verificado"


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


def test_exigir_motivo_retificacao_ok_sem_nunca_ter_sido_concluida_mesmo_com_versao_alta():
    """Rodar a validação várias vezes seguidas, ainda pendente, não é retificação — só conta depois da
    primeira conclusão de verdade."""
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          versao_atual=5, ja_concluida=False, motivo_retificacao="")
    regra = _regra(operacao="exigir_motivo_retificacao", severidade="erro")
    assert regras.avaliar_regra(regra, ctx).status == "ok"


def test_exigir_motivo_retificacao_falha_sem_motivo_apos_ja_ter_sido_concluida():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          versao_atual=2, ja_concluida=True, motivo_retificacao="")
    regra = _regra(operacao="exigir_motivo_retificacao", severidade="erro")
    assert regras.avaliar_regra(regra, ctx).status == "erro"


def test_exigir_motivo_retificacao_ok_com_motivo_apos_ja_ter_sido_concluida():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          versao_atual=2, ja_concluida=True, motivo_retificacao="Correção de valor informado pelo cliente.")
    regra = _regra(operacao="exigir_motivo_retificacao", severidade="erro")
    assert regras.avaliar_regra(regra, ctx).status == "ok"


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


# ---------------------------------------------------------------- mapeador visual ----
def _palavra(texto: str, x0: float, x1: float, top: float, altura: float = 12.0) -> dict:
    return {"texto": texto, "x0": x0, "x1": x1, "top": top, "bottom": top + altura}


def _palavras_mit_pagina1() -> list[dict]:
    """Reproduz o layout real do PDF do MIT (print de tela, grid): "333 ENGENHARIA ... - CNPJ:" e
    "PERÍODO DA APURAÇÃO:" lado a lado numa linha; os valores ("55.802.007/0001-19" e "Janeiro/2026") lado a
    lado na linha de baixo, cada um alinhado ao INÍCIO da célula (não à palavra exata do rótulo)."""
    linha_rotulos = [
        _palavra("333", 103.5, 124.7, 218.2), _palavra("ENGENHARIA", 128.0, 206.7, 218.2),
        _palavra("E", 209.6, 216.9, 218.2), _palavra("LOGISTICA", 220.2, 282.1, 218.2),
        _palavra("LTDA", 285.0, 314.7, 218.2), _palavra("-", 317.6, 322.6, 218.2),
        _palavra("CNPJ:", 325.9, 358.1, 218.2), _palavra("PERÍODO", 399.1, 452.0, 218.2),
        _palavra("DA", 455.3, 471.8, 218.2), _palavra("APURAÇÃO:", 474.3, 542.6, 218.2),
        _palavra("Verificar", 609.0, 652.5, 218.2),
    ]
    linha_valores = [
        _palavra("55.802.007/0001-19", 103.5, 220.9, 236.2),
        _palavra("Janeiro/2026", 399.1, 476.7, 236.2),
        _palavra("Pendências", 600.6, 660.9, 236.2),
    ]
    return linha_rotulos + linha_valores


def test_sugerir_rotulo_acha_rotulo_na_linha_de_cima_alinhado_ao_inicio_da_celula():
    palavras = _palavras_mit_pagina1()
    indice = next(i for i, p in enumerate(palavras) if p["texto"] == "55.802.007/0001-19")
    sugestao = extracao.sugerir_rotulo(palavras, [indice], "texto")
    assert sugestao == {"rotuloAncora": "CNPJ:", "captura": "abaixo", "valorPreview": "55.802.007/0001-19"}


def test_sugerir_rotulo_nao_confunde_colunas_vizinhas_na_linha_de_cima():
    # O valor de baixo ("Janeiro/2026") não pode "vazar" para a célula vizinha da esquerda (CNPJ) nem
    # pegar o rótulo dela — a sugestão tem que vir da própria célula de cima ("PERÍODO DA APURAÇÃO:").
    palavras = _palavras_mit_pagina1()
    indice = next(i for i, p in enumerate(palavras) if p["texto"] == "Janeiro/2026")
    sugestao = extracao.sugerir_rotulo(palavras, [indice], "texto")
    assert sugestao is not None
    assert "cnpj" not in sugestao["rotuloAncora"].lower()
    assert sugestao["valorPreview"] == "Janeiro/2026"
    assert sugestao["captura"] == "abaixo"


def _palavras_tabela_sped() -> list[dict]:
    """Reproduz o recibo de EFD-Contribuições colado pelo usuário: rótulo na 1ª coluna, dois valores (R$) nas
    colunas seguintes (PIS/PASEP e COFINS) na mesma linha — clicar no valor da 2ª coluna não pode "parar" no
    valor da 1ª coluna, tem que pular por cima dele até achar o texto do rótulo."""
    return [
        _palavra("Valor", 50.0, 90.0, 100.0), _palavra("Total", 95.0, 130.0, 100.0),
        _palavra("da", 135.0, 150.0, 100.0), _palavra("Contribuição", 155.0, 230.0, 100.0),
        _palavra("Apurada", 235.0, 290.0, 100.0),
        _palavra("R$", 350.0, 365.0, 100.0), _palavra("200.006,36", 370.0, 430.0, 100.0),
        _palavra("R$", 460.0, 475.0, 100.0), _palavra("921.903,91", 480.0, 540.0, 100.0),
    ]


def test_sugerir_rotulo_acha_coluna_unica_em_tabela():
    # 1ª coluna (PIS/PASEP): o rótulo à esquerda é único para ela — sem ambiguidade. O algoritmo prefere o
    # candidato mais curto que já funciona ("Apurada" sozinho já identifica a célula certa).
    palavras = _palavras_tabela_sped()
    indice = next(i for i, p in enumerate(palavras) if p["texto"] == "200.006,36")
    sugestao = extracao.sugerir_rotulo(palavras, [indice], "decimal")
    assert sugestao == {"rotuloAncora": "Apurada", "captura": "", "valorPreview": "200.006,36"}


def test_sugerir_rotulo_nao_confunde_2a_coluna_com_a_1a_em_tabela():
    # 2ª coluna (COFINS): o mesmo rótulo está à esquerda das DUAS colunas — o motor de extração sempre
    # resolveria para a 1ª ocorrência (PIS), nunca a clicada; sem um jeito de diferenciar as colunas pelo
    # texto do rótulo, a sugestão automática tem que desistir (None) em vez de devolver a coluna errada.
    palavras = _palavras_tabela_sped()
    indice = next(i for i, p in enumerate(palavras) if p["texto"] == "921.903,91")
    assert extracao.sugerir_rotulo(palavras, [indice], "decimal") is None


def test_sugerir_rotulo_devolve_none_sem_candidato_plausivel():
    palavras = [_palavra("921.903,91", 480.0, 540.0, 100.0)]
    assert extracao.sugerir_rotulo(palavras, [0], "decimal") is None


def test_sugerir_rotulo_flag_presente_usa_o_proprio_texto_clicado():
    palavras = [_palavra("Sem", 50.0, 70.0, 100.0), _palavra("pendências", 75.0, 130.0, 100.0)]
    sugestao = extracao.sugerir_rotulo(palavras, [0], "flag_presente")
    assert sugestao == {"rotuloAncora": "Sem pendências", "captura": "", "valorPreview": "sim"}


def _palavras_recibo_quadro() -> list[dict]:
    """Reproduz o quadro "Número do Recibo:" do recibo de SPED real do usuário: rótulo numa linha, o valor
    (um hash de 62 caracteres somando as duas linhas) quebrado em duas linhas pela largura da coluna — o
    usuário arrasta o quadro INTEIRO (rótulo + as duas linhas do valor), não só o valor."""
    rotulo = [
        _palavra("Número", 50.0, 100.0, 400.0), _palavra("do", 104.0, 120.0, 400.0),
        _palavra("Recibo:", 124.0, 170.0, 400.0),
    ]
    linha1 = [_palavra("8D.09.E2.D5.F5.F9.F3.05.28.46.02.30.07.B", 50.0, 260.0, 450.0)]
    linha2 = [_palavra("C.48.17.23.9E.AB.D7-0", 50.0, 170.0, 480.0)]
    depois = [_palavra("Assinatura", 50.0, 110.0, 560.0)]  # fora do quadro selecionado
    return rotulo + linha1 + linha2 + depois


def test_sugerir_rotulo_quadro_acha_area_relativa_e_junta_sem_espaco():
    # Caso real do usuário: arrastar "Número do Recibo:" + as 2 linhas do hash. Sem tolerância de
    # distância — a 1ª linha selecionada ("Número do Recibo:") termina em ":" e vira o rótulo
    # determinístico; as linhas abaixo dela, dentro da seleção, são o valor. Hash = "código" (só
    # letras/dígitos/pontuação) → junta sem espaço, reconstruindo o valor de 62 caracteres original.
    palavras = _palavras_recibo_quadro()
    indices = list(range(len(palavras) - 1))  # tudo, menos "Assinatura" (fora da seleção)
    sugestao = extracao.sugerir_rotulo(palavras, indices, "texto")
    assert sugestao is not None
    assert sugestao["rotuloAncora"] == "Número do Recibo:"
    assert sugestao["captura"] == "area"
    assert sugestao["valorPreview"] == "8D.09.E2.D5.F5.F9.F3.05.28.46.02.30.07.BC.48.17.23.9E.AB.D7-0"
    assert sugestao["area"]["juncao"] == "sem_espaco"


def test_sugerir_rotulo_quadro_respeita_juncao_forcada():
    # Botão "inverter junção" da prévia: força "com_espaco" mesmo sendo um código, sem readivinhar.
    palavras = _palavras_recibo_quadro()
    indices = list(range(len(palavras) - 1))
    sugestao = extracao.sugerir_rotulo(palavras, indices, "texto", juncao_forcada="com_espaco")
    assert sugestao["area"]["juncao"] == "com_espaco"
    assert sugestao["valorPreview"] == "8D.09.E2.D5.F5.F9.F3.05.28.46.02.30.07.B C.48.17.23.9E.AB.D7-0"


def test_sugerir_rotulo_quadro_sem_dois_pontos_na_1a_linha_devolve_none():
    # Sem ":" no fim da 1ª linha selecionada não dá pra saber onde acaba o rótulo — desiste (None) em vez
    # de adivinhar errado (o front avisa o usuário para reselecionar).
    palavras = _palavras_recibo_quadro()
    indices = [i for i, p in enumerate(palavras) if p["texto"] in (
        "Número", "do", "8D.09.E2.D5.F5.F9.F3.05.28.46.02.30.07.B", "C.48.17.23.9E.AB.D7-0",
    )]
    assert extracao.sugerir_rotulo(palavras, indices, "texto") is None


def test_sugerir_rotulo_quadro_texto_comum_junta_com_espaco():
    # Valor de texto normal (não código): a quebra de linha do PDF já separa em palavras de verdade —
    # juntar com espaço preserva a leitura, ao contrário do hash do teste acima.
    palavras = [
        _palavra("Observação:", 50.0, 120.0, 400.0),
        _palavra("Sem", 50.0, 80.0, 450.0), _palavra("pendências", 83.0, 140.0, 450.0),
        _palavra("fiscais", 50.0, 95.0, 480.0), _palavra("encontradas", 98.0, 170.0, 480.0),
    ]
    sugestao = extracao.sugerir_rotulo(palavras, list(range(len(palavras))), "texto")
    assert sugestao is not None
    assert sugestao["captura"] == "area"
    assert sugestao["valorPreview"] == "Sem pendências fiscais encontradas"
    assert sugestao["area"]["juncao"] == "com_espaco"


def test_capturar_por_posicao_area_junta_sem_espaco_e_nao_trunca_valor_longo():
    # Bug real corrigido nesta sessão: o hash tem 62 caracteres somando as duas linhas — passava do corte
    # de 60 caracteres pensado para texto livre de uma linha só, cortando o fim do valor ("-0").
    palavras = [
        _palavra("Recibo:", 124.0, 170.0, 400.0),
        _palavra("8D.09.E2.D5.F5.F9.F3.05.28.46.02.30.07.B", 50.0, 260.0, 450.0),
        _palavra("C.48.17.23.9E.AB.D7-0", 50.0, 170.0, 480.0),
    ]
    area = json.dumps({"x0": -20.0, "x1": 300.0, "top": 20.0, "bottom": 100.0, "juncao": "sem_espaco"})
    campo = _campo(rotulo_ancora="Recibo:", captura="area", area_relativa_json=area)
    assert extracao._capturar_por_posicao(palavras, campo) == (
        "8D.09.E2.D5.F5.F9.F3.05.28.46.02.30.07.BC.48.17.23.9E.AB.D7-0"
    )


def test_capturar_por_posicao_area_rotulo_nao_encontrado_devolve_none():
    palavras = [_palavra("8D.09.E2.D5.F5.F9.F3.05.28.46.02.30.07.B", 50.0, 260.0, 450.0)]
    area = json.dumps({"x0": -20.0, "x1": 300.0, "top": 0.0, "bottom": 100.0, "juncao": "sem_espaco"})
    campo = _campo(rotulo_ancora="Recibo:", captura="area", area_relativa_json=area)
    assert extracao._capturar_por_posicao(palavras, campo) is None


def test_arvore_xml_marca_xpath_simples_e_item_repetido():
    arvore = extracao.arvore_xml(_xml_fevereiro())
    por_tag = {f["tag"]: f for f in arvore["filhos"]}
    contrib = por_tag["DadosIdentificadoresContribuinte"]
    insc = next(f for f in contrib["filhos"] if f["tag"] == "inscContrib")
    assert insc["xpath"] == "DadosIdentificadoresContribuinte/inscContrib"
    assert insc["repeticaoXpath"] == ""
    assert insc["texto"] == "55802007000119"

    debitos = por_tag["DebitosApurados"]
    itens = [f for f in debitos["filhos"] if f["tag"] == "DebitoApurado"]
    assert len(itens) == 2
    cod_trib = next(f for f in itens[1]["filhos"] if f["tag"] == "codTrib")
    assert cod_trib["xpath"] == "codTrib"
    assert cod_trib["repeticaoXpath"] == "DebitosApurados/DebitoApurado"
    assert cod_trib["texto"] == "585601"


# ---------------------------------------------------------------- extração do MIT em JSON ----
CAMPOS_JSON = [
    _campo(campo="sem_movimento", tipo_dado="texto", xpath="DadosIniciais.SemMovimento"),
    _campo(campo="tributacao_lucro", tipo_dado="texto", xpath="DadosIniciais.TributacaoLucro"),
    _campo(campo="regime_pis_cofins", tipo_dado="texto", xpath="DadosIniciais.RegimePisCofins"),
    _campo(campo="periodo_apuracao", tipo_dado="texto",
          xpath="periodo:PeriodoApuracao.MesApuracao,PeriodoApuracao.AnoApuracao"),
    _campo(campo="debitos_irpj", tipo_dado="lista_registros", repeticao_xpath="Debitos.Irpj.ListaDebitos"),
    _campo(campo="debitos_csll", tipo_dado="lista_registros", repeticao_xpath="Debitos.Csll.ListaDebitos"),
    _campo(campo="debitos_pis", tipo_dado="lista_registros", repeticao_xpath="Debitos.PisPasep.ListaDebitos"),
    _campo(campo="debitos_cofins", tipo_dado="lista_registros", repeticao_xpath="Debitos.Cofins.ListaDebitos"),
]


def _mit_json_setembro() -> bytes:
    """Recorte do caso real anexado pelo usuário (empresa 1/Projeart Indústria, competência 2026-09):
    Real Trimestral, não cumulativo, com movimento — só PIS/COFINS tiveram débito nesse mês."""
    return json.dumps({
        "PeriodoApuracao": {"MesApuracao": 9, "AnoApuracao": 2026},
        "DadosIniciais": {
            "SemMovimento": False, "QualificacaoPj": 1, "TributacaoLucro": 2, "VariacoesMonetarias": 2,
            "RegimePisCofins": 1,
        },
        "Debitos": {
            "PisPasep": {"ListaDebitos": [{"IdDebito": 2, "CodigoDebito": "691201", "ValorDebito": 17280.00}]},
            "Cofins": {"ListaDebitos": [{"IdDebito": 3, "CodigoDebito": "585601", "ValorDebito": 82450.82}]},
        },
    }).encode("utf-8")


def test_extrai_json_campos_simples_e_periodo_derivado():
    saida = extracao.extrair_json(_mit_json_setembro(), CAMPOS_JSON)
    assert saida["sem_movimento"] == "false"
    assert saida["tributacao_lucro"] == "2"
    assert saida["regime_pis_cofins"] == "1"
    assert saida["periodo_apuracao"] == "01/09/2026"


def test_extrai_json_lista_registros_por_tributo_e_secao_ausente_vira_lista_vazia():
    saida = extracao.extrair_json(_mit_json_setembro(), CAMPOS_JSON)
    assert saida["debitos_pis"] == [{"IdDebito": "2", "CodigoDebito": "691201", "ValorDebito": "17280.0"}]
    assert saida["debitos_cofins"][0]["CodigoDebito"] == "585601"
    assert saida["debitos_irpj"] == []  # seção só aparece no documento real quando há débito no mês


def test_extrai_json_campo_ausente_vira_none_nunca_erro():
    saida = extracao.extrair_json(b'{"DadosIniciais": {}}', CAMPOS_JSON)
    assert saida["tributacao_lucro"] is None
    assert saida["periodo_apuracao"] is None
    assert saida["debitos_pis"] == []


def test_extrai_json_corrompido_vira_erro_extracao_nunca_trava():
    try:
        extracao.extrair_json(b"{nao fecha", CAMPOS_JSON)
        assert False, "deveria ter levantado ErroExtracao"
    except extracao.ErroExtracao:
        pass


# ---------------------------------------------------------------- sem_movimento_coerente ----
_LISTAS_DEBITO = [{"documento": "mit_json", "campo": c}
                  for c in ("debitos_irpj", "debitos_csll", "debitos_pis", "debitos_cofins")]


def _regra_sem_movimento(**kw) -> GestaoRegraValidacao:
    return _regra(operacao="sem_movimento_coerente", parametros_json=json.dumps({
        "ref": {"documento": "mit_json", "campo": "sem_movimento"}, "listas": _LISTAS_DEBITO,
    }), **kw)


def test_sem_movimento_coerente_ok_quando_declarado_com_movimento_e_tem_debito():
    ctx = regras.Contexto(
        empresa="9090", empresa_regime=None, competencia="2026-09",
        documentos={"mit_json": {"sem_movimento": "false", "debitos_irpj": [], "debitos_csll": [],
                                 "debitos_pis": [{"CodigoDebito": "691201"}], "debitos_cofins": [{"CodigoDebito": "585601"}]}},
    )
    resultado = regras.avaliar_regra(_regra_sem_movimento(severidade="erro"), ctx)
    assert resultado.status == "ok"


def test_sem_movimento_coerente_erro_quando_declarado_zerado_mas_tem_debito():
    ctx = regras.Contexto(
        empresa="9090", empresa_regime=None, competencia="2026-09",
        documentos={"mit_json": {"sem_movimento": "true", "debitos_irpj": [], "debitos_csll": [],
                                 "debitos_pis": [{"CodigoDebito": "691201"}], "debitos_cofins": []}},
    )
    resultado = regras.avaliar_regra(_regra_sem_movimento(severidade="erro"), ctx)
    assert resultado.status == "erro"


def test_sem_movimento_coerente_alerta_quando_declarado_com_movimento_mas_sem_nenhum_debito():
    ctx = regras.Contexto(
        empresa="9090", empresa_regime=None, competencia="2026-09",
        documentos={"mit_json": {"sem_movimento": "false", "debitos_irpj": [], "debitos_csll": [],
                                 "debitos_pis": [], "debitos_cofins": []}},
    )
    resultado = regras.avaliar_regra(_regra_sem_movimento(severidade="alerta"), ctx)
    assert resultado.status == "alerta"


def test_sem_movimento_coerente_flag_nao_lida_vira_nao_verificado():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          documentos={"mit_json": {"debitos_irpj": [], "debitos_csll": [], "debitos_pis": [], "debitos_cofins": []}})
    resultado = regras.avaliar_regra(_regra_sem_movimento(severidade="erro"), ctx)
    assert resultado.status == "nao_verificado"


# ---------------------------------------------------------------- campo_igual_cadastro generalizado ----
def test_campo_igual_cadastro_compararcom_regime_pis_cofins_usa_o_campo_certo():
    ctx = regras.Contexto(
        empresa="9090", empresa_regime="2", empresa_regime_pis_cofins="1", competencia="2026-09",
        documentos={"mit_json": {"regime_pis_cofins": "1"}},
        codigos={("regimePisCofins", "1"): {"significado": "Não cumulativo", "regimeRelacionado": "1"}},
    )
    regra = _regra(operacao="campo_igual_cadastro", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "mit_json", "campo": "regime_pis_cofins"}, "campoTabela": "regimePisCofins",
        "compararCom": "regimePisCofins",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "ok"
    assert resultado.valor_esperado == "1 (Não cumulativo)" and resultado.valor_encontrado == "1 (Não cumulativo)"


def test_campo_igual_cadastro_sem_compararcom_continua_usando_regime_de_tributacao_do_lucro():
    """Garante que a generalização não quebrou o comportamento padrão (`compararCom` ausente)."""
    ctx = regras.Contexto(
        empresa="9090", empresa_regime="1", empresa_regime_pis_cofins="2", competencia="2026-09",
        documentos={"mit_json": {"tributacao_lucro": "2"}},
        codigos={("tributacaoLucro", "2"): {"significado": "Lucro Real Trimestral", "regimeRelacionado": "2"}},
    )
    regra = _regra(operacao="campo_igual_cadastro", severidade="erro", parametros_json=json.dumps({
        "ref": {"documento": "mit_json", "campo": "tributacao_lucro"}, "campoTabela": "tributacaoLucro",
    }))
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"
    assert resultado.valor_esperado == "2 (Lucro Real Trimestral)" and resultado.valor_encontrado == "1"


# ---------------------------------------------------------------- código de receita (checagem secundária) ----
def _parametrizacao(tl: str, enquadramento: str = "", regime_pc: str = "") -> dict[str, str]:
    return {"tributacaoLucro": tl, "enquadramento": enquadramento, "regimePisCofins": regime_pc}


def test_codigo_esperado_real_anual_ajuste_em_dezembro_estimativa_nos_demais_meses():
    codigos_receita = {
        ("IRPJ", "1", "obrigatorio", "estimativa_mensal", ""): "2362",
        ("IRPJ", "1", "obrigatorio", "ajuste_anual", ""): "2430",
    }
    param = _parametrizacao("1", enquadramento="obrigatorio")
    ctx_setembro = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                                   parametrizacao_tributaria=param, codigos_receita=codigos_receita)
    ctx_dezembro = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-12",
                                   parametrizacao_tributaria=param, codigos_receita=codigos_receita)
    assert regras._codigo_esperado(ctx_setembro, "IRPJ") == "2362"
    assert regras._codigo_esperado(ctx_dezembro, "IRPJ") == "2430"


def test_codigo_esperado_pis_cofins_usa_regime_pis_cofins_nao_tributacao_lucro():
    codigos_receita = {("PIS", "", "", "", "1"): "691201"}
    param = _parametrizacao("2", regime_pc="1")
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          parametrizacao_tributaria=param, codigos_receita=codigos_receita)
    assert regras._codigo_esperado(ctx, "PIS") == "691201"


_REGRA_CODIGO_IRPJ = json.dumps({
    "tributo": "IRPJ", "listaRef": {"documento": "mit_json", "campo": "debitos_irpj"},
    "subcampoCodigo": "CodigoDebito", "subcampoValor": "ValorDebito",
})


def _ctx_codigo_receita(competencia: str, parametrizacao_tributaria, *, codigos_receita=None,
                        codigos_receita_por_tributo=None, excecoes_codigo_receita=None, debitos_irpj=None):
    return regras.Contexto(
        empresa="9090", empresa_regime=None, competencia=competencia,
        documentos={"mit_json": {"debitos_irpj": debitos_irpj if debitos_irpj is not None else []}},
        parametrizacao_tributaria=parametrizacao_tributaria,
        codigos_receita=codigos_receita or {}, codigos_receita_por_tributo=codigos_receita_por_tributo or {},
        excecoes_codigo_receita=excecoes_codigo_receita or {},
    )


def test_codigo_receita_bate_parametrizacao_ok():
    ctx = _ctx_codigo_receita("2026-09", _parametrizacao("2", enquadramento="obrigatorio"),
                              codigos_receita={("IRPJ", "2", "obrigatorio", "", ""): "0220"},
                              codigos_receita_por_tributo={"IRPJ": {"0220", "3373"}},
                              debitos_irpj=[{"CodigoDebito": "0220", "ValorDebito": "1000.00"}])
    regra = _regra(operacao="codigo_receita_bate_parametrizacao", severidade="erro", parametros_json=_REGRA_CODIGO_IRPJ)
    assert regras.avaliar_regra(regra, ctx).status == "ok"


def test_codigo_receita_bate_parametrizacao_incompativel_com_regime():
    ctx = _ctx_codigo_receita("2026-09", _parametrizacao("2", enquadramento="obrigatorio"),
                              codigos_receita={("IRPJ", "2", "obrigatorio", "", ""): "0220"},
                              codigos_receita_por_tributo={"IRPJ": {"0220", "3373"}},
                              debitos_irpj=[{"CodigoDebito": "3373", "ValorDebito": "1000.00"}])
    regra = _regra(operacao="codigo_receita_bate_parametrizacao", severidade="erro", parametros_json=_REGRA_CODIGO_IRPJ)
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro"
    assert resultado.valor_esperado == "0220" and resultado.valor_encontrado == "3373"


def test_codigo_receita_bate_parametrizacao_codigo_nao_parametrizado_em_lugar_nenhum():
    ctx = _ctx_codigo_receita("2026-09", _parametrizacao("2", enquadramento="obrigatorio"),
                              codigos_receita={("IRPJ", "2", "obrigatorio", "", ""): "0220"},
                              codigos_receita_por_tributo={"IRPJ": {"0220"}},
                              debitos_irpj=[{"CodigoDebito": "9999", "ValorDebito": "1000.00"}])
    regra = _regra(operacao="codigo_receita_bate_parametrizacao", severidade="erro", parametros_json=_REGRA_CODIGO_IRPJ)
    assert regras.avaliar_regra(regra, ctx).status == "alerta"


def test_codigo_receita_bate_parametrizacao_empresa_sem_parametrizacao_nunca_falha_sozinha():
    ctx = _ctx_codigo_receita("2026-09", None, debitos_irpj=[{"CodigoDebito": "0220", "ValorDebito": "1000.00"}])
    regra = _regra(operacao="codigo_receita_bate_parametrizacao", severidade="erro", parametros_json=_REGRA_CODIGO_IRPJ)
    assert regras.avaliar_regra(regra, ctx).status == "alerta"


def test_codigo_receita_bate_parametrizacao_duplicidade_de_debito():
    ctx = _ctx_codigo_receita("2026-09", _parametrizacao("2", enquadramento="obrigatorio"),
                              codigos_receita={("IRPJ", "2", "obrigatorio", "", ""): "0220"},
                              debitos_irpj=[{"CodigoDebito": "0220", "ValorDebito": "500.00"},
                                           {"CodigoDebito": "3373", "ValorDebito": "500.00"}])
    regra = _regra(operacao="codigo_receita_bate_parametrizacao", severidade="erro", parametros_json=_REGRA_CODIGO_IRPJ)
    resultado = regras.avaliar_regra(regra, ctx)
    assert resultado.status == "erro" and "duplicidade" in resultado.descricao.lower()


def test_codigo_receita_bate_parametrizacao_fora_do_escopo_antes_de_2025():
    ctx = _ctx_codigo_receita("2024-12", _parametrizacao("2", enquadramento="obrigatorio"),
                              debitos_irpj=[{"CodigoDebito": "0220", "ValorDebito": "1000.00"}])
    regra = _regra(operacao="codigo_receita_bate_parametrizacao", severidade="erro", parametros_json=_REGRA_CODIGO_IRPJ)
    assert regras.avaliar_regra(regra, ctx).status == "nao_verificado"


def test_codigo_receita_bate_parametrizacao_excecao_da_empresa_tem_prioridade():
    ctx = _ctx_codigo_receita("2026-09", _parametrizacao("2", enquadramento="obrigatorio"),
                              codigos_receita={("IRPJ", "2", "obrigatorio", "", ""): "0220"},
                              codigos_receita_por_tributo={"IRPJ": {"0220"}},
                              excecoes_codigo_receita={"IRPJ": "9999"},
                              debitos_irpj=[{"CodigoDebito": "9999", "ValorDebito": "1000.00"}])
    regra = _regra(operacao="codigo_receita_bate_parametrizacao", severidade="erro", parametros_json=_REGRA_CODIGO_IRPJ)
    assert regras.avaliar_regra(regra, ctx).status == "ok"


# ---------------------------------------------------------------- débito × apuração PIS/COFINS (Focco) ----
_REGRA_PIS_LISTA = json.dumps({
    "tributo": "PIS", "listaRef": {"documento": "mit_json", "campo": "debitos_pis"}, "subcampoValor": "ValorDebito",
})
_REGRA_PIS_REF = json.dumps({"tributo": "PIS", "ref": {"documento": "sped_recibo", "campo": "valor_pis_apurado"}})
_REGRA_PIS_REFS = json.dumps({"tributo": "PIS", "refs": [
    {"documento": "sped_recibo", "campo": "valor_pis_apurado"},
    {"documento": "sped_recibo", "campo": "valor_pis_apurado_cumulativo"},
]})


def test_debito_bate_apuracao_pis_cofins_focco_indisponivel_vira_nao_verificado():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          documentos={"mit_json": {"debitos_pis": []}}, apuracao_pis_cofins=None)
    regra = _regra(operacao="debito_bate_apuracao_pis_cofins", severidade="erro", parametros_json=_REGRA_PIS_LISTA)
    assert regras.avaliar_regra(regra, ctx).status == "nao_verificado"


def test_debito_bate_apuracao_pis_cofins_erro_quando_ha_recolher_sem_debito_na_lista():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          documentos={"mit_json": {"debitos_pis": []}}, apuracao_pis_cofins={"PIS": 17280.00, "COFINS": 0})
    regra = _regra(operacao="debito_bate_apuracao_pis_cofins", severidade="erro", parametros_json=_REGRA_PIS_LISTA)
    assert regras.avaliar_regra(regra, ctx).status == "erro"


def test_debito_bate_apuracao_pis_cofins_ok_quando_lista_bate_dentro_da_tolerancia():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          documentos={"mit_json": {"debitos_pis": [{"CodigoDebito": "691201", "ValorDebito": "17281.50"}]}},
                          apuracao_pis_cofins={"PIS": 17280.00, "COFINS": 0})
    regra = _regra(operacao="debito_bate_apuracao_pis_cofins", severidade="erro", parametros_json=_REGRA_PIS_LISTA)
    assert regras.avaliar_regra(regra, ctx).status == "ok"


def test_debito_bate_apuracao_pis_cofins_alerta_quando_lista_diverge_alem_da_tolerancia():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          documentos={"mit_json": {"debitos_pis": [{"CodigoDebito": "691201", "ValorDebito": "16000.00"}]}},
                          apuracao_pis_cofins={"PIS": 17280.00, "COFINS": 0})
    regra = _regra(operacao="debito_bate_apuracao_pis_cofins", severidade="erro", parametros_json=_REGRA_PIS_LISTA)
    assert regras.avaliar_regra(regra, ctx).status == "alerta"


def test_debito_bate_apuracao_pis_cofins_alerta_quando_declara_debito_sem_recolher_apurado():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          documentos={"mit_json": {"debitos_pis": [{"CodigoDebito": "691201", "ValorDebito": "500.00"}]}},
                          apuracao_pis_cofins={"PIS": 0, "COFINS": 0})
    regra = _regra(operacao="debito_bate_apuracao_pis_cofins", severidade="erro", parametros_json=_REGRA_PIS_LISTA)
    assert regras.avaliar_regra(regra, ctx).status == "alerta"


def test_debito_bate_apuracao_pis_cofins_aceita_valor_unico_do_recibo_sped():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          documentos={"sped_recibo": {"valor_pis_apurado": "17280.00"}},
                          apuracao_pis_cofins={"PIS": 17280.00, "COFINS": 0})
    regra = _regra(operacao="debito_bate_apuracao_pis_cofins", severidade="erro", parametros_json=_REGRA_PIS_REF)
    assert regras.avaliar_regra(regra, ctx).status == "ok"


def test_debito_bate_apuracao_pis_cofins_refs_soma_nao_cumulativo_e_cumulativo():
    """O recibo do SPED Contribuições sempre traz as duas seções de regime — só uma vem preenchida; somar
    as duas (`parametros.refs`) pega o débito certo sem precisar saber de antemão qual regime a empresa usa."""
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          documentos={"sped_recibo": {"valor_pis_apurado": "0.00", "valor_pis_apurado_cumulativo": "2963.77"}},
                          apuracao_pis_cofins={"PIS": 2916.49, "COFINS": 0})
    regra = _regra(operacao="debito_bate_apuracao_pis_cofins", severidade="erro", parametros_json=_REGRA_PIS_REFS)
    r = regras.avaliar_regra(regra, ctx)
    assert r.status == "alerta"
    assert r.valor_encontrado == "R$ 2.963,77"


def test_debito_bate_apuracao_pis_cofins_refs_sem_debito_em_nenhuma_secao_e_ok():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          documentos={"sped_recibo": {"valor_pis_apurado": "0.00", "valor_pis_apurado_cumulativo": "0.00"}},
                          apuracao_pis_cofins={"PIS": 0, "COFINS": 0})
    regra = _regra(operacao="debito_bate_apuracao_pis_cofins", severidade="erro", parametros_json=_REGRA_PIS_REFS)
    assert regras.avaliar_regra(regra, ctx).status == "ok"


# ---------------------------------------------------------------- resultado do período (IRPJ/CSLL) ----
_REGRA_RESULTADO_IRPJ = json.dumps({"tributo": "IRPJ", "listaRef": {"documento": "mit_json", "campo": "debitos_irpj"}})


def test_resultado_periodo_coerente_nao_informado_vira_nao_verificado():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09",
                          documentos={"mit_json": {"debitos_irpj": []}})
    regra = _regra(operacao="resultado_periodo_coerente", severidade="erro", parametros_json=_REGRA_RESULTADO_IRPJ)
    assert regras.avaliar_regra(regra, ctx).status == "nao_verificado"


def test_resultado_periodo_coerente_erro_quando_prejuizo_mas_ha_debito():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09", resultado_irpj="prejuizo",
                          documentos={"mit_json": {"debitos_irpj": [{"CodigoDebito": "2362", "ValorDebito": "100.00"}]}})
    regra = _regra(operacao="resultado_periodo_coerente", severidade="erro", parametros_json=_REGRA_RESULTADO_IRPJ)
    assert regras.avaliar_regra(regra, ctx).status == "erro"


def test_resultado_periodo_coerente_alerta_quando_lucro_mas_sem_debito():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09", resultado_irpj="lucro",
                          documentos={"mit_json": {"debitos_irpj": []}})
    regra = _regra(operacao="resultado_periodo_coerente", severidade="erro", parametros_json=_REGRA_RESULTADO_IRPJ)
    assert regras.avaliar_regra(regra, ctx).status == "alerta"


def test_resultado_periodo_coerente_ok_quando_lucro_com_debito():
    ctx = regras.Contexto(empresa="9090", empresa_regime=None, competencia="2026-09", resultado_irpj="lucro",
                          documentos={"mit_json": {"debitos_irpj": [{"CodigoDebito": "2362", "ValorDebito": "100.00"}]}})
    regra = _regra(operacao="resultado_periodo_coerente", severidade="erro", parametros_json=_REGRA_RESULTADO_IRPJ)
    assert regras.avaliar_regra(regra, ctx).status == "ok"
