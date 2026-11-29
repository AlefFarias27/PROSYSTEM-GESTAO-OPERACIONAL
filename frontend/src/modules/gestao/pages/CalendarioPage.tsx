/**
 * Utilitários › Gestão Operacional › Calendário: feriados e dias não úteis usados no prazo do fechamento do
 * balancete (Nº dia útil do mês seguinte). Sábados e domingos são automáticos. A instalação traz o «Calendário
 * Padrão Projeart» 2026–2040 (cópia do Cronograma de Fechamento do ProSystem · Contabilidade); daqui em diante ele
 * é mantido só aqui. O prazo geral do balancete escolhe o calendário (ou usa o que cobre o mês).
 */
import { useEffect, useMemo, useState } from 'react';
import { Pencil, Plus, Save, Trash2 } from 'lucide-react';
import { Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import { competenciaBr } from '../core/balancete';
import { dataBr } from '../core/situacao';
import type { Calendario, CalendarioIn } from '../core/tipos';
import { gestaoApi, mensagemErro } from '../services/gestaoApi';

const TIPOS = ['Nacional', 'Estadual', 'Municipal', 'Dia não útil', 'Dia não útil sugerido'];
const SEMANA = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
const diaSemana = (iso: string) => SEMANA[new Date(`${iso}T12:00:00`).getDay()];

export default function CalendarioPage() {
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [lista, setLista] = useState<Calendario[] | null>(null);
  const [erro, setErro] = useState('');
  const [selId, setSelId] = useState('');
  const [anoSel, setAnoSel] = useState('');
  const [novoDia, setNovoDia] = useState({ data: '', descricao: '', tipo: 'Nacional' });
  const [editar, setEditar] = useState<Calendario | 'novo' | null>(null);
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    let vivo = true;
    gestaoApi.calendarios().then((l) => { if (vivo) setLista(l); }).catch((e) => { if (vivo) setErro(mensagemErro(e)); });
    return () => { vivo = false; };
  }, []);

  const cal = lista?.find((c) => c.id === selId) ?? lista?.[0] ?? null;
  const anos = useMemo(() => {
    const s = new Set((cal?.dias ?? []).map((d) => d.data.slice(0, 4)));
    s.add(String(new Date().getFullYear()));
    return [...s].sort();
  }, [cal]);
  const ano = anoSel && anos.includes(anoSel) ? anoSel : String(new Date().getFullYear());
  const doAno = (cal?.dias ?? []).filter((d) => d.data.startsWith(ano));

  const aplicar = async (fn: () => Promise<Calendario[]>, ok: string): Promise<boolean> => {
    setSalvando(true);
    try {
      setLista(await fn());
      toast(ok, 'ok');
      return true;
    } catch (e) {
      toast(mensagemErro(e), 'err');
      return false;
    } finally {
      setSalvando(false);
    }
  };

  const incluirDia = async () => {
    if (!cal || !novoDia.data) return;
    if (await aplicar(() => gestaoApi.gravarDia(cal.id, novoDia), `${dataBr(novoDia.data)} gravado em ${cal.nome}.`)) {
      setAnoSel(novoDia.data.slice(0, 4));
      setNovoDia({ data: '', descricao: '', tipo: novoDia.tipo });
    }
  };
  const tirarDia = (data: string) => {
    if (!cal || !window.confirm(`Tirar ${dataBr(data)} dos dias não úteis de «${cal.nome}»?`)) return;
    void aplicar(() => gestaoApi.excluirDia(cal.id, data), `${dataBr(data)} voltou a ser dia útil.`);
  };
  const excluirCalendario = () => {
    if (!cal || !window.confirm(`Excluir o calendário «${cal.nome}» e os ${cal.dias.length} dias dele?`)) return;
    void aplicar(() => gestaoApi.excluirCalendario(cal.id), 'Calendário excluído.').then((ok) => { if (ok) setSelId(''); });
  };

  if (erro) return <div className="notice err">{erro}</div>;
  if (!lista) return <div className="card"><div className="hint">Carregando os calendários…</div></div>;

  return (
    <div className="stack go">
      <div className="card">
        <div className="card-h">
          <div>
            <h2>Calendário de dias não úteis</h2>
            <div className="sub">
              Usado no prazo do fechamento do balancete (Nº dia útil do mês seguinte). Sábados e domingos já são não úteis; aqui
              entram feriados e dias não úteis adicionais.
            </div>
          </div>
          <div className="tools">
            <button type="button" className="btn small" disabled={!podeEditar} onClick={() => setEditar('novo')}>
              <Plus size={14} strokeWidth={1.75} aria-hidden /> Novo calendário
            </button>
          </div>
        </div>
        <div className="filters go-filtros">
          <div className="field">
            <label htmlFor="go-cal-sel">Calendário</label>
            <select id="go-cal-sel" className="select" value={cal?.id ?? ''} onChange={(e) => setSelId(e.target.value)}>
              {lista.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
            </select>
          </div>
          <div className="field narrow">
            <label htmlFor="go-cal-ano">Ano</label>
            <select id="go-cal-ano" className="select" value={ano} onChange={(e) => setAnoSel(e.target.value)}>
              {anos.map((a) => <option key={a} value={a}>{a}</option>)}
            </select>
          </div>
          <div className="spacer" />
          {cal && (
            <>
              <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditar(cal)}>
                <Pencil size={13} strokeWidth={1.75} aria-hidden /> Editar
              </button>
              <button type="button" className="btn small ghost" disabled={!podeEditar || cal.emUso > 0} onClick={excluirCalendario}
                title={cal.emUso ? 'Usado no prazo geral do balancete: troque o calendário lá antes' : 'Excluir o calendário'}>
                <Trash2 size={13} strokeWidth={1.75} aria-hidden /> Excluir
              </button>
            </>
          )}
        </div>
        {cal ? (
          <div className="hint section-gap">
            Vale de {cal.inicio ? competenciaBr(cal.inicio) : 'sempre'} até {cal.fim ? competenciaBr(cal.fim) : 'sem fim'} · {cal.dias.length} dia(s) não
            útil(eis) no total{cal.emUso ? ` · usado em ${cal.emUso} prazo(s) do balancete` : ''} · alterado em {dataBr(cal.alteradoEm)}
            {cal.alteradoPor ? ` por ${cal.alteradoPor}` : ''}.{cal.descricao ? ` ${cal.descricao}` : ''}
          </div>
        ) : <div className="notice section-gap">Nenhum calendário cadastrado: o prazo em dia útil conta só sábados e domingos.</div>}
      </div>

      {cal && (
        <div className="card tight">
          <div className="card-h"><div><h2>{ano}</h2><div className="sub">{doAno.length} dia(s) não útil(eis) além dos fins de semana.</div></div></div>
          {podeEditar && (
            <div className="filters go-filtros">
              <div className="field narrow">
                <label htmlFor="go-cal-data">Data</label>
                <input id="go-cal-data" className="input" type="date" value={novoDia.data} onChange={(e) => setNovoDia({ ...novoDia, data: e.target.value })} />
              </div>
              <div className="field go-busca">
                <label htmlFor="go-cal-desc">Descrição</label>
                <input id="go-cal-desc" className="input" maxLength={255} placeholder="ex.: Consciência Negra" value={novoDia.descricao}
                  onChange={(e) => setNovoDia({ ...novoDia, descricao: e.target.value })} />
              </div>
              <div className="field">
                <label htmlFor="go-cal-tipo">Tipo</label>
                <select id="go-cal-tipo" className="select" value={novoDia.tipo} onChange={(e) => setNovoDia({ ...novoDia, tipo: e.target.value })}>
                  {[...new Set([...TIPOS, novoDia.tipo])].map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <button type="button" className="btn primary" disabled={salvando || !/^\d{4}-\d{2}-\d{2}$/.test(novoDia.data)} onClick={() => { void incluirDia(); }}>
                <Save size={14} strokeWidth={1.75} aria-hidden /> Gravar dia
              </button>
            </div>
          )}
          <div className="twrap tall">
            <table className="t">
              <thead><tr><th>Data</th><th>Dia</th><th>Descrição</th><th>Tipo</th><th /></tr></thead>
              <tbody>
                {doAno.map((d) => (
                  <tr key={d.data}>
                    <td className="mono">{dataBr(d.data)}</td><td>{diaSemana(d.data)}</td><td>{d.descricao || <span className="hint">—</span>}</td><td>{d.tipo}</td>
                    <td className="go-acoes">
                      <button type="button" className="btn small ghost" disabled={!podeEditar || salvando} onClick={() => tirarDia(d.data)}
                        aria-label={`Tirar ${dataBr(d.data)}`}><Trash2 size={13} strokeWidth={1.75} aria-hidden /></button>
                    </td>
                  </tr>
                ))}
                {!doAno.length && <tr><td className="empty-cell" colSpan={5}>Nenhum feriado ou dia não útil em {ano}.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {editar && (
        <CalendarioModal key={editar === 'novo' ? 'novo' : editar.id} alvo={editar === 'novo' ? null : editar} lista={lista} onFechar={() => setEditar(null)}
          onSalvar={async (b) => {
            const ok = await aplicar(() => (editar === 'novo' ? gestaoApi.criarCalendario(b) : gestaoApi.alterarCalendario(editar.id, b)),
              editar === 'novo' ? `Calendário «${b.nome}» criado.` : 'Calendário alterado.');
            if (ok) setEditar(null);
          }} />
      )}
    </div>
  );
}

interface ModalProps {
  alvo: Calendario | null; lista: Calendario[]; onFechar: () => void; onSalvar: (b: CalendarioIn) => Promise<void>;
}

function CalendarioModal({ alvo, lista, onFechar, onSalvar }: ModalProps) {
  const [v, setV] = useState<CalendarioIn>({ nome: alvo?.nome ?? '', inicio: alvo?.inicio ?? '', fim: alvo?.fim ?? '', descricao: alvo?.descricao ?? '', copiarDe: alvo ? undefined : lista[0]?.id ?? '' });
  const [salvando, setSalvando] = useState(false);
  const salvar = async () => {
    setSalvando(true);
    await onSalvar(v);
    setSalvando(false);
  };
  return (
    <Modal aberto titulo={alvo ? `Editar · ${alvo.nome}` : 'Novo calendário'} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || !v.nome.trim()} onClick={() => { void salvar(); }}>
            <Save size={14} strokeWidth={1.75} aria-hidden /> {salvando ? 'Salvando…' : 'Salvar'}
          </button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo">
          <label htmlFor="go-calm-nome">Nome *</label>
          <input id="go-calm-nome" className="input" maxLength={160} value={v.nome} onChange={(e) => setV({ ...v, nome: e.target.value })} />
        </div>
        <div className="field">
          <label htmlFor="go-calm-ini">Vale a partir de</label>
          <input id="go-calm-ini" className="input" type="month" value={v.inicio} onChange={(e) => setV({ ...v, inicio: e.target.value })} />
        </div>
        <div className="field">
          <label htmlFor="go-calm-fim">Até</label>
          <input id="go-calm-fim" className="input" type="month" value={v.fim} onChange={(e) => setV({ ...v, fim: e.target.value })} />
        </div>
        {!alvo && (
          <div className="field go-largo">
            <label htmlFor="go-calm-copia">Começar com os dias de</label>
            <select id="go-calm-copia" className="select" value={v.copiarDe ?? ''} onChange={(e) => setV({ ...v, copiarDe: e.target.value })}>
              <option value="">Nenhum (calendário vazio)</option>
              {lista.map((c) => <option key={c.id} value={c.id}>{c.nome} ({c.dias.length} dias)</option>)}
            </select>
          </div>
        )}
        <div className="field go-largo">
          <label htmlFor="go-calm-desc">Descrição</label>
          <textarea id="go-calm-desc" className="input" rows={3} maxLength={4000} value={v.descricao} onChange={(e) => setV({ ...v, descricao: e.target.value })} />
        </div>
      </div>
    </Modal>
  );
}
