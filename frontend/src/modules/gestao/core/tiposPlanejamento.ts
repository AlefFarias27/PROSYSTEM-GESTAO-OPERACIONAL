/** Tipos do Catálogo de Atividades e Perfis de Empresa — espelham `backend/app/schemas_gestao_planejamento.py`. */
import type { Escopo, RegimeTributario } from './tipos';

export type TipoAtividade = 'legal' | 'interna';
export type PeriodicidadeCanonica =
  | 'diaria' | 'semanal' | 'quinzenal' | 'mensal' | 'bimestral' | 'trimestral' | 'semestral' | 'anual' | 'personalizada' | 'eventual';
export type AjusteDiaNaoUtil = 'antecipar' | 'postergar' | 'manter';
export type VinculoModuloLegado = '' | 'balancete' | 'certificado' | 'atividade_fiscal' | 'processo_tramita' | 'intimacao';

export const TIPOS_ATIVIDADE: TipoAtividade[] = ['legal', 'interna'];
export const PERIODICIDADES_CANONICAS: PeriodicidadeCanonica[] = [
  'diaria', 'semanal', 'quinzenal', 'mensal', 'bimestral', 'trimestral', 'semestral', 'anual', 'personalizada', 'eventual',
];
export const ROTULO_PERIODICIDADE: Record<PeriodicidadeCanonica, string> = {
  diaria: 'Diária', semanal: 'Semanal', quinzenal: 'Quinzenal', mensal: 'Mensal', bimestral: 'Bimestral',
  trimestral: 'Trimestral', semestral: 'Semestral', anual: 'Anual', personalizada: 'Personalizada', eventual: 'Eventual',
};
export const ROTULO_VINCULO_LEGADO: Record<VinculoModuloLegado, string> = {
  '': '(nenhum — atividade só deste módulo)', balancete: 'Fechamento do balancete', certificado: 'Certificado digital',
  atividade_fiscal: 'Atividade fiscal recorrente', processo_tramita: 'Processo Tramita', intimacao: 'Intimação fiscal',
};

export type RegraVencimento =
  | { tipo: 'dia_fixo_mes'; dia: number; diaInexistente: 'ultimo_dia_mes' | 'bloquear'; ajuste: AjusteDiaNaoUtil }
  | { tipo: 'dia_util_mes'; n: number; aPartirDo: 'inicio' | 'fim' }
  | { tipo: 'dia_semana_ocorrencia'; diaSemana: number; ocorrencia: number; ajuste: AjusteDiaNaoUtil }
  | { tipo: 'offset_dias'; quantidade: number; unidade: 'corridos' | 'uteis'; direcao: 'antes' | 'depois';
      referencia: 'inicio_competencia' | 'fim_competencia'; ajuste: AjusteDiaNaoUtil }
  | { tipo: 'derivado_do_legal'; quantidade: number; unidade: 'corridos' | 'uteis'; ajuste: AjusteDiaNaoUtil }
  | { tipo: 'nenhum' };

export const DIAS_SEMANA = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo'];

export function regraPadrao(tipo: RegraVencimento['tipo']): RegraVencimento {
  switch (tipo) {
    case 'dia_fixo_mes': return { tipo, dia: 20, diaInexistente: 'ultimo_dia_mes', ajuste: 'manter' };
    case 'dia_util_mes': return { tipo, n: 5, aPartirDo: 'inicio' };
    case 'dia_semana_ocorrencia': return { tipo, diaSemana: 0, ocorrencia: 1, ajuste: 'manter' };
    case 'offset_dias': return { tipo, quantidade: 0, unidade: 'uteis', direcao: 'depois', referencia: 'fim_competencia', ajuste: 'manter' };
    case 'derivado_do_legal': return { tipo, quantidade: 0, unidade: 'uteis', ajuste: 'manter' };
    default: return { tipo: 'nenhum' };
  }
}

