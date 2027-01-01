"""Schemas do catálogo de atividades, perfis de empresa e exceções (Planejamento de Atividades, Fase 1).

A regra de vencimento é um `Union` discriminado por `tipo` (espelha os dataclasses de
`services/vencimento_service.py`), serializado como JSON em coluna `Text`: `None` (campo ausente/`null`) é
"não informado, herda da camada de cima"; um objeto presente, inclusive `{"tipo": "nenhum"}`, é uma decisão
explícita desta camada.
"""
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas_gestao import (  # noqa: F401
    Competencia, Data, DataOpcional, EmpresaChave, Login, RegimeTributario, Texto, TextoLongo,
)

Obrigatorio = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]

TipoAtividade = Literal["legal", "interna"]
PeriodicidadeCanonica = Literal[
    "diaria", "semanal", "quinzenal", "mensal", "bimestral", "trimestral", "semestral", "anual", "personalizada", "eventual",
]
AjusteDiaNaoUtil = Literal["antecipar", "postergar", "manter"]


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------- regra de vencimento (Union discriminado) ----
class RegraDiaFixoMes(_Entrada):
    tipo: Literal["dia_fixo_mes"] = "dia_fixo_mes"
    dia: int = Field(ge=1, le=31)
    diaInexistente: Literal["ultimo_dia_mes", "bloquear"] = "ultimo_dia_mes"
    ajuste: AjusteDiaNaoUtil = "manter"


class RegraDiaUtilMes(_Entrada):
    tipo: Literal["dia_util_mes"] = "dia_util_mes"
    n: int = Field(ge=1, le=23)
    aPartirDo: Literal["inicio", "fim"] = "inicio"


class RegraDiaSemanaOcorrencia(_Entrada):
    tipo: Literal["dia_semana_ocorrencia"] = "dia_semana_ocorrencia"
    diaSemana: int = Field(ge=0, le=6)
    ocorrencia: int = Field(default=1)
    ajuste: AjusteDiaNaoUtil = "manter"


class RegraOffsetDias(_Entrada):
    tipo: Literal["offset_dias"] = "offset_dias"
    quantidade: int = Field(ge=0)
    unidade: Literal["corridos", "uteis"] = "corridos"
    direcao: Literal["antes", "depois"] = "depois"
    referencia: Literal["inicio_competencia", "fim_competencia"] = "fim_competencia"
    ajuste: AjusteDiaNaoUtil = "manter"


class RegraDerivadoDoLegal(_Entrada):
    tipo: Literal["derivado_do_legal"] = "derivado_do_legal"
    quantidade: int = Field(default=0, ge=0)
    unidade: Literal["corridos", "uteis"] = "uteis"
    ajuste: AjusteDiaNaoUtil = "manter"


class RegraSemPrazo(_Entrada):
    tipo: Literal["nenhum"] = "nenhum"


RegraVencimento = Annotated[
    Union[RegraDiaFixoMes, RegraDiaUtilMes, RegraDiaSemanaOcorrencia, RegraOffsetDias, RegraDerivadoDoLegal, RegraSemPrazo],
    Field(discriminator="tipo"),
]
RegraVencimentoOuHerdar = RegraVencimento | None  # None = não informado nesta camada, herda da de cima


# ---------------------------------------------------------------- catálogo de atividades ----
class ChecklistItem(BaseModel):
    id: int
    ordem: int
    texto: str
    obrigatorio: bool


class ChecklistItemIn(_Entrada):
    ordem: int = 0
    texto: Obrigatorio
    obrigatorio: bool = True


class DependenciaIn(_Entrada):
    dependeDeModeloId: int = Field(ge=1)
    obrigatoria: bool = True


