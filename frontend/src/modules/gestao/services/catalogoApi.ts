/** Chamadas à API do Catálogo de Atividades, Perfis de Empresa e Exceções (`/api/gestao/...`). */
import api from '../../../services/api';
import type { Comentario, Escopo } from '../core/tipos';
import { mensagemErro } from './gestaoApi';
import type {
  AjusteItemIn, AtivModelo, AtivModeloIn, DecisaoPerfilIn, DependenciaOcorrenciaIn, EmpresaEstabelecimento,
  EmpresaEstabelecimentoIn, EmpresaExcecao, EmpresaExcecaoIn,
  EmpresaInscricao, EmpresaInscricaoIn,
  EmpresaParcelamento, EmpresaParcelamentoIn,
  EmpresaPerfil, EmpresaPerfilIn, EmpresaPrefeiturasResultado, EvidenciaIn, GerarComplementarIn, Indicadores,
  MapeamentoLegado, MapeamentoLegadoIn,
  Ocorrencia, Perfil,
  PerfilAtividade, PerfilAtividadeIn, PerfilIn, PlanejamentoExclusaoResultado, PlanejamentoItem, PlanejamentoMensal,
  Prefeitura, PrefeituraIn,
  PreVisualizacaoOcorrencia,
  ReconciliarOut, RevisaoIn, TransicaoStatusIn, VinculoLegado,
} from '../core/tiposPlanejamento';
import type {
  CodigoReceita, CodigoReceitaIn, EmpresaCodigoReceitaExcecao, EmpresaCodigoReceitaExcecaoIn,
  ParametrizacaoTributaria, ParametrizacaoTributariaIn,
} from '../core/tiposTributario';
import type { LiberarExcecaoIn, ValidacaoExecucao } from '../core/tiposValidacao';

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

