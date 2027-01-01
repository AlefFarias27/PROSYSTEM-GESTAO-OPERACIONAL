/** Parametrização Tributária por Empresa e Exercício (MIT) — espelham `backend/app/schemas_gestao_tributario.py`.
 * `tributacaoLucro`/`regimePisCofins` usam o domínio oficial que o próprio MIT declara em
 * `DadosIniciais.TributacaoLucro`/`DadosIniciais.RegimePisCofins`. */

export type TributacaoLucro = '1' | '2' | '3' | '4' | '5' | '6' | '7';
export const TRIBUTACOES_LUCRO: TributacaoLucro[] = ['1', '2', '3', '4', '5', '6', '7'];
export const ROTULO_TRIBUTACAO_LUCRO: Record<TributacaoLucro, string> = {
  '1': 'Lucro Real Anual', '2': 'Lucro Real Trimestral', '3': 'Lucro Presumido', '4': 'Lucro Arbitrado',
  '5': 'Imune do IRPJ', '6': 'Isenta do IRPJ', '7': 'Optante pelo Simples Nacional',
};

export type RegimePisCofins = '1' | '2' | '3' | '4';
export const REGIMES_PIS_COFINS: RegimePisCofins[] = ['1', '2', '3', '4'];
export const ROTULO_REGIME_PIS_COFINS: Record<RegimePisCofins, string> = {
  '1': 'Não cumulativo', '2': 'Cumulativo', '3': 'Não cumulativo e cumulativo (misto)', '4': 'Não se aplica',
};

export type EnquadramentoLucroReal = 'obrigatorio' | 'opcao' | '';
export const ENQUADRAMENTOS_LUCRO_REAL: EnquadramentoLucroReal[] = ['', 'obrigatorio', 'opcao'];
export const ROTULO_ENQUADRAMENTO_LUCRO_REAL: Record<EnquadramentoLucroReal, string> = {
  '': '(não se aplica)', obrigatorio: 'Obrigatório', opcao: 'Por opção',
};

export type MomentoApuracao = '' | 'estimativa_mensal' | 'ajuste_anual';
export const MOMENTOS_APURACAO: MomentoApuracao[] = ['', 'estimativa_mensal', 'ajuste_anual'];
export const ROTULO_MOMENTO_APURACAO: Record<MomentoApuracao, string> = {
  '': '(não se aplica)', estimativa_mensal: 'Estimativa mensal', ajuste_anual: 'Ajuste anual (dezembro)',
};

export type TributoReceita = 'IRPJ' | 'CSLL' | 'PIS' | 'COFINS';
export const TRIBUTOS_RECEITA: TributoReceita[] = ['IRPJ', 'CSLL', 'PIS', 'COFINS'];

export interface ParametrizacaoTributaria {
  id: number; empresa: string; empresaNome: string; cnpj: string; anoCalendario: number;
  tributacaoLucro: TributacaoLucro; enquadramentoLucroReal: EnquadramentoLucroReal; regimePisCofins: RegimePisCofins;
  vigenciaInicio: string; vigenciaFim: string; observacoes: string;
}
export interface ParametrizacaoTributariaIn {
  anoCalendario: number; tributacaoLucro: TributacaoLucro; enquadramentoLucroReal: EnquadramentoLucroReal;
  regimePisCofins: RegimePisCofins; vigenciaInicio: string; vigenciaFim: string; observacoes: string;
}

export interface CodigoReceita {
  id: number; tributo: TributoReceita; tributacaoLucro: TributacaoLucro | ''; enquadramentoLucroReal: EnquadramentoLucroReal;
  momentoApuracao: MomentoApuracao; regimePisCofins: RegimePisCofins | ''; codigo: string;
  vigenciaInicio: string; vigenciaFim: string; ativo: boolean;
}
export interface CodigoReceitaIn {
  tributo: TributoReceita; tributacaoLucro: TributacaoLucro | ''; enquadramentoLucroReal: EnquadramentoLucroReal;
  momentoApuracao: MomentoApuracao; regimePisCofins: RegimePisCofins | ''; codigo: string;
  vigenciaInicio: string; vigenciaFim: string; ativo: boolean;
}

export interface EmpresaCodigoReceitaExcecao {
  id: number; empresa: string; empresaNome: string; tributo: TributoReceita; codigo: string;
  vigenciaInicio: string; vigenciaFim: string; motivo: string;
}
export interface EmpresaCodigoReceitaExcecaoIn {
  tributo: TributoReceita; codigo: string; vigenciaInicio: string; vigenciaFim: string; motivo: string;
}
