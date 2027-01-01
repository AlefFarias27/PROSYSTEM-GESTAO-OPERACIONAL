"""Semeia a primeira configuração do motor de comprovação fiscal (`0014_motor_validacao.py`): a
atividade-modelo "MIT — Módulo de Inclusão de Tributos", os 2 tipos de documento esperados (XML exportado do
MIT e PDF da aba "Encerramento") com os campos a extrair, e um conjunto de regras cobrindo o espírito das
~30 verificações da especificação original (arquivos/identificação, conteúdo, somas, regime×cadastro,
cruzamentos externos sem fonte de dados no sistema e retificação) — a numeração dos códigos (A1..F2) é uma
organização própria do motor, não necessariamente a mesma do documento de origem. Os códigos MIT já
confirmados (`gestao_mit_codigos`) completam o cadastro de apoio.

Idempotente por natureza da migration (roda uma única vez, controlada pelo `alembic_version`) — sem
`WHERE NOT EXISTS`, seguindo o precedente mais simples já usado para o calendário de feriados em
`0003_gestao_operacional.py` (lá sem seed condicional; aqui também não há necessidade, pois nunca roda duas
vezes na mesma base).

Revision ID: 0015_mit_seed
Revises: 0014_motor_validacao
Create Date: 2026-12-23
"""
import json
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0015_mit_seed"
down_revision: Union[str, None] = "0014_motor_validacao"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# (campo, rotulo, tipo_dado, xpath, repeticao_xpath, ordem)
_CAMPOS_XML = [
    ("insc_contrib", "Inscrição do contribuinte (CNPJ)", "texto", "DadosIdentificadoresContribuinte/inscContrib", "", 1),
    ("per_apuracao", "Período de apuração (MMAAAA)", "texto", "DadosIdentificadoresContribuinte/perApuracao", "", 2),
    ("ident_efd", "Identificador (ID) do MIT", "texto", "DadosIdentificadoresContribuinte/identEfd", "", 3),
    ("ind_conteudo", "Indicador de conteúdo", "texto", "DadosIdentificadoresContribuinte/indConteudo", "", 4),
    ("ind_zerada", "Indicador de apuração zerada", "texto", "DadosIdentificadoresContribuinte/indZerada", "", 5),
    ("dt_apuracao_debitos", "Data de apuração dos débitos", "texto", "dtApuracaoDebitos", "", 6),
    ("ind_trans_imediata", "Indicador de transmissão imediata", "texto", "indTransImediata", "", 7),
    ("contato_nome", "Nome do contato", "texto", "DadosContatoContribuinte/contatoNome", "", 8),
    ("contato_cpf", "CPF do contato", "texto", "DadosContatoContribuinte/contatoCpf", "", 9),
    ("contato_telefone", "Telefone do contato", "texto", "DadosContatoContribuinte/contatoTelefone", "", 10),
    ("contato_email", "E-mail do contato", "texto", "DadosContatoContribuinte/contatoEmail", "", 11),
    ("qualificacao_pj", "Qualificação da PJ", "texto", "DadosIdentificadoresApuracaoMit/qualificacaoPj", "", 12),
    ("forma_tributacao", "Forma de tributação", "texto", "DadosIdentificadoresApuracaoMit/formaTributacao", "", 13),
    ("crvm", "Regime (CRVM)", "texto", "DadosIdentificadoresApuracaoMit/crvm", "", 14),
    ("regime_pis_cofins", "Regime de PIS/COFINS", "texto", "DadosIdentificadoresApuracaoMit/regimePisCofins", "", 15),
    ("pj_levantou_balanco", "PJ levantou balanço/balancete", "texto",
     "DadosIdentificadoresApuracaoMit/pjLevantouBalancoBalancete", "", 16),
    ("debitos", "Débitos apurados (código, valor, período)", "lista_registros", "", "DebitosApurados/DebitoApurado", 17),
]

# (campo, rotulo, tipo_dado, rotulo_ancora, captura, ordem)
_CAMPOS_PDF = [
    ("razao_social", "Razão social", "texto", "- CNPJ:", "antes", 1),
    ("cnpj", "CNPJ", "texto", "CNPJ:", "abaixo", 2),
    ("periodo_apuracao", "Período da apuração", "data_mes_extenso", "Período da Apuração:", "abaixo", 3),
    ("identificador", "Identificador (ID) do MIT", "texto", "ID:", "", 4),
    ("data_encerramento", "Data de encerramento", "data_aaaammdd", "Encerrada em", "", 5),
    ("pendencias", "Sem pendências impeditivas", "flag_presente", "Sem pendências impeditivas", "", 6),
    ("total_apurado", "Total apurado", "decimal", "Total Apurado:", "", 7),
    ("suspensoes", "Valor suspenso/com exigibilidade suspensa", "decimal", "Suspensões:", "", 8),
]