export const catalogoApi = {
  modelos: () => desembrulhar<AtivModelo[]>(api.get(`${B}/atividades-modelo`)),
  gravarModelo: (id: number | null, b: AtivModeloIn) =>
    desembrulhar<AtivModelo>(id ? api.put(`${B}/atividades-modelo/${id}`, b) : api.post(`${B}/atividades-modelo`, b)),
  excluirModelo: (id: number) => desembrulhar<null>(api.delete(`${B}/atividades-modelo/${id}`)),
  preVisualizar: (modeloId: number, empresa: string, competencia: string) =>
    desembrulhar<PreVisualizacaoOcorrencia>(api.get(`${B}/atividades-modelo/${modeloId}/pre-visualizar`, { params: { empresa, competencia } })),

  perfis: () => desembrulhar<Perfil[]>(api.get(`${B}/perfis`)),
  gravarPerfil: (id: number | null, b: PerfilIn) =>
    desembrulhar<Perfil>(id ? api.put(`${B}/perfis/${id}`, b) : api.post(`${B}/perfis`, b)),
  excluirPerfil: (id: number) => desembrulhar<null>(api.delete(`${B}/perfis/${id}`)),

  perfilAtividades: (perfilId: number) => desembrulhar<PerfilAtividade[]>(api.get(`${B}/perfis/${perfilId}/atividades`)),
  gravarPerfilAtividade: (perfilId: number, b: PerfilAtividadeIn) =>
    desembrulhar<PerfilAtividade[]>(api.put(`${B}/perfis/${perfilId}/atividades`, b)),
  excluirPerfilAtividade: (perfilId: number, id: number) =>
    desembrulhar<PerfilAtividade[]>(api.delete(`${B}/perfis/${perfilId}/atividades/${id}`)),

  empresaPerfis: (empresa: string) => desembrulhar<EmpresaPerfil[]>(api.get(`${B}/empresas/${empresa}/perfis`)),
  gravarEmpresaPerfil: (empresa: string, b: EmpresaPerfilIn) =>
    desembrulhar<EmpresaPerfil[]>(api.put(`${B}/empresas/${empresa}/perfis`, b)),
  excluirEmpresaPerfil: (empresa: string, id: number) =>
    desembrulhar<EmpresaPerfil[]>(api.delete(`${B}/empresas/${empresa}/perfis/${id}`)),
  perfisPendentes: () => desembrulhar<EmpresaPerfil[]>(api.get(`${B}/perfis/pendencias`)),
  decidirPendencia: (empresa: string, id: number, b: DecisaoPerfilIn) =>
    desembrulhar<EmpresaPerfil[]>(api.put(`${B}/empresas/${empresa}/perfis/${id}/decisao`, b)),

  empresaExcecoes: (empresa: string) => desembrulhar<EmpresaExcecao[]>(api.get(`${B}/empresas/${empresa}/excecoes`)),
  gravarEmpresaExcecao: (empresa: string, b: EmpresaExcecaoIn) =>
    desembrulhar<EmpresaExcecao[]>(api.put(`${B}/empresas/${empresa}/excecoes`, b)),
  excluirEmpresaExcecao: (empresa: string, id: number) =>
    desembrulhar<EmpresaExcecao[]>(api.delete(`${B}/empresas/${empresa}/excecoes/${id}`)),

  empresaInscricoes: (empresa: string) => desembrulhar<EmpresaInscricao[]>(api.get(`${B}/empresas/${empresa}/inscricoes`)),
  gravarEmpresaInscricao: (empresa: string, b: EmpresaInscricaoIn) =>
    desembrulhar<EmpresaInscricao[]>(api.put(`${B}/empresas/${empresa}/inscricoes`, b)),
  excluirEmpresaInscricao: (empresa: string, id: number) =>
    desembrulhar<EmpresaInscricao[]>(api.delete(`${B}/empresas/${empresa}/inscricoes/${id}`)),
  empresaEstabelecimentos: (empresa: string) => desembrulhar<EmpresaEstabelecimento[]>(api.get(`${B}/empresas/${empresa}/estabelecimentos`)),
  gravarEmpresaEstabelecimento: (empresa: string, b: EmpresaEstabelecimentoIn) =>
    desembrulhar<EmpresaEstabelecimento[]>(api.put(`${B}/empresas/${empresa}/estabelecimentos`, b)),
  excluirEmpresaEstabelecimento: (empresa: string, id: number) =>
    desembrulhar<EmpresaEstabelecimento[]>(api.delete(`${B}/empresas/${empresa}/estabelecimentos/${id}`)),
  empresaParcelamentos: (empresa: string) => desembrulhar<EmpresaParcelamento[]>(api.get(`${B}/empresas/${empresa}/parcelamentos`)),
  gravarEmpresaParcelamento: (empresa: string, b: EmpresaParcelamentoIn) =>
    desembrulhar<EmpresaParcelamento[]>(api.put(`${B}/empresas/${empresa}/parcelamentos`, b)),
  excluirEmpresaParcelamento: (empresa: string, id: number) =>
    desembrulhar<EmpresaParcelamento[]>(api.delete(`${B}/empresas/${empresa}/parcelamentos/${id}`)),

  parametrizacoesTributarias: (empresa: string) =>
    desembrulhar<ParametrizacaoTributaria[]>(api.get(`${B}/empresas/${empresa}/parametrizacao-tributaria`)),
  gravarParametrizacaoTributaria: (empresa: string, b: ParametrizacaoTributariaIn) =>
    desembrulhar<ParametrizacaoTributaria[]>(api.put(`${B}/empresas/${empresa}/parametrizacao-tributaria`, b)),
  excluirParametrizacaoTributaria: (empresa: string, id: number) =>
    desembrulhar<ParametrizacaoTributaria[]>(api.delete(`${B}/empresas/${empresa}/parametrizacao-tributaria/${id}`)),

  codigosReceita: () => desembrulhar<CodigoReceita[]>(api.get(`${B}/codigos-receita`)),
  gravarCodigoReceita: (id: number | null, b: CodigoReceitaIn) =>
    desembrulhar<CodigoReceita[]>(api.put(`${B}/codigos-receita/${id ?? 0}`, b)),
  excluirCodigoReceita: (id: number) => desembrulhar<CodigoReceita[]>(api.delete(`${B}/codigos-receita/${id}`)),

  prefeituras: () => desembrulhar<Prefeitura[]>(api.get(`${B}/prefeituras`)),
  gravarPrefeitura: (id: number | null, b: PrefeituraIn) =>
    desembrulhar<Prefeitura[]>(api.put(`${B}/prefeituras/${id ?? 0}`, b)),
  excluirPrefeitura: (id: number) => desembrulhar<Prefeitura[]>(api.delete(`${B}/prefeituras/${id}`)),

  empresaPrefeituras: (empresa: string) => desembrulhar<number[]>(api.get(`${B}/empresas/${empresa}/prefeituras`)),
  gravarEmpresaPrefeituras: (empresa: string, prefeituraIds: number[], competencia: string) =>
    desembrulhar<EmpresaPrefeiturasResultado>(api.put(`${B}/empresas/${empresa}/prefeituras`, { prefeituraIds, competencia })),

  excecoesCodigoReceita: (empresa: string) =>
    desembrulhar<EmpresaCodigoReceitaExcecao[]>(api.get(`${B}/empresas/${empresa}/codigo-receita-excecoes`)),
  gravarExcecaoCodigoReceita: (empresa: string, b: EmpresaCodigoReceitaExcecaoIn) =>
    desembrulhar<EmpresaCodigoReceitaExcecao[]>(api.put(`${B}/empresas/${empresa}/codigo-receita-excecoes`, b)),
  excluirExcecaoCodigoReceita: (empresa: string, id: number) =>
    desembrulhar<EmpresaCodigoReceitaExcecao[]>(api.delete(`${B}/empresas/${empresa}/codigo-receita-excecoes/${id}`)),
};

