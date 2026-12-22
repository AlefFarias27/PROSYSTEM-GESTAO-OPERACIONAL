/** Chamadas ao cadastro genérico de valores de lista (`/api/gestao/listas/{categoria}`) — combobox com busca
 * e criação inline. */
import api from '../../../services/api';
import { mensagemErro } from './gestaoApi';
import type { CategoriaLista, ValorLista, ValorListaIn } from '../core/tipos';

export { mensagemErro };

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

const B = '/api/gestao/listas';

export const listasApi = {
  listar: (categoria: CategoriaLista) => desembrulhar<ValorLista[]>(api.get(`${B}/${categoria}`)),
  gravar: (categoria: CategoriaLista, id: number | null, b: ValorListaIn) =>
    desembrulhar<ValorLista>(id ? api.put(`${B}/${categoria}/${id}`, b) : api.post(`${B}/${categoria}`, b)),
  excluir: (categoria: CategoriaLista, id: number) => desembrulhar<null>(api.delete(`${B}/${categoria}/${id}`)),
};
