/**
 * Utilitários › Gestão Operacional › Catálogo de atividades (Planejamento de Atividades, Fase 1): atividade
 * canônica reutilizável (não uma execução) — periodicidade, regra de prazo interno (obrigatória) e legal
 * (opcional, podendo ser explicitamente «nenhum»), calendário, responsável/revisor padrão, revisão/evidência
 * obrigatória, checklist, dependências e vínculo com o módulo legado que esta atividade representa, se houver.
 */
import { useEffect, useState } from 'react';
import { Eye, MapPin, Pencil, Plus, Search, ShieldCheck, Trash2, X } from 'lucide-react';
import { ComboBox, Modal, MultiSelect, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import { useGestao } from '../GestaoContext';
import EditorRegraVencimento from '../components/EditorRegraVencimento';
import MapeadorDocumento from '../components/MapeadorDocumento';
import { useListaCombo } from '../hooks/useListaCombo';
import {
  ROTULO_PERIODICIDADE, ROTULO_VINCULO_LEGADO, PERIODICIDADES_CANONICAS, descreverRegra, mesParaVigenciaFim,
  mesParaVigenciaInicio, regraPadrao, vigenciaParaMes,
  type AtivModelo, type AtivModeloIn, type Prefeitura, type PrefeituraIn, type PreVisualizacaoOcorrencia,
  type RegraVencimento, type VinculoModuloLegado,
} from '../core/tiposPlanejamento';
import {
  ENQUADRAMENTOS_LUCRO_REAL, MOMENTOS_APURACAO, REGIMES_PIS_COFINS, ROTULO_ENQUADRAMENTO_LUCRO_REAL,
  ROTULO_MOMENTO_APURACAO, ROTULO_REGIME_PIS_COFINS, ROTULO_TRIBUTACAO_LUCRO, TRIBUTACOES_LUCRO, TRIBUTOS_RECEITA,
  type CodigoReceita, type CodigoReceitaIn, type EnquadramentoLucroReal, type MomentoApuracao, type RegimePisCofins,
  type TributacaoLucro, type TributoReceita,
} from '../core/tiposTributario';
import {
  CAMPOS_MIT_CODIGO, type Captura, type CampoMitCodigo, type FormatoDocumento, type MitCodigo, type MitCodigoIn,
  type MitPrazo, type MitPrazoIn, type Operacao, type RegraValidacao, type RegraValidacaoIn, type Severidade,
  type TipoDado, type TipoDocumento, type TipoDocumentoCampoIn, type TipoDocumentoIn,
} from '../core/tiposValidacao';
import { catalogoApi, mensagemErro } from '../services/catalogoApi';
import { validacaoApi } from '../services/validacaoApi';

const FORMATOS_DOCUMENTO: FormatoDocumento[] = ['xml', 'pdf', 'json'];
const TIPOS_DADO: TipoDado[] = [
  'texto', 'cnpj', 'data_mmaaaa', 'data_aaaammdd', 'data_mes_extenso', 'decimal', 'lista_decimal', 'lista_registros',
  'flag_presente',
];
const CAPTURAS: Captura[] = ['', 'depois', 'antes', 'abaixo', 'area'];
const ROTULO_CAPTURA: Record<Captura, string> = {
  '': '(no próprio rótulo)', depois: 'depois do rótulo', antes: 'antes do rótulo',
  abaixo: 'na linha abaixo do rótulo', area: 'quadro mapeado (área, várias linhas)',
};
const SEVERIDADES: Severidade[] = ['erro', 'alerta'];
const OPERACOES: Operacao[] = [
  'arquivo_presente', 'campo_presente', 'campos_iguais', 'soma_igual', 'campo_em_tabela', 'campo_igual_cadastro',
  'dentro_do_prazo', 'comparacao_historica', 'hash_duplicado', 'manual_necessario',
  'sem_movimento_informativo', 'sem_repeticao', 'subcampo_igual_a_campo', 'zerado_em_mes_exige_justificativa',
  'versao_menor_bloqueia', 'exigir_motivo_retificacao',
  'periodo_bate_competencia', 'cnpj_bate_cadastro', 'inscricao_bate_cadastro', 'referencia_bate_competencia',
  'dentro_do_prazo_ocorrencia', 'cnpj_completo_bate_estabelecimento', 'apuracao_icms_bate_focco', 'apuracao_ipi_bate_focco',
  'sem_movimento_coerente', 'codigo_receita_bate_parametrizacao', 'faturamento_bate_enquadramento',
  'debito_bate_apuracao_pis_cofins', 'resultado_periodo_coerente', 'campo_contem_texto', 'receita_bate_focco',
];

const VINCULOS: VinculoModuloLegado[] = ['', 'balancete', 'certificado', 'atividade_fiscal', 'processo_tramita', 'intimacao'];

function vazio(): AtivModeloIn {
  return {
    nome: '', descricao: '', departamento: '', tipo: 'interna', periodicidade: 'mensal',
    regraInterna: regraPadrao('dia_util_mes'), regraLegal: null, deslocamentoMesLegal: 0, deslocamentoMesInterno: 0,
    calendarioInternoId: null, calendarioLegalId: null,
    responsavelPadrao: '', revisorPadrao: '', revisaoObrigatoria: false, evidenciaObrigatoria: false,
    porEstabelecimento: false, checklistPrefeituras: false,
    referenciaNormativa: '', vinculoModuloLegado: '', vigenciaInicio: '', vigenciaFim: '', ativo: true,
    checklist: [], dependencias: [],
  };
}

function paraEntrada(m: AtivModelo): AtivModeloIn {
  return {
    nome: m.nome, descricao: m.descricao, departamento: m.departamento, tipo: m.tipo,
    periodicidade: m.periodicidade, regraInterna: m.regraInterna ?? regraPadrao('dia_util_mes'), regraLegal: m.regraLegal,
    deslocamentoMesLegal: m.deslocamentoMesLegal, deslocamentoMesInterno: m.deslocamentoMesInterno,
    calendarioInternoId: m.calendarioInternoId, calendarioLegalId: m.calendarioLegalId, responsavelPadrao: m.responsavelPadrao,
    revisorPadrao: m.revisorPadrao, revisaoObrigatoria: m.revisaoObrigatoria, evidenciaObrigatoria: m.evidenciaObrigatoria,
    porEstabelecimento: m.porEstabelecimento, checklistPrefeituras: m.checklistPrefeituras,
    referenciaNormativa: m.referenciaNormativa, vinculoModuloLegado: m.vinculoModuloLegado, vigenciaInicio: m.vigenciaInicio,
    vigenciaFim: m.vigenciaFim, ativo: m.ativo,
    checklist: m.checklist.map((c) => ({ ordem: c.ordem, texto: c.texto, obrigatorio: c.obrigatorio })),
    dependencias: m.dependencias.map((d) => ({ dependeDeModeloId: d, obrigatoria: true })),
  };
}

export default function CatalogoPage() {
  const { contexto } = useGestao();
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [lista, setLista] = useState<AtivModelo[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [busca, setBusca] = useState('');
  const [editando, setEditando] = useState<AtivModelo | 'novo' | null>(null);
  const [previsualizando, setPrevisualizando] = useState<AtivModelo | null>(null);
  const [validandoModelo, setValidandoModelo] = useState<AtivModelo | null>(null);

  const carregar = () => {
    catalogoApi.modelos().then((m) => { setLista(m); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
  };
  useEffect(() => { carregar(); }, []);

  const termo = busca.trim().toLowerCase();
  const filtrados = (lista ?? []).filter((m) => !termo || `${m.codigo} ${m.nome} ${m.departamento}`.toLowerCase().includes(termo));

  const excluir = async (m: AtivModelo) => {
    if (!window.confirm(`Excluir a atividade "${m.nome}" do catálogo?`)) return;
    try {
      await catalogoApi.excluirModelo(m.id);
      carregar();
      toast('Atividade excluída.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <div className="stack go">
      <div className="card">
        <div className="row spread">
          <div className="hint go-ajuda">
            Catálogo canônico de atividades (modelo reutilizável, não uma execução): periodicidade, prazo interno e legal,
            calendário, responsável/revisor padrão e vínculo com o módulo legado, se esta atividade já existir lá.
            <br />Para a atividade aparecer de fato no Planejamento Mensal de uma empresa: 1) vincule-a a um perfil
            (Utilitários › Perfis) e a empresa precisa usar esse perfil (Cadastros › Empresas), ou cadastre uma exceção
            pontual direto na empresa; 2) garanta um responsável padrão (aqui no modelo, no vínculo do perfil ou na
            exceção) — sem isso a aprovação do mês trava; 3) se o modelo for "por estabelecimento", a empresa precisa
            ter estabelecimento cadastrado; 4) a competência precisa estar liberada (ou gerada de novo, pelo próprio
            Planejamento Mensal, se o vínculo foi feito depois do mês já liberado).
          </div>
          <div className="row">
            <label className="go-busca-in">
              <Search size={14} strokeWidth={1.75} aria-hidden />
              <input className="input" type="search" placeholder="buscar" value={busca} onChange={(e) => setBusca(e.target.value)} aria-label="Buscar no catálogo" />
            </label>
            <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setEditando('novo')}>
              <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar
            </button>
          </div>
        </div>
        {erro && <div className="notice err section-gap">{erro}</div>}
        <div className="twrap tall section-gap">
          <table className="t">
            <thead>
              <tr><th>Código</th><th>Nome</th><th>Departamento</th><th>Tipo</th><th>Periodicidade</th><th>Prazo interno</th>
                <th>Prazo legal</th><th>Vínculo legado</th><th /></tr>
            </thead>
            <tbody>
              {filtrados.map((m) => (
                <tr key={m.id} className={m.ativo ? '' : 'muted'}>
                  <td className="mono">{m.codigo}</td><td className="go-titulo">{m.nome}</td><td>{m.departamento}</td>
                  <td>{m.tipo === 'legal' ? 'Obrigação legal' : 'Interna'}</td><td>{ROTULO_PERIODICIDADE[m.periodicidade]}</td>
                  <td>{descreverRegra(m.regraInterna)}</td><td>{descreverRegra(m.regraLegal)}</td>
                  <td>{ROTULO_VINCULO_LEGADO[m.vinculoModuloLegado]}</td>
                  <td className="go-acoes">
                    <button type="button" className="btn small ghost" onClick={() => setPrevisualizando(m)}>
                      <Eye size={13} strokeWidth={1.75} aria-hidden /> Pré-visualizar
                    </button>
                    <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditando(m)}>
                      <Pencil size={13} strokeWidth={1.75} aria-hidden /> Editar
                    </button>
                    <button type="button" className="btn small ghost" onClick={() => setValidandoModelo(m)}>
                      <ShieldCheck size={13} strokeWidth={1.75} aria-hidden /> Documentos e validação
                    </button>
                    <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => { void excluir(m); }}>
                      <Trash2 size={13} strokeWidth={1.75} aria-hidden /> Excluir
                    </button>
                  </td>
                </tr>
              ))}
              {lista && !filtrados.length && <tr><td className="empty-cell" colSpan={9}>Nenhuma atividade cadastrada.</td></tr>}
              {!lista && !erro && <tr><td className="empty-cell" colSpan={9}>Carregando…</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
      {editando && (
        <EditorModelo alvo={editando === 'novo' ? null : editando} onFechar={() => setEditando(null)}
          onSalvo={() => { setEditando(null); carregar(); toast('Atividade salva.', 'ok'); }} />
      )}
      {previsualizando && (
        <PreVisualizarModal modelo={previsualizando} empresas={contexto?.empresas ?? []} onFechar={() => setPrevisualizando(null)} />
      )}
      {validandoModelo && <EditorMotorValidacao modelo={validandoModelo} onFechar={() => setValidandoModelo(null)} />}
    </div>
  );
}

