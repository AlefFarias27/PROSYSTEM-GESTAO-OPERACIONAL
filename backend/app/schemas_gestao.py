"""Schemas Pydantic da Gestão Operacional (contrato em docs/gestao-api.md)."""
from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, model_validator

Texto = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
Obrigatorio = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
TextoLongo = Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]
ComentarioTexto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


def _data(v: str) -> str:
    """AAAA-MM-DD que existe no calendário e com ano de 1900 a 2199 (a mesma faixa do CampoData do front):
    recusa o que sai de uma digitação pela metade (ano 0202) e datas como 31/02, que quebrariam o cálculo."""
    try:
        d = date.fromisoformat(v)
    except ValueError:
        raise ValueError("data inválida (use AAAA-MM-DD)") from None
    if not 1900 <= d.year <= 2199:
        raise ValueError("ano fora do intervalo aceito (1900 a 2199)")
    return v


def _data_opcional(v: str) -> str:
    return v if v == "" else _data(v)


def _competencia(v: str) -> str:
    if not 1900 <= int(v[:4]) <= 2199:
        raise ValueError("ano fora do intervalo aceito (1900 a 2199)")
    return v


_FORMATO_DATA = r"^\d{4}-\d{2}-\d{2}$"
Data = Annotated[str, StringConstraints(pattern=_FORMATO_DATA), AfterValidator(_data)]
DataOpcional = Annotated[str, StringConstraints(pattern=r"^(\d{4}-\d{2}-\d{2})?$"), AfterValidator(_data_opcional)]
EmpresaChave = Annotated[str, StringConstraints(pattern=r"^\d{1,20}$")]
EmpresaOuTodas = Annotated[str, StringConstraints(pattern=r"^(\d{1,20})?$")]
Competencia = Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"), AfterValidator(_competencia)]
ContaFocco = Annotated[str, StringConstraints(pattern=r"^\d{1,20}$")]
ContaOuGeral = Annotated[str, StringConstraints(pattern=r"^(\d{1,20})?$")]
Login = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]

Esfera = Literal["Federal", "Estadual", "Municipal"]
TipoCertificado = Literal["A1", "A3", "Outro"]
Periodicidade = Literal["Semanal", "Mensal", "Bimestral", "Trimestral", "Semestral", "Anual"]
SituacaoProcesso = Literal["Em andamento", "Aguardando retorno", "Concluído", "Arquivado"]
SituacaoIntimacao = Literal["Em análise", "Em atendimento", "Respondida", "Arquivada"]
RegimeTributario = Literal["Simples Nacional", "Lucro Presumido", "Lucro Real"]
OrigemEmpresa = Literal["focco", "topmanager", "avulsa"]


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------- contexto ----
class UsuarioGestao(BaseModel):
    username: str
    nome: str


class EmpresaGestao(BaseModel):
    """Empresa do grupo (Focco), do TopManager ou avulsa (cadastrada à mão), cadastro central em
    `gestao_empresas`. Para `origem='focco'`: matriz + filiais pela raiz do CNPJ (`chave` = código da matriz,
    `empresas` = os códigos). Para `origem='topmanager'` e `origem='avulsa'`: `empresas` fica vazio. Os campos
    novos (`id`, `origem`, `regimeTributario`, `ativo`) têm default porque `focco_service.empresas()` e
    `topmanager_service.empresas()` ainda montam este mesmo schema só com chave/nome/cnpj/empresas (leitura
    direta da fonte, sem cadastro local)."""
    id: int = 0
    chave: str
    nome: str
    cnpj: str
    empresas: list[int]
    origem: OrigemEmpresa = "focco"
    regimeTributario: RegimeTributario | None = None
    ativo: bool = True
    obs: str = ""


EmpresaFocco = EmpresaGestao


class EmpresaIn(_Entrada):
    nome: Obrigatorio
    cnpj: Texto = ""
    regimeTributario: RegimeTributario | None = None
    ativo: bool = True
    obs: TextoLongo = ""


class EmpresaInscricao(BaseModel):
    id: int
    empresa: str
    uf: str
    inscricao: str
    vigenciaInicio: str
    vigenciaFim: str


class EmpresaInscricaoIn(_Entrada):
    uf: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Z]{2}$")]
    inscricao: Obrigatorio
    vigenciaInicio: str = ""
    vigenciaFim: str = ""