class AtivModelo(BaseModel):
    id: int
    codigo: str
    nome: str
    descricao: str
    departamento: str
    tipo: TipoAtividade
    periodicidade: PeriodicidadeCanonica
    regraInterna: RegraVencimento | None
    regraLegal: RegraVencimentoOuHerdar
    deslocamentoMesLegal: int
    deslocamentoMesInterno: int
    calendarioInternoId: str | None
    calendarioLegalId: str | None
    responsavelPadrao: str
    revisorPadrao: str
    revisaoObrigatoria: bool
    evidenciaObrigatoria: bool
    # Gera uma ocorrência por estabelecimento (`gestao_empresa_estabelecimentos`) cadastrado da empresa, em vez
    # de uma por empresa — obrigação entregue por filial (ex.: SPED ICMS/IPI).
    porEstabelecimento: bool
    # Monta o checklist da ocorrência a partir das prefeituras ativas (`GestaoPrefeitura`), em vez do template
    # fixo — ex.: Encerramento de ISS, uma linha por prefeitura, marcada manualmente conforme movimentou no mês.
    checklistPrefeituras: bool
    referenciaNormativa: str
    vinculoModuloLegado: str
    vigenciaInicio: str
    vigenciaFim: str
    ativo: bool
    checklist: list[ChecklistItem] = []
    dependencias: list[int] = []
    alteradoEm: str | None
    alteradoPor: str


class AtivModeloIn(_Entrada):
    """`codigo` não é informado — é gerado a partir do nome na criação (mesmo padrão do id de calendário em
    `gestao_calendario_service._slug`) e nunca muda na edição."""
    nome: Obrigatorio
    descricao: TextoLongo = ""
    departamento: Texto = ""
    tipo: TipoAtividade
    periodicidade: PeriodicidadeCanonica
    regraInterna: RegraVencimento
    regraLegal: RegraVencimentoOuHerdar = None
    deslocamentoMesLegal: int = Field(default=0, ge=0, le=11)
    deslocamentoMesInterno: int = Field(default=0, ge=0, le=11)
    calendarioInternoId: Annotated[str, StringConstraints(max_length=40)] | None = None
    calendarioLegalId: Annotated[str, StringConstraints(max_length=40)] | None = None
    responsavelPadrao: Texto = ""
    revisorPadrao: Texto = ""
    revisaoObrigatoria: bool = False
    evidenciaObrigatoria: bool = False
    porEstabelecimento: bool = False
    checklistPrefeituras: bool = False
    referenciaNormativa: TextoLongo = ""
    vinculoModuloLegado: Literal["", "balancete", "certificado", "atividade_fiscal", "processo_tramita", "intimacao"] = ""
    vigenciaInicio: DataOpcional = ""
    vigenciaFim: DataOpcional = ""
    ativo: bool = True
    checklist: list[ChecklistItemIn] = []
    dependencias: list[DependenciaIn] = []


# ---------------------------------------------------------------- perfis de empresa ----
class Perfil(BaseModel):
    id: int
    codigo: str
    nome: str
    descricao: str
    ativo: bool
    # Perfil "dono" de um regime tributário (no máximo um por regime, validado no service): empresas com esse
    # regime cadastrado são vinculadas a ele automaticamente.
    regimeTributario: RegimeTributario | None
    alteradoEm: str | None
    alteradoPor: str


class PerfilIn(_Entrada):
    """`codigo` não é informado — gerado a partir do nome na criação, nunca muda na edição."""
    nome: Obrigatorio
    descricao: TextoLongo = ""
    ativo: bool = True
    regimeTributario: RegimeTributario | None = None


class SobrescritaAtividade(_Entrada):
    """Bloco comum de sobrescrita (perfil-atividade / exceção de empresa): campo ausente = herda da camada de
    cima; presente (mesmo `false`/`{"tipo":"nenhum"}`) = decisão explícita desta camada."""
    aplicavel: bool | None = None
    periodicidade: PeriodicidadeCanonica | None = None
    regraInterna: RegraVencimentoOuHerdar = None
    regraLegal: RegraVencimentoOuHerdar = None
    deslocamentoMesLegal: int | None = None
    deslocamentoMesInterno: int | None = None
    calendarioInternoId: Annotated[str, StringConstraints(max_length=40)] | None = None
    calendarioLegalId: Annotated[str, StringConstraints(max_length=40)] | None = None
    responsavelPadrao: Texto | None = None
    revisorPadrao: Texto | None = None
    revisaoObrigatoria: bool | None = None
    evidenciaObrigatoria: bool | None = None