function EditorModelo({ alvo, onFechar, onSalvo }: { alvo: AtivModelo | null; onFechar: () => void; onSalvo: () => void }) {
  const { contexto } = useGestao();
  const { toast } = useToast();
  const [v, setV] = useState<AtivModeloIn>(() => (alvo ? paraEntrada(alvo) : vazio()));
  const [salvando, setSalvando] = useState(false);
  const usuarios = contexto?.usuarios ?? [];
  const deptos = useListaCombo('departamento');
  const normas = useListaCombo('referencia_normativa');

  const salvar = async () => {
    setSalvando(true);
    try {
      await catalogoApi.gravarModelo(alvo?.id ?? null, v);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  const outrasAtividades = useGestaoCatalogoCache().filter((m) => m.id !== alvo?.id);

  return (
    <Modal aberto largo titulo={`${alvo ? 'Editar' : 'Cadastrar'} · Atividade do catálogo`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo"><label htmlFor="cat-nome">Nome *</label>
          <input id="cat-nome" className="input" value={v.nome} maxLength={200} onChange={(e) => setV({ ...v, nome: e.target.value })} /></div>
        <div className="field narrow"><label htmlFor="cat-depto">Departamento</label>
          <ComboBox id="cat-depto" valor={v.departamento} onChange={(valor) => setV({ ...v, departamento: valor })}
            opcoes={deptos.itens} onCriar={deptos.criar} onInativar={deptos.inativar} onReativar={deptos.reativar} /></div>
        <div className="field narrow"><label htmlFor="cat-tipo">Tipo *</label>
          <select id="cat-tipo" className="select" value={v.tipo} onChange={(e) => setV({ ...v, tipo: e.target.value as AtivModeloIn['tipo'] })}>
            <option value="interna">Atividade operacional interna</option><option value="legal">Obrigação legal</option>
          </select></div>
        <div className="field narrow"><label htmlFor="cat-periodicidade">Periodicidade *</label>
          <select id="cat-periodicidade" className="select" value={v.periodicidade}
            onChange={(e) => setV({ ...v, periodicidade: e.target.value as AtivModeloIn['periodicidade'] })}>
            {PERIODICIDADES_CANONICAS.map((p) => <option key={p} value={p}>{ROTULO_PERIODICIDADE[p]}</option>)}
          </select></div>
        <div className="field go-largo"><label htmlFor="cat-descricao">Descrição</label>
          <textarea id="cat-descricao" className="input" rows={2} value={v.descricao} onChange={(e) => setV({ ...v, descricao: e.target.value })} /></div>

        <div className="go-largo go-regra-bloco">
          <div className="hint">Prazo interno (obrigatório)</div>
          <EditorRegraVencimento idPrefixo="cat-int" valor={v.regraInterna} onChange={(r) => setV({ ...v, regraInterna: r as RegraVencimento })} />
          <div className="field narrow"><label htmlFor="cat-desl-int">Mês do vencimento</label>
            <select id="cat-desl-int" className="select" value={v.deslocamentoMesInterno} onChange={(e) => setV({ ...v, deslocamentoMesInterno: Number(e.target.value) })}>
              <option value={0}>Mesmo mês da competência</option><option value={1}>Mês seguinte</option><option value={2}>Segundo mês seguinte</option>
            </select></div>
        </div>
        <div className="go-largo go-regra-bloco">
          <div className="hint">Prazo legal (opcional — pode ser «sem prazo legal», diferente de não informar)</div>
          <EditorRegraVencimento idPrefixo="cat-leg" valor={v.regraLegal} onChange={(r) => setV({ ...v, regraLegal: r })} permiteHerdar={false} permiteNenhum />
          {v.regraLegal && v.regraLegal.tipo !== 'nenhum' && (
            <div className="field narrow"><label htmlFor="cat-desl-leg">Mês do vencimento</label>
              <select id="cat-desl-leg" className="select" value={v.deslocamentoMesLegal} onChange={(e) => setV({ ...v, deslocamentoMesLegal: Number(e.target.value) })}>
                <option value={0}>Mesmo mês da competência</option><option value={1}>Mês seguinte</option><option value={2}>Segundo mês seguinte</option>
              </select></div>
          )}
        </div>

        <div className="field"><label htmlFor="cat-resp">Responsável padrão</label>
          <select id="cat-resp" className="select" value={v.responsavelPadrao} onChange={(e) => setV({ ...v, responsavelPadrao: e.target.value })}>
            <option value="">(resolvido na geração)</option>
            {usuarios.map((u) => <option key={u.username} value={u.username}>{u.nome}</option>)}
          </select></div>
        <div className="field"><label htmlFor="cat-rev">Revisor padrão</label>
          <select id="cat-rev" className="select" value={v.revisorPadrao} onChange={(e) => setV({ ...v, revisorPadrao: e.target.value })}>
            <option value="">(resolvido na geração)</option>
            {usuarios.map((u) => <option key={u.username} value={u.username}>{u.nome}</option>)}
          </select></div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.revisaoObrigatoria}
          onChange={(e) => setV({ ...v, revisaoObrigatoria: e.target.checked })} /> Revisão obrigatória</label></div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.evidenciaObrigatoria}
          onChange={(e) => setV({ ...v, evidenciaObrigatoria: e.target.checked })} /> Evidência obrigatória</label></div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.porEstabelecimento}
          onChange={(e) => setV({ ...v, porEstabelecimento: e.target.checked })} /> Vínculo por estabelecimento</label>
          <span className="hint">Gera uma ocorrência por estabelecimento cadastrado da empresa, em vez de uma por empresa.</span></div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.checklistPrefeituras}
          onChange={(e) => setV({ ...v, checklistPrefeituras: e.target.checked })} /> Checklist por prefeitura</label>
          <span className="hint">O checklist de cada ocorrência vira uma linha por prefeitura ativa (cadastro global), em vez
            dos itens fixos abaixo — ex.: Encerramento de ISS.</span></div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.ativo}
          onChange={(e) => setV({ ...v, ativo: e.target.checked })} /> Ativa</label></div>

        <div className="field narrow"><label htmlFor="cat-vig-inicio">Vigência — início</label>
          <input id="cat-vig-inicio" className="input" type="month" value={vigenciaParaMes(v.vigenciaInicio)}
            onChange={(e) => setV({ ...v, vigenciaInicio: mesParaVigenciaInicio(e.target.value) })} /></div>
        <div className="field narrow"><label htmlFor="cat-vig-fim">Vigência — fim</label>
          <input id="cat-vig-fim" className="input" type="month" value={vigenciaParaMes(v.vigenciaFim)}
            onChange={(e) => setV({ ...v, vigenciaFim: mesParaVigenciaFim(e.target.value) })} /></div>
        <div className="hint go-largo">Deixe em branco para valer sempre. Fora da vigência, a atividade não entra na geração do planejamento.</div>

        <div className="field"><label htmlFor="cat-vinculo">Vínculo com módulo legado</label>
          <select id="cat-vinculo" className="select" value={v.vinculoModuloLegado}
            onChange={(e) => setV({ ...v, vinculoModuloLegado: e.target.value as VinculoModuloLegado })}>
            {VINCULOS.map((vi) => <option key={vi} value={vi}>{ROTULO_VINCULO_LEGADO[vi]}</option>)}
          </select></div>
        <div className="field go-largo"><label htmlFor="cat-norma">Referência normativa</label>
          <ComboBox id="cat-norma" valor={v.referenciaNormativa} onChange={(valor) => setV({ ...v, referenciaNormativa: valor })}
            opcoes={normas.itens} onCriar={normas.criar} onInativar={normas.inativar} onReativar={normas.reativar} /></div>

        <div className="field go-largo">
          <label>Dependências (predecessoras)</label>
          <MultiSelect
            itens={outrasAtividades.map((m) => String(m.id))}
            selecionados={v.dependencias.map((d) => String(d.dependeDeModeloId))}
            onChange={(ids) => setV({ ...v, dependencias: ids.map((id) => ({ dependeDeModeloId: Number(id), obrigatoria: true })) })}
            nome={['atividade', 'atividades']}
            formatar={(id) => outrasAtividades.find((m) => String(m.id) === id)?.nome ?? id}
            busca
          />
        </div>

        <div className="field go-largo">
          <label>Checklist</label>
          {v.checklistPrefeituras ? (
            <div className="hint">Montado automaticamente a partir do cadastro de prefeituras ativas — nada a editar aqui.</div>
          ) : (
            <div className="stack">
              {v.checklist.map((item, i) => (
                <div key={i} className="row">
                  <input className="input" value={item.texto} placeholder="item do checklist"
                    onChange={(e) => setV({ ...v, checklist: v.checklist.map((c, j) => (j === i ? { ...c, texto: e.target.value } : c)) })} />
                  <button type="button" className="btn icon ghost" aria-label="Remover item"
                    onClick={() => setV({ ...v, checklist: v.checklist.filter((_, j) => j !== i) })}>
                    <X size={14} strokeWidth={1.75} aria-hidden />
                  </button>
                </div>
              ))}
              <button type="button" className="btn small ghost"
                onClick={() => setV({ ...v, checklist: [...v.checklist, { ordem: v.checklist.length, texto: '', obrigatorio: true }] })}>
                <Plus size={13} strokeWidth={1.75} aria-hidden /> Adicionar item
              </button>
            </div>
          )}
        </div>
      </div>
    </Modal>
  );
}

