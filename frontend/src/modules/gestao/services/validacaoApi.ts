/** CRUD do motor de comprovação fiscal (Fase 6): tipos de documento/regras por atividade-modelo e os
 * cadastros de apoio do MIT (`/api/gestao/...`). */
import api from '../../../services/api';
import { mensagemErro } from './gestaoApi';
import type {
  MitCodigo, MitCodigoIn, MitContaTributo, MitContaTributoIn, MitPrazo, MitPrazoIn, RegraValidacao, RegraValidacaoIn,
  TipoDocumento, TipoDocumentoIn,
} from '../core/tiposValidacao';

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

const B = '/api/gestao';

export const validacaoApi = {
  tiposDocumento: (modeloId: number) => desembrulhar<TipoDocumento[]>(api.get(`${B}/atividades-modelo/${modeloId}/tipos-documento`)),
  gravarTipoDocumento: (modeloId: number, id: number | null, b: TipoDocumentoIn) =>
    desembrulhar<TipoDocumento>(api.put(`${B}/atividades-modelo/${modeloId}/tipos-documento/${id ?? 0}`, b)),
  excluirTipoDocumento: (modeloId: number, id: number) =>
    desembrulhar<null>(api.delete(`${B}/atividades-modelo/${modeloId}/tipos-documento/${id}`)),

  regras: (modeloId: number) => desembrulhar<RegraValidacao[]>(api.get(`${B}/atividades-modelo/${modeloId}/regras-validacao`)),
  gravarRegra: (modeloId: number, id: number | null, b: RegraValidacaoIn) =>
    desembrulhar<RegraValidacao>(api.put(`${B}/atividades-modelo/${modeloId}/regras-validacao/${id ?? 0}`, b)),
  excluirRegra: (modeloId: number, id: number) =>
    desembrulhar<null>(api.delete(`${B}/atividades-modelo/${modeloId}/regras-validacao/${id}`)),

  mitCodigos: () => desembrulhar<MitCodigo[]>(api.get(`${B}/mit/codigos`)),
  gravarMitCodigo: (id: number | null, b: MitCodigoIn) => desembrulhar<MitCodigo>(api.put(`${B}/mit/codigos/${id ?? 0}`, b)),
  excluirMitCodigo: (id: number) => desembrulhar<null>(api.delete(`${B}/mit/codigos/${id}`)),

  mitContaTributo: () => desembrulhar<MitContaTributo[]>(api.get(`${B}/mit/conta-tributo`)),
  gravarMitContaTributo: (id: number | null, b: MitContaTributoIn) =>
    desembrulhar<MitContaTributo>(api.put(`${B}/mit/conta-tributo/${id ?? 0}`, b)),
  excluirMitContaTributo: (id: number) => desembrulhar<null>(api.delete(`${B}/mit/conta-tributo/${id}`)),

  mitPrazos: () => desembrulhar<MitPrazo[]>(api.get(`${B}/mit/prazos`)),
  gravarMitPrazo: (id: number | null, b: MitPrazoIn) => desembrulhar<MitPrazo>(api.put(`${B}/mit/prazos/${id ?? 0}`, b)),
  excluirMitPrazo: (id: number) => desembrulhar<null>(api.delete(`${B}/mit/prazos/${id}`)),
};