class EmpresaEstabelecimento(BaseModel):
    id: int
    empresa: str
    cnpj: str
    uf: str
    apelido: str
    foccoEmpresaId: int | None = None


class EmpresaEstabelecimentoIn(_Entrada):
    cnpj: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{14}$|^\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}$")]
    uf: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Z]{2}$")] = ""
    apelido: Obrigatorio
    foccoEmpresaId: int | None = None


class EmpresaConta(BaseModel):
    """Empresa (chave do grupo) em que uma conta analítica está cadastrada no Focco, com a descrição e o reduzido de lá."""
    empresa: int
    descricao: str = ""
    reduzido: str = ""


class ContaFoccoPlano(BaseModel):
    """Conta do plano do Focco (níveis 1 a 5); as analíticas trazem as empresas em que estão cadastradas."""
    conta: str
    descricao: str
    reduzido: str
    nivel: int
    ativa: bool
    empresas: list[EmpresaConta]


class SetorParaFiltro(BaseModel):
    """Setor com os usernames vigentes hoje — só o que a Visão Geral precisa para o filtro "Setor" (o
    cadastro completo, com cargo/superior/vigência, é `schemas_gestao_setor.Setor`)."""
    id: int
    nome: str
    membros: list[str]


class Contexto(BaseModel):
    usuario: str
    # Quem pode editar os cadastros (Central de Acesso) vê todos os registros e alterna «Todos / Meus».
    gestor: bool
    usuarios: list[UsuarioGestao]
    empresas: list[EmpresaGestao]
    # Aviso quando o Focco não respondeu (a lista de empresas vem vazia; os registros continuam).
    aviso: str = ""
    # Setores (organograma) para o filtro "Setor" da Visão Geral.
    setores: list[SetorParaFiltro] = []
    # Quem está abaixo desta pessoa na hierarquia vigente hoje — vazio para quem não tem subordinado. Usado
    # pelo front para decidir se mostra o alternador «Todos / Meus» também para quem não é gestor.
    subordinados: list[str] = []


# ---------------------------------------------------------------- registros ----
class Obrigacao(BaseModel):
    id: int
    nome: str
    esfera: str
    atividades: int = 0


class Certificado(BaseModel):
    id: int
    empresa: str
    empresaNome: str
    nome: str
    tipo: str
    validade: str
    responsavel: str
    obs: str
    alteradoEm: str | None
    alteradoPor: str


class Conclusao(BaseModel):
    id: int
    vencimento: str
    concluidoEm: str | None
    concluidoPor: str
    obs: str


class Atividade(BaseModel):
    """Atividade fiscal recorrente (o lado contábil é o fechamento do balancete)."""
    id: int
    empresa: str
    empresaNome: str
    descricao: str
    obrigacaoId: int
    obrigacaoNome: str
    responsavel: str
    periodicidade: str
    primeiroVencimento: str
    proximoVencimento: str
    obs: str
    ultimaConclusao: Conclusao | None
    conclusoes: int
    alteradoEm: str | None
    alteradoPor: str


class Processo(BaseModel):
    id: int
    empresa: str
    empresaNome: str
    numero: str
    assunto: str
    prazo: str
    situacao: str
    responsavel: str
    obs: str
    alteradoEm: str | None
    alteradoPor: str


class Intimacao(BaseModel):
    id: int
    empresa: str
    empresaNome: str
    orgao: str
    numero: str
    assunto: str
    ciencia: str
    prazo: str
    situacao: str
    responsavel: str
    obs: str
    alteradoEm: str | None
    alteradoPor: str


class Registros(BaseModel):
    """Tudo o que a pessoa pode ver na visão pedida (`todos` só vale para gestor)."""
    escopo: Literal["todos", "meus"]
    obrigacoes: list[Obrigacao]
    certificados: list[Certificado]
    atividades: list[Atividade]
    processos: list[Processo]
    intimacoes: list[Intimacao]


# ---------------------------------------------------------------- entradas ----
class ObrigacaoIn(_Entrada):
    nome: Obrigatorio
    esfera: Esfera


class CertificadoIn(_Entrada):
    empresa: EmpresaChave
    nome: Obrigatorio
    tipo: TipoCertificado
    validade: Data
    responsavel: Login
    obs: TextoLongo = ""


