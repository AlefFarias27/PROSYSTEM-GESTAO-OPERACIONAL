/**
 * Gestão Operacional › Planejamento mensal · De Acordo (Planejamento de Atividades, Fase 2): prévia do mês
 * (gerada a partir do catálogo/perfis da Fase 1), aprovação em lote (nunca linha a linha), devolução para
 * ajuste e liberação — só na liberação as ocorrências passam a existir de fato.
 */
import { useEffect, useState } from 'react';
import {
  CheckCircle2, ClipboardCheck, FileEdit, Pencil, RefreshCw, Rocket, Undo2, type LucideIcon,
} from 'lucide-react';
import { Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import {
  ROTULO_SITUACAO_PLANEJAMENTO, type PlanejamentoItem, type PlanejamentoMensal, type SituacaoPlanejamento,
} from '../core/tiposPlanejamento';
import { mensagemErro, planejamentoApi } from '../services/catalogoApi';

const ICONE_SITUACAO: Record<SituacaoPlanejamento, LucideIcon> = {
  em_elaboracao: FileEdit, aguardando_aprovacao: ClipboardCheck, aprovado: CheckCircle2, liberado: Rocket,
  em_ajuste: Undo2, encerrado: CheckCircle2,
};
const TOM_SITUACAO: Record<SituacaoPlanejamento, string> = {
  em_elaboracao: '', aguardando_aprovacao: 'warn', aprovado: 'ok', liberado: 'ok', em_ajuste: 'warn', encerrado: '',
};

function StatusPlanejamento({ s }: { s: SituacaoPlanejamento }) {
  const Icone = ICONE_SITUACAO[s];
  const tom = TOM_SITUACAO[s];
  return <span className={`tag${tom ? ` ${tom}` : ''}`}><Icone size={12} strokeWidth={1.75} aria-hidden /> {ROTULO_SITUACAO_PLANEJAMENTO[s]}</span>;
}

function mesAtual(): string {
  return new Date().toISOString().slice(0, 7);
}

export default function PlanejamentoMensalPage() {
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [competencia, setCompetencia] = useState(mesAtual());
  const [planejamento, setPlanejamento] = useState<PlanejamentoMensal | null>(null);
  const [itens, setItens] = useState<PlanejamentoItem[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [acaoEmCurso, setAcaoEmCurso] = useState(false);
  const [editandoItem, setEditandoItem] = useState<PlanejamentoItem | null>(null);
  const [modalAcao, setModalAcao] = useState<'aprovar' | 'devolver' | 'versao-complementar' | null>(null);

  const carregar = () => {
    planejamentoApi.obter(competencia)
      .then((p) => { setPlanejamento(p); setErro(null); return planejamentoApi.itens(competencia); })
      .then(setItens)
      .catch((e) => {
        if (String(e.message).includes('404') || String((e.cause as { response?: { status?: number } } | undefined)?.response?.status) === '404') {
          setPlanejamento(null); setItens([]); setErro(null);
        } else {
          setErro(mensagemErro(e));
        }
      });
  };
  useEffect(() => { carregar(); }, [competencia]); // eslint-disable-line react-hooks/exhaustive-deps

  const executar = async (acao: () => Promise<PlanejamentoMensal>, mensagem: string) => {
    setAcaoEmCurso(true);
    try {
      await acao();
      carregar();
      toast(mensagem, 'ok');
      setModalAcao(null);
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setAcaoEmCurso(false);
    }
  };

  const podeGerar = !planejamento || planejamento.situacao === 'em_elaboracao' || planejamento.situacao === 'em_ajuste';
  const podeSubmeter = planejamento && (planejamento.situacao === 'em_elaboracao' || planejamento.situacao === 'em_ajuste');
  const podeAprovarOuDevolver = planejamento?.situacao === 'aguardando_aprovacao';
  const podeLiberar = planejamento?.situacao === 'aprovado';
  const podeVersaoComplementar = planejamento?.situacao === 'aprovado' || planejamento?.situacao === 'liberado';

  return (
    <div className="stack go">
      <div className="card">
        <div className="row spread">
          <div className="field narrow"><label htmlFor="plan-mes">Mês planejado</label>
            <input id="plan-mes" className="input" type="month" value={competencia} onChange={(e) => setCompetencia(e.target.value)} /></div>
          {planejamento && <StatusPlanejamento s={planejamento.situacao} />}
        </div>
        {erro && <div className="notice err section-gap">{erro}</div>}
        {planejamento && (
          <div className="kpis section-gap" style={{ gridTemplateColumns: 'repeat(4, minmax(0, 1fr))' }}>
            <div className="kpi"><span className="k-l">Itens</span><span className="k-v">{planejamento.totalItens}</span></div>
            <div className="kpi"><span className="k-l">Conflitos</span><span className="k-v">{planejamento.totalConflitos}</span></div>
            <div className="kpi"><span className="k-l">Empresas</span><span className="k-v">{planejamento.empresas.length}</span></div>
            <div className="kpi"><span className="k-l">Versão</span><span className="k-v">{planejamento.versaoAtual}</span></div>
          </div>
        )}
        <div className="row section-gap">
          {podeGerar && (
            <button type="button" className="btn small" disabled={!podeEditar || acaoEmCurso}
              onClick={() => { void executar(() => planejamentoApi.gerar(competencia), 'Prévia gerada.'); }}>
              <RefreshCw size={13} strokeWidth={1.75} aria-hidden /> {planejamento ? 'Regerar prévia' : 'Gerar prévia'}
            </button>
          )}
          {podeSubmeter && (
            <button type="button" className="btn small primary" disabled={!podeEditar || acaoEmCurso}
              onClick={() => { void executar(() => planejamentoApi.submeter(competencia), 'Planejamento submetido para aprovação.'); }}>
              <ClipboardCheck size={13} strokeWidth={1.75} aria-hidden /> Submeter
            </button>
          )}
          {podeAprovarOuDevolver && (
            <>
              <button type="button" className="btn small primary" disabled={!podeEditar || acaoEmCurso} onClick={() => setModalAcao('aprovar')}>
                <CheckCircle2 size={13} strokeWidth={1.75} aria-hidden /> Aprovar (De Acordo)
              </button>
              <button type="button" className="btn small ghost" disabled={!podeEditar || acaoEmCurso} onClick={() => setModalAcao('devolver')}>
                <Undo2 size={13} strokeWidth={1.75} aria-hidden /> Devolver
              </button>
            </>
          )}
          {podeLiberar && (
            <button type="button" className="btn small primary" disabled={!podeEditar || acaoEmCurso}
              onClick={() => { void executar(() => planejamentoApi.liberar(competencia), 'Planejamento liberado — ocorrências criadas.'); }}>
              <Rocket size={13} strokeWidth={1.75} aria-hidden /> Liberar
            </button>
          )}
          {podeVersaoComplementar && (
            <button type="button" className="btn small ghost" disabled={!podeEditar || acaoEmCurso} onClick={() => setModalAcao('versao-complementar')}>
              Versão complementar
            </button>
          )}
        </div>
      </div>

      <div className="card">
        <div className="twrap tall">
          <table className="t">
            <thead>
              <tr><th>Empresa</th><th>Atividade</th><th>Competência</th><th>Prazo legal</th><th>Prazo interno</th>
                <th>Responsável</th><th /></tr>
            </thead>
            <tbody>
              {(itens ?? []).map((i) => (
                <tr key={i.id} className={i.conflito ? 'warn' : ''}>
                  <td className="go-emp">{i.empresaNome || i.empresa}</td>
                  <td className="go-titulo">{i.modeloNome}{i.ajusteManual && <span className="hint"> · ajuste manual</span>}</td>
                  <td>{i.competenciaReferencia}</td>
                  <td>{i.prazoLegalEfetivo || '—'}</td>
                  <td>{i.prazoInternoEfetivo}</td>
                  <td>{i.responsavel || <span className="hint">sem responsável</span>}</td>
                  <td className="go-acoes">
                    <button type="button" className="btn small ghost" disabled={!podeEditar || !podeGerar} onClick={() => setEditandoItem(i)}>
                      <Pencil size={13} strokeWidth={1.75} aria-hidden />
                    </button>
                  </td>
                </tr>
              ))}
              {itens && !itens.length && <tr><td className="empty-cell" colSpan={7}>Nenhum item — gere a prévia deste mês.</td></tr>}
            </tbody>
          </table>
        </div>
        {itens?.some((i) => i.conflito) && (
          <div className="notice warn section-gap">
            Há itens com conflito de regra entre perfis: o valor do modelo está valendo até uma exceção de empresa
            (Utilitários › Catálogo/Perfis) resolver.
          </div>
        )}
      </div>

      {editandoItem && (
        <EditorItem item={editandoItem} competencia={competencia} onFechar={() => setEditandoItem(null)}
          onSalvo={() => { setEditandoItem(null); carregar(); toast('Item ajustado.', 'ok'); }} />
      )}
      {modalAcao === 'aprovar' && (
        <ModalTexto titulo="Aprovar (De Acordo)" rotulo="Observação" botao="Aprovar" onFechar={() => setModalAcao(null)}
          onConfirmar={(texto) => executar(() => planejamentoApi.aprovar(competencia, texto), 'Planejamento aprovado.')} />
      )}
      {modalAcao === 'devolver' && (
        <ModalTexto titulo="Devolver para ajuste" rotulo="Motivo" botao="Devolver" onFechar={() => setModalAcao(null)}
          onConfirmar={(texto) => executar(() => planejamentoApi.devolver(competencia, texto), 'Planejamento devolvido para ajuste.')} />
      )}
      {modalAcao === 'versao-complementar' && (
        <ModalTexto titulo="Versão complementar" rotulo="Motivo *" botao="Registrar" obrigatorio onFechar={() => setModalAcao(null)}
          onConfirmar={(texto) => executar(() => planejamentoApi.versaoComplementar(competencia, texto), 'Versão complementar registrada.')} />
      )}
    </div>
  );
}

function EditorItem({ item, competencia, onFechar, onSalvo }: {
  item: PlanejamentoItem; competencia: string; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [responsavel, setResponsavel] = useState(item.responsavel);
  const [prazoInterno, setPrazoInterno] = useState(item.prazoInternoEfetivo);
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await planejamentoApi.ajustarItem(competencia, item.id, { responsavel, prazoInternoEfetivo: prazoInterno });
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`Ajustar item · ${item.modeloNome}`} onFechar={onFechar}
      sub="Exceção pontual aprovada para esta ocorrência específica — a regeneração da prévia não sobrescreve."
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field"><label htmlFor="item-resp">Responsável</label>
          <input id="item-resp" className="input" value={responsavel} onChange={(e) => setResponsavel(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="item-prazo">Prazo interno efetivo</label>
          <input id="item-prazo" className="input" type="date" value={prazoInterno} onChange={(e) => setPrazoInterno(e.target.value)} /></div>
      </div>
    </Modal>
  );
}

function ModalTexto({ titulo, rotulo, botao, obrigatorio, onFechar, onConfirmar }: {
  titulo: string; rotulo: string; botao: string; obrigatorio?: boolean; onFechar: () => void; onConfirmar: (texto: string) => Promise<void>;
}) {
  const [texto, setTexto] = useState('');
  const [enviando, setEnviando] = useState(false);
  const confirmar = async () => {
    setEnviando(true);
    try {
      await onConfirmar(texto);
    } finally {
      setEnviando(false);
    }
  };
  return (
    <Modal aberto titulo={titulo} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={enviando || (!!obrigatorio && !texto.trim())} onClick={() => { void confirmar(); }}>
            {enviando ? 'Enviando…' : botao}
          </button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo"><label htmlFor="modal-texto">{rotulo}</label>
          <textarea id="modal-texto" className="input" rows={3} value={texto} onChange={(e) => setTexto(e.target.value)} /></div>
      </div>
    </Modal>
  );
}
