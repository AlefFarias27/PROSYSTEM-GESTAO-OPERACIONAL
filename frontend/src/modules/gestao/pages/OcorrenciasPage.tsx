/**
 * Gestão Operacional › Atividades e ocorrências (Planejamento de Atividades, Fase 4): tarefas criadas na
 * liberação do Planejamento mensal. Atraso é calculado pela API a cada leitura, nunca um status gravado.
 * Conclusão é bloqueada por dependência obrigatória, checklist obrigatório, evidência obrigatória e revisão
 * obrigatória — a tela só mostra o motivo que a API devolve quando a tentativa falha.
 */
import { useEffect, useMemo, useState } from 'react';
import { Link2, Plus, Search } from 'lucide-react';
import { Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import { useGestao } from '../GestaoContext';
import StatusOcorrenciaTag from '../components/StatusOcorrenciaTag';
import {
  ROTULO_MODULO_LEGADO, ROTULO_SITUACAO_OCORRENCIA, SITUACOES_OCORRENCIA, type ModuloLegado, type Ocorrencia,
  type SituacaoOcorrencia,
} from '../core/tiposPlanejamento';
import { mensagemErro, ocorrenciasApi } from '../services/catalogoApi';

export default function OcorrenciasPage() {
  const { contexto, escopo, nomeEmpresa, nomeUsuario } = useGestao();
  const [lista, setLista] = useState<Ocorrencia[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [aberta, setAberta] = useState<Ocorrencia | null>(null);
  const [empresa, setEmpresa] = useState('');
  const [competencia, setCompetencia] = useState('');
  const [situacao, setSituacao] = useState('');
  const [somenteAtrasadas, setSomenteAtrasadas] = useState(false);
  const [busca, setBusca] = useState('');

  const carregar = () => {
    ocorrenciasApi.listar(escopo).then((l) => { setLista(l); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
  };
  useEffect(() => { carregar(); }, [escopo]); // eslint-disable-line react-hooks/exhaustive-deps

  const competencias = useMemo(
    () => [...new Set((lista ?? []).map((o) => o.competenciaReferencia))].sort().reverse(),
    [lista],
  );
  const termo = busca.trim().toLowerCase();
  const filtradas = (lista ?? []).filter((o) => (
    (!empresa || o.empresa === empresa)
    && (!competencia || o.competenciaReferencia === competencia)
    && (!situacao || o.situacao === situacao)
    && (!somenteAtrasadas || o.atrasada)
    && (!termo || [o.modeloNome, nomeEmpresa(o.empresa, o.empresaNome), nomeUsuario(o.responsavel)].join(' ').toLowerCase().includes(termo))
  ));

  return (
    <div className="stack go">
      <div className="filters go-filtros filtros-tela">
        <div className="field">
          <label htmlFor="oc-f-emp">Empresa</label>
          <select id="oc-f-emp" className="select" value={empresa} onChange={(e) => setEmpresa(e.target.value)}>
            <option value="">Todas</option>
            {(contexto?.empresas ?? []).map((e) => <option key={e.chave} value={e.chave}>{e.nome}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="oc-f-comp">Competência</label>
          <select id="oc-f-comp" className="select" value={competencia} onChange={(e) => setCompetencia(e.target.value)}>
            <option value="">Todas</option>
            {competencias.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="oc-f-sit">Situação</label>
          <select id="oc-f-sit" className="select" value={situacao} onChange={(e) => setSituacao(e.target.value)}>
            <option value="">Todas</option>
            {SITUACOES_OCORRENCIA.map((s) => <option key={s} value={s}>{ROTULO_SITUACAO_OCORRENCIA[s]}</option>)}
          </select>
        </div>
        <label className="go-check">
          <input type="checkbox" checked={somenteAtrasadas} onChange={(e) => setSomenteAtrasadas(e.target.checked)} /> Só em atraso
        </label>
        <div className="spacer" />
        <label className="go-busca-in">
          <Search size={14} strokeWidth={1.75} aria-hidden />
          <input className="input" type="search" placeholder="buscar atividade, empresa ou responsável" value={busca}
            onChange={(e) => setBusca(e.target.value)} aria-label="Buscar ocorrência" />
        </label>
      </div>
      <div className="card">
        {erro && <div className="notice err">{erro}</div>}
        <div className="twrap tall">
          <table className="t">
            <thead>
              <tr><th>Empresa</th><th>Atividade</th><th>Competência</th><th>Prazo interno</th><th>Responsável</th><th>Situação</th><th /></tr>
            </thead>
            <tbody>
              {filtradas.map((o) => (
                <tr key={o.id}>
                  <td className="go-emp">{nomeEmpresa(o.empresa, o.empresaNome)}</td>
                  <td className="go-titulo">{o.modeloNome}{o.vinculoModuloLegado && <span className="hint"> · vinculada ao legado</span>}</td>
                  <td>{o.competenciaReferencia}</td>
                  <td>{o.prazoInternoEfetivo}</td>
                  <td>{o.responsavel ? nomeUsuario(o.responsavel) : <span className="hint">sem responsável</span>}</td>
                  <td><StatusOcorrenciaTag s={o.situacao} atrasada={o.atrasada} /></td>
                  <td className="go-acoes">
                    <button type="button" className="btn small ghost" onClick={() => setAberta(o)}>Abrir</button>
                  </td>
                </tr>
              ))}
              {lista && !filtradas.length && <tr><td className="empty-cell" colSpan={7}>Nenhuma ocorrência encontrada.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
      {aberta && (
        <DetalheOcorrencia id={aberta.id} onFechar={() => setAberta(null)} onMudou={carregar} />
      )}
    </div>
  );
}

function DetalheOcorrencia({ id, onFechar, onMudou }: { id: number; onFechar: () => void; onMudou: () => void }) {
  const { contexto } = useGestao();
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [o, setO] = useState<Ocorrencia | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [novaSituacao, setNovaSituacao] = useState<SituacaoOcorrencia>('pendente');
  const [observacao, setObservacao] = useState('');
  const [evDescricao, setEvDescricao] = useState('');
  const [evReferencia, setEvReferencia] = useState('');
  const [predecessoraId, setPredecessoraId] = useState('');
  const [salvando, setSalvando] = useState(false);

  const carregar = () => {
    ocorrenciasApi.obter(id).then((r) => { setO(r); setNovaSituacao(r.situacao); setObservacao(r.observacao); setErro(null); })
      .catch((e) => setErro(mensagemErro(e)));
  };
  useEffect(() => { carregar(); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  const eu = contexto?.usuario ?? '';
  const souResponsavel = !!o && (contexto?.gestor || o.responsavel === eu);
  const souRevisor = !!o && (contexto?.gestor || o.revisor === eu);

  const salvarStatus = async () => {
    setSalvando(true);
    try {
      await ocorrenciasApi.transicionarStatus(id, { situacao: novaSituacao, observacao });
      carregar(); onMudou(); toast('Situação atualizada.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  const marcarChecklist = async (itemId: number, concluido: boolean) => {
    try {
      await ocorrenciasApi.marcarChecklist(id, itemId, concluido);
      carregar(); onMudou();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const iniciarChecklist = async (itemId: number) => {
    try {
      await ocorrenciasApi.iniciarChecklist(id, itemId);
      carregar(); onMudou();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const anexarEvidencia = async () => {
    if (!evDescricao.trim()) return;
    try {
      await ocorrenciasApi.anexarEvidencia(id, { descricao: evDescricao, referencia: evReferencia });
      setEvDescricao(''); setEvReferencia('');
      carregar(); onMudou(); toast('Evidência anexada.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const revisar = async (aceita: boolean) => {
    try {
      await ocorrenciasApi.revisar(id, { aceita, observacao: '' });
      carregar(); onMudou(); toast(aceita ? 'Revisão aceita.' : 'Revisão recusada.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const adicionarDependencia = async () => {
    const pid = Number(predecessoraId);
    if (!pid) return;
    try {
      await ocorrenciasApi.gravarDependencia(id, { predecessoraOcorrenciaId: pid, obrigatoria: true });
      setPredecessoraId('');
      carregar(); onMudou(); toast('Dependência adicionada.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  if (!o) {
    return (
      <Modal aberto titulo="Ocorrência" onFechar={onFechar} rodape={<button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
        {erro ? <div className="notice err">{erro}</div> : <div className="hint">Carregando…</div>}
      </Modal>
    );
  }

  return (
    <Modal aberto largo titulo={`${o.modeloNome} · ${o.empresaNome || o.empresa}`} onFechar={onFechar}
      sub={`Competência ${o.competenciaReferencia} · prazo interno ${o.prazoInternoEfetivo}${o.prazoLegalEfetivo ? ` · prazo legal ${o.prazoLegalEfetivo}` : ''}`}
      rodape={<button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
      <div className="stack">
        <div className="row spread">
          <StatusOcorrenciaTag s={o.situacao} atrasada={o.atrasada} />
          <span className="hint">Responsável: {o.responsavel || '—'} {o.revisor && `· Revisor: ${o.revisor}`}</span>
        </div>

        {o.vinculoModuloLegado && (
          <div className="notice">
            <Link2 size={13} strokeWidth={1.75} aria-hidden /> Vinculada ao legado ({ROTULO_MODULO_LEGADO[o.vinculoModuloLegado as ModuloLegado]}) —
            a conclusão é feita na tela original e reflete aqui automaticamente.
          </div>
        )}

        <div className="fields go-form">
          <div className="field"><label htmlFor="oc-situacao">Nova situação</label>
            <select id="oc-situacao" className="select" value={novaSituacao} disabled={!souResponsavel || !!o.vinculoModuloLegado}
              onChange={(e) => setNovaSituacao(e.target.value as SituacaoOcorrencia)}>
              {SITUACOES_OCORRENCIA.map((s) => <option key={s} value={s}>{ROTULO_SITUACAO_OCORRENCIA[s]}</option>)}
            </select></div>
          <div className="field go-largo"><label htmlFor="oc-obs">Observação</label>
            <input id="oc-obs" className="input" value={observacao} disabled={!souResponsavel || !!o.vinculoModuloLegado} onChange={(e) => setObservacao(e.target.value)} /></div>
        </div>
        <button type="button" className="btn primary small" disabled={!souResponsavel || !!o.vinculoModuloLegado || salvando} onClick={() => { void salvarStatus(); }}>
          {salvando ? 'Salvando…' : 'Salvar situação'}
        </button>

        {o.checklist.length > 0 && (
          <div className="section-gap">
            <div className="hint">Checklist</div>
            <div className="stack">
              {o.checklist.map((item) => (
                <div key={item.id} className="row">
                  <label className="go-check">
                    <input type="checkbox" checked={item.concluido} disabled={!souResponsavel || !!o.vinculoModuloLegado}
                      onChange={(e) => { void marcarChecklist(item.id, e.target.checked); }} />
                    {item.texto}{item.obrigatorio && <span className="hint"> · obrigatório</span>}
                    {item.iniciadoEm && <span className="hint"> · iniciado por {item.iniciadoPor}</span>}
                    {item.concluido && <span className="hint"> · concluído por {item.concluidoPor}</span>}
                  </label>
                  {!item.iniciadoEm && souResponsavel && !o.vinculoModuloLegado && (
                    <button type="button" className="btn small ghost" onClick={() => { void iniciarChecklist(item.id); }}>Iniciar</button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="section-gap">
          <div className="hint">Evidências {o.evidenciaObrigatoria && '(obrigatória para concluir)'}</div>
          <div className="stack">
            {o.evidencias.map((e) => (
              <div key={e.id} className="row">
                <span>{e.descricao}</span>
                {e.referencia && <a href={e.referencia} target="_blank" rel="noreferrer"><Link2 size={13} strokeWidth={1.75} aria-hidden /></a>}
                <span className="hint">{e.enviadoPor}</span>
              </div>
            ))}
          </div>
          {souResponsavel && (
            <div className="row section-gap">
              <input className="input" placeholder="Descrição" value={evDescricao} onChange={(e) => setEvDescricao(e.target.value)} />
              <input className="input" placeholder="Link (opcional)" value={evReferencia} onChange={(e) => setEvReferencia(e.target.value)} />
              <button type="button" className="btn small" onClick={() => { void anexarEvidencia(); }}>
                <Plus size={13} strokeWidth={1.75} aria-hidden /> Anexar
              </button>
            </div>
          )}
        </div>

        {o.revisaoObrigatoria && (
          <div className="section-gap">
            <div className="hint">Revisão — status: {o.revisaoStatus || 'pendente'}</div>
            {souRevisor && o.revisaoStatus !== 'aceita' && (
              <div className="row">
                <button type="button" className="btn small primary" onClick={() => { void revisar(true); }}>Aceitar</button>
                <button type="button" className="btn small ghost" onClick={() => { void revisar(false); }}>Recusar</button>
              </div>
            )}
          </div>
        )}

        {podeEditar && (
          <div className="section-gap">
            <div className="hint">Dependências (ids de outras ocorrências) — só o gestor configura</div>
            <div className="row">
              <input className="input" type="number" placeholder="id da ocorrência predecessora" value={predecessoraId}
                onChange={(e) => setPredecessoraId(e.target.value)} />
              <button type="button" className="btn small" onClick={() => { void adicionarDependencia(); }}>Adicionar</button>
            </div>
            {o.dependencias.length > 0 && <div className="hint section-gap">Depende de: #{o.dependencias.join(', #')}</div>}
          </div>
        )}
      </div>
    </Modal>
  );
}
