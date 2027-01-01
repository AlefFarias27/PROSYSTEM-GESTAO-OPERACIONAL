/**
 * Filtros das listas da Gestão Operacional: busca, empresa, situação, prazo e responsável (este, só o gestor).
 * Empresa/situação/responsável são de múltipla escolha (lista vazia = sem restrição, mostra tudo); prazo continua
 * de escolha única porque as opções são faixas que se sobrepõem (7 dias já inclui os vencidos), não categorias.
 */
import { PRAZOS, prazoPassa, type FiltroPrazo } from './situacao';

export interface FiltrosEstado {
  busca: string;
  empresas: string[];
  situacoes: string[];
  prazo: FiltroPrazo;
  responsaveis: string[];
}

export const FILTROS_VAZIOS: FiltrosEstado = { busca: '', empresas: [], situacoes: [], prazo: '', responsaveis: [] };

export const filtroAtivo = (f: FiltrosEstado): boolean => (
  !!f.busca.trim() || !!f.empresas.length || !!f.situacoes.length || !!f.prazo || !!f.responsaveis.length
);

/** Lê `?empresa=&situacao=&prazo=&responsavel=` (vindos de um link da Visão geral) para abrir a tela já
 * filtrada; empresa e situação aceitam vários valores separados por vírgula. */
export function filtrosDaUrl(params: URLSearchParams): FiltrosEstado {
  const empresa = params.get('empresa');
  const situacao = params.get('situacao');
  const prazo = params.get('prazo') as FiltroPrazo | null;
  const responsavel = params.get('responsavel');
  return {
    ...FILTROS_VAZIOS,
    empresas: empresa ? empresa.split(',') : [],
    situacoes: situacao ? situacao.split(',') : [],
    prazo: prazo && PRAZOS.some(([v]) => v === prazo) ? prazo : '',
    responsaveis: responsavel ? [responsavel] : [],
  };
}

export interface Acesso<T> {
  texto: (r: T) => string;
  empresa: (r: T) => string;
  situacao: (r: T) => string;
  prazo: (r: T) => string;
  responsavel: (r: T) => string;
}

const semAcento = (t: string) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

export function filtrar<T>(itens: T[], f: FiltrosEstado, a: Acesso<T>): T[] {
  const termo = semAcento(f.busca.trim());
  return itens.filter((r) => (!f.empresas.length || f.empresas.includes(a.empresa(r)))
    && (!f.situacoes.length || f.situacoes.includes(a.situacao(r)))
    && (!f.responsaveis.length || f.responsaveis.includes(a.responsavel(r)))
    && prazoPassa(a.prazo(r), f.prazo)
    && (!termo || semAcento(a.texto(r)).includes(termo)));
}
