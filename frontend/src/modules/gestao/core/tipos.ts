/** Tipos da Gestão Operacional — espelham `backend/app/schemas_gestao.py` (contrato em `docs/gestao-api.md`). */
import type { SetorParaFiltro } from './tiposSetor';

export interface UsuarioGestao { username: string; nome: string }

export type RegimeTributario = 'Simples Nacional' | 'Lucro Presumido' | 'Lucro Real';
export const REGIMES_TRIBUTARIOS: RegimeTributario[] = ['Simples Nacional', 'Lucro Presumido', 'Lucro Real'];
export type OrigemEmpresa = 'focco' | 'topmanager' | 'avulsa';

/** Cadastro genérico de valores de lista (combobox com busca e criação inline). */
export type CategoriaLista = 'departamento' | 'orgao' | 'referencia_normativa';
export interface ValorLista { id: number; categoria: CategoriaLista; valor: string; ativo: boolean; alteradoEm: string | null; alteradoPor: string }
export interface ValorListaIn { valor: string; ativo: boolean }

export interface EmpresaGestao {
  id: number;
  /** Código da matriz no Focco (matriz + filiais pela raiz do CNPJ) ou, para uma avulsa, uma chave gerada. */
  chave: string;
  nome: string;
  cnpj: string;
  /** Estabelecimentos do Focco (vazio para uma empresa avulsa). */
  empresas: number[];
  origem: OrigemEmpresa;
  regimeTributario: RegimeTributario | null;
  ativo: boolean;
  obs: string;
}

/** Nome/CNPJ só gravam para `origem: 'avulsa'` (o backend ignora para uma do Focco ou do TopManager). */
export interface EmpresaIn { nome: string; cnpj: string; regimeTributario: RegimeTributario | null; ativo: boolean; obs: string }

export interface Contexto {
  usuario: string;
  /** Edita os cadastros (Central de Acesso): vê todos os registros e alterna «Todos / Meus». */
  gestor: boolean;
  usuarios: UsuarioGestao[];
  empresas: EmpresaGestao[];
  aviso: string;
  /** Setores (organograma) para o filtro "Setor" da Visão Geral. */
  setores: SetorParaFiltro[];
  /** Quem está abaixo desta pessoa na hierarquia vigente hoje — vazio para quem não tem subordinado. */
  subordinados: string[];
}

export interface Obrigacao { id: number; nome: string; esfera: Esfera; atividades: number }

interface Auditoria { alteradoEm: string | null; alteradoPor: string }

export interface Certificado extends Auditoria {
  id: number; empresa: string; empresaNome: string; nome: string; tipo: TipoCertificado; validade: string;
  responsavel: string; obs: string;
}

export interface Conclusao { id: number; vencimento: string; concluidoEm: string | null; concluidoPor: string; obs: string }

/** Atividade fiscal recorrente (o lado contábil é o fechamento do balancete). */
export interface Atividade extends Auditoria {
  id: number; empresa: string; empresaNome: string; descricao: string;
  obrigacaoId: number; obrigacaoNome: string; responsavel: string; periodicidade: Periodicidade;
  primeiroVencimento: string; proximoVencimento: string; obs: string; ultimaConclusao: Conclusao | null; conclusoes: number;
}

export interface Processo extends Auditoria {
  id: number; empresa: string; empresaNome: string; numero: string; assunto: string; prazo: string;
  situacao: SituacaoProcesso; responsavel: string; obs: string;
}

export interface Intimacao extends Auditoria {
  id: number; empresa: string; empresaNome: string; orgao: string; numero: string; assunto: string; ciencia: string;
  prazo: string; situacao: SituacaoIntimacao; responsavel: string; obs: string;
}

export type Escopo = 'todos' | 'meus';

export interface Registros {
  escopo: Escopo;
  obrigacoes: Obrigacao[];
  certificados: Certificado[];
  atividades: Atividade[];
  processos: Processo[];
  intimacoes: Intimacao[];
}

export type Esfera = 'Federal' | 'Estadual' | 'Municipal';
export type TipoCertificado = 'A1' | 'A3' | 'Outro';
export type Periodicidade = 'Semanal' | 'Mensal' | 'Bimestral' | 'Trimestral' | 'Semestral' | 'Anual';
export type SituacaoProcesso = 'Em andamento' | 'Aguardando retorno' | 'Concluído' | 'Arquivado';
export type SituacaoIntimacao = 'Em análise' | 'Em atendimento' | 'Respondida' | 'Arquivada';

export const ESFERAS: Esfera[] = ['Federal', 'Estadual', 'Municipal'];
export const TIPOS_CERTIFICADO: TipoCertificado[] = ['A1', 'A3', 'Outro'];
export const PERIODICIDADES: Periodicidade[] = ['Semanal', 'Mensal', 'Bimestral', 'Trimestral', 'Semestral', 'Anual'];
export const SITUACOES_PROCESSO: SituacaoProcesso[] = ['Em andamento', 'Aguardando retorno', 'Concluído', 'Arquivado'];
export const SITUACOES_INTIMACAO: SituacaoIntimacao[] = ['Em análise', 'Em atendimento', 'Respondida', 'Arquivada'];

