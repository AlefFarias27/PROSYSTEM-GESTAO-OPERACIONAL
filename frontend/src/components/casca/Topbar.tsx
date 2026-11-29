/**
 * Barra do topo do ProSystem — porte desacoplado.
 *
 * Estrutura idêntica à do sistema de origem: `.crumbs > .crumbleft + .gsearch + .crumbright`.
 * Três coisas moram aqui e em nenhum outro lugar:
 *
 *   1. IDENTIDADE DA TELA — título e subtítulo. Quem calcula é a aplicação (um mapa de
 *      rota → par de textos, como o `TITULOS` do original); a barra só desenha.
 *   2. BUSCA GLOBAL — um BOTÃO com cara de campo, que abre a paleta de comandos. Não é
 *      um input: a busca do ProSystem não filtra a tela, ela navega.
 *   3. EXIBIÇÃO — zoom e densidade. São as duas únicas preferências sem um elemento na
 *      tela onde pendurar o controle; por isso ficam num menu e nada mais entra aqui.
 *
 * O resto (pastilha de período, botão de filtros, sino de alertas) entra pelo slot
 * `acoes`, porque é vocabulário do sistema de despesas e não da casca. O sino está em
 * `referencia/Alertas.original.tsx` se você quiser um igual — o CSS dele já vem em
 * `casca.css`.
 */
import { useEffect, useRef, useState, type ReactNode } from 'react';

import { ZOOMS, type Densidade } from './prefs';

export interface TopbarProps {
  titulo: string;
  sub?: string;
  /** Abre a paleta de comandos. Sem isto a busca global não é desenhada. */
  onBuscar?: () => void;
  /** Texto dentro da busca. O padrão diz o que ELA faz, não «pesquisar». */
  dicaBusca?: string;
  /** Pastilhas e botões do próprio sistema, à direita, antes de «Exibição». */
  acoes?: ReactNode;
  zoom: number;
  setZoom: (z: number) => void;
  densidade: Densidade;
  setDensidade: (d: Densidade) => void;
}

const DENSIDADES: [Densidade, string][] = [
  ['compact', 'Compacta'],
  ['normal', 'Normal'],
  ['amplo', 'Ampla'],
];

export default function Topbar({
  titulo, sub, onBuscar, dicaBusca = 'Buscar tela, filtro ou ação…', acoes,
  zoom, setZoom, densidade, setDensidade,
}: TopbarProps) {
  const [exib, setExib] = useState(false);
  const refExib = useRef<HTMLDivElement>(null);

  // Menu suspenso fecha no clique fora e no Esc. Sem os dois ele fica aberto atrás do
  // conteúdo e o próximo clique da pessoa é para fechá-lo, não para trabalhar.
  useEffect(() => {
    if (!exib) return;
    const fora = (e: MouseEvent) => {
      if (refExib.current && !refExib.current.contains(e.target as Node)) setExib(false);
    };
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setExib(false); };
    document.addEventListener('mousedown', fora);
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('mousedown', fora);
      document.removeEventListener('keydown', esc);
    };
  }, [exib]);

  return (
    <div className="crumbs">
      <div className="crumbleft">
        <div className="tt">
          {titulo}
          {sub && <small>{sub}</small>}
        </div>
      </div>

      {onBuscar && (
        <button
          className="gsearch gbtn"
          onClick={onBuscar}
          title="Buscar tela, filtro ou ação (Ctrl+K)"
        >
          <span className="gic">⌕</span>
          <span className="gtx">{dicaBusca}</span>
          <span className="gkbd">Ctrl K</span>
        </button>
      )}

      <div className="crumbright">
        {acoes}

        <div className="exib" ref={refExib}>
          <button
            className={`fbtn${exib ? ' on' : ''}`}
            onClick={() => setExib(!exib)}
            title="Zoom e densidade das tabelas"
          >
            Exibição <span>{exib ? '⌃' : '⌄'}</span>
          </button>

          {exib && (
            <div className="popmenu">
              <div className="pm-l">Zoom da interface</div>
              <div className="pm-seg">
                {ZOOMS.map((z) => (
                  <button key={z} className={zoom === z ? 'on' : ''} onClick={() => setZoom(z)}>
                    {Math.round(z * 100)}%
                  </button>
                ))}
              </div>

              <div className="pm-l">Altura das linhas</div>
              <div className="pm-seg">
                {DENSIDADES.map(([d, t]) => (
                  <button
                    key={d}
                    className={densidade === d ? 'on' : ''}
                    onClick={() => setDensidade(d)}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
