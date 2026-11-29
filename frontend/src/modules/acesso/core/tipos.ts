/** Tipos da Central de Acesso — espelham `backend/app/schemas_acesso.py`. */
import type { Nivel } from '../../../context/AcessoContext';

export type { Nivel };
export type Permissoes = Record<string, Nivel>;
export type Situacao = 'ativo' | 'inativo' | 'pendente';
export type Modo = 'perfil' | 'tela';

export interface Tela { id: string; nome: string; grupo: string }

export interface Perfil {
  id: number;
  nome: string;
  descricao: string;
  permissoes: Permissoes;
  sistema: boolean;
  usuarios: number;
  alteradoEm: string | null;
  alteradoPor: string;
}

export interface PerfilIn { nome: string; descricao: string; permissoes: Permissoes }

export interface Usuario {
  username: string;
  nome: string;
  email: string;
  situacao: Situacao;
  modo: Modo;
  perfilId: number | null;
  perfil: string | null;
  permissoes: Permissoes;
  ultimoAcesso: string | null;
  alteradoEm: string | null;
  alteradoPor: string;
}

export interface UsuarioIn {
  nome: string;
  email: string;
  situacao: 'ativo' | 'inativo';
  modo: Modo;
  perfilId: number | null;
  permissoes: Permissoes;
}

export const ROTULO_SITUACAO: Record<Situacao, string> = { ativo: 'Ativo', inativo: 'Inativo', pendente: 'Pedido pendente' };

/** Telas agrupadas na ordem do catálogo. */
export function porGrupo(telas: readonly Tela[]): [string, Tela[]][] {
  const m = new Map<string, Tela[]>();
  telas.forEach((t) => { m.set(t.grupo, [...(m.get(t.grupo) ?? []), t]); });
  return [...m.entries()];
}

/** «12 telas · 5 editam» para os resumos das listas. */
export function resumo(p: Permissoes): string {
  const n = Object.keys(p).length;
  const e = Object.values(p).filter((x) => x === 'editar').length;
  return n ? `${n} tela(s) · ${e} com edição` : 'Nenhuma tela';
}

export function dataHora(iso: string | null): string {
  return iso ? new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—';
}