const PL = `${B}/planejamento`;

export const planejamentoApi = {
  gerar: (competencia: string) => desembrulhar<PlanejamentoMensal>(api.post(`${PL}/gerar`, null, { params: { competencia } })),
  obter: (competencia: string) => desembrulhar<PlanejamentoMensal>(api.get(`${PL}/${competencia}`)),
  itens: (competencia: string) => desembrulhar<PlanejamentoItem[]>(api.get(`${PL}/${competencia}/itens`)),
  ajustarItem: (competencia: string, itemId: number, b: AjusteItemIn) =>
    desembrulhar<PlanejamentoItem>(api.put(`${PL}/${competencia}/itens/${itemId}`, b)),
  submeter: (competencia: string) => desembrulhar<PlanejamentoMensal>(api.post(`${PL}/${competencia}/submeter`)),
  aprovar: (competencia: string, observacao: string) =>
    desembrulhar<PlanejamentoMensal>(api.post(`${PL}/${competencia}/aprovar`, { observacao })),
  devolver: (competencia: string, motivo: string) =>
    desembrulhar<PlanejamentoMensal>(api.post(`${PL}/${competencia}/devolver`, { motivo })),
  liberar: (competencia: string) => desembrulhar<PlanejamentoMensal>(api.post(`${PL}/${competencia}/liberar`)),
  versaoComplementar: (competencia: string, motivo: string) =>
    desembrulhar<PlanejamentoMensal>(api.post(`${PL}/${competencia}/versao-complementar`, { motivo })),
  gerarComplementar: (competencia: string, b: GerarComplementarIn) =>
    desembrulhar<PlanejamentoMensal>(api.post(`${PL}/${competencia}/gerar-complementar`, b)),
  excluir: (competencia: string) => desembrulhar<PlanejamentoExclusaoResultado>(api.delete(`${PL}/${competencia}`)),
};

const OC = `${B}/ocorrencias`;

