import { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown } from 'lucide-react';
import { semAcento } from '../../utils/formato';

export interface AcaoMultiSelect {
  rotulo: string;
  /** Recebe todos os itens (na ordem) e devolve os que ficam marcados. */
  aplicar: (itens: string[]) => string[];
}

export interface MultiSelectProps {
  itens: string[];
  selecionados: string[];
  onChange: (selecionados: string[]) => void;
  /** Nome no singular e plural para o rótulo do botão: ['empresa', 'empresas']. */
  nome: [string, string];
  /** Feminino muda «Nenhum/Todos» → «Nenhuma/Todas». */
  feminino?: boolean;
  formatar?: (v: string) => string;
  /** Ações extras além de «Marcar todos / Desmarcar todos». */
  acoes?: AcaoMultiSelect[];
  busca?: boolean;
  alinhar?: 'esquerda' | 'direita';
  desabilitado?: boolean;
  /** Texto quando não há itens. */
  vazio?: string;
}

/**
 * Lista suspensa de seleção múltipla (.dd de ui.css): botão com resumo, painel com ações,
 * busca opcional e caixas de marcação. Fecha no clique fora e no Esc.
 */
export default function MultiSelect({
  itens, selecionados, onChange, nome, feminino, formatar, acoes, busca, alinhar, desabilitado, vazio,
}: MultiSelectProps) {
  const [aberto, setAberto] = useState(false);
  const [q, setQ] = useState('');
  const ref = useRef<HTMLDivElement>(null);
  const sel = useMemo(() => new Set(selecionados), [selecionados]);

  useEffect(() => {
    if (!aberto) return;
    const fora = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setAberto(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setAberto(false); };
    document.addEventListener('mousedown', fora);
    document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', fora); document.removeEventListener('keydown', esc); };
  }, [aberto]);

  const visiveis = useMemo(() => {
    const qq = semAcento(q);
    return qq ? itens.filter((i) => semAcento(i).includes(qq)) : itens;
  }, [itens, q]);

  const marcados = itens.filter((i) => sel.has(i));
  const todos = feminino ? 'Todas' : 'Todos';
  const nenhum = feminino ? 'Nenhuma' : 'Nenhum';
  const fmt = formatar ?? ((v: string) => v);
  let resumo: string;
  if (!itens.length) resumo = vazio ?? `Sem ${nome[1]}`;
  else if (!marcados.length) resumo = `${nenhum} ${nome[0]}`;
  else if (marcados.length === itens.length) resumo = `${todos} ${feminino ? 'as' : 'os'} ${nome[1]} (${itens.length})`;
  else if (marcados.length === 1) resumo = fmt(marcados[0]);
  else resumo = `${marcados.length} ${nome[1]}`;

  const alternar = (item: string) => {
    const n = new Set(sel);
    if (n.has(item)) n.delete(item); else n.add(item);
    onChange(itens.filter((i) => n.has(i)));
  };

  const acoesTodas: AcaoMultiSelect[] = [
    { rotulo: `Marcar ${todos.toLowerCase()}`, aplicar: (all) => all },
    { rotulo: `Desmarcar ${todos.toLowerCase()}`, aplicar: () => [] },
    ...(acoes ?? []),
  ];
  if (busca) {
    acoesTodas.push({ rotulo: 'Marcar visíveis', aplicar: () => [...new Set([...marcados, ...visiveis])] });
  }

  return (
    <div className="dd" ref={ref}>
      <button
        type="button"
        className={`btn dd-btn${aberto ? ' on' : ''}`}
        onClick={() => setAberto(!aberto)}
        disabled={desabilitado || !itens.length}
        title={marcados.length ? marcados.map(fmt).join(', ').slice(0, 300) : undefined}
      >
        <span className="ellipsis">{resumo}</span>
        <ChevronDown size={14} strokeWidth={1.75} aria-hidden />
      </button>
      {aberto && (
        <div className={`dd-panel${alinhar === 'direita' ? ' right' : ''}`}>
          <div className="dd-actions">
            {acoesTodas.map((a) => (
              <button key={a.rotulo} type="button" className="btn small" onClick={() => onChange(a.aplicar(itens))}>
                {a.rotulo}
              </button>
            ))}
          </div>
          {busca && (
            <input
              className="input dd-search"
              type="search"
              placeholder={`Pesquisar ${nome[0]}…`}
              value={q}
              onChange={(e) => setQ(e.target.value)}
              autoFocus
            />
          )}
          <div className="dd-list">
            {visiveis.map((item) => (
              <label key={item} className="dd-opt">
                <input type="checkbox" checked={sel.has(item)} onChange={() => alternar(item)} />
                <span>{fmt(item)}</span>
              </label>
            ))}
            {!visiveis.length && <div className="dd-opt muted">Nada encontrado.</div>}
          </div>
          <div className="dd-meta">{marcados.length} de {itens.length}{busca ? ` • ${visiveis.length} visíveis` : ''}</div>
        </div>
      )}
    </div>
  );
}
