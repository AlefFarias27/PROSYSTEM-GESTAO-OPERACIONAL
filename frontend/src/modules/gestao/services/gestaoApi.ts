/** Chamadas à API da Gestão Operacional (`/api/gestao/...`), conforme `docs/gestao-api.md`. */
import api, { mensagemErro } from '../../../services/api';
import type {
  Atividade, AtividadeIn, Balancete, Calendario, CalendarioIn, Certificado, CertificadoIn, Comentario, Conclusao, ContaBalancete,
  Contexto, EmpresaGestao, EmpresaIn, Escopo, Intimacao, DiaNaoUtilIn, IntimacaoIn, MarcaBalanceteIn, Obrigacao, ObrigacaoIn,
  PrazoBalancete, PrazoBalanceteIn, Processo, ProcessoIn, Registros, RegrasBalancete, RegrasExclusaoResultado, ResponsavelBalancete,
  ResponsavelBalanceteIn, ResumoBalancete, SituacaoIntimacao, SituacaoProcesso,
} from '../core/tipos';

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
const BAL = `${B}/balancete`;
const CAL = `${B}/calendarios`;

export type Cadastro = 'obrigacoes' | 'certificados' | 'atividades' | 'processos' | 'intimacoes';

export const gestaoApi = {
  contexto: () => desembrulhar<Contexto>(api.get(`${B}/contexto`)),
  registros: (escopo: Escopo) => desembrulhar<Registros>(api.get(`${B}/registros`, { params: { escopo } })),
  conclusoes: (id: number) => desembrulhar<Conclusao[]>(api.get(`${B}/atividades/${id}/conclusoes`)),
  concluir: (id: number, obs: string) => desembrulhar<Atividade>(api.post(`${B}/atividades/${id}/concluir`, { obs })),
  desfazer: (id: number) => desembrulhar<Atividade>(api.post(`${B}/atividades/${id}/desfazer`)),
  acompanharProcesso: (id: number, b: { situacao: SituacaoProcesso; prazo: string; obs: string }) =>
    desembrulhar<Processo>(api.put(`${B}/processos/${id}/acompanhamento`, b)),
  acompanharIntimacao: (id: number, b: { situacao: SituacaoIntimacao; obs: string }) =>
    desembrulhar<Intimacao>(api.put(`${B}/intimacoes/${id}/acompanhamento`, b)),
  gravarObrigacao: (id: number | null, b: ObrigacaoIn) =>
    desembrulhar<Obrigacao>(id ? api.put(`${B}/obrigacoes/${id}`, b) : api.post(`${B}/obrigacoes`, b)),
  gravarCertificado: (id: number | null, b: CertificadoIn) =>
    desembrulhar<Certificado>(id ? api.put(`${B}/certificados/${id}`, b) : api.post(`${B}/certificados`, b)),
  gravarAtividade: (id: number | null, b: AtividadeIn) =>
    desembrulhar<Atividade>(id ? api.put(`${B}/atividades/${id}`, b) : api.post(`${B}/atividades`, b)),
  gravarProcesso: (id: number | null, b: ProcessoIn) =>
    desembrulhar<Processo>(id ? api.put(`${B}/processos/${id}`, b) : api.post(`${B}/processos`, b)),
  gravarIntimacao: (id: number | null, b: IntimacaoIn) =>
    desembrulhar<Intimacao>(id ? api.put(`${B}/intimacoes/${id}`, b) : api.post(`${B}/intimacoes`, b)),
  excluir: (cadastro: Cadastro, id: number) => desembrulhar<null>(api.delete(`${B}/${cadastro}/${id}`)),

  // Cadastro de empresas (grupo Focco + avulsas), com regime tributário
  empresas: () => desembrulhar<EmpresaGestao[]>(api.get(`${B}/empresas`)),
  gravarEmpresa: (id: number | null, b: EmpresaIn) =>
    desembrulhar<EmpresaGestao>(id ? api.put(`${B}/empresas/${id}`, b) : api.post(`${B}/empresas`, b)),
  excluirEmpresa: (id: number) => desembrulhar<null>(api.delete(`${B}/empresas/${id}`)),

  // Fechamento do balancete
  balancete: (empresa: string, competencia: string, escopo: Escopo) =>
    desembrulhar<Balancete>(api.get(BAL, { params: { empresa, competencia, escopo } })),
  marcar: (b: MarcaBalanceteIn) => desembrulhar<ContaBalancete>(api.put(`${BAL}/situacao`, b)),
  resumoBalancete: (competencia: string, escopo: Escopo) =>
    desembrulhar<ResumoBalancete>(api.get(`${BAL}/resumo`, { params: { competencia, escopo } })),
  regrasBalancete: () => desembrulhar<RegrasBalancete>(api.get(`${BAL}/regras`)),
  gravarPrazoBalancete: (b: PrazoBalanceteIn) => desembrulhar<PrazoBalancete>(api.put(`${BAL}/prazos`, b)),
  excluirPrazoBalancete: (id: number) => desembrulhar<null>(api.delete(`${BAL}/prazos/${id}`)),
  gravarResponsavelBalancete: (b: ResponsavelBalanceteIn) => desembrulhar<ResponsavelBalancete>(api.put(`${BAL}/responsaveis`, b)),
  excluirResponsavelBalancete: (id: number) => desembrulhar<null>(api.delete(`${BAL}/responsaveis/${id}`)),
  excluirRegrasCompetenciaBalancete: (competencia: string) =>
    desembrulhar<RegrasExclusaoResultado>(api.delete(`${BAL}/regras/${competencia}`)),
  ocultarCompetenciaBalancete: (competencia: string) => desembrulhar<null>(api.post(`${BAL}/competencias/${competencia}/ocultar`)),
  gerarCompetenciaBalancete: (competencia: string) => desembrulhar<null>(api.post(`${BAL}/competencias/${competencia}/gerar`)),

  // Comentários (balancete por conta/mês; atividade e ocorrência por id) — ver core/tipos.ts#Comentario
  comentariosBalancete: (empresa: string, competencia: string, conta: string) =>
    desembrulhar<Comentario[]>(api.get(`${BAL}/comentarios`, { params: { empresa, competencia, conta } })),
  criarComentarioBalancete: (empresa: string, competencia: string, conta: string, texto: string, respostaA?: number | null) =>
    desembrulhar<Comentario>(api.post(`${BAL}/comentarios`, { empresa, competencia, conta, texto, respostaA })),
  editarComentarioBalancete: (id: number, texto: string) => desembrulhar<Comentario>(api.put(`${BAL}/comentarios/${id}`, { texto })),
  excluirComentarioBalancete: (id: number) => desembrulhar<null>(api.delete(`${BAL}/comentarios/${id}`)),

  // Atividade — ocorrências usam `ocorrenciasApi` em services/catalogoApi.ts (já importa daqui)
  comentariosAtividade: (id: number) => desembrulhar<Comentario[]>(api.get(`${B}/atividades/${id}/comentarios`)),
  criarComentarioAtividade: (id: number, texto: string, respostaA?: number | null) =>
    desembrulhar<Comentario>(api.post(`${B}/atividades/${id}/comentarios`, { texto, respostaA })),
  editarComentarioAtividade: (id: number, cid: number, texto: string) =>
    desembrulhar<Comentario>(api.put(`${B}/atividades/${id}/comentarios/${cid}`, { texto })),
  excluirComentarioAtividade: (id: number, cid: number) => desembrulhar<null>(api.delete(`${B}/atividades/${id}/comentarios/${cid}`)),

  // Calendário de dias não úteis (todas as gravações devolvem a lista atualizada)
  calendarios: () => desembrulhar<Calendario[]>(api.get(CAL)),
  criarCalendario: (b: CalendarioIn) => desembrulhar<Calendario[]>(api.post(CAL, b)),
  alterarCalendario: (id: string, b: CalendarioIn) => desembrulhar<Calendario[]>(api.put(`${CAL}/${id}`, b)),
  excluirCalendario: (id: string) => desembrulhar<Calendario[]>(api.delete(`${CAL}/${id}`)),
  gravarDia: (id: string, b: DiaNaoUtilIn) => desembrulhar<Calendario[]>(api.put(`${CAL}/${id}/dias`, b)),
  excluirDia: (id: string, data: string) => desembrulhar<Calendario[]>(api.delete(`${CAL}/${id}/dias/${data}`)),
};
