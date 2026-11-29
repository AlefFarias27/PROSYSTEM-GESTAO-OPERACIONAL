/**
 * Ferramentas de todas as telas, à direita na barra do topo (depois das ações do módulo):
 *  - «Filtros»: mostra/esconde os blocos de filtro da tela — todo bloco marcado com a classe
 *    `filtros-tela` (faixa da DRE e das Demonstrações, filtros do Tributário, PER/DCOMP,
 *    Fechamento, Visão geral). Aparece só quando a tela tem um. A escolha fica neste navegador.
 *  - «Tela cheia»: leva a área da tela (`.main`: barra do topo, filtros e conteúdo) para a tela
 *    inteira, sem o menu lateral (`hooks/useTelaCheia`).
 */
import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Filter, FilterX, Maximize2, Minimize2 } from 'lucide-react';

import { useTelaCheia } from '../../hooks/useTelaCheia';
import './ferramentas.css';

const CHAVE = 'prosystem_filtros_ocultos';
const CLASSE_OCULTOS = 'filtros-ocultos';

function lerOcultos(): boolean {
  try { return localStorage.getItem(CHAVE) === '1'; } catch { return false; }
}

const areaDaTela = () => document.querySelector<HTMLElement>('.app > .main');

export default function FerramentasTela() {
  const { pathname } = useLocation();
  const [ocultos, setOcultos] = useState(lerOcultos);
  const [temFiltros, setTemFiltros] = useState(false);
  const telaCheia = useTelaCheia(areaDaTela);

  useEffect(() => {
    document.body.classList.toggle(CLASSE_OCULTOS, ocultos);
    try { localStorage.setItem(CHAVE, ocultos ? '1' : '0'); } catch { /* sem storage */ }
  }, [ocultos]);
  useEffect(() => () => document.body.classList.remove(CLASSE_OCULTOS), []);

  // Os filtros aparecem depois que a tela carrega: observa a área até eles surgirem ou sumirem.
  useEffect(() => {
    const area = areaDaTela();
    if (!area) return undefined;
    const ver = () => setTemFiltros(area.querySelector('.filtros-tela') !== null);
    ver();
    const obs = new MutationObserver(ver);
    obs.observe(area, { childList: true, subtree: true });
    return () => obs.disconnect();
  }, [pathname]);

  const IconeFiltro = ocultos ? Filter : FilterX;
  const IconeTela = telaCheia.ativa ? Minimize2 : Maximize2;
  return (
    <>
      {temFiltros && (
        <button type="button" className={`fbtn${ocultos ? ' on' : ''}`} onClick={() => setOcultos(!ocultos)} aria-pressed={ocultos}
          title={ocultos ? 'Mostrar os filtros da tela' : 'Esconder os filtros da tela'}>
          <IconeFiltro size={14} strokeWidth={1.75} aria-hidden /> {ocultos ? 'Mostrar filtros' : 'Esconder filtros'}
        </button>
      )}
      <button type="button" className={`fbtn${telaCheia.ativa ? ' on' : ''}`} onClick={telaCheia.alternar} aria-pressed={telaCheia.ativa}
        title={telaCheia.ativa ? 'Voltar ao layout normal (Esc)' : 'Ver a tela ocupando a tela inteira, sem o menu'}>
        <IconeTela size={14} strokeWidth={1.75} aria-hidden /> {telaCheia.ativa ? 'Sair da tela cheia' : 'Tela cheia'}
      </button>
    </>
  );
}
