/** Chamadas à API da Central de Acesso (`/api/acesso/...`), ver `docs/acesso-api.md`. */
import api, { mensagemErro } from '../../../services/api';
import type { Perfil, PerfilIn, Tela, Usuario, UsuarioIn } from '../core/tipos';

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

const B = '/api/acesso';
const login = (u: string) => encodeURIComponent(u.trim().toLowerCase());

export const acessoApi = {
  telas: () => desembrulhar<Tela[]>(api.get(`${B}/telas`)),
  usuarios: () => desembrulhar<Usuario[]>(api.get(`${B}/usuarios`)),
  gravarUsuario: (username: string, u: UsuarioIn) => desembrulhar<Usuario[]>(api.put(`${B}/usuarios/${login(username)}`, u)),
  excluirUsuario: (username: string) => desembrulhar<Usuario[]>(api.delete(`${B}/usuarios/${login(username)}`)),
  perfis: () => desembrulhar<Perfil[]>(api.get(`${B}/perfis`)),
  gravarPerfil: (p: PerfilIn, id?: number) =>
    desembrulhar<Perfil[]>(id ? api.put(`${B}/perfis/${id}`, p) : api.post(`${B}/perfis`, p)),
  excluirPerfil: (id: number) => desembrulhar<Perfil[]>(api.delete(`${B}/perfis/${id}`)),
};
