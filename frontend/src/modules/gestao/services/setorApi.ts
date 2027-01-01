/** Chamadas à API de Setores (organograma) e responsável pela empresa (`/api/gestao/setores`,
 * `/api/gestao/empresas/{empresa}/responsaveis`). */
import api from '../../../services/api';
import { mensagemErro } from '../services/gestaoApi';
import type { EmpresaResponsavel, EmpresaResponsavelIn, Setor, SetorIn, SetorMembro, SetorMembroIn } from '../core/tiposSetor';

interface Envelope<T> { success: boolean; data: T; error?: string | null }

async function desembrulhar<T>(p: Promise<{ data: Envelope<T> }>): Promise<T> {
  let r: { data: Envelope<T> };
  try {
    r = await p;
  } catch (e) {
    throw new Error(mensagemErro(e), { cause: e });
  }
  if (!r.data || typeof r.data !== 'object' || !('success' in r.data)) throw new Error('Resposta inesperada da API.');
  if (!r.data.success) throw new Error(r.data.error || 'Falha na API.');
  return r.data.data;
}

const B = '/api/gestao';
const S = `${B}/setores`;

export const setorApi = {
  setores: () => desembrulhar<Setor[]>(api.get(S)),
  gravarSetor: (id: number | null, b: SetorIn) => desembrulhar<Setor>(id ? api.put(`${S}/${id}`, b) : api.post(S, b)),
  excluirSetor: (id: number) => desembrulhar<null>(api.delete(`${S}/${id}`)),
  gravarMembro: (b: SetorMembroIn) => desembrulhar<SetorMembro>(api.put(`${S}/membros`, b)),
  excluirMembro: (id: number) => desembrulhar<null>(api.delete(`${S}/membros/${id}`)),

  empresaResponsaveis: (empresa: string) => desembrulhar<EmpresaResponsavel[]>(api.get(`${B}/empresas/${empresa}/responsaveis`)),
  gravarEmpresaResponsavel: (empresa: string, b: EmpresaResponsavelIn) =>
    desembrulhar<EmpresaResponsavel[]>(api.put(`${B}/empresas/${empresa}/responsaveis`, b)),
  excluirEmpresaResponsavel: (empresa: string, id: number) =>
    desembrulhar<EmpresaResponsavel[]>(api.delete(`${B}/empresas/${empresa}/responsaveis/${id}`)),
};
