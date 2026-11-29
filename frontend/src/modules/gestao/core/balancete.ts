/**
 * Fechamento do balancete (puro, sem React): árvore do plano a partir da lista da API, resumo de cada grupo,
 * situação das contas e dos grupos, filtros e as linhas visíveis.
 *   - A situação é marcada nas analíticas (nível 5). Um grupo (níveis 1 a 4) fica «OK» sozinho quando todas
 *     as contas de baixo estão concluídas (OK ou não se aplica); antes disso, «Em andamento» ou «Pendente».
 *   - Em atraso = pendente ou em andamento com o prazo (Nº dia útil do mês seguinte) já passado.
 *   - A tela mostra só os grupos, até o nível 4; dois cliques num grupo abrem uma janela com as contas do
 *     nível 5 dele. Busca e filtros deixam na árvore só os grupos que têm contas que batem.
 */
import { diasAte, type Tom } from './situacao';
import type { ContaBalancete, SituacaoConta } from './tipos';

export interface Resumo {
  total: number; ok: number; na: number; andamento: number; pendentes: number; atrasadas: number;
  /** Menor prazo entre as contas em aberto ('' = nenhuma em aberto). */
  proximoPrazo: string;
  responsaveis: string[];
  /** Dias úteis de prazo das contas de baixo (sem repetição). */
  dias: number[];
}

export interface NoArvore { c: ContaBalancete; filhos: NoArvore[]; resumo: Resumo }

export const SITUACOES_CONTA: [Exclude<SituacaoConta, ''>, string][] = [['ok', 'OK'], ['andamento', 'Em andamento'], ['na', 'Não se aplica']];
export const ROTULO_SITUACAO: Record<SituacaoConta, string> = { '': 'Pendente', ok: 'OK', andamento: 'Em andamento', na: 'Não se aplica' };

export const concluida = (c: ContaBalancete) => c.situacao === 'ok' || c.situacao === 'na';
export const atrasada = (c: ContaBalancete, hoje?: string) => !concluida(c) && !!c.prazo && (diasAte(c.prazo, hoje) ?? 0) < 0;

export function situacaoConta(c: ContaBalancete): { rotulo: string; tom: Tom } {
  const tom: Tom = c.situacao === 'ok' ? 'ok' : c.situacao === 'andamento' ? 'warn' : atrasada(c) ? 'err' : 'neutro';
  return { rotulo: ROTULO_SITUACAO[c.situacao], tom };
}

export function situacaoGrupo(r: Resumo): { rotulo: string; tom: Tom } {
  if (!r.total) return { rotulo: '—', tom: 'neutro' };
  if (r.ok + r.na === r.total) return r.ok ? { rotulo: 'OK', tom: 'ok' } : { rotulo: 'Não se aplica', tom: 'neutro' };
  if (r.ok || r.na || r.andamento) return { rotulo: 'Em andamento', tom: 'warn' };
  return { rotulo: 'Pendente', tom: r.atrasadas ? 'err' : 'neutro' };
}

const vazio = (): Resumo => ({ total: 0, ok: 0, na: 0, andamento: 0, pendentes: 0, atrasadas: 0, proximoPrazo: '', responsaveis: [], dias: [] });

function resumir(no: NoArvore, hoje?: string): Resumo {
  const r = vazio();
  if (no.c.nivel === 5) {
    const c = no.c;
    r.total = 1;
    if (c.situacao === 'ok') r.ok = 1;
    else if (c.situacao === 'na') r.na = 1;
    else {
      if (c.situacao === 'andamento') r.andamento = 1; else r.pendentes = 1;
      if (atrasada(c, hoje)) r.atrasadas = 1;
      r.proximoPrazo = c.prazo;
    }
    r.responsaveis = [c.responsavel];
    r.dias = c.diaUtil ? [c.diaUtil] : [];
  } else {
    const resp = new Set<string>();
    const dias = new Set<number>();
    for (const f of no.filhos) {
      const x = resumir(f, hoje);
      r.total += x.total; r.ok += x.ok; r.na += x.na; r.andamento += x.andamento; r.pendentes += x.pendentes;
      r.atrasadas += x.atrasadas;
      if (x.proximoPrazo && (!r.proximoPrazo || x.proximoPrazo < r.proximoPrazo)) r.proximoPrazo = x.proximoPrazo;
      x.responsaveis.forEach((u) => resp.add(u));
      x.dias.forEach((d) => dias.add(d));
    }
    r.responsaveis = [...resp];
    r.dias = [...dias];
  }
  no.resumo = r;
  return r;
}

