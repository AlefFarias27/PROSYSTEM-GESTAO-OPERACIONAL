/**
 * O que o responsável faz nas telas operacionais: concluir a ocorrência de uma atividade (com observação),
 * ver o histórico de conclusões (e desfazer a última) e atualizar situação, prazo e observações de processo
 * e intimação. O gestor faz o mesmo em qualquer registro.
 */
import { useEffect, useState } from 'react';
import { Check, Save, Undo2 } from 'lucide-react';
import { Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import Comentarios from './Comentarios';
import { useGestao } from '../GestaoContext';
import { dataBr, quando } from '../core/situacao';
import {
  SITUACOES_INTIMACAO, SITUACOES_PROCESSO, type Atividade, type Comentario, type Conclusao, type Intimacao, type Processo,
  type SituacaoIntimacao, type SituacaoProcesso,
} from '../core/tipos';
import { gestaoApi, mensagemErro } from '../services/gestaoApi';

const quandoFoi = (iso: string | null) => (iso ? new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—');

export function ConcluirModal({ atividade, onFechar }: { atividade: Atividade; onFechar: () => void }) {
  const { recarregar } = useGestao();
  const { toast } = useToast();
  const [obs, setObs] = useState('');
  const [salvando, setSalvando] = useState(false);
  const concluir = async () => {
    setSalvando(true);
    try {
      const a = await gestaoApi.concluir(atividade.id, obs);
      await recarregar();
      toast(`Ocorrência de ${dataBr(atividade.proximoVencimento)} concluída. Próximo vencimento: ${dataBr(a.proximoVencimento)}.`, 'ok');
      onFechar();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };
  return (
    <Modal aberto titulo="Concluir ocorrência" sub={atividade.descricao.slice(0, 140)} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void concluir(); }}>
            <Check size={14} strokeWidth={1.75} aria-hidden /> {salvando ? 'Concluindo…' : 'Concluir'}
          </button>
        </>
      )}>
      <div className="notice">
        Vencimento desta ocorrência: <b>{dataBr(atividade.proximoVencimento)}</b> ({quando(atividade.proximoVencimento)}).
        Ao concluir, fica registrado quem e quando, e o próximo vencimento passa para o período seguinte ({atividade.periodicidade.toLowerCase()}).
      </div>
      <div className="field section-gap">
        <label htmlFor="go-conc-obs">Observação (opcional)</label>
        <textarea id="go-conc-obs" className="input" rows={3} maxLength={4000} value={obs} onChange={(e) => setObs(e.target.value)} />
      </div>
    </Modal>
  );
}