class PerfilAtividade(BaseModel):
    id: int
    perfilId: int
    modeloId: int
    modeloNome: str
    sobrescrita: SobrescritaAtividade


class PerfilAtividadeIn(SobrescritaAtividade):
    modeloId: int = Field(ge=1)


StatusVinculoPerfil = Literal["pendente", "vinculada", "nao_aplica"]


class EmpresaPerfil(BaseModel):
    id: int
    empresa: str
    empresaNome: str
    perfilId: int
    perfilNome: str
    vigenciaInicio: str
    vigenciaFim: str
    # "pendente" = sugerido pela sincronização automática de regime, aguardando decisão do gestor (não entra na
    # resolução de hierarquia nem na prévia); "vinculada" = confirmado (manual já nasce assim); "nao_aplica" =
    # rejeitado — a automação nunca mais sugere esse par.
    status: StatusVinculoPerfil


class EmpresaPerfilIn(_Entrada):
    perfilId: int = Field(ge=1)
    vigenciaInicio: DataOpcional = ""
    vigenciaFim: DataOpcional = ""


class DecisaoPerfilIn(_Entrada):
    """Decisão do gestor sobre um vínculo pendente de confirmação."""
    status: Literal["vinculada", "nao_aplica"]


class EmpresaExcecao(BaseModel):
    id: int
    empresa: str
    empresaNome: str
    modeloId: int
    modeloNome: str
    sobrescrita: SobrescritaAtividade
    vigenciaInicio: str
    vigenciaFim: str
    motivo: str


class EmpresaExcecaoIn(SobrescritaAtividade):
    modeloId: int = Field(ge=1)
    vigenciaInicio: DataOpcional = ""
    vigenciaFim: DataOpcional = ""
    motivo: TextoLongo = ""


class EmpresaParcelamento(BaseModel):
    """`parcelasPagas`/`parcelasFaltam` são calculados a partir de `mesInicio`/`totalParcelas` e do mês
    corrente — nunca armazenados, para não exigir atualização manual todo mês."""
    id: int
    empresa: str
    empresaNome: str
    modeloId: int
    modeloNome: str
    numeroParcelamento: str
    totalParcelas: int
    mesInicio: str
    parcelasPagas: int
    parcelasFaltam: int
    observacoes: str


class EmpresaParcelamentoIn(_Entrada):
    modeloId: int = Field(ge=1)
    numeroParcelamento: Texto = ""
    totalParcelas: int = Field(ge=1, le=999)
    mesInicio: Competencia
    observacoes: TextoLongo = ""


class Prefeitura(BaseModel):
    """Catálogo global (não por empresa) — alimenta o checklist de modelos `checklistPrefeituras` (ex.:
    Encerramento de ISS)."""
    id: int
    nome: str
    uf: str
    ativa: bool


class PrefeituraIn(_Entrada):
    nome: Obrigatorio
    uf: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2)] = ""
    ativa: bool = True


class EmpresaPrefeiturasIn(_Entrada):
    prefeituraIds: list[int] = []
    competencia: Competencia


class EmpresaPrefeiturasResultado(BaseModel):
    prefeituraIds: list[int]
    ocorrenciasAtualizadas: int


# ---------------------------------------------------------------- resolução de regra / pré-visualização ----
class RegraResolvida(BaseModel):
    """Valor efetivo de um campo após aplicar a hierarquia modelo→perfil→empresa, com a origem (para a UI
    mostrar "de onde veio esse prazo")."""
    valor: RegraVencimentoOuHerdar
    origem: Literal["modelo", "perfil", "empresa", ""]


