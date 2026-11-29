/** Peças comuns às telas da Gestão Operacional: etiqueta de situação, prazo com «em N dias», barra de filtros e cabeçalho. */
import type { ReactNode } from 'react';
import { Search } from 'lucide-react';
import { useGestao } from '../GestaoContext';
import type { FiltrosEstado } from '../core/filtros';
import { PRAZOS, dataBr, diasAte, quando, type FiltroPrazo, type Situacao } from '../core/situacao';

export function SituacaoTag({ s }: { s: Situacao }) {
  return (
    <span className={`tag${s.tom === 'neutro' ? '' : ` ${s.tom}`}`}>
      {s.rotulo}{s.atrasado && s.rotulo !== 'Vencido' && s.rotulo !== 'Em atraso' ? ' · prazo vencido' : ''}
    </span>
  );
}

export function Prazo({ data, fechado }: { data: string; fechado?: boolean }) {
  if (!data) return <span className="hint">sem prazo</span>;
  const n = diasAte(data) ?? 0;
  return (
    <span className={`go-prazo${!fechado && n < 0 ? ' atrasado' : !fechado && n <= 7 ? ' perto' : ''}`}>
      {dataBr(data)}{!fechado && <small> {quando(data)}</small>}
    </span>
  );
}

interface FiltrosProps {
  f: FiltrosEstado;
  setF: (f: FiltrosEstado) => void;
  situacoes: string[];
  rotuloPrazo?: string;
  children?: ReactNode;
}

/** Busca, empresa, situação, prazo e — só para o gestor vendo todos — responsável. */
export function BarraFiltros({ f, setF, situacoes, rotuloPrazo = 'Prazo', children }: FiltrosProps) {
  const { contexto, registros } = useGestao();
  const verResponsavel = !!contexto?.gestor && registros?.escopo === 'todos';
  const mudar = (campo: keyof FiltrosEstado, v: string) => setF({ ...f, [campo]: v });
  const algum = Object.values(f).some(Boolean);
  return (
    <div className="filters go-filtros filtros-tela">
      <div className="field go-busca">
        <label htmlFor="go-busca">Buscar</label>
        <div className="go-busca-in">
          <Search size={14} strokeWidth={1.75} aria-hidden />
          <input id="go-busca" className="input" type="search" placeholder="nome, número, assunto…" value={f.busca} onChange={(e) => mudar('busca', e.target.value)} />
        </div>
      </div>
      <div className="field">
        <label htmlFor="go-empresa">Empresa</label>
        <select id="go-empresa" className="select" value={f.empresa} onChange={(e) => mudar('empresa', e.target.value)}>
          <option value="">Todas</option>
          {(contexto?.empresas ?? []).map((e) => <option key={e.chave} value={e.chave}>{e.nome}</option>)}
        </select>
      </div>
      <div className="field narrow">
        <label htmlFor="go-situacao">Situação</label>
        <select id="go-situacao" className="select" value={f.situacao} onChange={(e) => mudar('situacao', e.target.value)}>
          <option value="">Todas</option>
          {situacoes.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>
      <div className="field narrow">
        <label htmlFor="go-prazo">{rotuloPrazo}</label>
        <select id="go-prazo" className="select" value={f.prazo} onChange={(e) => mudar('prazo', e.target.value as FiltroPrazo)}>
          {PRAZOS.map(([v, r]) => <option key={v} value={v}>{r}</option>)}
        </select>
      </div>
      {verResponsavel && (
        <div className="field">
          <label htmlFor="go-resp">Responsável</label>
          <select id="go-resp" className="select" value={f.responsavel} onChange={(e) => mudar('responsavel', e.target.value)}>
            <option value="">Todos</option>
            {(contexto?.usuarios ?? []).map((u) => <option key={u.username} value={u.username}>{u.nome}</option>)}
          </select>
        </div>
      )}
      {algum && <button type="button" className="btn ghost small" onClick={() => setF({ busca: '', empresa: '', situacao: '', prazo: '', responsavel: '' })}>Limpar filtros</button>}
      {children}
    </div>
  );
}

/** Aviso de carregamento/erro e do Focco fora do ar; devolve o conteúdo quando há dados. */
export function Carregando({ children }: { children: ReactNode }) {
  const { contexto, registros, erro } = useGestao();
  if (erro && !registros) return <div className="notice err">{erro}</div>;
  if (!registros || !contexto) {
    return <div className="card"><div className="empty"><span className="spinner" aria-hidden /> Carregando…</div></div>;
  }
  return (
    <>
      {erro && <div className="notice err">{erro}</div>}
      {contexto.aviso && <div className="notice warn">{contexto.aviso}</div>}
      {children}
    </>
  );
}