export function HistoricoModal({ atividade, onFechar }: { atividade: Atividade; onFechar: () => void }) {
  const { recarregar, nomeUsuario, podeMexer } = useGestao();
  const { toast } = useToast();
  const [lista, setLista] = useState<Conclusao[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [versao, setVersao] = useState(0);

  useEffect(() => {
    let vivo = true;
    gestaoApi.conclusoes(atividade.id)
      .then((l) => { if (vivo) setLista(l); })
      .catch((e) => { if (vivo) setErro(mensagemErro(e)); });
    return () => { vivo = false; };
  }, [atividade.id, versao]);

  const desfazer = async () => {
    if (!window.confirm('Desfazer a última conclusão? O vencimento dela volta a ser o próximo.')) return;
    setSalvando(true);
    try {
      await gestaoApi.desfazer(atividade.id);
      await recarregar();
      setVersao((x) => x + 1);
      toast('Última conclusão desfeita.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto largo titulo="Histórico de conclusões" sub={atividade.descricao.slice(0, 140)} onFechar={onFechar}
      rodape={(
        <>
          {podeMexer(atividade.responsavel) && !!lista?.length && (
            <button type="button" className="btn ghost" disabled={salvando} onClick={() => { void desfazer(); }}>
              <Undo2 size={14} strokeWidth={1.75} aria-hidden /> Desfazer a última
            </button>
          )}
          <span className="go-espaco" />
          <button type="button" className="btn" onClick={onFechar}>Fechar</button>
        </>
      )}>
      {erro && <div className="notice err">{erro}</div>}
      {!lista && !erro && <div className="empty"><span className="spinner" aria-hidden /> Carregando…</div>}
      {lista && (
        <div className="twrap">
          <table className="t">
            <thead><tr><th>Vencimento original</th><th>Concluída em</th><th>Por</th><th>Observação</th></tr></thead>
            <tbody>
              {lista.map((c) => (
                <tr key={c.id}>
                  <td>{dataBr(c.vencimento)}</td>
                  <td>{quandoFoi(c.concluidoEm)}</td>
                  <td>{nomeUsuario(c.concluidoPor)}</td>
                  <td className="go-obs">{c.obs || '—'}</td>
                </tr>
              ))}
              {!lista.length && <tr><td className="empty-cell" colSpan={4}>Nenhuma ocorrência concluída ainda.</td></tr>}
            </tbody>
          </table>
        </div>
      )}
    </Modal>
  );
}

type Acompanhado = { tipo: 'processo'; item: Processo } | { tipo: 'intimacao'; item: Intimacao };

export function AcompanharModal({ alvo, onFechar }: { alvo: Acompanhado; onFechar: () => void }) {
  const { recarregar } = useGestao();
  const { toast } = useToast();
  const [situacao, setSituacao] = useState<string>(alvo.item.situacao);
  const [prazo, setPrazo] = useState(alvo.tipo === 'processo' ? alvo.item.prazo : '');
  const [obs, setObs] = useState(alvo.item.obs);
  const [salvando, setSalvando] = useState(false);
  const opcoes: readonly string[] = alvo.tipo === 'processo' ? SITUACOES_PROCESSO : SITUACOES_INTIMACAO;

  const salvar = async () => {
    setSalvando(true);
    try {
      if (alvo.tipo === 'processo') await gestaoApi.acompanharProcesso(alvo.item.id, { situacao: situacao as SituacaoProcesso, prazo, obs });
      else await gestaoApi.acompanharIntimacao(alvo.item.id, { situacao: situacao as SituacaoIntimacao, obs });
      await recarregar();
      toast('Acompanhamento atualizado.', 'ok');
      onFechar();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={alvo.tipo === 'processo' ? 'Atualizar processo' : 'Atualizar intimação'}
      sub={`${alvo.item.numero} · ${alvo.item.assunto.slice(0, 120)}`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>
            <Save size={14} strokeWidth={1.75} aria-hidden /> {salvando ? 'Salvando…' : 'Salvar'}
          </button>
        </>
      )}>
      {alvo.tipo === 'intimacao' && (
        <div className="notice">Prazo de resposta: <b>{dataBr(alvo.item.prazo)}</b> ({quando(alvo.item.prazo)}). O prazo é do órgão e só muda no cadastro.</div>
      )}
      <div className="fields section-gap">
        <div className="field">
          <label htmlFor="go-ac-sit">Situação</label>
          <select id="go-ac-sit" className="select" value={situacao} onChange={(e) => setSituacao(e.target.value)}>
            {opcoes.map((o) => <option key={o} value={o}>{o}</option>)}
          </select>
        </div>
        {alvo.tipo === 'processo' && (
          <div className="field narrow">
            <label htmlFor="go-ac-prazo">Próximo prazo</label>
            <input id="go-ac-prazo" className="input" type="date" value={prazo} onChange={(e) => setPrazo(e.target.value)} />
          </div>
        )}
      </div>
      <div className="field section-gap">
        <label htmlFor="go-ac-obs">Observações</label>
        <textarea id="go-ac-obs" className="input" rows={4} maxLength={4000} value={obs} onChange={(e) => setObs(e.target.value)} />
      </div>
    </Modal>
  );
}

export function ComentariosAtividadeModal({ atividade, onFechar }: { atividade: Atividade; onFechar: () => void }) {
  const podeEditar = usePodeEditar();
  const [lista, setLista] = useState<Comentario[] | null>(null);
  const [erro, setErro] = useState('');

  useEffect(() => {
    let vivo = true;
    gestaoApi.comentariosAtividade(atividade.id)
      .then((l) => { if (vivo) setLista(l); })
      .catch((e) => { if (vivo) setErro(mensagemErro(e)); });
    return () => { vivo = false; };
  }, [atividade.id]);

  const criar = async (texto: string, respostaA: number | null) => {
    const novo = await gestaoApi.criarComentarioAtividade(atividade.id, texto, respostaA);
    setLista((l) => [...(l ?? []), novo]);
    return true;
  };
  const editar = async (id: number, texto: string) => {
    const atualizado = await gestaoApi.editarComentarioAtividade(atividade.id, id, texto);
    setLista((l) => (l ?? []).map((c) => (c.id === id ? atualizado : c)));
    return true;
  };
  const excluir = async (id: number) => {
    await gestaoApi.excluirComentarioAtividade(atividade.id, id);
    setLista((l) => (l ?? []).filter((c) => c.id !== id));
    return true;
  };

  return (
    <Modal aberto largo titulo="Comentários" sub={atividade.descricao.slice(0, 140)} onFechar={onFechar}
      rodape={<button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
      <Comentarios comentarios={lista} erro={erro} podeComentar={podeEditar} onCriar={criar} onEditar={editar} onExcluir={excluir} />
    </Modal>
  );
}
