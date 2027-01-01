"""Schemas do motor de comprovação fiscal (Fase 6): tipo de documento (+ campos a extrair), regra de
validação e o relatório de uma execução. `parametros` de uma regra fica solto (`dict[str, Any]`) — é um DSL
interno interpretado por `services/gestao_regras_service.py`, não um contrato de API pensado para uso externo.
"""
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas_gestao import Competencia, EmpresaChave, Texto, TextoLongo

Obrigatorio = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


FormatoDocumento = Literal["xml", "pdf", "json"]
TipoDado = Literal[
    "texto", "cnpj", "data_mmaaaa", "data_aaaammdd", "data_mes_extenso", "decimal", "lista_decimal", "lista_registros",
    "flag_presente",
]
# PDF: onde capturar o valor em relação ao rótulo-âncora no texto extraído ('' = depois, mesmo padrão).
# "area": campo mapeado por seleção de quadro (rótulo + valor, possivelmente em várias linhas) — a área do
# valor fica em `area` (deslocamento relativo à posição do rótulo), não por tolerância de distância fixa.
Captura = Literal["", "depois", "antes", "abaixo", "area"]
Juncao = Literal["com_espaco", "sem_espaco"]
Severidade = Literal["erro", "alerta"]
Operacao = Literal[
    "arquivo_presente", "campo_presente", "campos_iguais", "soma_igual", "campo_em_tabela", "campo_igual_cadastro",
    "dentro_do_prazo", "comparacao_historica", "hash_duplicado", "manual_necessario",
    "sem_movimento_informativo", "sem_repeticao", "subcampo_igual_a_campo", "zerado_em_mes_exige_justificativa",
    "versao_menor_bloqueia", "exigir_motivo_retificacao", "periodo_bate_competencia", "cnpj_bate_cadastro",
    "faturamento_bate_enquadramento",
    "inscricao_bate_cadastro", "referencia_bate_competencia", "dentro_do_prazo_ocorrencia",
    "cnpj_completo_bate_estabelecimento", "apuracao_icms_bate_focco", "apuracao_ipi_bate_focco",
    "sem_movimento_coerente", "codigo_receita_bate_parametrizacao",
    "debito_bate_apuracao_pis_cofins", "resultado_periodo_coerente", "campo_contem_texto", "receita_bate_focco",
]
StatusItem = Literal["ok", "alerta", "erro", "nao_verificado"]
ResultadoGeral = Literal["aprovado", "aprovado_ressalva", "reprovado"]


# ---------------------------------------------------------------- tipo de documento ----
class AreaRelativa(BaseModel):
    """Área do valor de um campo "area", como deslocamento a partir da posição do rótulo achado: x0/x1
    relativos ao x0 do rótulo, top/bottom relativos ao bottom do rótulo."""
    x0: float
    x1: float
    top: float
    bottom: float
    juncao: Juncao


class TipoDocumentoCampo(BaseModel):
    id: int
    campo: str
    rotulo: str
    tipoDado: TipoDado
    xpath: str
    repeticaoXpath: str
    rotuloAncora: str
    captura: Captura
    area: AreaRelativa | None
    pagina: int | None
    ordem: int


class TipoDocumentoCampoIn(_Entrada):
    campo: Obrigatorio
    rotulo: Texto = ""
    tipoDado: TipoDado
    xpath: Texto = ""
    repeticaoXpath: Texto = ""
    rotuloAncora: Texto = ""
    captura: Captura = ""
    area: AreaRelativa | None = None
    pagina: int | None = None
    ordem: int = 0


class TipoDocumento(BaseModel):
    id: int
    modeloId: int
    codigo: str
    nome: str
    formato: FormatoDocumento
    obrigatorio: bool
    ativo: bool
    campos: list[TipoDocumentoCampo] = []
    alteradoEm: str | None
    alteradoPor: str


class TipoDocumentoIn(_Entrada):
    """`codigo` não é informado na edição (só na criação) — é a chave estável referenciada pelo anexo."""
    codigo: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40, pattern=r"^[a-z0-9_]+$")]
    nome: Obrigatorio
    formato: FormatoDocumento
    obrigatorio: bool = True
    ativo: bool = True
    campos: list[TipoDocumentoCampoIn] = []