class ConflitoRegra(BaseModel):
    campo: str
    perfilAId: int
    perfilANome: str
    perfilBId: int
    perfilBNome: str


class PreVisualizacaoOcorrencia(BaseModel):
    competencia: str
    prazoLegalNominal: str | None
    prazoLegalEfetivo: str | None
    prazoInternoNominal: str
    prazoInternoEfetivo: str
    origemRegraInterna: Literal["modelo", "perfil", "empresa", ""]
    origemRegraLegal: Literal["modelo", "perfil", "empresa", ""]
    conflitos: list[ConflitoRegra] = []


# ---------------------------------------------------------------- Fase 2: planejamento mensal ----
SituacaoPlanejamento = Literal["em_elaboracao", "aguardando_aprovacao", "aprovado", "liberado", "em_ajuste", "encerrado"]


class PlanejamentoMensal(BaseModel):
    id: int
    competencia: str
    situacao: SituacaoPlanejamento
    versaoAtual: int
    geradoEm: str | None
    geradoPor: str
    submetidoEm: str | None
    submetidoPor: str
    aprovadoEm: str | None
    aprovadoPor: str
    liberadoEm: str | None
    liberadoPor: str
    observacao: str
    totalItens: int
    totalConflitos: int
    empresas: list[str]


class PlanejamentoItem(BaseModel):
    id: int
    modeloId: int
    modeloNome: str
    empresa: str
    empresaNome: str
    competenciaReferencia: str
    estabelecimentoApelido: str
    prazoLegalNominal: str
    prazoLegalEfetivo: str
    prazoInternoNominal: str
    prazoInternoEfetivo: str
    responsavel: str
    revisor: str
    conflito: bool
    conflitoDetalhe: str
    ajusteManual: bool


class DevolverIn(_Entrada):
    motivo: TextoLongo = ""


class AprovarIn(_Entrada):
    observacao: TextoLongo = ""


class VersaoComplementarIn(_Entrada):
    motivo: Obrigatorio


class GerarComplementarIn(_Entrada):
    """Filtro opcional de `gerar_ocorrencias_complementares`: sem nada informado, varre todas as empresas e
    atividades aplicáveis na competência — só cria o que ainda não existe."""
    empresa: EmpresaChave | None = None
    modeloIds: list[int] = []


class PlanejamentoExclusaoResultado(BaseModel):
    ocorrenciasRemovidas: int
    itensRemovidos: int


class AjusteItemIn(_Entrada):
    """Exceção pontual de uma ocorrência específica: sobrescreve prazo e/ou responsável só deste item."""
    prazoInternoEfetivo: str | None = None
    prazoLegalEfetivo: str | None = None
    responsavel: str | None = None
    revisor: str | None = None


# ---------------------------------------------------------------- Fase 4: execução de ocorrências ----
SituacaoOcorrencia = Literal[
    "pendente", "em_andamento", "aguardando_setor", "pendente_liberacao", "concluida", "nao_aplicavel", "cancelada",
]
RevisaoStatus = Literal["", "pendente", "aceita", "recusada"]


class ChecklistOcorrenciaItem(BaseModel):
    id: int
    ordem: int
    texto: str
    obrigatorio: bool
    concluido: bool
    concluidoPor: str
    concluidoEm: str | None
    iniciadoPor: str
    iniciadoEm: str | None


class Anexo(BaseModel):
    id: int
    tipoDocumentoCodigo: str
    nomeOriginal: str
    mimeTipo: str
    tamanhoBytes: int
    versao: int
    enviadoPor: str
    enviadoEm: str


class Evidencia(BaseModel):
    id: int
    descricao: str
    referencia: str
    enviadoPor: str
    enviadoEm: str
    anexos: list[Anexo] = []