class AtividadeIn(_Entrada):
    empresa: EmpresaChave
    descricao: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    obrigacaoId: int = Field(ge=1)
    responsavel: Login
    periodicidade: Periodicidade
    primeiroVencimento: Data
    obs: TextoLongo = ""


class ProcessoIn(_Entrada):
    empresa: EmpresaChave
    numero: Obrigatorio
    assunto: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    prazo: DataOpcional = ""
    situacao: SituacaoProcesso
    responsavel: Login
    obs: TextoLongo = ""


class IntimacaoIn(_Entrada):
    empresa: EmpresaChave
    orgao: Obrigatorio
    numero: Obrigatorio
    assunto: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    ciencia: Data
    prazo: Data
    situacao: SituacaoIntimacao
    responsavel: Login
    obs: TextoLongo = ""


class ConclusaoIn(_Entrada):
    obs: TextoLongo = ""


class AcompanhamentoProcessoIn(_Entrada):
    """O que o responsável atualiza no processo: situação, próximo prazo e observações."""
    situacao: SituacaoProcesso
    prazo: DataOpcional = ""
    obs: TextoLongo = ""


class AcompanhamentoIntimacaoIn(_Entrada):
    """O que o responsável atualiza na intimação: situação e observações (o prazo de resposta é do órgão)."""
    situacao: SituacaoIntimacao
    obs: TextoLongo = ""


# ---------------------------------------------------------------- fechamento do balancete ----
SituacaoConta = Literal["ok", "andamento", "na", "pendente_terceiros"]


class ContaBalancete(BaseModel):
    """Nó da árvore do plano. Contas sintéticas (níveis 1 a 4) vêm só com código, descrição e nível; a
    analítica (nível 5) traz prazo, responsável e situação do mês (situação vazia = pendente).
    `totalComentarios` é quantos comentários a conta tem no mês (qualquer situação — ver `GestaoComentario`);
    marcar «pendente_terceiros» exige pelo menos um. `pendenciaResolvidaEm` é quando ela deixou de ser pendente
    de terceiros (nulo enquanto estiver pendente, ou se nunca esteve)."""
    conta: str
    descricao: str
    nivel: int
    reduzido: str = ""
    diaUtil: int | None = None
    prazo: str = ""
    # De onde veio o prazo / o responsável: «conta» (a própria), «grupo» (uma conta de cima), «geral» ou «».
    origemPrazo: str = ""
    responsavel: str = ""
    origemResponsavel: str = ""
    situacao: str = ""
    totalComentarios: int = 0
    marcadoPor: str = ""
    marcadoEm: str | None = None
    pendenciaResolvidaEm: str | None = None


class Balancete(BaseModel):
    empresa: str
    competencia: str
    escopo: Literal["todos", "meus"]
    # Prazo geral do mês (Nº dia útil do mês seguinte) e o calendário de dias não úteis usado.
    diaUtilGeral: int | None
    prazoGeral: str
    calendario: str
    contas: list[ContaBalancete]
    # False = competência apagada (Cadastros › Fechamento do balancete): `contas` vem vazio mesmo a árvore do
    # Focco existindo — "Gerar" traz de volta, sem perder nada (situações já marcadas só ficam invisíveis).
    gerada: bool = True


class MarcaBalanceteIn(_Entrada):
    empresa: EmpresaChave
    competencia: Competencia
    conta: ContaFocco
    # Vazio = volta a pendente. «pendente_terceiros» exige pelo menos um comentário já existente para a conta
    # no mês (o motivo da pendência) — checado no serviço, não aqui (depende do banco).
    situacao: Literal["", "ok", "andamento", "na", "pendente_terceiros"]


# ---------------------------------------------------------------- comentários (balancete, atividades, ocorrências) ----
class Comentario(BaseModel):
    """Um comentário (ver `GestaoComentario`). `respostaA` é o id de outro comentário do mesmo registro quando
    é uma resposta; a lista vem sempre em ordem cronológica (nunca aninhada) — o front mostra "em resposta a
    fulano" quando houver. `podeEditar` = o autor sou eu (só o autor edita; excluir também pelo gestor)."""
    id: int
    autor: str
    texto: str
    respostaA: int | None = None
    criadoEm: str
    editadoEm: str | None = None
    podeEditar: bool = False
    podeExcluir: bool = False