def _regras(modelo_id: int) -> list[dict]:
    def p(**kw) -> str:
        return json.dumps(kw)

    linhas = [
        # A — arquivos e identificação
        ("A1", "A", "XML do MIT anexado", "erro", "arquivo_presente", p(documento="mit_xml")),
        ("A2", "A", "PDF da aba Encerramento anexado", "erro", "arquivo_presente", p(documento="mit_pdf")),
        ("A3", "A", "CNPJ do XML confere com o do PDF", "erro", "campos_iguais",
         p(a={"documento": "mit_xml", "campo": "insc_contrib"}, b={"documento": "mit_pdf", "campo": "cnpj"}, somenteDigitos=True)),
        ("A4", "A", "Competência do XML confere com a do PDF", "erro", "campos_iguais",
         p(a={"documento": "mit_xml", "campo": "per_apuracao"}, b={"documento": "mit_pdf", "campo": "periodo_apuracao"}, competencia=True)),
        ("A5", "A", "Identificador (ID) do XML confere com o do PDF", "erro", "campos_iguais",
         p(a={"documento": "mit_xml", "campo": "ident_efd"}, b={"documento": "mit_pdf", "campo": "identificador"}, ignorarZerosEsquerda=True)),
        ("A6", "A", "Arquivo XML não foi usado em outra empresa/competência", "erro", "hash_duplicado", p(documento="mit_xml")),
        # B — conteúdo básico
        ("B1", "B", "Indicador de apuração zerada presente", "alerta", "campo_presente",
         p(ref={"documento": "mit_xml", "campo": "ind_zerada"})),
        ("B2", "B", "PDF sem pendências impeditivas", "alerta", "campo_presente",
         p(ref={"documento": "mit_pdf", "campo": "pendencias"})),
        ("B3", "B", "Identificador (ID) do MIT presente no XML", "alerta", "campo_presente",
         p(ref={"documento": "mit_xml", "campo": "ident_efd"})),
        ("B4", "B", "Encerramento dentro do prazo interno", "alerta", "dentro_do_prazo",
         p(ref={"documento": "mit_pdf", "campo": "data_encerramento"}, limite="interno")),
        # C — valores e somas
        ("C1", "C", "Soma dos débitos do XML confere com o Total Apurado do PDF", "erro", "soma_igual",
         p(somaDe={"listaRef": {"documento": "mit_xml", "campo": "debitos"}, "subcampo": "ctValor"},
           igual={"documento": "mit_pdf", "campo": "total_apurado"})),
        ("C2", "C", "Período de cada débito confere com o período da apuração", "erro", "subcampo_igual_a_campo",
         p(listaRef={"documento": "mit_xml", "campo": "debitos"}, subcampo="paDebito",
           ref={"documento": "mit_xml", "campo": "per_apuracao"})),
        ("C3", "C", "Sem código de tributo repetido entre os débitos", "alerta", "sem_repeticao",
         p(listaRef={"documento": "mit_xml", "campo": "debitos"}, subcampo="codTrib")),
        ("C4", "C", "Código de tributo (codTrib) cadastrado e reconhecido", "alerta", "campo_em_tabela",
         p(listaRef={"documento": "mit_xml", "campo": "debitos"}, subcampo="codTrib", campoTabela="codTrib")),
        ("C5", "C", "Sem movimento e sem forma de tributação: opção de regime não registrada neste mês", "alerta",
         "sem_movimento_informativo",
         p(refLista={"documento": "mit_xml", "campo": "debitos"}, refForma={"documento": "mit_xml", "campo": "forma_tributacao"})),
        # D — regime e cadastro
        ("D1", "D", "Forma de tributação do MIT confere com o regime cadastrado da empresa", "erro", "campo_igual_cadastro",
         p(ref={"documento": "mit_xml", "campo": "forma_tributacao"}, campoTabela="formaTributacao")),
        ("D2", "D", "Forma de tributação igual à dos outros meses do mesmo ano", "erro", "comparacao_historica",
         p(ref={"documento": "mit_xml", "campo": "forma_tributacao"})),
        ("D3", "D", "Trimestre com IRPJ/CSLL zerado exige justificativa (ex.: prejuízo fiscal)", "alerta",
         "zerado_em_mes_exige_justificativa",
         p(meses=[3, 6, 9, 12], refLista={"documento": "mit_xml", "campo": "debitos"},
           refForma={"documento": "mit_xml", "campo": "forma_tributacao"}, formaTributacaoEsperada=["1"],
           filtroCodigos=["0220", "3373", "6012"])),
        ("D4", "D", "Encerramento dentro do prazo legal", "erro", "dentro_do_prazo",
         p(ref={"documento": "mit_pdf", "campo": "data_encerramento"}, limite="legal")),
        # E — cruzamentos externos (sem fonte de dados hoje: sempre NÃO VERIFICADO, nunca presumido OK)
        ("E1", "E", "Cruzamento com a EFD-Contribuições", "alerta", "manual_necessario",
         p(mensagem="Sem integração com a EFD-Contribuições neste sistema — confira manualmente.")),
        ("E2", "E", "Cruzamento com o LALUR/LACS", "alerta", "manual_necessario",
         p(mensagem="Sem integração com o LALUR/LACS neste sistema — confira manualmente.")),
        ("E3", "E", "Cruzamento com o saldo da conta a recolher no fechamento do balancete", "alerta", "manual_necessario",
         p(mensagem="Este sistema não lê saldo de conta do Focco (só situação do fechamento) — confira manualmente.")),
        ("E4", "E", "Regime Real Anual zerado exige balancete de suspensão/redução", "alerta", "manual_necessario",
         p(mensagem="Checagem automática pendente: confirme o código de formaTributacao para Real Anual em "
                     "Utilitários › Validações antes de automatizar — por ora, confira manualmente.")),
        # F — retificação e histórico
        ("F1", "F", "Retificação com motivo registrado", "alerta", "exigir_motivo_retificacao", p()),
        ("F2", "F", "Retificação não pode ser igual, menor ou zerada sem aprovação do gestor", "erro", "versao_menor_bloqueia",
         p(somaDe={"listaRef": {"documento": "mit_xml", "campo": "debitos"}, "subcampo": "ctValor"})),
    ]
    return [
        {"modelo_id": modelo_id, "codigo": codigo, "categoria": categoria, "descricao": descricao,
         "severidade": severidade, "operacao": operacao, "parametros_json": parametros, "ordem": i}
        for i, (codigo, categoria, descricao, severidade, operacao, parametros) in enumerate(linhas)
    ]