/** Descrição curta da regra para exibir em lista/tabela, sem abrir o editor. */
export function descreverRegra(r: RegraVencimento | null): string {
  if (!r) return 'herda';
  switch (r.tipo) {
    case 'nenhum': return 'sem prazo legal';
    case 'dia_fixo_mes': return `dia ${r.dia} do mês`;
    case 'dia_util_mes': return `${r.n}º dia útil (a partir do ${r.aPartirDo === 'inicio' ? 'início' : 'fim'})`;
    case 'dia_semana_ocorrencia': return `${DIAS_SEMANA[r.diaSemana]}, ${r.ocorrencia > 0 ? `${r.ocorrencia}ª ocorrência` : 'última ocorrência'}`;
    case 'offset_dias': return `${r.quantidade} dia(s) ${r.unidade} ${r.direcao} do ${r.referencia === 'inicio_competencia' ? 'início' : 'fim'} da competência`;
    case 'derivado_do_legal': return r.quantidade === 0 ? 'igual ao prazo legal' : `${r.quantidade} dia(s) ${r.unidade} antes do prazo legal`;
    default: return '';
  }
}

export interface ChecklistItem { id: number; ordem: number; texto: string; obrigatorio: boolean }
export interface ChecklistItemIn { ordem: number; texto: string; obrigatorio: boolean }
export interface DependenciaIn { dependeDeModeloId: number; obrigatoria: boolean }

export interface AtivModelo {
  id: number; codigo: string; nome: string; descricao: string; departamento: string; tipo: TipoAtividade;
  periodicidade: PeriodicidadeCanonica; regraInterna: RegraVencimento | null; regraLegal: RegraVencimento | null;
  /** Deslocamento de mês (0 = mesmo mês da competência, 1 = mês seguinte, 2 = segundo mês seguinte…). */
  deslocamentoMesLegal: number; deslocamentoMesInterno: number;
  calendarioInternoId: string | null; calendarioLegalId: string | null; responsavelPadrao: string; revisorPadrao: string;
  revisaoObrigatoria: boolean; evidenciaObrigatoria: boolean; referenciaNormativa: string; vinculoModuloLegado: VinculoModuloLegado;
  vigenciaInicio: string; vigenciaFim: string; ativo: boolean; checklist: ChecklistItem[]; dependencias: number[];
  alteradoEm: string | null; alteradoPor: string;
}

export interface AtivModeloIn {
  nome: string; descricao: string; departamento: string; tipo: TipoAtividade;
  periodicidade: PeriodicidadeCanonica; regraInterna: RegraVencimento; regraLegal: RegraVencimento | null;
  deslocamentoMesLegal: number; deslocamentoMesInterno: number;
  calendarioInternoId: string | null; calendarioLegalId: string | null; responsavelPadrao: string; revisorPadrao: string;
  revisaoObrigatoria: boolean; evidenciaObrigatoria: boolean; referenciaNormativa: string; vinculoModuloLegado: VinculoModuloLegado;
  vigenciaInicio: string; vigenciaFim: string; ativo: boolean; checklist: ChecklistItemIn[]; dependencias: DependenciaIn[];
}

export interface Perfil {
  id: number; codigo: string; nome: string; descricao: string; ativo: boolean;
  /** Perfil "dono" de um regime (no máximo um por regime): empresas com esse regime são vinculadas a ele sozinhas. */
  regimeTributario: RegimeTributario | null;
  alteradoEm: string | null; alteradoPor: string;
}
export interface PerfilIn { nome: string; descricao: string; ativo: boolean; regimeTributario: RegimeTributario | null }

export interface SobrescritaAtividade {
  aplicavel: boolean | null; periodicidade: PeriodicidadeCanonica | null; regraInterna: RegraVencimento | null;
  regraLegal: RegraVencimento | null; deslocamentoMesLegal: number | null; deslocamentoMesInterno: number | null;
  calendarioInternoId: string | null; calendarioLegalId: string | null;
  responsavelPadrao: string | null; revisorPadrao: string | null; revisaoObrigatoria: boolean | null; evidenciaObrigatoria: boolean | null;
}
export const SOBRESCRITA_VAZIA: SobrescritaAtividade = {
  aplicavel: null, periodicidade: null, regraInterna: null, regraLegal: null, deslocamentoMesLegal: null, deslocamentoMesInterno: null,
  calendarioInternoId: null, calendarioLegalId: null,
  responsavelPadrao: null, revisorPadrao: null, revisaoObrigatoria: null, evidenciaObrigatoria: null,
};

export interface PerfilAtividade { id: number; perfilId: number; modeloId: number; modeloNome: string; sobrescrita: SobrescritaAtividade }
export type PerfilAtividadeIn = SobrescritaAtividade & { modeloId: number };

