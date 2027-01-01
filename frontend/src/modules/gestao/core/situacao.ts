/**
 * Situação e prazo de cada registro da Gestão Operacional, calculados no navegador sobre o que a API
 * devolveu (a API já filtra o que a pessoa pode ver: indicadores e listas respeitam a visão).
 *   certificado: Vencido / A vencer (até 30 dias) / Vigente
 *   atividade:   Em atraso / Vence hoje / A vencer (até 7 dias) / Programada
 *   processo e intimação: a situação gravada; aberto com prazo passado ganha «prazo vencido».
 */
import { ROTULO_SITUACAO_OCORRENCIA, type Ocorrencia } from './tiposPlanejamento';
import type { Atividade, Certificado, Intimacao, Processo } from './tipos';

export type Tom = 'ok' | 'warn' | 'err' | 'neutro';
export interface Situacao { rotulo: string; tom: Tom; aberto: boolean; atrasado: boolean }

export function hojeIso(hoje = new Date()): string {
  return `${hoje.getFullYear()}-${String(hoje.getMonth() + 1).padStart(2, '0')}-${String(hoje.getDate()).padStart(2, '0')}`;
}

/** Dias de hoje até a data (negativo = passou); null sem data. */
export function diasAte(data: string, hoje = hojeIso()): number | null {
  if (!data) return null;
  const [a, m, d] = data.split('-').map(Number);
  const [ha, hm, hd] = hoje.split('-').map(Number);
  return Math.round((Date.UTC(a, m - 1, d) - Date.UTC(ha, hm - 1, hd)) / 86400000);
}

export function situacaoCertificado(c: Certificado): Situacao {
  const n = diasAte(c.validade) ?? 0;
  if (n < 0) return { rotulo: 'Vencido', tom: 'err', aberto: true, atrasado: true };
  if (n <= 30) return { rotulo: 'A vencer', tom: 'warn', aberto: true, atrasado: false };
  return { rotulo: 'Vigente', tom: 'ok', aberto: false, atrasado: false };
}

export function situacaoAtividade(a: Atividade): Situacao {
  const n = diasAte(a.proximoVencimento) ?? 0;
  if (n < 0) return { rotulo: 'Em atraso', tom: 'err', aberto: true, atrasado: true };
  if (n === 0) return { rotulo: 'Vence hoje', tom: 'warn', aberto: true, atrasado: false };
  if (n <= 7) return { rotulo: 'A vencer', tom: 'warn', aberto: true, atrasado: false };
  return { rotulo: 'Programada', tom: 'neutro', aberto: true, atrasado: false };
}

const FECHADOS = new Set(['Concluído', 'Arquivado', 'Respondida', 'Arquivada']);

function situacaoComPrazo(situacao: string, prazo: string): Situacao {
  const aberto = !FECHADOS.has(situacao);
  const atrasado = aberto && !!prazo && (diasAte(prazo) ?? 0) < 0;
  const tom: Tom = !aberto ? 'ok' : atrasado ? 'err' : situacao === 'Em análise' || situacao === 'Aguardando retorno' ? 'warn' : 'neutro';
  return { rotulo: situacao, tom, aberto, atrasado };
}
export const situacaoProcesso = (p: Processo) => situacaoComPrazo(p.situacao, p.prazo);
export const situacaoIntimacao = (i: Intimacao) => situacaoComPrazo(i.situacao, i.prazo);

const FECHADAS_OCORRENCIA = new Set(['concluida', 'nao_aplicavel', 'cancelada']);

/** `atrasada` já vem calculada pela API sobre o prazo interno efetivo (nunca status gravado). */
export function situacaoOcorrencia(o: Ocorrencia): Situacao {
  const aberto = !FECHADAS_OCORRENCIA.has(o.situacao);
  const atrasado = aberto && o.atrasada;
  const tom: Tom = !aberto ? 'ok' : atrasado ? 'err'
    : o.situacao === 'em_andamento' || o.situacao === 'aguardando_setor' || o.situacao === 'pendente_liberacao' ? 'warn' : 'neutro';
  return { rotulo: o.situacao === 'pendente' && atrasado ? 'Em atraso' : ROTULO_SITUACAO_OCORRENCIA[o.situacao], tom, aberto, atrasado };
}

/** Filtro de prazo das listas. */
export type FiltroPrazo = '' | 'vencidos' | '7' | '30';
export const PRAZOS: [FiltroPrazo, string][] = [['', 'Todos os prazos'], ['vencidos', 'Vencidos'], ['7', 'Próximos 7 dias'], ['30', 'Próximos 30 dias']];

/** O prazo passa no filtro? «Próximos N dias» inclui os vencidos (é o que precisa de atenção até lá). */
export function prazoPassa(data: string, filtro: FiltroPrazo): boolean {
  if (!filtro) return true;
  const n = diasAte(data);
  if (n === null) return false;
  return filtro === 'vencidos' ? n < 0 : n <= Number(filtro);
}

export const dataBr = (iso: string | null | undefined) => (iso ? iso.slice(0, 10).split('-').reverse().join('/') : '—');

/** «3 dias», «hoje», «há 2 dias» — apoio ao lado do prazo. */
export function quando(data: string): string {
  const n = diasAte(data);
  if (n === null) return '';
  if (n === 0) return 'hoje';
  if (n === 1) return 'amanhã';
  if (n === -1) return 'ontem';
  return n > 0 ? `em ${n} dias` : `há ${-n} dias`;
}