export const ocorrenciasApi = {
  listar: (escopo: Escopo) => desembrulhar<Ocorrencia[]>(api.get(OC, { params: { escopo } })),
  obter: (id: number) => desembrulhar<Ocorrencia>(api.get(`${OC}/${id}`)),
  transicionarStatus: (id: number, b: TransicaoStatusIn) => desembrulhar<Ocorrencia>(api.put(`${OC}/${id}/status`, b)),
  marcarChecklist: (id: number, itemId: number, concluido: boolean) =>
    desembrulhar<Ocorrencia>(api.put(`${OC}/${id}/checklist/${itemId}`, null, { params: { concluido } })),
  iniciarChecklist: (id: number, itemId: number) =>
    desembrulhar<Ocorrencia>(api.post(`${OC}/${id}/checklist/${itemId}/iniciar`)),
  anexarEvidencia: (id: number, b: EvidenciaIn) => desembrulhar<Ocorrencia>(api.post(`${OC}/${id}/evidencias`, b)),
  anexarArquivo: (id: number, evidenciaId: number, arquivo: File, tipoDocumentoCodigo: string) => {
    const form = new FormData();
    form.append('arquivo', arquivo);
    form.append('tipoDocumentoCodigo', tipoDocumentoCodigo);
    return desembrulhar<Ocorrencia>(api.post(`${OC}/${id}/evidencias/${evidenciaId}/anexos`, form));
  },
  urlAnexo: (id: number, evidenciaId: number, anexoId: number) => `${OC}/${id}/evidencias/${evidenciaId}/anexos/${anexoId}/arquivo`,
  excluirAnexo: (id: number, evidenciaId: number, anexoId: number) =>
    desembrulhar<Ocorrencia>(api.delete(`${OC}/${id}/evidencias/${evidenciaId}/anexos/${anexoId}`)),
  validar: (id: number, evidenciaId: number, motivoRetificacao: string, resultadoIrpj = '', resultadoCsll = '') =>
    desembrulhar<ValidacaoExecucao>(api.post(`${OC}/${id}/evidencias/${evidenciaId}/validar`, null,
      { params: { motivoRetificacao, resultadoIrpj, resultadoCsll } })),
  listarValidacoes: (id: number, evidenciaId: number) =>
    desembrulhar<ValidacaoExecucao[]>(api.get(`${OC}/${id}/evidencias/${evidenciaId}/validacoes`)),
  liberarValidacao: (id: number, evidenciaId: number, validacaoId: number, b: LiberarExcecaoIn) =>
    desembrulhar<ValidacaoExecucao>(api.post(`${OC}/${id}/evidencias/${evidenciaId}/validacoes/${validacaoId}/liberar`, b)),
  recusarValidacao: (id: number, evidenciaId: number, validacaoId: number, b: LiberarExcecaoIn) =>
    desembrulhar<ValidacaoExecucao>(api.post(`${OC}/${id}/evidencias/${evidenciaId}/validacoes/${validacaoId}/recusar`, b)),
  revisar: (id: number, b: RevisaoIn) => desembrulhar<Ocorrencia>(api.post(`${OC}/${id}/revisao`, b)),
  gravarDependencia: (id: number, b: DependenciaOcorrenciaIn) => desembrulhar<Ocorrencia>(api.put(`${OC}/${id}/dependencias`, b)),
  excluirDependencia: (id: number, depId: number) => desembrulhar<Ocorrencia>(api.delete(`${OC}/${id}/dependencias/${depId}`)),

  // Comentários (qualquer situação da ocorrência) — ver core/tipos.ts#Comentario
  comentarios: (id: number) => desembrulhar<Comentario[]>(api.get(`${OC}/${id}/comentarios`)),
  criarComentario: (id: number, texto: string, respostaA?: number | null) =>
    desembrulhar<Comentario>(api.post(`${OC}/${id}/comentarios`, { texto, respostaA })),
  editarComentario: (id: number, cid: number, texto: string) => desembrulhar<Comentario>(api.put(`${OC}/${id}/comentarios/${cid}`, { texto })),
  excluirComentario: (id: number, cid: number) => desembrulhar<null>(api.delete(`${OC}/${id}/comentarios/${cid}`)),
};

const VI = `${B}/vinculos`;

export const vinculosApi = {
  mapeamentos: (empresa: string) => desembrulhar<MapeamentoLegado[]>(api.get(`${VI}/mapeamento`, { params: { empresa } })),
  gravarMapeamento: (empresa: string, b: MapeamentoLegadoIn) =>
    desembrulhar<MapeamentoLegado[]>(api.put(`${VI}/mapeamento`, b, { params: { empresa } })),
  excluirMapeamento: (empresa: string, id: number) =>
    desembrulhar<MapeamentoLegado[]>(api.delete(`${VI}/mapeamento/${id}`, { params: { empresa } })),
  vinculos: (empresa?: string) => desembrulhar<VinculoLegado[]>(api.get(VI, { params: empresa ? { empresa } : {} })),
  reconciliar: (empresa?: string) => desembrulhar<ReconciliarOut>(api.post(`${VI}/reconciliar`, null, { params: empresa ? { empresa } : {} })),
};

export const indicadoresApi = {
  obter: (mesExecucao: string, escopo: Escopo, competencia?: string, empresa?: string) =>
    desembrulhar<Indicadores>(api.get(`${B}/indicadores`, { params: { mesExecucao, escopo, competencia, empresa } })),
};