/** "pendente" = sugerido pela sincronização automática de regime, aguardando decisão do gestor (não entra na
 * resolução de hierarquia nem na prévia); "vinculada" = confirmado; "nao_aplica" = rejeitado (permanente). */
export type StatusVinculoPerfil = 'pendente' | 'vinculada' | 'nao_aplica';
export interface EmpresaPerfil {
  id: number; empresa: string; empresaNome: string; perfilId: number; perfilNome: string;
  vigenciaInicio: string; vigenciaFim: string; status: StatusVinculoPerfil;
}
export interface EmpresaPerfilIn { perfilId: number; vigenciaInicio: string; vigenciaFim: string }
export interface DecisaoPerfilIn { status: 'vinculada' | 'nao_aplica' }

export interface EmpresaExcecao {
  id: number; empresa: string; empresaNome: string; modeloId: number; modeloNome: string; sobrescrita: SobrescritaAtividade;
  vigenciaInicio: string; vigenciaFim: string; motivo: string;
}
export type EmpresaExcecaoIn = SobrescritaAtividade & { modeloId: number; vigenciaInicio: string; vigenciaFim: string; motivo: string };

export interface ConflitoRegra { campo: string; perfilAId: number; perfilANome: string; perfilBId: number; perfilBNome: string }
export interface PreVisualizacaoOcorrencia {
  competencia: string; prazoLegalNominal: string | null; prazoLegalEfetivo: string | null; prazoInternoNominal: string;
  prazoInternoEfetivo: string; origemRegraInterna: 'modelo' | 'perfil' | 'empresa' | ''; origemRegraLegal: 'modelo' | 'perfil' | 'empresa' | '';
  conflitos: ConflitoRegra[];
}

// ---------------------------------------------------------------- Fase 2: planejamento mensal ----
export type SituacaoPlanejamento = 'em_elaboracao' | 'aguardando_aprovacao' | 'aprovado' | 'liberado' | 'em_ajuste' | 'encerrado';

export const ROTULO_SITUACAO_PLANEJAMENTO: Record<SituacaoPlanejamento, string> = {
  em_elaboracao: 'Em elaboração', aguardando_aprovacao: 'Aguardando aprovação', aprovado: 'Aprovado',
  liberado: 'Liberado', em_ajuste: 'Em ajuste', encerrado: 'Encerrado',
};

export interface PlanejamentoMensal {
  id: number; competencia: string; situacao: SituacaoPlanejamento; versaoAtual: number;
  geradoEm: string | null; geradoPor: string; submetidoEm: string | null; submetidoPor: string;
  aprovadoEm: string | null; aprovadoPor: string; liberadoEm: string | null; liberadoPor: string;
  observacao: string; totalItens: number; totalConflitos: number; empresas: string[];
}

export interface PlanejamentoItem {
  id: number; modeloId: number; modeloNome: string; empresa: string; empresaNome: string;
  competenciaReferencia: string; prazoLegalNominal: string; prazoLegalEfetivo: string;
  prazoInternoNominal: string; prazoInternoEfetivo: string; responsavel: string; revisor: string;
  conflito: boolean; conflitoDetalhe: string; ajusteManual: boolean;
}

export interface AjusteItemIn { prazoInternoEfetivo?: string; prazoLegalEfetivo?: string; responsavel?: string; revisor?: string }

// ---------------------------------------------------------------- Fase 4: execução de ocorrências ----
export type SituacaoOcorrencia =
  | 'pendente' | 'em_andamento' | 'aguardando_cliente' | 'aguardando_setor' | 'em_revisao' | 'devolvida'
  | 'concluida' | 'nao_aplicavel' | 'cancelada';
export type RevisaoStatus = '' | 'pendente' | 'aceita' | 'recusada';

export const ROTULO_SITUACAO_OCORRENCIA: Record<SituacaoOcorrencia, string> = {
  pendente: 'Pendente', em_andamento: 'Em andamento', aguardando_cliente: 'Aguardando cliente',
  aguardando_setor: 'Aguardando setor', em_revisao: 'Em revisão', devolvida: 'Devolvida', concluida: 'Concluída',
  nao_aplicavel: 'Não se aplica', cancelada: 'Cancelada',
};
export const SITUACOES_OCORRENCIA: SituacaoOcorrencia[] = [
  'pendente', 'em_andamento', 'aguardando_cliente', 'aguardando_setor', 'em_revisao', 'devolvida',
  'concluida', 'nao_aplicavel', 'cancelada',
];

