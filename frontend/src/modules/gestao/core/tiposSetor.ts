/** Tipos de Setores (organograma) e responsável pela empresa — espelham `backend/app/schemas_gestao_setor.py`. */

export interface SetorMembro {
  id: number;
  setorId: number;
  usuario: string;
  cargo: string;
  superior: string;
  vigenciaInicio: string;
  vigenciaFim: string;
}

export type SetorMembroIn = { setorId: number; usuario: string; cargo: string; superior: string; vigenciaInicio: string; vigenciaFim: string };

export interface Setor {
  id: number;
  nome: string;
  ativo: boolean;
  membros: SetorMembro[];
}

export type SetorIn = { nome: string; ativo: boolean };

export interface EmpresaResponsavel {
  id: number;
  empresa: string;
  responsavel: string;
  vigenciaInicio: string;
  vigenciaFim: string;
}

export type EmpresaResponsavelIn = { responsavel: string; vigenciaInicio: string; vigenciaFim: string };

/** Setor com os usernames vigentes hoje — o que `Contexto.setores` traz para o filtro "Setor" da Visão Geral. */
export interface SetorParaFiltro {
  id: number;
  nome: string;
  membros: string[];
}
