/** Motor de comprovação fiscal (Fase 6) — espelham `backend/app/schemas_gestao_validacao.py`. O MIT é a
 * primeira configuração (tipos de documento + regras semeados pela migration `0015_mit_seed.py`); uma
 * atividade nova (ex.: SPED) reaproveita o mesmo motor cadastrando seu próprio conjunto. */

export type FormatoDocumento = 'xml' | 'pdf';
export type TipoDado = 'texto' | 'data_mmaaaa' | 'data_aaaammdd' | 'decimal' | 'lista_decimal' | 'lista_registros' | 'flag_presente';
export type Captura = '' | 'depois' | 'antes' | 'abaixo';
export type Severidade = 'erro' | 'alerta';
export type Operacao =
  | 'arquivo_presente' | 'campo_presente' | 'campos_iguais' | 'soma_igual' | 'campo_em_tabela' | 'campo_igual_cadastro'
  | 'dentro_do_prazo' | 'comparacao_historica' | 'cruzamento_fechamento' | 'hash_duplicado' | 'manual_necessario'
  | 'sem_movimento_informativo' | 'sem_repeticao' | 'subcampo_igual_a_campo' | 'zerado_em_mes_exige_justificativa'
  | 'versao_menor_bloqueia' | 'exigir_motivo_retificacao';
export type StatusItem = 'ok' | 'alerta' | 'erro' | 'nao_verificado';
export type ResultadoGeral = 'aprovado' | 'aprovado_ressalva' | 'reprovado';

export const ROTULO_RESULTADO_GERAL: Record<ResultadoGeral, string> = {
  aprovado: 'Aprovado', aprovado_ressalva: 'Aprovado com ressalva', reprovado: 'Reprovado',
};
export const ROTULO_STATUS_ITEM: Record<StatusItem, string> = {
  ok: 'OK', alerta: 'Alerta', erro: 'Erro', nao_verificado: 'Não verificado',
};
export const TOM_STATUS_ITEM: Record<StatusItem, string> = { ok: 'ok', alerta: 'warn', erro: 'err', nao_verificado: '' };
export const TOM_RESULTADO_GERAL: Record<ResultadoGeral, string> = { aprovado: 'ok', aprovado_ressalva: 'warn', reprovado: 'err' };
/** Ordem de exibição do relatório: erros primeiro, "ok" por último (pedido explícito do MIT). */
export const ORDEM_STATUS: Record<StatusItem, number> = { erro: 0, alerta: 1, nao_verificado: 2, ok: 3 };

export interface TipoDocumentoCampo {
  id: number; campo: string; rotulo: string; tipoDado: TipoDado; xpath: string; repeticaoXpath: string;
  rotuloAncora: string; captura: Captura; pagina: number | null; ordem: number;
}
export interface TipoDocumentoCampoIn {
  campo: string; rotulo: string; tipoDado: TipoDado; xpath: string; repeticaoXpath: string; rotuloAncora: string;
  captura: Captura; pagina: number | null; ordem: number;
}
export interface TipoDocumento {
  id: number; modeloId: number; codigo: string; nome: string; formato: FormatoDocumento; obrigatorio: boolean;
  ativo: boolean; campos: TipoDocumentoCampo[]; alteradoEm: string | null; alteradoPor: string;
}
export interface TipoDocumentoIn {
  codigo: string; nome: string; formato: FormatoDocumento; obrigatorio: boolean; ativo: boolean; campos: TipoDocumentoCampoIn[];
}

export interface RegraValidacao {
  id: number; modeloId: number; codigo: string; categoria: string; descricao: string; severidade: Severidade;
  operacao: Operacao; parametros: Record<string, unknown>; ordem: number; ativo: boolean;
  alteradoEm: string | null; alteradoPor: string;
}
export interface RegraValidacaoIn {
  codigo: string; categoria: string; descricao: string; severidade: Severidade; operacao: Operacao;
  parametros: Record<string, unknown>; ordem: number; ativo: boolean;
}

export interface ValidacaoItem {
  codigo: string; categoria: string; severidade: Severidade; status: StatusItem; descricao: string;
  valorEsperado: string; valorEncontrado: string; origem: string; orientacao: string;
}
export interface ValidacaoExecucao {
  id: number; evidenciaId: number; versao: number; resultadoGeral: ResultadoGeral; executadoPor: string;
  executadoEm: string; liberadoPor: string; liberadoMotivo: string; liberadoEm: string | null; itens: ValidacaoItem[];
}
export interface LiberarExcecaoIn { motivo: string }

// ---------------------------------------------------------------- cadastros de apoio do MIT ----
export type CampoMitCodigo = 'formaTributacao' | 'crvm' | 'regimePisCofins' | 'qualificacaoPj' | 'codTrib';
export const CAMPOS_MIT_CODIGO: CampoMitCodigo[] = ['formaTributacao', 'crvm', 'regimePisCofins', 'qualificacaoPj', 'codTrib'];

export interface MitCodigo {
  id: number; campo: CampoMitCodigo; codigo: string; significado: string; regimeRelacionado: string; ativo: boolean;
  alteradoEm: string | null; alteradoPor: string;
}
export interface MitCodigoIn { campo: CampoMitCodigo; codigo: string; significado: string; regimeRelacionado: string; ativo: boolean }

export type TributoMit = 'pis' | 'cofins' | 'irpj' | 'csll' | 'ipi' | 'iof' | 'irrf' | 'cpss' | 'ret_unificado' | 'contrib_diversas';
export const TRIBUTOS_MIT: TributoMit[] = ['pis', 'cofins', 'irpj', 'csll', 'ipi', 'iof', 'irrf', 'cpss', 'ret_unificado', 'contrib_diversas'];
export const ROTULO_TRIBUTO_MIT: Record<TributoMit, string> = {
  pis: 'PIS', cofins: 'COFINS', irpj: 'IRPJ', csll: 'CSLL', ipi: 'IPI', iof: 'IOF', irrf: 'IRRF', cpss: 'CPSS',
  ret_unificado: 'Retenção unificada', contrib_diversas: 'Contribuições diversas',
};

export interface MitContaTributo {
  id: number; empresa: string; tributo: TributoMit; conta: string; alteradoEm: string | null; alteradoPor: string;
}
export interface MitContaTributoIn { empresa: string; tributo: TributoMit; conta: string }

export interface MitPrazo {
  id: number; competencia: string; diaLimiteInterno: number | null; diaLimiteLegal: number | null;
  alteradoEm: string | null; alteradoPor: string;
}
export interface MitPrazoIn { competencia: string; diaLimiteInterno: number | null; diaLimiteLegal: number | null }