def upgrade() -> None:
    bind = op.get_bind()

    modelos = sa.table(
        "gestao_ativ_modelos", sa.column("id"), sa.column("codigo"), sa.column("nome"), sa.column("descricao"),
        sa.column("departamento"), sa.column("tipo"), sa.column("periodicidade"), sa.column("evidencia_obrigatoria"),
        sa.column("ativo"), sa.column("alterado_por"),
    )
    modelo_id = bind.execute(sa.insert(modelos).values(
        codigo="mit", nome="MIT — Módulo de Inclusão de Tributos",
        descricao="Apuração mensal do MIT: anexar o XML exportado (ApuracaoDebitosDctf) e o PDF da aba "
                   "Encerramento — o sistema cruza XML × PDF × cadastro × fechamento do balancete.",
        departamento="Fiscal", tipo="legal", periodicidade="mensal", evidencia_obrigatoria=True, ativo=True,
        alterado_por="(instalação)",
    ).returning(modelos.c.id)).scalar_one()

    tipos = sa.table(
        "gestao_tipo_documento", sa.column("id"), sa.column("modelo_id"), sa.column("codigo"), sa.column("nome"),
        sa.column("formato"), sa.column("obrigatorio"), sa.column("ativo"), sa.column("alterado_por"),
    )
    tipo_xml_id = bind.execute(sa.insert(tipos).values(
        modelo_id=modelo_id, codigo="mit_xml", nome="XML exportado do MIT", formato="xml", obrigatorio=True,
        ativo=True, alterado_por="(instalação)",
    ).returning(tipos.c.id)).scalar_one()
    tipo_pdf_id = bind.execute(sa.insert(tipos).values(
        modelo_id=modelo_id, codigo="mit_pdf", nome="PDF da aba Encerramento", formato="pdf", obrigatorio=True,
        ativo=True, alterado_por="(instalação)",
    ).returning(tipos.c.id)).scalar_one()

    campos = sa.table(
        "gestao_tipo_documento_campos", sa.column("tipo_documento_id"), sa.column("campo"), sa.column("rotulo"),
        sa.column("tipo_dado"), sa.column("xpath"), sa.column("repeticao_xpath"), sa.column("rotulo_ancora"),
        sa.column("captura"), sa.column("ordem"),
    )
    op.bulk_insert(campos, [
        {"tipo_documento_id": tipo_xml_id, "campo": campo, "rotulo": rotulo, "tipo_dado": tipo_dado, "xpath": xpath,
         "repeticao_xpath": repeticao, "rotulo_ancora": "", "captura": "", "ordem": ordem}
        for campo, rotulo, tipo_dado, xpath, repeticao, ordem in _CAMPOS_XML
    ])
    op.bulk_insert(campos, [
        {"tipo_documento_id": tipo_pdf_id, "campo": campo, "rotulo": rotulo, "tipo_dado": tipo_dado, "xpath": "",
         "repeticao_xpath": "", "rotulo_ancora": rotulo_ancora, "captura": captura, "ordem": ordem}
        for campo, rotulo, tipo_dado, rotulo_ancora, captura, ordem in _CAMPOS_PDF
    ])

    regras = sa.table(
        "gestao_regras_validacao", sa.column("modelo_id"), sa.column("codigo"), sa.column("categoria"),
        sa.column("descricao"), sa.column("severidade"), sa.column("operacao"), sa.column("parametros_json"),
        sa.column("ordem"), sa.column("ativo"), sa.column("alterado_por"),
    )
    op.bulk_insert(regras, [
        {**linha, "ativo": True, "alterado_por": "(instalação)"} for linha in _regras(modelo_id)
    ])

    codigos = sa.table(
        "gestao_mit_codigos", sa.column("campo"), sa.column("codigo"), sa.column("significado"),
        sa.column("regime_relacionado"), sa.column("ativo"), sa.column("alterado_por"),
    )
    op.bulk_insert(codigos, [
        {"campo": campo, "codigo": codigo, "significado": significado, "regime_relacionado": regime,
         "ativo": True, "alterado_por": "(instalação)"}
        for campo, codigo, significado, regime in [
            ("formaTributacao", "1", "Real Trimestral", "Lucro Real"),
            ("crvm", "2", "Regime de Competência", ""),
            ("regimePisCofins", "1", "Não cumulativo", ""),
            ("qualificacaoPj", "8", "PJ em geral", ""),
            ("codTrib", "691201", "PIS não cumulativo", ""),
            ("codTrib", "585601", "COFINS não cumulativo", ""),
            ("codTrib", "0220", "IRPJ Real Trimestral", ""),
            ("codTrib", "3373", "IRPJ Real Trimestral", ""),
            ("codTrib", "2362", "IRPJ estimativa (Real Anual)", ""),
            ("codTrib", "5993", "IRPJ estimativa (Real Anual)", ""),
            ("codTrib", "6012", "CSLL Real Trimestral", ""),
            ("codTrib", "2484", "CSLL estimativa (Real Anual)", ""),
            ("codTrib", "8109", "PIS cumulativo", ""),
            ("codTrib", "2172", "COFINS cumulativo", ""),
        ]
    ])


def downgrade() -> None:
    bind = op.get_bind()
    modelo_id = bind.execute(sa.text("SELECT id FROM gestao_ativ_modelos WHERE codigo = 'mit'")).scalar_one_or_none()
    bind.execute(sa.text("DELETE FROM gestao_mit_codigos"))
    if modelo_id is not None:
        bind.execute(sa.text("DELETE FROM gestao_regras_validacao WHERE modelo_id = :m"), {"m": modelo_id})
        bind.execute(sa.text(
            "DELETE FROM gestao_tipo_documento_campos WHERE tipo_documento_id IN "
            "(SELECT id FROM gestao_tipo_documento WHERE modelo_id = :m)"
        ), {"m": modelo_id})
        bind.execute(sa.text("DELETE FROM gestao_tipo_documento WHERE modelo_id = :m"), {"m": modelo_id})
        bind.execute(sa.text("DELETE FROM gestao_ativ_modelos WHERE id = :m"), {"m": modelo_id})
