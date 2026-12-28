/**
 * Utilitários › Gestão Operacional › Motor de validação (MIT): cadastros de apoio do motor de comprovação
 * fiscal (Fase 6) — códigos confirmados (formaTributacao, crvm, regimePisCofins, qualificacaoPj, codTrib),
 * mapeamento conta × tributo (para o cruzamento com o fechamento do balancete) e prazos do MIT por
 * competência. O cadastro dos tipos de documento e das regras de validação em si (por atividade-modelo) é
 * feito via seed/migration — esta tela cobre só os dados que mudam com uso (código novo, conta, prazo do mês).
 */
import { useEffect, useState } from 'react';
import { Pencil, Plus, Trash2 } from 'lucide-react';
import { Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import {
  CAMPOS_MIT_CODIGO, ROTULO_TRIBUTO_MIT, TRIBUTOS_MIT, type CampoMitCodigo, type MitCodigo, type MitCodigoIn,
  type MitContaTributo, type MitContaTributoIn, type MitPrazo, type MitPrazoIn, type TributoMit,
} from '../core/tiposValidacao';
import { mensagemErro, validacaoApi } from '../services/validacaoApi';

type Aba = 'codigos' | 'conta-tributo' | 'prazos';
const ABAS: [Aba, string][] = [['codigos', 'Códigos MIT'], ['conta-tributo', 'Conta × Tributo'], ['prazos', 'Prazos']];

export default function ValidacoesPage() {
  const [aba, setAba] = useState<Aba>('codigos');
  return (
    <div className="stack go">
      <div className="card">
        <div className="tabs" role="tablist">
          {ABAS.map(([a, rot]) => (
            <button key={a} type="button" role="tab" aria-selected={aba === a} className={aba === a ? 'on' : ''} onClick={() => setAba(a)}>
              {rot}
            </button>
          ))}
        </div>
        <div className="section-gap">
          {aba === 'codigos' && <AbaCodigos />}
          {aba === 'conta-tributo' && <AbaContaTributo />}
          {aba === 'prazos' && <AbaPrazos />}
        </div>
      </div>
    </div>
  );
}

function AbaCodigos() {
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
    <>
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
        <EditorCodigo alvo={editando === 'novo' ? null : editando} onFechar={() => setEditando(null)}
          onSalvo={() => { setEditando(null); carregar(); toast('Código salvo.', 'ok'); }} />
      )}
    </>
  );
}

function EditorCodigo({ alvo, onFechar, onSalvo }: { alvo: MitCodigo | null; onFechar: () => void; onSalvo: () => void }) {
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

function AbaContaTributo() {
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [itens, setItens] = useState<MitContaTributo[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [editando, setEditando] = useState<MitContaTributo | 'novo' | null>(null);

  const carregar = () => validacaoApi.mitContaTributo().then((l) => { setItens(l); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
  useEffect(() => { carregar(); }, []);

  const excluir = async (id: number) => {
    if (!window.confirm('Excluir este mapeamento?')) return;
    try {
      await validacaoApi.excluirMitContaTributo(id);
      carregar(); toast('Mapeamento excluído.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <>
      <div className="row spread">
        <div className="hint go-ajuda">Conta do plano de contas que recebe cada tributo, para o cruzamento com o fechamento do balancete.
          Empresa em branco vale como mapeamento geral. Sem mapeamento, a checagem fica "não verificado" — nunca é presumida.</div>
        <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setEditando('novo')}>
          <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar
        </button>
      </div>
      {erro && <div className="notice err section-gap">{erro}</div>}
      <div className="twrap tall section-gap">
        <table className="t">
          <thead><tr><th>Empresa</th><th>Tributo</th><th>Conta</th><th /></tr></thead>
          <tbody>
            {(itens ?? []).map((c) => (
              <tr key={c.id}>
                <td>{c.empresa || <span className="hint">(geral)</span>}</td><td>{ROTULO_TRIBUTO_MIT[c.tributo]}</td><td className="mono">{c.conta}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditando(c)}>
                    <Pencil size={13} strokeWidth={1.75} aria-hidden /></button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void excluir(c.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden /></button>
                </td>
              </tr>
            ))}
            {itens && !itens.length && <tr><td className="empty-cell" colSpan={4}>Nenhum mapeamento cadastrado.</td></tr>}
          </tbody>
        </table>
      </div>
      {editando && (
        <EditorContaTributo alvo={editando === 'novo' ? null : editando} onFechar={() => setEditando(null)}
          onSalvo={() => { setEditando(null); carregar(); toast('Mapeamento salvo.', 'ok'); }} />
      )}
    </>
  );
}

function EditorContaTributo({ alvo, onFechar, onSalvo }: { alvo: MitContaTributo | null; onFechar: () => void; onSalvo: () => void }) {
  const { toast } = useToast();
  const [v, setV] = useState<MitContaTributoIn>(() => ({ empresa: alvo?.empresa ?? '', tributo: alvo?.tributo ?? 'pis', conta: alvo?.conta ?? '' }));
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await validacaoApi.gravarMitContaTributo(alvo?.id ?? null, v);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Cadastrar'} · Conta × Tributo`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field"><label htmlFor="mct-empresa">Empresa (chave, vazio = geral)</label>
          <input id="mct-empresa" className="input" value={v.empresa} disabled={!!alvo} onChange={(e) => setV({ ...v, empresa: e.target.value })} /></div>
        <div className="field"><label htmlFor="mct-tributo">Tributo *</label>
          <select id="mct-tributo" className="select" value={v.tributo} disabled={!!alvo} onChange={(e) => setV({ ...v, tributo: e.target.value as TributoMit })}>
            {TRIBUTOS_MIT.map((t) => <option key={t} value={t}>{ROTULO_TRIBUTO_MIT[t]}</option>)}
          </select></div>
        <div className="field"><label htmlFor="mct-conta">Conta *</label>
          <input id="mct-conta" className="input" value={v.conta} onChange={(e) => setV({ ...v, conta: e.target.value })} /></div>
      </div>
    </Modal>
  );
}

function AbaPrazos() {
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
    <>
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
        <EditorPrazo alvo={editando === 'novo' ? null : editando} onFechar={() => setEditando(null)}
          onSalvo={() => { setEditando(null); carregar(); toast('Prazo salvo.', 'ok'); }} />
      )}
    </>
  );
}

function EditorPrazo({ alvo, onFechar, onSalvo }: { alvo: MitPrazo | null; onFechar: () => void; onSalvo: () => void }) {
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