class EvidenciaIn(_Entrada):
    descricao: Obrigatorio
    referencia: Texto = ""


class Ocorrencia(BaseModel):
    id: int
    modeloId: int
    modeloNome: str
    empresa: str
    empresaNome: str
    competenciaReferencia: str
    estabelecimentoApelido: str
    prazoLegalEfetivo: str
    prazoInternoEfetivo: str
    responsavel: str
    revisor: str
    situacao: SituacaoOcorrencia
    revisaoStatus: RevisaoStatus
    revisaoObrigatoria: bool
    evidenciaObrigatoria: bool
    # True quando o modelo tem alguma regra ativa de `resultado_periodo_coerente` — só então a tela de
    # validação mostra os seletores de "deu lucro/prejuízo" de IRPJ/CSLL (hoje só o MIT usa).
    usaResultadoPeriodo: bool
    atrasada: bool
    concluidaEm: str | None
    concluidaPor: str
    # True quando a conclusão só aconteceu porque o gestor liberou uma validação reprovada — calculado na
    # leitura, nunca gravado (mesma filosofia de `atrasada`).
    concluidaComRessalva: bool
    observacao: str
    vinculoModuloLegado: str  # "" = sem vínculo; senão, o módulo legado que sincroniza esta ocorrência (Fase 3)
    checklist: list[ChecklistOcorrenciaItem]
    evidencias: list[Evidencia]
    dependencias: list[int]
    alteradoEm: str | None
    alteradoPor: str


class TransicaoStatusIn(_Entrada):
    situacao: SituacaoOcorrencia
    observacao: TextoLongo = ""


class RevisaoIn(_Entrada):
    aceita: bool
    observacao: TextoLongo = ""


class DependenciaOcorrenciaIn(_Entrada):
    predecessoraOcorrenciaId: int = Field(ge=1)
    obrigatoria: bool = True


# ---------------------------------------------------------------- Fase 3: integração com o legado ----
ModuloLegado = Literal["balancete", "certificado", "atividade_fiscal", "processo_tramita", "intimacao"]


class MapeamentoLegado(BaseModel):
    id: int
    empresa: str
    empresaNome: str
    modeloId: int
    modeloNome: str
    moduloLegado: ModuloLegado
    registroLegadoId: str
    registroLegadoRotulo: str


class MapeamentoLegadoIn(_Entrada):
    modeloId: int = Field(ge=1)
    moduloLegado: ModuloLegado
    registroLegadoId: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class VinculoLegado(BaseModel):
    id: int
    ocorrenciaId: int
    modeloNome: str
    empresa: str
    empresaNome: str
    competenciaReferencia: str
    moduloLegado: ModuloLegado
    registroLegadoId: str
    situacaoOcorrencia: SituacaoOcorrencia
    situacaoLegadoSnapshot: str
    sincronizadoEm: str | None


class ReconciliarOut(BaseModel):
    atualizados: int
    total: int


# ---------------------------------------------------------------- Fase 5: indicadores ----
class IndicadorResponsavel(BaseModel):
    responsavel: str
    total: int
    concluidas: int
    concluidasNoPrazo: int
    concluidasEmAtraso: int
    abertasVencidas: int


class Reincidencia(BaseModel):
    empresa: str
    empresaNome: str
    modeloId: int
    modeloNome: str
    ocorrenciasEmAtraso: int


class Indicadores(BaseModel):
    mesExecucao: str
    competencia: str
    empresa: str
    escopo: Literal["todos", "meus"]
    totalOcorrencias: int
    concluidas: int
    concluidasNoPrazo: int
    concluidasEmAtraso: int
    abertasVencidas: int
    abertasNoPrazo: int
    # None = não aplicável (denominador zero), nunca 0%.
    taxaPontualidade: float | None
    taxaExecucao: float | None
    taxaAtrasoAberto: float | None
    porResponsavel: list[IndicadorResponsavel]
    reincidencia: list[Reincidencia]