class ComentarioIn(_Entrada):
    """Usado onde o registro já é identificado pela URL (atividades, ocorrências)."""
    texto: ComentarioTexto
    respostaA: int | None = None


class ComentarioBalanceteIn(_Entrada):
    """No balancete o registro é (empresa, competência, conta), não um id — por isso vem tudo no corpo, como
    em `MarcaBalanceteIn`."""
    empresa: EmpresaChave
    competencia: Competencia
    conta: ContaFocco
    texto: ComentarioTexto
    respostaA: int | None = None


class ComentarioEditarIn(_Entrada):
    texto: ComentarioTexto


class PrazoBalancete(BaseModel):
    id: int
    conta: str
    contaNome: str
    competencia: str
    diaUtil: int | None
    calendario: str
    alteradoEm: str | None
    alteradoPor: str


class PrazoBalanceteIn(_Entrada):
    """Vale a partir de `competencia`. Conta vazia = prazo geral (dia útil obrigatório); numa conta, dia útil
    vazio = volta a seguir a regra de cima."""
    conta: ContaOuGeral = ""
    competencia: Competencia
    diaUtil: int | None = Field(default=None, ge=1, le=22)
    calendario: Annotated[str, StringConstraints(max_length=40)] = ""

    @model_validator(mode="after")
    def _geral_tem_dia(self) -> "PrazoBalanceteIn":
        if not self.conta and self.diaUtil is None:
            raise ValueError("o prazo geral precisa do dia útil")
        return self


class ResponsavelBalancete(BaseModel):
    id: int
    empresa: str
    conta: str
    contaNome: str
    competencia: str
    responsavel: str
    alteradoEm: str | None
    alteradoPor: str


class ResponsavelBalanceteIn(_Entrada):
    """Vale a partir de `competencia`. Empresa vazia = todas; conta vazia = geral; responsável vazio = volta a
    seguir a regra de cima."""
    empresa: EmpresaOuTodas = ""
    conta: ContaOuGeral = ""
    competencia: Competencia
    responsavel: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] = ""


class CalendarioOpcao(BaseModel):
    id: str
    nome: str


class RegrasBalancete(BaseModel):
    prazos: list[PrazoBalancete]
    responsaveis: list[ResponsavelBalancete]
    calendarios: list[CalendarioOpcao]


class RegrasExclusaoResultado(BaseModel):
    prazosRemovidos: int
    responsaveisRemovidos: int


class ResumoResponsavel(BaseModel):
    responsavel: str
    total: int
    # OK + não se aplica.
    concluidas: int
    andamento: int
    # Sem marca.
    pendentes: int
    pendentesTerceiros: int
    # Em aberto (pendente, em andamento ou pendente de terceiros) com o prazo passado.
    atrasadas: int
    # Menor prazo entre as contas em aberto ('' = nenhuma em aberto ou sem prazo).
    proximoPrazo: str


class ResumoEmpresa(BaseModel):
    empresa: str
    empresaNome: str
    porResponsavel: list[ResumoResponsavel]


class ResumoBalancete(BaseModel):
    competencia: str
    escopo: Literal["todos", "meus"]
    prazoGeral: str
    empresas: list[ResumoEmpresa]
    aviso: str = ""
    gerada: bool = True


# ---------------------------------------------------------------- calendário de dias não úteis ----
class DiaNaoUtil(BaseModel):
    data: str
    descricao: str
    tipo: str


class Calendario(BaseModel):
    id: str
    nome: str
    inicio: str
    fim: str
    descricao: str
    dias: list[DiaNaoUtil]
    # Prazos do balancete que usam este calendário (não pode ser excluído enquanto houver).
    emUso: int = 0
    alteradoEm: str | None
    alteradoPor: str


CompetenciaOuVazia = Annotated[str, StringConstraints(pattern=r"^((19|20|21)\d{2}-(0[1-9]|1[0-2]))?$")]


class CalendarioIn(_Entrada):
    nome: Obrigatorio
    inicio: CompetenciaOuVazia = ""
    fim: CompetenciaOuVazia = ""
    descricao: TextoLongo = ""
    # Só ao criar: copia os dias de outro calendário.
    copiarDe: Annotated[str, StringConstraints(max_length=40)] = ""


class DiaNaoUtilIn(_Entrada):
    data: Data
    descricao: Texto = ""
    tipo: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] = "Dia não útil"