/** A API manda as contas em ordem de código (o pai antes dos filhos); o pai é o ancestral mais próximo. */
export function montarArvore(contas: ContaBalancete[], hoje?: string): NoArvore[] {
  const raiz: NoArvore[] = [];
  const pilha: NoArvore[] = [];
  for (const c of contas) {
    const no: NoArvore = { c, filhos: [], resumo: vazio() };
    while (pilha.length && !c.conta.startsWith(pilha[pilha.length - 1].c.conta)) pilha.pop();
    (pilha.length ? pilha[pilha.length - 1].filhos : raiz).push(no);
    if (c.nivel < 5) pilha.push(no);
  }
  raiz.forEach((n) => resumir(n, hoje));
  return raiz;
}

export function somar(nos: NoArvore[]): Resumo {
  const r = vazio();
  for (const n of nos) {
    r.total += n.resumo.total; r.ok += n.resumo.ok; r.na += n.resumo.na; r.andamento += n.resumo.andamento;
    r.pendentes += n.resumo.pendentes; r.atrasadas += n.resumo.atrasadas;
  }
  return r;
}

export type FiltroSituacao = '' | 'aberto' | 'pendente' | 'andamento' | 'atraso' | 'ok' | 'na';
export const FILTROS_SITUACAO: [FiltroSituacao, string][] = [
  ['', 'Todas'], ['aberto', 'Em aberto'], ['pendente', 'Pendentes'], ['andamento', 'Em andamento'], ['atraso', 'Em atraso'],
  ['ok', 'OK'], ['na', 'Não se aplica'],
];

export interface FiltroBalancete { busca: string; situacao: FiltroSituacao; responsavel: string }
export const FILTRO_VAZIO: FiltroBalancete = { busca: '', situacao: '', responsavel: '' };

const semAcento = (t: string) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

function passaSituacao(c: ContaBalancete, f: FiltroSituacao): boolean {
  switch (f) {
    case '': return true;
    case 'aberto': return !concluida(c);
    case 'pendente': return c.situacao === '';
    case 'atraso': return atrasada(c);
    default: return c.situacao === f;
  }
}

/** Mantém as analíticas que passam e os grupos acima delas; a busca num grupo vale para tudo embaixo. O resumo
 * dos grupos continua o do grupo inteiro. */
export function filtrarArvore(nos: NoArvore[], f: FiltroBalancete): NoArvore[] {
  const termo = semAcento(f.busca.trim());
  const bate = (c: ContaBalancete) => semAcento(`${c.conta} ${c.reduzido} ${c.descricao}`).includes(termo);
  const visitar = (no: NoArvore, herdou: boolean): NoArvore | null => {
    const texto = herdou || !termo || bate(no.c);
    if (no.c.nivel === 5) {
      return texto && passaSituacao(no.c, f.situacao) && (!f.responsavel || no.c.responsavel === f.responsavel) ? no : null;
    }
    const filhos = no.filhos.map((x) => visitar(x, texto && !!termo)).filter((x): x is NoArvore => x !== null);
    return filhos.length ? { ...no, filhos } : null;
  };
  return nos.map((n) => visitar(n, false)).filter((x): x is NoArvore => x !== null);
}

export const filtroAtivo = (f: FiltroBalancete) => !!(f.busca.trim() || f.situacao || f.responsavel);

export const ehConta = (no: NoArvore) => no.c.nivel === 5 && !no.filhos.length;

/** As contas do nível 5 logo abaixo do grupo (o que a janela dos dois cliques mostra). */
export const folhasDiretas = (no: NoArvore) => no.filhos.filter(ehConta);

export interface Linha { no: NoArvore; profundidade: number }

/** Só os grupos (níveis 1 a 4), todos abertos: as contas do nível 5 ficam para a janela do grupo. */
export function linhasGrupos(nos: NoArvore[]): Linha[] {
  const saida: Linha[] = [];
  const andar = (lista: NoArvore[], p: number) => {
    for (const no of lista) {
      if (ehConta(no)) continue;
      saida.push({ no, profundidade: p });
      andar(no.filhos, p + 1);
    }
  };
  andar(nos, 0);
  return saida;
}

export function acharNo(nos: NoArvore[], conta: string): NoArvore | null {
  for (const no of nos) {
    if (no.c.conta === conta) return no;
    if (conta.startsWith(no.c.conta)) {
      const achado = acharNo(no.filhos, conta);
      if (achado) return achado;
    }
  }
  return null;
}

/** A conta bate com a busca (código, reduzido ou descrição, sem acento)? */
export function bateBusca(c: ContaBalancete, busca: string): boolean {
  const termo = semAcento(busca.trim());
  return !!termo && semAcento(`${c.conta} ${c.reduzido} ${c.descricao}`).includes(termo);
}

// ---------------------------------------------------------------- competência ----
export function competenciaAnterior(hoje = new Date()): string {
  const d = new Date(hoje.getFullYear(), hoje.getMonth() - 1, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

export const competenciaBr = (c: string) => (c ? `${c.slice(5, 7)}/${c.slice(0, 4)}` : '—');

export const ORIGEM: Record<string, string> = { conta: 'da conta', grupo: 'do grupo', geral: 'geral' };