# ---------------------------------------------------------------- regra de validação ----
class RegraValidacao(BaseModel):
    id: int
    modeloId: int
    codigo: str
    categoria: str
    descricao: str
    severidade: Severidade
    operacao: Operacao
    parametros: dict[str, Any]
    ordem: int
    ativo: bool
    alteradoEm: str | None
    alteradoPor: str


class RegraValidacaoIn(_Entrada):
    codigo: Obrigatorio
    categoria: Texto = ""
    descricao: TextoLongo = ""
    severidade: Severidade
    operacao: Operacao
    parametros: dict[str, Any] = {}
    ordem: int = 0
    ativo: bool = True


# ---------------------------------------------------------------- execução/relatório ----
class ValidacaoItem(BaseModel):
    codigo: str
    categoria: str
    severidade: Severidade
    status: StatusItem
    descricao: str
    valorEsperado: str
    valorEncontrado: str
    origem: str
    orientacao: str


class ValidacaoExecucao(BaseModel):
    id: int
    evidenciaId: int
    versao: int
    resultadoGeral: ResultadoGeral
    executadoPor: str
    executadoEm: str
    liberadoPor: str
    liberadoMotivo: str
    liberadoEm: str | None
    itens: list[ValidacaoItem]


class LiberarExcecaoIn(_Entrada):
    motivo: Obrigatorio


# ---------------------------------------------------------------- cadastros de apoio do MIT ----
CampoMitCodigo = Literal["formaTributacao", "tributacaoLucro", "crvm", "regimePisCofins", "qualificacaoPj", "codTrib"]


class MitCodigo(BaseModel):
    id: int
    campo: CampoMitCodigo
    codigo: str
    significado: str
    regimeRelacionado: str
    ativo: bool
    alteradoEm: str | None
    alteradoPor: str


class MitCodigoIn(_Entrada):
    campo: CampoMitCodigo
    codigo: Obrigatorio
    significado: Obrigatorio
    regimeRelacionado: Texto = ""
    ativo: bool = True


class MitPrazo(BaseModel):
    id: int
    competencia: str
    diaLimiteInterno: int | None
    diaLimiteLegal: int | None
    alteradoEm: str | None
    alteradoPor: str


class MitPrazoIn(_Entrada):
    competencia: Competencia
    diaLimiteInterno: int | None = Field(default=None, ge=1, le=31)
    diaLimiteLegal: int | None = Field(default=None, ge=1, le=31)


# ---------------------------------------------------------------- mapeador visual (documento de exemplo) ----
class PalavraExemplo(BaseModel):
    texto: str
    x0: float
    x1: float
    top: float
    bottom: float


class PaginaExemplo(BaseModel):
    largura: float
    altura: float
    palavras: list[PalavraExemplo]


class ExemploPdf(BaseModel):
    paginas: list[PaginaExemplo]


class SugerirCampoIn(_Entrada):
    palavras: list[PalavraExemplo]
    indices: Annotated[list[Annotated[int, Field(ge=0)]], Field(min_length=1)]
    tipoDado: TipoDado
    # Só para campos de quadro (`captura="area"`, seleção de várias linhas): força "com_espaco"/"sem_espaco"
    # em vez de adivinhar — usado pelo botão "inverter junção" da prévia, sem precisar reselecionar.
    juncaoForcada: Juncao | None = None


class SugestaoCampo(BaseModel):
    rotuloAncora: str
    captura: Captura
    valorPreview: str
    area: AreaRelativa | None = None


class NoXml(BaseModel):
    tag: str
    xpath: str
    repeticaoXpath: str
    texto: str | None
    filhos: list["NoXml"] = []


class AnexoExemplo(BaseModel):
    """Anexo real já enviado numa evidência, oferecido como atalho no mapeador visual — evita ter que
    procurar e subir de novo um arquivo que o usuário já mandou para o sistema."""
    id: int
    nomeOriginal: str
    empresaNome: str
    competenciaReferencia: str
    enviadoEm: str


class ExemploDeAnexo(BaseModel):
    formato: FormatoDocumento
    pdf: ExemploPdf | None = None
    xml: NoXml | None = None


NoXml.model_rebuild()
