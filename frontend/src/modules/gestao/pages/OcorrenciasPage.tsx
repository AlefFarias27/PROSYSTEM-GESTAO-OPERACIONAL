/**
 * Gestão Operacional › Atividades e ocorrências (Planejamento de Atividades, Fase 4): tarefas criadas na
 * liberação do Planejamento mensal. Atraso é calculado pela API a cada leitura, nunca um status gravado.
 * Conclusão é bloqueada por dependência obrigatória, checklist obrigatório, evidência obrigatória e revisão
 * obrigatória — a tela só mostra o motivo que a API devolve quando a tentativa falha.
 */
import { useEffect, useState } from 'react';
import { Link2, Plus, Search, Upload } from 'lucide-react';
import { Modal, MultiSelect, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import { useGestao } from '../GestaoContext';
import StatusOcorrenciaTag from '../components/StatusOcorrenciaTag';
import {
  ROTULO_MODULO_LEGADO, ROTULO_SITUACAO_OCORRENCIA, SITUACOES_OCORRENCIA, type ModuloLegado, type Ocorrencia,
  type SituacaoOcorrencia,
} from '../core/tiposPlanejamento';
import {
  ORDEM_STATUS, ROTULO_RESULTADO_GERAL, ROTULO_STATUS_ITEM, TOM_RESULTADO_GERAL, TOM_STATUS_ITEM,
  type TipoDocumento, type ValidacaoExecucao,
} from '../core/tiposValidacao';
import { mensagemErro, ocorrenciasApi } from '../services/catalogoApi';
import { validacaoApi } from '../services/validacaoApi';

export default function OcorrenciasPage() {
  const { contexto, escopo, nomeEmpresa, nomeUsuario } = useGestao();
  const [lista, setLista] = useState<Ocorrencia[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [aberta, setAberta] = useState<Ocorrencia | null>(null);
  const [empresas, setEmpresas] = useState<string[]>([]);
  const [competenciaDe, setCompetenciaDe] = useState('');
  const [competenciaAte, setCompetenciaAte] = useState('');
  const [situacoesSel, setSituacoesSel] = useState<SituacaoOcorrencia[]>([...SITUACOES_OCORRENCIA]);
  const [somenteAtrasadas, setSomenteAtrasadas] = useState(false);
  const [busca, setBusca] = useState('');

  const carregar = () => {
    ocorrenciasApi.listar(escopo).then((l) => { setLista(l); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
  };
  useEffect(() => { carregar(); }, [escopo]); // eslint-disable-line react-hooks/exhaustive-deps

  const termo = busca.trim().toLowerCase();
  const filtradas = (lista ?? []).filter((o) => (
    (!empresas.length || empresas.includes(o.empresa))
    && (!competenciaDe || o.competenciaReferencia >= competenciaDe)
    && (!competenciaAte || o.competenciaReferencia <= competenciaAte)
    && situacoesSel.includes(o.situacao)
    && (!somenteAtrasadas || o.atrasada)
    && (!termo || [o.modeloNome, nomeEmpresa(o.empresa, o.empresaNome), nomeUsuario(o.responsavel)].join(' ').toLowerCase().includes(termo))
  ));

  return (
    <div className="stack go">
      <div className="filters go-filtros filtros-tela">
        <div className="field">
          <label>Empresa</label>
          <MultiSelect itens={(contexto?.empresas ?? []).map((e) => e.chave)} selecionados={empresas} onChange={setEmpresas}
            nome={['empresa', 'empresas']} formatar={(c) => contexto?.empresas.find((e) => e.chave === c)?.nome ?? c}
            busca vazio="Sem empresas" />
        </div>
        <div className="field narrow">
          <label htmlFor="oc-f-de">De</label>
          <input id="oc-f-de" className="input" type="month" value={competenciaDe} onChange={(e) => setCompetenciaDe(e.target.value)} />
        </div>
        <div className="field narrow">
          <label htmlFor="oc-f-ate">Até</label>
          <input id="oc-f-ate" className="input" type="month" value={competenciaAte} onChange={(e) => setCompetenciaAte(e.target.value)} />
        </div>
        <div className="field">
          <label>Situação</label>
          <MultiSelect
            itens={[...SITUACOES_OCORRENCIA]}
            selecionados={situacoesSel}
            onChange={(sel) => setSituacoesSel(sel as SituacaoOcorrencia[])}
            nome={['situação', 'situações']}
            feminino
            formatar={(s) => ROTULO_SITUACAO_OCORRENCIA[s as SituacaoOcorrencia]}
          />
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
              <div key={e.id} className="stack">
                <div className="row">
                  <span>{e.descricao}</span>
                  {e.referencia && <a href={e.referencia} target="_blank" rel="noreferrer"><Link2 size={13} strokeWidth={1.75} aria-hidden /></a>}
                  <span className="hint">{e.enviadoPor}</span>
                </div>
                {e.anexos.map((a) => (
                  <div key={a.id} className="row hint" style={{ paddingLeft: 16 }}>
                    <a href={ocorrenciasApi.urlAnexo(o.id, e.id, a.id)} target="_blank" rel="noreferrer">
                      {a.nomeOriginal}
                    </a>
                    {a.tipoDocumentoCodigo && <span> · {a.tipoDocumentoCodigo}</span>} · v{a.versao} · {a.enviadoPor}
                  </div>
                ))}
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

        <BlocoValidacao o={o} souResponsavel={souResponsavel} eGestor={!!contexto?.gestor} onMudou={() => { carregar(); onMudou(); }} />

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

/** Documentos e validação automática (Fase 6 — motor de comprovação fiscal, MIT é a primeira configuração):
 * só aparece quando a atividade tem tipos de documento cadastrados. Usa a primeira evidência da ocorrência
 * como "contêiner" dos anexos — criada automaticamente no primeiro envio, se ainda não existir nenhuma. */
function BlocoValidacao({ o, souResponsavel, eGestor, onMudou }: {
  o: Ocorrencia; souResponsavel: boolean; eGestor: boolean; onMudou: () => void;
}) {
  const { toast } = useToast();
  const [tipos, setTipos] = useState<TipoDocumento[] | null>(null);
  const [execucoes, setExecucoes] = useState<ValidacaoExecucao[]>([]);
  const [enviando, setEnviando] = useState<string | null>(null);
  const [validando, setValidando] = useState(false);
  const [motivo, setMotivo] = useState('');

  useEffect(() => { validacaoApi.tiposDocumento(o.modeloId).then(setTipos).catch(() => setTipos([])); }, [o.modeloId]);

  const evidenciaAlvo = o.evidencias[0] ?? null;
  useEffect(() => {
    const chamada = evidenciaAlvo ? ocorrenciasApi.listarValidacoes(o.id, evidenciaAlvo.id) : Promise.resolve([]);
    chamada.then(setExecucoes).catch(() => setExecucoes([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [o.id, evidenciaAlvo?.id, evidenciaAlvo?.anexos.length]);

  if (!tipos || !tipos.length) return null;

  const enviarArquivo = async (tipo: TipoDocumento, arquivo: File) => {
    setEnviando(tipo.codigo);
    try {
      const eid = evidenciaAlvo
        ? evidenciaAlvo.id
        : (await ocorrenciasApi.anexarEvidencia(o.id, { descricao: 'Documentos para validação automática', referencia: '' }))
          .evidencias.slice(-1)[0].id;
      await ocorrenciasApi.anexarArquivo(o.id, eid, arquivo, tipo.codigo);
      onMudou();
      toast(`${tipo.nome} anexado.`, 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setEnviando(null);
    }
  };

  const validar = async () => {
    if (!evidenciaAlvo) return;
    setValidando(true);
    try {
      await ocorrenciasApi.validar(o.id, evidenciaAlvo.id, motivo);
      setMotivo('');
      onMudou();
      toast('Validação concluída.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setValidando(false);
    }
  };

  const liberar = async (vid: number, motivoLiberacao: string) => {
    if (!evidenciaAlvo) return;
    try {
      await ocorrenciasApi.liberarValidacao(o.id, evidenciaAlvo.id, vid, { motivo: motivoLiberacao });
      onMudou();
      toast('Exceção liberada.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <div className="section-gap">
      <div className="hint">Documentos e validação</div>
      <div className="stack">
        {tipos.map((tipo) => {
          const anexos = (evidenciaAlvo?.anexos ?? []).filter((a) => a.tipoDocumentoCodigo === tipo.codigo);
          const ultimo = anexos.slice(-1)[0];
          return (
            <div key={tipo.codigo} className="row spread">
              <span>{tipo.nome}{tipo.obrigatorio && <span className="hint"> · obrigatório</span>}</span>
              {ultimo
                ? <a href={ocorrenciasApi.urlAnexo(o.id, evidenciaAlvo!.id, ultimo.id)} target="_blank" rel="noreferrer">{ultimo.nomeOriginal} (v{ultimo.versao})</a>
                : <span className="hint">não anexado</span>}
              {souResponsavel && (
                <label className="btn small ghost">
                  <Upload size={13} strokeWidth={1.75} aria-hidden /> {enviando === tipo.codigo ? 'Enviando…' : (ultimo ? 'Retificar' : 'Enviar')}
                  <input type="file" hidden disabled={enviando === tipo.codigo}
                    onChange={(e) => { const f = e.target.files?.[0]; if (f) void enviarArquivo(tipo, f); e.target.value = ''; }} />
                </label>
              )}
            </div>
          );
        })}
      </div>

      {evidenciaAlvo && souResponsavel && (
        <div className="row section-gap">
          <input className="input" placeholder="Motivo da retificação (se for o caso)" value={motivo} onChange={(e) => setMotivo(e.target.value)} />
          <button type="button" className="btn small primary" disabled={validando} onClick={() => { void validar(); }}>
            {validando ? 'Validando…' : 'Rodar validação'}
          </button>
        </div>
      )}

      {execucoes[0] && <RelatorioValidacao execucao={execucoes[0]} eGestor={eGestor} onLiberar={liberar} />}
    </div>
  );
}

function RelatorioValidacao({ execucao, eGestor, onLiberar }: {
  execucao: ValidacaoExecucao; eGestor: boolean; onLiberar: (vid: number, motivo: string) => void;
}) {
  const [motivoLiberacao, setMotivoLiberacao] = useState('');
  const itens = [...execucao.itens].sort((a, b) => ORDEM_STATUS[a.status] - ORDEM_STATUS[b.status]);
  const tom = TOM_RESULTADO_GERAL[execucao.resultadoGeral];
  return (
    <div className="card section-gap">
      <div className="row spread">
        <span className={`tag${tom ? ` ${tom}` : ''}`}>Validação v{execucao.versao} · {ROTULO_RESULTADO_GERAL[execucao.resultadoGeral]}</span>
        <span className="hint">{execucao.executadoPor} · {new Date(execucao.executadoEm).toLocaleString('pt-BR')}</span>
      </div>
      {execucao.liberadoPor && (
        <div className="notice ok">Exceção liberada por {execucao.liberadoPor}: {execucao.liberadoMotivo}</div>
      )}
      <div className="twrap">
        <table className="t">
          <thead><tr><th>Código</th><th>Status</th><th>Descrição</th><th>Esperado</th><th>Encontrado</th><th>Orientação</th></tr></thead>
          <tbody>
            {itens.map((i) => {
              const tomItem = TOM_STATUS_ITEM[i.status];
              return (
                <tr key={i.codigo}>
                  <td>{i.codigo}</td>
                  <td><span className={`tag${tomItem ? ` ${tomItem}` : ''}`}>{ROTULO_STATUS_ITEM[i.status]}</span></td>
                  <td>{i.descricao}</td>
                  <td>{i.valorEsperado}</td>
                  <td>{i.valorEncontrado}</td>
                  <td className="hint">{i.orientacao}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {execucao.resultadoGeral === 'reprovado' && !execucao.liberadoPor && eGestor && (
        <div className="row section-gap">
          <input className="input" placeholder="Motivo da liberação" value={motivoLiberacao} onChange={(e) => setMotivoLiberacao(e.target.value)} />
          <button type="button" className="btn small" disabled={!motivoLiberacao.trim()}
            onClick={() => onLiberar(execucao.id, motivoLiberacao)}>Liberar exceção</button>
        </div>
      )}
    </div>
  );
}
