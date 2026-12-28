/** Peças comuns às telas da Gestão Operacional: etiqueta de situação, prazo com «em N dias», barra de filtros e cabeçalho. */
import type { ReactNode } from 'react';
import { Search } from 'lucide-react';
import { MultiSelect } from '../../../components/ui';
import { useGestao } from '../GestaoContext';
import { FILTROS_VAZIOS, filtroAtivo, type FiltrosEstado } from '../core/filtros';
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
  const { contexto, registros, nomeUsuario } = useGestao();
  const verResponsavel = !!contexto?.gestor && registros?.escopo === 'todos';
  const nomesEmpresa = new Map((contexto?.empresas ?? []).map((e) => [e.chave, e.nome]));
  return (
    <div className="filters go-filtros filtros-tela">
      <div className="field go-busca">
        <label htmlFor="go-busca">Buscar</label>
        <div className="go-busca-in">
          <Search size={14} strokeWidth={1.75} aria-hidden />
          <input id="go-busca" className="input" type="search" placeholder="nome, número, assunto…" value={f.busca} onChange={(e) => setF({ ...f, busca: e.target.value })} />
        </div>
      </div>
      <div className="field">
        <label>Empresa</label>
        <MultiSelect itens={(contexto?.empresas ?? []).map((e) => e.chave)} selecionados={f.empresas}
          onChange={(empresas) => setF({ ...f, empresas })} nome={['empresa', 'empresas']}
          formatar={(c) => nomesEmpresa.get(c) ?? c} busca vazio="Sem empresas" />
      </div>
      <div className="field narrow">
        <label>Situação</label>
        <MultiSelect itens={situacoes} selecionados={f.situacoes} onChange={(situacoes2) => setF({ ...f, situacoes: situacoes2 })}
          nome={['situação', 'situações']} feminino />
      </div>
      <div className="field narrow">
        <label htmlFor="go-prazo">{rotuloPrazo}</label>
        <select id="go-prazo" className="select" value={f.prazo} onChange={(e) => setF({ ...f, prazo: e.target.value as FiltroPrazo })}>
          {PRAZOS.map(([v, r]) => <option key={v} value={v}>{r}</option>)}
        </select>
      </div>
      {verResponsavel && (
        <div className="field">
          <label>Responsável</label>
          <MultiSelect itens={(contexto?.usuarios ?? []).map((u) => u.username)} selecionados={f.responsaveis}
            onChange={(responsaveis) => setF({ ...f, responsaveis })} nome={['responsável', 'responsáveis']}
            formatar={nomeUsuario} busca vazio="Sem usuários" />
        </div>
      )}
      {filtroAtivo(f) && <button type="button" className="btn ghost small" onClick={() => setF(FILTROS_VAZIOS)}>Limpar filtros</button>}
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
