/**
 * Tela cheia de um elemento: usa a Fullscreen API quando o navegador deixa; senão (ex.: página
 * dentro de iframe sem `allowfullscreen`) o elemento recebe a classe `.tela-cheia-simulada`, que
 * o faz cobrir a janela, e Esc fecha. O estado acompanha `fullscreenchange`, então sair com Esc
 * também atualiza o botão. Uma implementação só para todas as telas (ferramenta do Layout).
 */
import { useCallback, useEffect, useState } from 'react';

export interface TelaCheia {
  ativa: boolean;
  alternar: () => void;
}

const CLASSE_SIMULADA = 'tela-cheia-simulada';

export function useTelaCheia(alvo: () => HTMLElement | null): TelaCheia {
  const [nativa, setNativa] = useState(false);
  const [simulada, setSimulada] = useState(false);

  useEffect(() => {
    const aoMudar = () => setNativa(document.fullscreenElement !== null && document.fullscreenElement === alvo());
    document.addEventListener('fullscreenchange', aoMudar);
    return () => document.removeEventListener('fullscreenchange', aoMudar);
  }, [alvo]);

  useEffect(() => {
    const el = alvo();
    if (!simulada || !el) return undefined;
    el.classList.add(CLASSE_SIMULADA);
    const aoTeclar = (e: KeyboardEvent) => { if (e.key === 'Escape') setSimulada(false); };
    document.addEventListener('keydown', aoTeclar);
    return () => {
      el.classList.remove(CLASSE_SIMULADA);
      document.removeEventListener('keydown', aoTeclar);
    };
  }, [alvo, simulada]);

  const alternar = useCallback(() => {
    const el = alvo();
    if (nativa) void document.exitFullscreen();
    else if (simulada) setSimulada(false);
    else if (document.fullscreenEnabled && el) el.requestFullscreen().catch(() => setSimulada(true));
    else setSimulada(true);
  }, [alvo, nativa, simulada]);

  return { ativa: nativa || simulada, alternar };
}
