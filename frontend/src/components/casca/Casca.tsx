/**
 * A casca: `.app > .side + .main > (.topbar + .content)`.
 *
 * Este componente existe para que a estrutura não seja remontada à mão no projeto de
 * destino — é ela que dá o comportamento, não só o desenho:
 *
 *   - `.app.collapsed` é o que encolhe a barra para 66px. A classe vive no CONTAINER,
 *     não na barra: todo o modo recolhido (marca, rótulos, balão, distintivo, rodapé)
 *     depende de `.app.collapsed` como ancestral;
 *   - `.topbar` é `position: sticky` e envolve a barra do topo MAIS o que vier em
 *     `barraExtra` (no sistema de origem, o bloco de filtros): as duas rolam juntas e
 *     grudam juntas;
 *   - o zoom é aplicado com a propriedade `zoom` em `.content` e não em `.app`, senão
 *     o menu e o topo escalam junto e a barra lateral deixa de caber na tela;
 *   - a densidade vira `body.dens-*` (ver `usePrefsCasca`).
 */
import type { ReactNode } from 'react';

import Sidebar, {
  type ContextoLateral, type Distintivo, type ItemMenu, type UsuarioLateral,
} from './Sidebar';
import Topbar from './Topbar';
import { usePrefsCasca } from './prefs';

export interface CascaProps {
  itens: ItemMenu[];
  sistema: string;
  titulo: string;
  sub?: string;
  distintivo?: (id: string) => Distintivo | null;
  contexto?: ContextoLateral | null;
  usuario?: UsuarioLateral | null;
  onSair?: () => void;
  onBuscar?: () => void;
  dicaBusca?: string;
  /** Pastilhas e botões próprios do sistema, à direita na barra do topo. */
  acoes?: ReactNode;
  /** Faixa sob a barra do topo, DENTRO do sticky: filtros, abas, avisos de escopo. */
  barraExtra?: ReactNode;
  marca?: { logo: string; mark: string; motto: string };
  /** Chave do localStorage das preferências. Troque se o projeto já usa `casca_prefs`. */
  prefsChave?: string;
  children: ReactNode;
}

export default function Casca({
  itens, sistema, titulo, sub, distintivo, contexto, usuario, onSair,
  onBuscar, dicaBusca, acoes, barraExtra, marca, prefsChave, children,
}: CascaProps) {
  const {
    sidebarRecolhida, zoom, densidade, alternarSidebar, setZoom, setDensidade,
  } = usePrefsCasca(prefsChave);

  return (
    <div className={`app${sidebarRecolhida ? ' collapsed' : ''}`}>
      <Sidebar
        itens={itens}
        sistema={sistema}
        recolhida={sidebarRecolhida}
        onRecolher={alternarSidebar}
        distintivo={distintivo}
        contexto={contexto}
        usuario={usuario}
        onSair={onSair}
        marca={marca}
      />

      <div className="main">
        <div className="topbar">
          <Topbar
            titulo={titulo}
            sub={sub}
            onBuscar={onBuscar}
            dicaBusca={dicaBusca}
            acoes={acoes}
            zoom={zoom}
            setZoom={setZoom}
            densidade={densidade}
            setDensidade={setDensidade}
          />
          {barraExtra}
        </div>

        {/* `zoom` é propriedade não padronizada, e é de propósito: escala a subárvore
            inteira sem reescrever medida nenhuma, e é o que o sistema de origem usa. */}
        <div className="content" style={{ zoom }}>{children}</div>
      </div>
    </div>
  );
}