/** Entradas dos cadastros. */
export interface ObrigacaoIn { nome: string; esfera: Esfera }
export interface CertificadoIn { empresa: string; nome: string; tipo: TipoCertificado; validade: string; responsavel: string; obs: string }
export interface AtividadeIn {
  empresa: string; descricao: string; obrigacaoId: number; responsavel: string; periodicidade: Periodicidade;
  primeiroVencimento: string; obs: string;
}
export interface ProcessoIn { empresa: string; numero: string; assunto: string; prazo: string; situacao: SituacaoProcesso; responsavel: string; obs: string }
export interface IntimacaoIn {
  empresa: string; orgao: string; numero: string; assunto: string; ciencia: string; prazo: string; situacao: SituacaoIntimacao;
  responsavel: string; obs: string;
}

// ---------------------------------------------------------------- comentários (balancete, atividades, ocorrências) ----
/** Um comentário. `respostaA` é o id de outro comentário do mesmo registro quando é uma resposta — a lista
 * vem sempre em ordem cronológica (nunca aninhada); mostrar "em resposta a fulano" quando houver.
 * `podeEditar`/`podeExcluir` já vêm calculados pelo backend (autor; excluir também pelo gestor). */
export interface Comentario {
  id: number; autor: string; texto: string; respostaA: number | null; criadoEm: string; editadoEm: string | null;
  podeEditar: boolean; podeExcluir: boolean;
}
export interface ComentarioIn { texto: string; respostaA?: number | null }

// ---------------------------------------------------------------- fechamento do balancete ----
/** Situação de uma conta analítica no mês ('' = pendente). Marcar «pendente_terceiros» exige pelo menos um
 * comentário já existente (o motivo da pendência) — comentários valem para qualquer situação. */
export type SituacaoConta = '' | 'ok' | 'andamento' | 'na' | 'pendente_terceiros';
/** De onde veio o prazo / o responsável: a própria conta, uma conta de cima, a regra geral ou nenhuma. */
export type Origem = '' | 'conta' | 'grupo' | 'geral';

/** Nó da árvore: as sintéticas (níveis 1 a 4) vêm só com código, descrição e nível. */
export interface ContaBalancete {
  conta: string; descricao: string; nivel: number; reduzido: string;
  diaUtil: number | null; prazo: string; origemPrazo: Origem;
  responsavel: string; origemResponsavel: Origem;
  situacao: SituacaoConta; totalComentarios: number; marcadoPor: string; marcadoEm: string | null;
  /** Quando saiu de `pendente_terceiros` para outra situação; null enquanto pendente ou se nunca esteve. */
  pendenciaResolvidaEm: string | null;
}

export interface Balancete {
  empresa: string; competencia: string; escopo: Escopo;
  diaUtilGeral: number | null; prazoGeral: string; calendario: string;
  contas: ContaBalancete[];
  /** false = competência apagada: `contas` vem vazio mesmo a árvore do Focco existindo. */
  gerada: boolean;
}

export interface MarcaBalanceteIn { empresa: string; competencia: string; conta: string; situacao: SituacaoConta }

export interface PrazoBalancete {
  id: number; conta: string; contaNome: string; competencia: string; diaUtil: number | null; calendario: string;
  alteradoEm: string | null; alteradoPor: string;
}
export interface ResponsavelBalancete {
  id: number; empresa: string; conta: string; contaNome: string; competencia: string; responsavel: string;
  alteradoEm: string | null; alteradoPor: string;
}
export interface RegrasBalancete {
  prazos: PrazoBalancete[]; responsaveis: ResponsavelBalancete[]; calendarios: { id: string; nome: string }[];
}
export interface RegrasExclusaoResultado { prazosRemovidos: number; responsaveisRemovidos: number }
/** Conta vazia = prazo geral; `diaUtil` null numa conta = seguir a regra de cima. */
export interface PrazoBalanceteIn { conta: string; competencia: string; diaUtil: number | null; calendario: string }
/** Empresa vazia = todas; responsável vazio = seguir a regra de cima. */
export interface ResponsavelBalanceteIn { empresa: string; conta: string; competencia: string; responsavel: string }

export interface ResumoResponsavel {
  responsavel: string; total: number; concluidas: number; andamento: number; pendentes: number; pendentesTerceiros: number;
  atrasadas: number; proximoPrazo: string;
}
export interface ResumoBalancete {
  competencia: string; escopo: Escopo; prazoGeral: string; aviso: string;
  empresas: { empresa: string; empresaNome: string; porResponsavel: ResumoResponsavel[] }[];
  gerada: boolean;
}

// ---------------------------------------------------------------- calendário de dias não úteis ----
export interface DiaNaoUtil { data: string; descricao: string; tipo: string }
export interface Calendario {
  id: string; nome: string; inicio: string; fim: string; descricao: string; dias: DiaNaoUtil[];
  /** Prazos do balancete que usam este calendário (não pode ser excluído enquanto houver). */
  emUso: number; alteradoEm: string | null; alteradoPor: string;
}
export interface CalendarioIn { nome: string; inicio: string; fim: string; descricao: string; copiarDe?: string }
export interface DiaNaoUtilIn { data: string; descricao: string; tipo: string }
