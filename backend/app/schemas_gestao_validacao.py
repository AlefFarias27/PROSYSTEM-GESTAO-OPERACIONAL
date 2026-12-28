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


FormatoDocumento = Literal["xml", "pdf"]
TipoDado = Literal["texto", "data_mmaaaa", "data_aaaammdd", "decimal", "lista_decimal", "lista_registros", "flag_presente"]
# PDF: onde capturar o valor em relação ao rótulo-âncora no texto extraído ('' = depois, mesmo padrão).
Captura = Literal["", "depois", "antes", "abaixo"]
Severidade = Literal["erro", "alerta"]
Operacao = Literal[
    "arquivo_presente", "campo_presente", "campos_iguais", "soma_igual", "campo_em_tabela", "campo_igual_cadastro",
    "dentro_do_prazo", "comparacao_historica", "cruzamento_fechamento", "hash_duplicado", "manual_necessario",
    "sem_movimento_informativo", "sem_repeticao", "subcampo_igual_a_campo", "zerado_em_mes_exige_justificativa",
    "versao_menor_bloqueia", "exigir_motivo_retificacao",
]
StatusItem = Literal["ok", "alerta", "erro", "nao_verificado"]
ResultadoGeral = Literal["aprovado", "aprovado_ressalva", "reprovado"]


# ---------------------------------------------------------------- tipo de documento ----
class TipoDocumentoCampo(BaseModel):
    id: int
    campo: str
    rotulo: str
    tipoDado: TipoDado
    xpath: str
    repeticaoXpath: str
    rotuloAncora: str
    captura: Captura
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
CampoMitCodigo = Literal["formaTributacao", "crvm", "regimePisCofins", "qualificacaoPj", "codTrib"]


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


TributoMit = Literal["pis", "cofins", "irpj", "csll", "ipi", "iof", "irrf", "cpss", "ret_unificado", "contrib_diversas"]


class MitContaTributo(BaseModel):
    id: int
    empresa: str
    tributo: TributoMit
    conta: str
    alteradoEm: str | None
    alteradoPor: str


class MitContaTributoIn(_Entrada):
    empresa: EmpresaChave = ""
    tributo: TributoMit
    conta: Obrigatorio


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
