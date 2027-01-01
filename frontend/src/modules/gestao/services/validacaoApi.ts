/** CRUD do motor de comprovação fiscal (Fase 6): tipos de documento/regras por atividade-modelo e os
 * cadastros de apoio do MIT (`/api/gestao/...`). */
import api from '../../../services/api';
import { mensagemErro } from './gestaoApi';
import type {
  AnexoExemplo, ExemploDeAnexo, ExemploPdf, Juncao, MitCodigo, MitCodigoIn,
  MitPrazo, MitPrazoIn, NoXml, PalavraExemplo, RegraValidacao, RegraValidacaoIn, SugestaoCampo, TipoDado,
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

  mitPrazos: () => desembrulhar<MitPrazo[]>(api.get(`${B}/mit/prazos`)),
  gravarMitPrazo: (id: number | null, b: MitPrazoIn) => desembrulhar<MitPrazo>(api.put(`${B}/mit/prazos/${id ?? 0}`, b)),
  excluirMitPrazo: (id: number) => desembrulhar<null>(api.delete(`${B}/mit/prazos/${id}`)),

  // Mapeador visual: subir um documento de exemplo e clicar no campo, em vez de digitar rótulo/xpath à mão.
  mapearExemploPdf: (arquivo: File) => {
    const form = new FormData();
    form.append('arquivo', arquivo);
    return desembrulhar<ExemploPdf>(api.post(`${B}/validacao/exemplos/pdf`, form));
  },
  mapearExemploXml: (arquivo: File) => {
    const form = new FormData();
    form.append('arquivo', arquivo);
    return desembrulhar<NoXml>(api.post(`${B}/validacao/exemplos/xml`, form));
  },
  sugerirCampo: (palavras: PalavraExemplo[], indices: number[], tipoDado: TipoDado, juncaoForcada?: Juncao) =>
    desembrulhar<SugestaoCampo>(api.post(`${B}/validacao/exemplos/sugerir-campo`, { palavras, indices, tipoDado, juncaoForcada })),

  // Atalho: reaproveitar um anexo real já enviado como exemplo, em vez de subir o arquivo de novo.
  anexosExemplo: (tipoDocumentoCodigo: string) =>
    desembrulhar<AnexoExemplo[]>(api.get(`${B}/validacao/exemplos/anexos`, { params: { tipoDocumentoCodigo } })),
  mapearAnexoExemplo: (anexoId: number) => desembrulhar<ExemploDeAnexo>(api.get(`${B}/validacao/exemplos/anexos/${anexoId}`)),
  urlAnexoExemplo: (anexoId: number) => `${B}/validacao/exemplos/anexos/${anexoId}/arquivo`,
};