function PreVisualizarModal({ modelo, empresas, onFechar }: {
  modelo: AtivModelo; empresas: { chave: string; nome: string }[]; onFechar: () => void;
}) {
  const [empresa, setEmpresa] = useState(empresas[0]?.chave ?? '');
  const [competencia, setCompetencia] = useState(() => new Date().toISOString().slice(0, 7));
  const [resultado, setResultado] = useState<PreVisualizacaoOcorrencia | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    if (!empresa) return undefined;
    let vivo = true;
    catalogoApi.preVisualizar(modelo.id, empresa, competencia)
      .then((r) => { if (vivo) { setResultado(r); setErro(null); } })
      .catch((e) => { if (vivo) { setErro(mensagemErro(e)); setResultado(null); } });
    return () => { vivo = false; };
  }, [modelo.id, empresa, competencia]);

  return (
    <Modal aberto titulo={`Pré-visualizar · ${modelo.nome}`} onFechar={onFechar} rodape={<button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
      <div className="fields go-form">
        <div className="field"><label htmlFor="pv-empresa">Empresa</label>
          <select id="pv-empresa" className="select" value={empresa} onChange={(e) => setEmpresa(e.target.value)}>
            {empresas.map((e) => <option key={e.chave} value={e.chave}>{e.nome}</option>)}
          </select></div>
        <div className="field narrow"><label htmlFor="pv-competencia">Competência</label>
          <input id="pv-competencia" className="input" type="month" value={competencia} onChange={(e) => setCompetencia(e.target.value)} /></div>
      </div>
      {erro && <div className="notice err section-gap">{erro}</div>}
      {resultado && (
        <div className="stack section-gap">
          <div className="kpis" style={{ gridTemplateColumns: 'repeat(2, minmax(0, 1fr))' }}>
            <div className="kpi"><span className="k-l">Prazo legal</span><span className="k-v">{resultado.prazoLegalEfetivo ?? '—'}</span>
              <span className="k-s">origem: {resultado.origemRegraLegal || '—'}</span></div>
            <div className="kpi"><span className="k-l">Prazo interno</span><span className="k-v">{resultado.prazoInternoEfetivo}</span>
              <span className="k-s">origem: {resultado.origemRegraInterna}</span></div>
          </div>
          {resultado.conflitos.length > 0 && (
            <div className="notice warn">
              Conflito entre perfis no campo <b>{resultado.conflitos[0].campo}</b> ({resultado.conflitos[0].perfilANome} × {resultado.conflitos[0].perfilBNome}):
              usando o valor do modelo até uma exceção de empresa resolver.
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}

type AbaMotor = 'documentos' | 'regras' | 'codigos-mit' | 'prazos-mit' | 'codigos-receita' | 'prefeituras';

function EditorMotorValidacao({ modelo, onFechar }: { modelo: AtivModelo; onFechar: () => void }) {
  const [aba, setAba] = useState<AbaMotor>('documentos');
  const ehMit = modelo.codigo === 'mit';
  const [tipos, setTipos] = useState<TipoDocumento[] | null>(null);
  const [regras, setRegras] = useState<RegraValidacao[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [editandoTipo, setEditandoTipo] = useState<TipoDocumento | 'novo' | null>(null);
  const [editandoRegra, setEditandoRegra] = useState<RegraValidacao | 'novo' | null>(null);
  const podeEditar = usePodeEditar();
  const { toast } = useToast();

  const carregar = () => {
    validacaoApi.tiposDocumento(modelo.id).then((l) => { setTipos(l); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
    validacaoApi.regras(modelo.id).then((l) => { setRegras(l); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
  };
  useEffect(() => { carregar(); }, [modelo.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const excluirTipo = async (t: TipoDocumento) => {
    if (!window.confirm(`Excluir o tipo de documento "${t.nome}"?`)) return;
    try {
      await validacaoApi.excluirTipoDocumento(modelo.id, t.id);
      carregar(); toast('Tipo de documento excluído.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const excluirRegra = async (r: RegraValidacao) => {
    if (!window.confirm(`Excluir a regra "${r.codigo}"?`)) return;
    try {
      await validacaoApi.excluirRegra(modelo.id, r.id);
      carregar(); toast('Regra excluída.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <Modal aberto largo titulo={`Documentos e validação · ${modelo.nome}`} onFechar={onFechar}
      rodape={<button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
      <div className="hint go-ajuda">
        Tipos de documento esperados (XML/PDF, com os campos a extrair) e regras que o motor roda ao validar uma evidência
        desta atividade. Sem nenhum tipo cadastrado, a atividade não usa o motor de validação.
      </div>
      <div className="tabs section-gap" role="tablist">
        <button type="button" role="tab" aria-selected={aba === 'documentos'} className={aba === 'documentos' ? 'on' : ''} onClick={() => setAba('documentos')}>
          Tipos de documento
        </button>
        <button type="button" role="tab" aria-selected={aba === 'regras'} className={aba === 'regras' ? 'on' : ''} onClick={() => setAba('regras')}>
          Regras de validação
        </button>
        {ehMit && (
          <>
            <button type="button" role="tab" aria-selected={aba === 'codigos-mit'} className={aba === 'codigos-mit' ? 'on' : ''} onClick={() => setAba('codigos-mit')}>
              Códigos MIT
            </button>
            <button type="button" role="tab" aria-selected={aba === 'prazos-mit'} className={aba === 'prazos-mit' ? 'on' : ''} onClick={() => setAba('prazos-mit')}>
              Prazos do MIT
            </button>
            <button type="button" role="tab" aria-selected={aba === 'codigos-receita'} className={aba === 'codigos-receita' ? 'on' : ''} onClick={() => setAba('codigos-receita')}>
              Códigos de receita
            </button>
          </>
        )}
        {modelo.checklistPrefeituras && (
          <button type="button" role="tab" aria-selected={aba === 'prefeituras'} className={aba === 'prefeituras' ? 'on' : ''} onClick={() => setAba('prefeituras')}>
            Prefeituras
          </button>
        )}
      </div>
      {erro && <div className="notice err section-gap">{erro}</div>}

      {aba === 'codigos-mit' && <AbaCodigosMit />}
      {aba === 'prazos-mit' && <AbaPrazosMit />}
      {aba === 'codigos-receita' && <AbaCodigosReceita />}
      {aba === 'prefeituras' && <AbaPrefeituras />}

      {aba === 'documentos' && (
        <div className="section-gap">
          <div className="row spread">
            <div />
            <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setEditandoTipo('novo')}>
              <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar tipo de documento
            </button>
          </div>
          <div className="twrap tall section-gap">
            <table className="t">
              <thead><tr><th>Código</th><th>Nome</th><th>Formato</th><th>Campos</th><th>Obrigatório</th><th>Situação</th><th /></tr></thead>
              <tbody>
                {(tipos ?? []).map((t) => (
                  <tr key={t.id} className={t.ativo ? '' : 'muted'}>
                    <td className="mono">{t.codigo}</td><td className="go-titulo">{t.nome}</td><td>{t.formato.toUpperCase()}</td>
                    <td>{t.campos.length}</td><td>{t.obrigatorio ? 'Sim' : 'Não'}</td><td>{t.ativo ? 'Ativo' : 'Inativo'}</td>
                    <td className="go-acoes">
                      <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditandoTipo(t)}>
                        <Pencil size={13} strokeWidth={1.75} aria-hidden /></button>
                      <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void excluirTipo(t)}>
                        <Trash2 size={13} strokeWidth={1.75} aria-hidden /></button>
                    </td>
                  </tr>
                ))}
                {tipos && !tipos.length && <tr><td className="empty-cell" colSpan={7}>Nenhum tipo de documento cadastrado.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {aba === 'regras' && (
        <div className="section-gap">
          <div className="row spread">
            <div />
            <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setEditandoRegra('novo')}>
              <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar regra
            </button>
          </div>
          <div className="twrap tall section-gap">
            <table className="t">
              <thead><tr><th>Código</th><th>Categoria</th><th>Severidade</th><th>Operação</th><th>Descrição</th><th>Situação</th><th /></tr></thead>
              <tbody>
                {(regras ?? []).map((r) => (
                  <tr key={r.id} className={r.ativo ? '' : 'muted'}>
                    <td className="mono">{r.codigo}</td><td>{r.categoria}</td>
                    <td><span className={`tag ${r.severidade === 'erro' ? 'err' : 'warn'}`}>{r.severidade}</span></td>
                    <td className="mono">{r.operacao}</td><td>{r.descricao}</td><td>{r.ativo ? 'Ativa' : 'Inativa'}</td>
                    <td className="go-acoes">
                      <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditandoRegra(r)}>
                        <Pencil size={13} strokeWidth={1.75} aria-hidden /></button>
                      <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void excluirRegra(r)}>
                        <Trash2 size={13} strokeWidth={1.75} aria-hidden /></button>
                    </td>
                  </tr>
                ))}
                {regras && !regras.length && <tr><td className="empty-cell" colSpan={7}>Nenhuma regra cadastrada.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {editandoTipo && (
        <EditorTipoDocumento modeloId={modelo.id} alvo={editandoTipo === 'novo' ? null : editandoTipo} onFechar={() => setEditandoTipo(null)}
          onSalvo={() => { setEditandoTipo(null); carregar(); toast('Tipo de documento salvo.', 'ok'); }} />
      )}
      {editandoRegra && (
        <EditorRegra modeloId={modelo.id} alvo={editandoRegra === 'novo' ? null : editandoRegra} onFechar={() => setEditandoRegra(null)}
          onSalvo={() => { setEditandoRegra(null); carregar(); toast('Regra salva.', 'ok'); }} />
      )}
    </Modal>
  );
}

// Dados de apoio do motor de validação do MIT que mudam com o uso (código novo, prazo do mês) — diferente
// das abas acima, que cadastram os tipos de documento e as regras em si.
function AbaCodigosMit() {
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [itens, setItens] = useState<MitCodigo[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [editando, setEditando] = useState<MitCodigo | 'novo' | null>(null);

  const carregar = () => validacaoApi.mitCodigos().then((l) => { setItens(l); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
  useEffect(() => { carregar(); }, []);

  const excluir = async (id: number) => {
    if (!window.confirm('Excluir este código?')) return;
    try {
      await validacaoApi.excluirMitCodigo(id);
      carregar(); toast('Código excluído.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <div className="section-gap">
      <div className="row spread">
        <div className="hint go-ajuda">Significado dos códigos usados pelo MIT (ex.: formaTributacao=1 é "Real Trimestral"). Código não
          cadastrado vira alerta na validação ("código não mapeado"), nunca é presumido.</div>
        <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setEditando('novo')}>
          <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar
        </button>
      </div>
      {erro && <div className="notice err section-gap">{erro}</div>}
      <div className="twrap tall section-gap">
        <table className="t">
          <thead><tr><th>Campo</th><th>Código</th><th>Significado</th><th>Regime relacionado</th><th>Situação</th><th /></tr></thead>
          <tbody>
            {(itens ?? []).map((c) => (
              <tr key={c.id} className={c.ativo ? '' : 'muted'}>
                <td className="mono">{c.campo}</td><td className="mono">{c.codigo}</td><td>{c.significado}</td>
                <td>{c.regimeRelacionado || <span className="hint">—</span>}</td><td>{c.ativo ? 'Ativo' : 'Inativo'}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditando(c)}>
                    <Pencil size={13} strokeWidth={1.75} aria-hidden /></button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void excluir(c.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden /></button>
                </td>
              </tr>
            ))}
            {itens && !itens.length && <tr><td className="empty-cell" colSpan={6}>Nenhum código cadastrado.</td></tr>}
          </tbody>
        </table>
      </div>
      {editando && (
        <EditorCodigoMit alvo={editando === 'novo' ? null : editando} onFechar={() => setEditando(null)}
          onSalvo={() => { setEditando(null); carregar(); toast('Código salvo.', 'ok'); }} />
      )}
    </div>
  );
}

function EditorCodigoMit({ alvo, onFechar, onSalvo }: { alvo: MitCodigo | null; onFechar: () => void; onSalvo: () => void }) {
  const { toast } = useToast();
  const [v, setV] = useState<MitCodigoIn>(() => ({
    campo: alvo?.campo ?? 'formaTributacao', codigo: alvo?.codigo ?? '', significado: alvo?.significado ?? '',
    regimeRelacionado: alvo?.regimeRelacionado ?? '', ativo: alvo?.ativo ?? true,
  }));
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await validacaoApi.gravarMitCodigo(alvo?.id ?? null, v);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Cadastrar'} · Código MIT`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field"><label htmlFor="mc-campo">Campo *</label>
          <select id="mc-campo" className="select" value={v.campo} disabled={!!alvo} onChange={(e) => setV({ ...v, campo: e.target.value as CampoMitCodigo })}>
            {CAMPOS_MIT_CODIGO.map((c) => <option key={c} value={c}>{c}</option>)}
          </select></div>
        <div className="field"><label htmlFor="mc-codigo">Código *</label>
          <input id="mc-codigo" className="input" value={v.codigo} disabled={!!alvo} onChange={(e) => setV({ ...v, codigo: e.target.value })} /></div>
        <div className="field go-largo"><label htmlFor="mc-significado">Significado *</label>
          <input id="mc-significado" className="input" value={v.significado} onChange={(e) => setV({ ...v, significado: e.target.value })} /></div>
        <div className="field"><label htmlFor="mc-regime">Regime relacionado (opcional)</label>
          <input id="mc-regime" className="input" placeholder="ex.: Lucro Real" value={v.regimeRelacionado}
            onChange={(e) => setV({ ...v, regimeRelacionado: e.target.value })} />
          <div className="hint">Só usado por formaTributacao, para comparar com o regime cadastrado da empresa (D1).</div></div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.ativo} onChange={(e) => setV({ ...v, ativo: e.target.checked })} /> Ativo</label></div>
      </div>
    </Modal>
  );
}

// Catálogo global (não por empresa) do código de receita esperado por tributo/regime — checagem secundária
// do MIT (o código declarado no débito batendo com o esperado pela parametrização tributária da empresa).
// Combinação sem linha aqui (ex. Simples Nacional, PIS/COFINS misto) é proposital: a checagem vira "não
// verificado", nunca falha sozinha por falta de cadastro.
function AbaCodigosReceita() {
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [itens, setItens] = useState<CodigoReceita[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [editando, setEditando] = useState<CodigoReceita | 'novo' | null>(null);

  const carregar = () => catalogoApi.codigosReceita().then((l) => { setItens(l); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
  useEffect(() => { carregar(); }, []);

  const excluir = async (id: number) => {
    if (!window.confirm('Excluir este código de receita?')) return;
    try {
      await catalogoApi.excluirCodigoReceita(id);
      carregar(); toast('Código de receita excluído.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <div className="section-gap">
      <div className="row spread">
        <div className="hint go-ajuda">Código de receita esperado por tributo e regime — a checagem secundária do MIT compara com o código
          declarado no débito. Sem linha para a combinação (ex.: Simples Nacional), a checagem só vira "não verificado".</div>
        <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setEditando('novo')}>
          <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar
        </button>
      </div>
      {erro && <div className="notice err section-gap">{erro}</div>}
      <div className="twrap tall section-gap">
        <table className="t">
          <thead><tr><th>Tributo</th><th>Tributação do lucro</th><th>Enquadramento</th><th>Momento</th><th>Regime PIS/COFINS</th>
            <th>Código</th><th>Vigência</th><th>Situação</th><th /></tr></thead>
          <tbody>
            {(itens ?? []).map((c) => (
              <tr key={c.id} className={c.ativo ? '' : 'muted'}>
                <td>{c.tributo}</td>
                <td>{c.tributacaoLucro ? ROTULO_TRIBUTACAO_LUCRO[c.tributacaoLucro] : <span className="hint">—</span>}</td>
                <td>{ROTULO_ENQUADRAMENTO_LUCRO_REAL[c.enquadramentoLucroReal]}</td>
                <td>{ROTULO_MOMENTO_APURACAO[c.momentoApuracao]}</td>
                <td>{c.regimePisCofins ? ROTULO_REGIME_PIS_COFINS[c.regimePisCofins] : <span className="hint">—</span>}</td>
                <td className="mono">{c.codigo}</td>
                <td>{c.vigenciaInicio}{c.vigenciaFim ? ` a ${c.vigenciaFim}` : ''}</td>
                <td>{c.ativo ? 'Ativo' : 'Inativo'}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditando(c)}>
                    <Pencil size={13} strokeWidth={1.75} aria-hidden /></button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void excluir(c.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden /></button>
                </td>
              </tr>
            ))}
            {itens && !itens.length && <tr><td className="empty-cell" colSpan={9}>Nenhum código de receita cadastrado.</td></tr>}
          </tbody>
        </table>
      </div>
      {editando && (
        <EditorCodigoReceita alvo={editando === 'novo' ? null : editando} onFechar={() => setEditando(null)}
          onSalvo={() => { setEditando(null); carregar(); toast('Código de receita salvo.', 'ok'); }} />
      )}
    </div>
  );
}

function EditorCodigoReceita({ alvo, onFechar, onSalvo }: { alvo: CodigoReceita | null; onFechar: () => void; onSalvo: () => void }) {
  const { toast } = useToast();
  const [v, setV] = useState<CodigoReceitaIn>(() => ({
    tributo: alvo?.tributo ?? 'IRPJ', tributacaoLucro: alvo?.tributacaoLucro ?? '',
    enquadramentoLucroReal: alvo?.enquadramentoLucroReal ?? '', momentoApuracao: alvo?.momentoApuracao ?? '',
    regimePisCofins: alvo?.regimePisCofins ?? '', codigo: alvo?.codigo ?? '',
    vigenciaInicio: alvo?.vigenciaInicio ?? '2025-01', vigenciaFim: alvo?.vigenciaFim ?? '', ativo: alvo?.ativo ?? true,
  }));
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await catalogoApi.gravarCodigoReceita(alvo?.id ?? null, v);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Cadastrar'} · Código de receita`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field"><label htmlFor="cr-tributo">Tributo *</label>
          <select id="cr-tributo" className="select" value={v.tributo} onChange={(e) => setV({ ...v, tributo: e.target.value as TributoReceita })}>
            {TRIBUTOS_RECEITA.map((t) => <option key={t} value={t}>{t}</option>)}
          </select></div>
        <div className="field"><label htmlFor="cr-codigo">Código *</label>
          <input id="cr-codigo" className="input" value={v.codigo} onChange={(e) => setV({ ...v, codigo: e.target.value })} /></div>
        <div className="field"><label htmlFor="cr-tl">Tributação do lucro</label>
          <select id="cr-tl" className="select" value={v.tributacaoLucro}
            onChange={(e) => setV({ ...v, tributacaoLucro: e.target.value as TributacaoLucro | '' })}>
            <option value="">(não se aplica — ex.: PIS/COFINS)</option>
            {TRIBUTACOES_LUCRO.map((t) => <option key={t} value={t}>{ROTULO_TRIBUTACAO_LUCRO[t]}</option>)}
          </select></div>
        <div className="field"><label htmlFor="cr-enq">Enquadramento (Real)</label>
          <select id="cr-enq" className="select" value={v.enquadramentoLucroReal}
            onChange={(e) => setV({ ...v, enquadramentoLucroReal: e.target.value as EnquadramentoLucroReal })}>
            {ENQUADRAMENTOS_LUCRO_REAL.map((o) => <option key={o} value={o}>{ROTULO_ENQUADRAMENTO_LUCRO_REAL[o]}</option>)}
          </select></div>
        <div className="field"><label htmlFor="cr-momento">Momento (Real Anual)</label>
          <select id="cr-momento" className="select" value={v.momentoApuracao}
            onChange={(e) => setV({ ...v, momentoApuracao: e.target.value as MomentoApuracao })}>
            {MOMENTOS_APURACAO.map((o) => <option key={o} value={o}>{ROTULO_MOMENTO_APURACAO[o]}</option>)}
          </select></div>
        <div className="field"><label htmlFor="cr-pc">Regime PIS/COFINS</label>
          <select id="cr-pc" className="select" value={v.regimePisCofins}
            onChange={(e) => setV({ ...v, regimePisCofins: e.target.value as RegimePisCofins | '' })}>
            <option value="">(não se aplica — ex.: IRPJ/CSLL)</option>
            {REGIMES_PIS_COFINS.map((r) => <option key={r} value={r}>{ROTULO_REGIME_PIS_COFINS[r]}</option>)}
          </select></div>
        <div className="field"><label htmlFor="cr-vi">Vigência início (AAAA-MM)</label>
          <input id="cr-vi" className="input" placeholder="2025-01" value={v.vigenciaInicio}
            onChange={(e) => setV({ ...v, vigenciaInicio: e.target.value })} /></div>
        <div className="field"><label htmlFor="cr-vf">Vigência fim (opcional)</label>
          <input id="cr-vf" className="input" placeholder="AAAA-MM" value={v.vigenciaFim}
            onChange={(e) => setV({ ...v, vigenciaFim: e.target.value })} /></div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.ativo} onChange={(e) => setV({ ...v, ativo: e.target.checked })} /> Ativo</label></div>
      </div>
    </Modal>
  );
}

// Catálogo global (não por empresa) de prefeituras — alimenta o checklist de modelos com `checklistPrefeituras`
// (ex.: Encerramento de ISS): uma linha por prefeitura ativa, marcada manualmente todo mês conforme movimentou.
function AbaPrefeituras() {
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [itens, setItens] = useState<Prefeitura[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [editando, setEditando] = useState<Prefeitura | 'novo' | null>(null);

  const carregar = () => catalogoApi.prefeituras().then((l) => { setItens(l); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
  useEffect(() => { carregar(); }, []);

  const excluir = async (id: number) => {
    if (!window.confirm('Excluir esta prefeitura?')) return;
    try {
      await catalogoApi.excluirPrefeitura(id);
      carregar(); toast('Prefeitura excluída.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <div className="section-gap">
      <div className="row spread">
        <div className="hint go-ajuda">Prefeituras ativas viram uma linha no checklist de cada ocorrência — marque manualmente
          quais movimentaram no mês. Para parar de aparecer em ocorrências novas, desative em vez de excluir.</div>
        <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setEditando('novo')}>
          <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar
        </button>
      </div>
      {erro && <div className="notice err section-gap">{erro}</div>}
      <div className="twrap tall section-gap">
        <table className="t">
          <thead><tr><th>Nome</th><th>UF</th><th>Situação</th><th /></tr></thead>
          <tbody>
            {(itens ?? []).map((p) => (
              <tr key={p.id} className={p.ativa ? '' : 'muted'}>
                <td className="go-titulo">{p.nome}</td>
                <td className="mono">{p.uf}</td>
                <td>{p.ativa ? 'Ativa' : 'Inativa'}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditando(p)}>
                    <Pencil size={13} strokeWidth={1.75} aria-hidden /></button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void excluir(p.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden /></button>
                </td>
              </tr>
            ))}
            {itens && !itens.length && <tr><td className="empty-cell" colSpan={4}>Nenhuma prefeitura cadastrada.</td></tr>}
          </tbody>
        </table>
      </div>
      {editando && (
        <EditorPrefeitura alvo={editando === 'novo' ? null : editando} onFechar={() => setEditando(null)}
          onSalvo={() => { setEditando(null); carregar(); toast('Prefeitura salva.', 'ok'); }} />
      )}
    </div>
  );
}

function EditorPrefeitura({ alvo, onFechar, onSalvo }: { alvo: Prefeitura | null; onFechar: () => void; onSalvo: () => void }) {
  const { toast } = useToast();
  const [v, setV] = useState<PrefeituraIn>(() => ({ nome: alvo?.nome ?? '', uf: alvo?.uf ?? '', ativa: alvo?.ativa ?? true }));
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await catalogoApi.gravarPrefeitura(alvo?.id ?? null, v);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Cadastrar'} · Prefeitura`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || !v.nome}
            onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo"><label htmlFor="pref-nome">Nome *</label>
          <input id="pref-nome" className="input" value={v.nome} onChange={(e) => setV({ ...v, nome: e.target.value })} /></div>
        <div className="field narrow"><label htmlFor="pref-uf">UF</label>
          <input id="pref-uf" className="input" maxLength={2} value={v.uf} onChange={(e) => setV({ ...v, uf: e.target.value.toUpperCase() })} /></div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.ativa} onChange={(e) => setV({ ...v, ativa: e.target.checked })} /> Ativa</label></div>
      </div>
    </Modal>
  );
}

function AbaPrazosMit() {
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [itens, setItens] = useState<MitPrazo[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [editando, setEditando] = useState<MitPrazo | 'novo' | null>(null);

  const carregar = () => validacaoApi.mitPrazos().then((l) => { setItens(l); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
  useEffect(() => { carregar(); }, []);

  const excluir = async (id: number) => {
    if (!window.confirm('Excluir este prazo?')) return;
    try {
      await validacaoApi.excluirMitPrazo(id);
      carregar(); toast('Prazo excluído.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <div className="section-gap">
      <div className="row spread">
        <div className="hint go-ajuda">Dia-limite do encerramento do MIT por competência (interno e legal). Sem prazo cadastrado para o mês, a
          checagem de prazo fica "não verificado".</div>
        <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setEditando('novo')}>
          <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar
        </button>
      </div>
      {erro && <div className="notice err section-gap">{erro}</div>}
      <div className="twrap tall section-gap">
        <table className="t">
          <thead><tr><th>Competência</th><th>Dia-limite interno</th><th>Dia-limite legal</th><th /></tr></thead>
          <tbody>
            {(itens ?? []).map((p) => (
              <tr key={p.id}>
                <td>{p.competencia}</td><td>{p.diaLimiteInterno ?? <span className="hint">—</span>}</td>
                <td>{p.diaLimiteLegal ?? <span className="hint">—</span>}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditando(p)}>
                    <Pencil size={13} strokeWidth={1.75} aria-hidden /></button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void excluir(p.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden /></button>
                </td>
              </tr>
            ))}
            {itens && !itens.length && <tr><td className="empty-cell" colSpan={4}>Nenhum prazo cadastrado.</td></tr>}
          </tbody>
        </table>
      </div>
      {editando && (
        <EditorPrazoMit alvo={editando === 'novo' ? null : editando} onFechar={() => setEditando(null)}
          onSalvo={() => { setEditando(null); carregar(); toast('Prazo salvo.', 'ok'); }} />
      )}
    </div>
  );
}

function EditorPrazoMit({ alvo, onFechar, onSalvo }: { alvo: MitPrazo | null; onFechar: () => void; onSalvo: () => void }) {
  const { toast } = useToast();
  const [v, setV] = useState<MitPrazoIn>(() => ({
    competencia: alvo?.competencia ?? '', diaLimiteInterno: alvo?.diaLimiteInterno ?? null, diaLimiteLegal: alvo?.diaLimiteLegal ?? null,
  }));
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await validacaoApi.gravarMitPrazo(alvo?.id ?? null, v);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Cadastrar'} · Prazo do MIT`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field"><label htmlFor="mp-competencia">Competência * (AAAA-MM)</label>
          <input id="mp-competencia" className="input" type="month" value={v.competencia} disabled={!!alvo}
            onChange={(e) => setV({ ...v, competencia: e.target.value })} /></div>
        <div className="field narrow"><label htmlFor="mp-interno">Dia-limite interno</label>
          <input id="mp-interno" className="input" type="number" min={1} max={31} value={v.diaLimiteInterno ?? ''}
            onChange={(e) => setV({ ...v, diaLimiteInterno: e.target.value ? Number(e.target.value) : null })} /></div>
        <div className="field narrow"><label htmlFor="mp-legal">Dia-limite legal</label>
          <input id="mp-legal" className="input" type="number" min={1} max={31} value={v.diaLimiteLegal ?? ''}
            onChange={(e) => setV({ ...v, diaLimiteLegal: e.target.value ? Number(e.target.value) : null })} /></div>
      </div>
    </Modal>
  );
}

function campoVazio(ordem: number): TipoDocumentoCampoIn {
  return {
    campo: '', rotulo: '', tipoDado: 'texto', xpath: '', repeticaoXpath: '', rotuloAncora: '', captura: '',
    area: null, pagina: null, ordem,
  };
}

function EditorTipoDocumento({ modeloId, alvo, onFechar, onSalvo }: {
  modeloId: number; alvo: TipoDocumento | null; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [v, setV] = useState<TipoDocumentoIn>(() => (alvo
    ? {
        codigo: alvo.codigo, nome: alvo.nome, formato: alvo.formato, obrigatorio: alvo.obrigatorio, ativo: alvo.ativo,
        campos: alvo.campos.map((c) => ({
          campo: c.campo, rotulo: c.rotulo, tipoDado: c.tipoDado, xpath: c.xpath, repeticaoXpath: c.repeticaoXpath,
          rotuloAncora: c.rotuloAncora, captura: c.captura, area: c.area, pagina: c.pagina, ordem: c.ordem,
        })),
      }
    : { codigo: '', nome: '', formato: 'xml', obrigatorio: true, ativo: true, campos: [] }));
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await validacaoApi.gravarTipoDocumento(modeloId, alvo?.id ?? null, v);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  const mudarCampo = (i: number, patch: Partial<TipoDocumentoCampoIn>) =>
    setV({ ...v, campos: v.campos.map((c, j) => (j === i ? { ...c, ...patch } : c)) });
  const [mapeandoIndice, setMapeandoIndice] = useState<number | null>(null);

  return (
    <Modal aberto largo titulo={`${alvo ? 'Editar' : 'Cadastrar'} · Tipo de documento`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field"><label htmlFor="td-codigo">Código *</label>
          <input id="td-codigo" className="input" value={v.codigo} disabled={!!alvo} onChange={(e) => setV({ ...v, codigo: e.target.value })} /></div>
        <div className="field go-largo"><label htmlFor="td-nome">Nome *</label>
          <input id="td-nome" className="input" value={v.nome} onChange={(e) => setV({ ...v, nome: e.target.value })} /></div>
        <div className="field narrow"><label htmlFor="td-formato">Formato *</label>
          <select id="td-formato" className="select" value={v.formato} onChange={(e) => setV({ ...v, formato: e.target.value as FormatoDocumento })}>
            {FORMATOS_DOCUMENTO.map((f) => <option key={f} value={f}>{f.toUpperCase()}</option>)}
          </select></div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.obrigatorio}
          onChange={(e) => setV({ ...v, obrigatorio: e.target.checked })} /> Obrigatório</label></div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.ativo}
          onChange={(e) => setV({ ...v, ativo: e.target.checked })} /> Ativo</label></div>
      </div>

      <div className="section-gap">
        <label>Campos a extrair</label>
        <div className="hint">
          XML: preencha o xpath (e repetição-xpath para listas, ex. "DebitosApurados/DebitoApurado"). PDF: preencha o
          rótulo-âncora (texto de referência no documento) e onde capturar o valor em relação a ele.
        </div>
        <div className="stack section-gap">
          {v.campos.map((c, i) => (
            <div key={i} className="card tight">
              <div className="row spread">
                <div className="fields go-form" style={{ flex: 1 }}>
                  <div className="field narrow"><label htmlFor={`tdc-campo-${i}`}>Campo (nome lógico) *</label>
                    <input id={`tdc-campo-${i}`} className="input" value={c.campo} onChange={(e) => mudarCampo(i, { campo: e.target.value })} /></div>
                  <div className="field"><label htmlFor={`tdc-rotulo-${i}`}>Rótulo</label>
                    <input id={`tdc-rotulo-${i}`} className="input" value={c.rotulo} onChange={(e) => mudarCampo(i, { rotulo: e.target.value })} /></div>
                  <div className="field narrow"><label htmlFor={`tdc-tipo-${i}`}>Tipo de dado *</label>
                    <select id={`tdc-tipo-${i}`} className="select" value={c.tipoDado} onChange={(e) => mudarCampo(i, { tipoDado: e.target.value as TipoDado })}>
                      {TIPOS_DADO.map((td) => <option key={td} value={td}>{td}</option>)}
                    </select></div>
                  <div className="field narrow"><label htmlFor={`tdc-ordem-${i}`}>Ordem</label>
                    <input id={`tdc-ordem-${i}`} className="input" type="number" value={c.ordem} onChange={(e) => mudarCampo(i, { ordem: Number(e.target.value) })} /></div>
                  <div className="field go-largo">
                    <button type="button" className="btn small" onClick={() => setMapeandoIndice(i)}>
                      <MapPin size={13} strokeWidth={1.75} aria-hidden /> Mapear no documento de exemplo
                    </button>
                  </div>

                  <div className="field go-largo"><label htmlFor={`tdc-xpath-${i}`}>XPath (XML)</label>
                    <input id={`tdc-xpath-${i}`} className="input" value={c.xpath} onChange={(e) => mudarCampo(i, { xpath: e.target.value })} /></div>
                  <div className="field go-largo"><label htmlFor={`tdc-repxpath-${i}`}>Repetição-XPath (XML, listas)</label>
                    <input id={`tdc-repxpath-${i}`} className="input" value={c.repeticaoXpath} onChange={(e) => mudarCampo(i, { repeticaoXpath: e.target.value })} /></div>

                  <div className="field go-largo"><label htmlFor={`tdc-ancora-${i}`}>Rótulo-âncora (PDF)</label>
                    <input id={`tdc-ancora-${i}`} className="input" value={c.rotuloAncora} onChange={(e) => mudarCampo(i, { rotuloAncora: e.target.value })} /></div>
                  <div className="field narrow"><label htmlFor={`tdc-captura-${i}`}>Captura (PDF)</label>
                    <select id={`tdc-captura-${i}`} className="select" value={c.captura} onChange={(e) => mudarCampo(i, { captura: e.target.value as Captura })}>
                      {CAPTURAS.map((cp) => <option key={cp} value={cp}>{ROTULO_CAPTURA[cp]}</option>)}
                    </select></div>
                  <div className="field narrow"><label htmlFor={`tdc-pagina-${i}`}>Página (PDF, opcional)</label>
                    <input id={`tdc-pagina-${i}`} className="input" type="number" min={1} value={c.pagina ?? ''}
                      onChange={(e) => mudarCampo(i, { pagina: e.target.value ? Number(e.target.value) : null })} /></div>
                </div>
                <button type="button" className="btn icon ghost" aria-label="Remover campo"
                  onClick={() => setV({ ...v, campos: v.campos.filter((_, j) => j !== i) })}>
                  <X size={14} strokeWidth={1.75} aria-hidden />
                </button>
              </div>
            </div>
          ))}
          <button type="button" className="btn small ghost" onClick={() => setV({ ...v, campos: [...v.campos, campoVazio(v.campos.length)] })}>
            <Plus size={13} strokeWidth={1.75} aria-hidden /> Adicionar campo
          </button>
        </div>
      </div>
      {mapeandoIndice !== null && (
        <MapeadorDocumento formato={v.formato} tipoDado={v.campos[mapeandoIndice].tipoDado} tipoDocumentoCodigo={v.codigo}
          onFechar={() => setMapeandoIndice(null)}
          onConfirmar={(r) => { mudarCampo(mapeandoIndice, r); setMapeandoIndice(null); }} />
      )}
    </Modal>
  );
}

function EditorRegra({ modeloId, alvo, onFechar, onSalvo }: {
  modeloId: number; alvo: RegraValidacao | null; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [v, setV] = useState(() => (alvo
    ? {
        codigo: alvo.codigo, categoria: alvo.categoria, descricao: alvo.descricao, severidade: alvo.severidade,
        operacao: alvo.operacao, ordem: alvo.ordem, ativo: alvo.ativo,
      }
    : { codigo: '', categoria: '', descricao: '', severidade: 'erro' as Severidade, operacao: 'manual_necessario' as Operacao, ordem: 0, ativo: true }));
  const [parametrosTexto, setParametrosTexto] = useState(() => JSON.stringify(alvo?.parametros ?? {}, null, 2));
  const [erroParametros, setErroParametros] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    let parametros: Record<string, unknown>;
    try {
      parametros = JSON.parse(parametrosTexto || '{}');
    } catch {
      setErroParametros('Parâmetros inválidos: não é um JSON válido.');
      return;
    }
    setErroParametros(null);
    setSalvando(true);
    const b: RegraValidacaoIn = { ...v, parametros };
    try {
      await validacaoApi.gravarRegra(modeloId, alvo?.id ?? null, b);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Cadastrar'} · Regra de validação`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field narrow"><label htmlFor="rv-codigo">Código *</label>
          <input id="rv-codigo" className="input" value={v.codigo} disabled={!!alvo} onChange={(e) => setV({ ...v, codigo: e.target.value })} /></div>
        <div className="field narrow"><label htmlFor="rv-categoria">Categoria</label>
          <input id="rv-categoria" className="input" maxLength={1} value={v.categoria} onChange={(e) => setV({ ...v, categoria: e.target.value })} /></div>
        <div className="field narrow"><label htmlFor="rv-severidade">Severidade *</label>
          <select id="rv-severidade" className="select" value={v.severidade} onChange={(e) => setV({ ...v, severidade: e.target.value as Severidade })}>
            {SEVERIDADES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select></div>
        <div className="field narrow"><label htmlFor="rv-ordem">Ordem</label>
          <input id="rv-ordem" className="input" type="number" value={v.ordem} onChange={(e) => setV({ ...v, ordem: Number(e.target.value) })} /></div>
        <div className="field go-largo"><label htmlFor="rv-operacao">Operação *</label>
          <select id="rv-operacao" className="select" value={v.operacao} onChange={(e) => setV({ ...v, operacao: e.target.value as Operacao })}>
            {OPERACOES.map((o) => <option key={o} value={o}>{o}</option>)}
          </select></div>
        <div className="field go-largo"><label htmlFor="rv-descricao">Descrição *</label>
          <textarea id="rv-descricao" className="input" rows={2} value={v.descricao} onChange={(e) => setV({ ...v, descricao: e.target.value })} /></div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.ativo}
          onChange={(e) => setV({ ...v, ativo: e.target.checked })} /> Ativa</label></div>
        <div className="field go-largo"><label htmlFor="rv-parametros">Parâmetros (JSON)</label>
          <textarea id="rv-parametros" className="input mono" rows={8} value={parametrosTexto} onChange={(e) => setParametrosTexto(e.target.value)} />
          <div className="hint">Campos esperados variam por operação (ex.: referência a documento/campo, tolerância, mensagem de orientação).</div>
          {erroParametros && <div className="notice err">{erroParametros}</div>}
        </div>
      </div>
    </Modal>
  );
}

/** Cache simples em módulo (evita refazer a chamada a cada abertura do editor na mesma sessão da página). */
let _cache: AtivModelo[] = [];
function useGestaoCatalogoCache(): AtivModelo[] {
  const [, forcar] = useState(0);
  useEffect(() => {
    if (_cache.length) return;
    catalogoApi.modelos().then((m) => { _cache = m; forcar((n) => n + 1); }).catch(() => undefined);
  }, []);
  return _cache;
}
