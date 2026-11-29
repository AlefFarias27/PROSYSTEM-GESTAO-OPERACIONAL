/** Filtros das listas da Gestão Operacional: busca, empresa, situação, prazo e responsável (este, só o gestor). */
import { prazoPassa, type FiltroPrazo } from './situacao';

export interface FiltrosEstado {
  busca: string;
  empresa: string;
  situacao: string;
  prazo: FiltroPrazo;
  responsavel: string;
}

export const FILTROS_VAZIOS: FiltrosEstado = { busca: '', empresa: '', situacao: '', prazo: '', responsavel: '' };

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
  return itens.filter((r) => (!f.empresa || a.empresa(r) === f.empresa)
    && (!f.situacao || a.situacao(r) === f.situacao)
    && (!f.responsavel || a.responsavel(r) === f.responsavel)
    && prazoPassa(a.prazo(r), f.prazo)
    && (!termo || semAcento(a.texto(r)).includes(termo)));
}
