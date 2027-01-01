/** Motor de comprovação fiscal (Fase 6) — espelham `backend/app/schemas_gestao_validacao.py`. O MIT é a
 * primeira configuração (tipos de documento + regras semeados pela migration `0015_mit_seed.py`); uma
 * atividade nova (ex.: SPED) reaproveita o mesmo motor cadastrando seu próprio conjunto. */

export type FormatoDocumento = 'xml' | 'pdf' | 'json';
export type TipoDado =
  | 'texto' | 'cnpj' | 'data_mmaaaa' | 'data_aaaammdd' | 'data_mes_extenso' | 'decimal' | 'lista_decimal'
  | 'lista_registros' | 'flag_presente';
export type Captura = '' | 'depois' | 'antes' | 'abaixo' | 'area';
export type Juncao = 'com_espaco' | 'sem_espaco';
export type Severidade = 'erro' | 'alerta';
export type Operacao =
  | 'arquivo_presente' | 'campo_presente' | 'campos_iguais' | 'soma_igual' | 'campo_em_tabela' | 'campo_igual_cadastro'
  | 'dentro_do_prazo' | 'comparacao_historica' | 'hash_duplicado' | 'manual_necessario'
  | 'sem_movimento_informativo' | 'sem_repeticao' | 'subcampo_igual_a_campo' | 'zerado_em_mes_exige_justificativa'
  | 'versao_menor_bloqueia' | 'exigir_motivo_retificacao'
  | 'periodo_bate_competencia' | 'cnpj_bate_cadastro' | 'inscricao_bate_cadastro' | 'referencia_bate_competencia'
  | 'dentro_do_prazo_ocorrencia' | 'cnpj_completo_bate_estabelecimento' | 'apuracao_icms_bate_focco' | 'apuracao_ipi_bate_focco'
  | 'sem_movimento_coerente' | 'codigo_receita_bate_parametrizacao' | 'faturamento_bate_enquadramento'
  | 'debito_bate_apuracao_pis_cofins' | 'resultado_periodo_coerente' | 'campo_contem_texto' | 'receita_bate_focco';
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

/** Área do valor de um campo "area" (quadro de várias linhas): deslocamento a partir da posição do
 * rótulo achado — x0/x1 relativos ao x0 do rótulo, top/bottom relativos ao bottom do rótulo. */
export interface AreaRelativa { x0: number; x1: number; top: number; bottom: number; juncao: Juncao }

export interface TipoDocumentoCampo {
  id: number; campo: string; rotulo: string; tipoDado: TipoDado; xpath: string; repeticaoXpath: string;
  rotuloAncora: string; captura: Captura; area: AreaRelativa | null; pagina: number | null; ordem: number;
}
export interface TipoDocumentoCampoIn {
  campo: string; rotulo: string; tipoDado: TipoDado; xpath: string; repeticaoXpath: string; rotuloAncora: string;
  captura: Captura; area: AreaRelativa | null; pagina: number | null; ordem: number;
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
export type CampoMitCodigo = 'formaTributacao' | 'tributacaoLucro' | 'crvm' | 'regimePisCofins' | 'qualificacaoPj' | 'codTrib';
export const CAMPOS_MIT_CODIGO: CampoMitCodigo[] =
  ['formaTributacao', 'tributacaoLucro', 'crvm', 'regimePisCofins', 'qualificacaoPj', 'codTrib'];

export interface MitCodigo {
  id: number; campo: CampoMitCodigo; codigo: string; significado: string; regimeRelacionado: string; ativo: boolean;
  alteradoEm: string | null; alteradoPor: string;
}
export interface MitCodigoIn { campo: CampoMitCodigo; codigo: string; significado: string; regimeRelacionado: string; ativo: boolean }

export interface MitPrazo {
  id: number; competencia: string; diaLimiteInterno: number | null; diaLimiteLegal: number | null;
  alteradoEm: string | null; alteradoPor: string;
}
export interface MitPrazoIn { competencia: string; diaLimiteInterno: number | null; diaLimiteLegal: number | null }

// ---------------------------------------------------------------- mapeador visual (documento de exemplo) ----
export interface PalavraExemplo { texto: string; x0: number; x1: number; top: number; bottom: number }
export interface PaginaExemplo { largura: number; altura: number; palavras: PalavraExemplo[] }
export interface ExemploPdf { paginas: PaginaExemplo[] }
export interface SugestaoCampo { rotuloAncora: string; captura: Captura; valorPreview: string; area: AreaRelativa | null }
export interface NoXml { tag: string; xpath: string; repeticaoXpath: string; texto: string | null; filhos: NoXml[] }
export interface AnexoExemplo {
  id: number; nomeOriginal: string; empresaNome: string; competenciaReferencia: string; enviadoEm: string;
}
export interface ExemploDeAnexo { formato: FormatoDocumento; pdf: ExemploPdf | null; xml: NoXml | null }