export interface ChecklistOcorrenciaItem {
  id: number; ordem: number; texto: string; obrigatorio: boolean; concluido: boolean; concluidoPor: string; concluidoEm: string | null;
  iniciadoPor: string; iniciadoEm: string | null;
}
export interface Anexo {
  id: number; tipoDocumentoCodigo: string; nomeOriginal: string; mimeTipo: string; tamanhoBytes: number;
  versao: number; enviadoPor: string; enviadoEm: string;
}
export interface Evidencia {
  id: number; descricao: string; referencia: string; enviadoPor: string; enviadoEm: string; anexos: Anexo[];
}
export interface EvidenciaIn { descricao: string; referencia: string }

export interface Ocorrencia {
  id: number; modeloId: number; modeloNome: string; empresa: string; empresaNome: string; competenciaReferencia: string;
  prazoLegalEfetivo: string; prazoInternoEfetivo: string; responsavel: string; revisor: string;
  situacao: SituacaoOcorrencia; revisaoStatus: RevisaoStatus; revisaoObrigatoria: boolean; evidenciaObrigatoria: boolean;
  atrasada: boolean; concluidaEm: string | null; concluidaPor: string; observacao: string;
  checklist: ChecklistOcorrenciaItem[]; evidencias: Evidencia[]; dependencias: number[];
  alteradoEm: string | null; alteradoPor: string;
  /** "" = sem vínculo; senão, o módulo legado que sincroniza esta ocorrência (Fase 3) — conclusão feita lá. */
  vinculoModuloLegado: string;
}

export interface TransicaoStatusIn { situacao: SituacaoOcorrencia; observacao?: string }
export interface RevisaoIn { aceita: boolean; observacao?: string }
export interface DependenciaOcorrenciaIn { predecessoraOcorrenciaId: number; obrigatoria: boolean }

// ---------------------------------------------------------------- Fase 3: integração com o legado ----
export type ModuloLegado = 'balancete' | 'certificado' | 'atividade_fiscal' | 'processo_tramita' | 'intimacao';

export const ROTULO_MODULO_LEGADO: Record<ModuloLegado, string> = {
  balancete: 'Fechamento do balancete', certificado: 'Certificado digital', atividade_fiscal: 'Atividade fiscal recorrente',
  processo_tramita: 'Processo Tramita', intimacao: 'Intimação fiscal',
};

export interface MapeamentoLegado {
  id: number; empresa: string; empresaNome: string; modeloId: number; modeloNome: string;
  moduloLegado: ModuloLegado; registroLegadoId: string; registroLegadoRotulo: string;
}
export interface MapeamentoLegadoIn { modeloId: number; moduloLegado: ModuloLegado; registroLegadoId: string }

export interface VinculoLegado {
  id: number; ocorrenciaId: number; modeloNome: string; empresa: string; empresaNome: string; competenciaReferencia: string;
  moduloLegado: ModuloLegado; registroLegadoId: string; situacaoOcorrencia: SituacaoOcorrencia;
  situacaoLegadoSnapshot: string; sincronizadoEm: string | null;
}

export interface ReconciliarOut { atualizados: number; total: number }

// ---------------------------------------------------------------- Fase 5: indicadores ----
export interface IndicadorResponsavel {
  responsavel: string; total: number; concluidas: number; concluidasNoPrazo: number; concluidasEmAtraso: number; abertasVencidas: number;
}
export interface Reincidencia { empresa: string; empresaNome: string; modeloId: number; modeloNome: string; ocorrenciasEmAtraso: number }

export interface Indicadores {
  mesExecucao: string; competencia: string; empresa: string; escopo: Escopo;
  totalOcorrencias: number; concluidas: number; concluidasNoPrazo: number; concluidasEmAtraso: number;
  abertasVencidas: number; abertasNoPrazo: number;
  /** null = não aplicável (sem base de cálculo) — nunca 0%, que é um resultado real. */
  taxaPontualidade: number | null; taxaExecucao: number | null; taxaAtrasoAberto: number | null;
  porResponsavel: IndicadorResponsavel[]; reincidencia: Reincidencia[];
}
