/**
 * Utilitários › Gestão Operacional › Catálogo de atividades (Planejamento de Atividades, Fase 1): atividade
 * canônica reutilizável (não uma execução) — periodicidade, regra de prazo interno (obrigatória) e legal
 * (opcional, podendo ser explicitamente «nenhum»), calendário, responsável/revisor padrão, revisão/evidência
 * obrigatória, checklist, dependências e vínculo com o módulo legado que esta atividade representa, se houver.
 */
import { useEffect, useState } from 'react';
import { Eye, Pencil, Plus, Search, Trash2, X } from 'lucide-react';
import { ComboBox, Modal, MultiSelect, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import { useGestao } from '../GestaoContext';
import EditorRegraVencimento from '../components/EditorRegraVencimento';
import { useListaCombo } from '../hooks/useListaCombo';
import {
  ROTULO_PERIODICIDADE, ROTULO_VINCULO_LEGADO, PERIODICIDADES_CANONICAS, descreverRegra, regraPadrao,
  type AtivModelo, type AtivModeloIn, type PreVisualizacaoOcorrencia, type RegraVencimento, type VinculoModuloLegado,
} from '../core/tiposPlanejamento';
import { catalogoApi, mensagemErro } from '../services/catalogoApi';

const VINCULOS: VinculoModuloLegado[] = ['', 'balancete', 'certificado', 'atividade_fiscal', 'processo_tramita', 'intimacao'];

function vazio(): AtivModeloIn {
  return {
    nome: '', descricao: '', departamento: '', tipo: 'interna', periodicidade: 'mensal',
    regraInterna: regraPadrao('dia_util_mes'), regraLegal: null, deslocamentoMesLegal: 0, deslocamentoMesInterno: 0,
    calendarioInternoId: null, calendarioLegalId: null,
    responsavelPadrao: '', revisorPadrao: '', revisaoObrigatoria: false, evidenciaObrigatoria: false,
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

  const carregar = () => {
    catalogoApi.modelos().then((m) => { setLista(m); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
  };
  useEffect(() => { carregar(); }, []);

  const termo = busca.trim().toLowerCase();
  const filtrados = (lista ?? []).filter((m) => !termo || `${m.codigo} ${m.nome} ${m.departamento}`.toLowerCase().includes(termo));

  return (
    <div className="stack go">
      <div className="card">
        <div className="row spread">
          <div className="hint go-ajuda">
            Catálogo canônico de atividades (modelo reutilizável, não uma execução): periodicidade, prazo interno e legal,
            calendário, responsável/revisor padrão e vínculo com o módulo legado, se esta atividade já existir lá.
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

  const excluir = async () => {
    if (!alvo || !window.confirm('Excluir esta atividade do catálogo?')) return;
    setSalvando(true);
    try {
      await catalogoApi.excluirModelo(alvo.id);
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
          {alvo && <button type="button" className="btn danger" disabled={salvando} onClick={() => { void excluir(); }}>
            <Trash2 size={14} strokeWidth={1.75} aria-hidden /> Excluir
          </button>}
          <span className="go-espaco" />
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
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.ativo}
          onChange={(e) => setV({ ...v, ativo: e.target.checked })} /> Ativa</label></div>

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
