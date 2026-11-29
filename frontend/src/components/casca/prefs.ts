/**
 * Preferências da casca: menu recolhido, zoom e densidade.
 *
 * O sistema de origem guarda isso no store global (zustand). Aqui é um hook sem
 * dependência nenhuma, porque a casca é a única coisa que lê estes três valores — e
 * obrigar o projeto de destino a adotar um store por causa da barra lateral seria
 * cobrar caro por pouco.
 *
 * PERSISTE em localStorage, e falhar é silencioso de propósito: em modo privativo o
 * acesso lança, e a barra lateral não é motivo para a aplicação não subir.
 */
import { useCallback, useEffect, useState } from 'react';

export type Densidade = 'compact' | 'normal' | 'amplo';

/** Degraus oferecidos no menu «Exibição». Os mesmos do sistema de origem. */
export const ZOOMS = [0.9, 1, 1.1, 1.25, 1.5] as const;

export interface Prefs {
  sidebarRecolhida: boolean;
  zoom: number;
  densidade: Densidade;
}

const PADRAO: Prefs = { sidebarRecolhida: false, zoom: 1, densidade: 'normal' };

function ler(chave: string): Prefs {
  try {
    const cru = localStorage.getItem(chave);
    if (!cru) return PADRAO;
    const p = JSON.parse(cru) as Partial<Prefs>;
    return {
      sidebarRecolhida: !!p.sidebarRecolhida,
      zoom: typeof p.zoom === 'number' ? p.zoom : PADRAO.zoom,
      densidade: p.densidade ?? PADRAO.densidade,
    };
  } catch {
    return PADRAO;
  }
}

export function usePrefsCasca(chave = 'casca_prefs') {
  const [prefs, setPrefs] = useState<Prefs>(() => ler(chave));

  useEffect(() => {
    try {
      localStorage.setItem(chave, JSON.stringify(prefs));
    } catch {
      /* modo privativo: a preferência não persiste, a app segue funcionando */
    }
  }, [chave, prefs]);

  // A densidade é aplicada por `body.dens-*` — a folha seleciona a partir da BODY, não
  // do container da app. Pôr a classe no `.app` faz o controle não surtir efeito.
  useEffect(() => {
    document.body.classList.remove('dens-compact', 'dens-normal', 'dens-amplo');
    document.body.classList.add(`dens-${prefs.densidade}`);
  }, [prefs.densidade]);

  const alternarSidebar = useCallback(
    () => setPrefs((p) => ({ ...p, sidebarRecolhida: !p.sidebarRecolhida })),
    [],
  );
  const setZoom = useCallback((zoom: number) => setPrefs((p) => ({ ...p, zoom })), []);
  const setDensidade = useCallback(
    (densidade: Densidade) => setPrefs((p) => ({ ...p, densidade })),
    [],
  );

  return { ...prefs, alternarSidebar, setZoom, setDensidade };
}
