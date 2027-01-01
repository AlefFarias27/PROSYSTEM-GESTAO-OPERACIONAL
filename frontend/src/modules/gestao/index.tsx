/**
 * MÓDULO GESTÃO OPERACIONAL — fechamento do balancete (árvore do plano do Focco), certificados digitais,
 * obrigações fiscais recorrentes, processos Tramita e intimações fiscais por empresa (`docs/gestao-api.md`).
 *
 * Contrato com o Layout e com o App (não renomear as exportações):
 *   GestaoProvider — contexto (usuário, gestor, usuários da Central, empresas do Focco) e registros na visão escolhida
 *   GestaoAcoes    — no topo: «Todos os registros / Meus registros» para o gestor; «Meus registros» para os demais
 *   GestaoVisaoGeralPage, GestaoBalancetePage, GestaoCertificadosPage, GestaoAtividadesPage, GestaoProcessosPage,
 *   GestaoIntimacoesPage, GestaoCadastrosPage, GestaoCalendarioPage
 */
import './gestao.css';
import { GestaoProvider, useGestao } from './GestaoContext';

export { GestaoProvider };
export { default as GestaoVisaoGeralPage } from './pages/VisaoGeralPage';
export { default as GestaoCadastrosPage } from './pages/CadastrosPage';
export { default as GestaoBalancetePage } from './pages/BalancetePage';
export { default as GestaoCalendarioPage } from './pages/CalendarioPage';
export { default as GestaoCatalogoPage } from './pages/CatalogoPage';
export { default as GestaoPerfisPage } from './pages/PerfisPage';
export { default as GestaoPlanejamentoPage } from './pages/PlanejamentoMensalPage';
export { default as GestaoOcorrenciasPage } from './pages/OcorrenciasPage';
export { default as GestaoVinculosPage } from './pages/VinculosPage';
export { default as GestaoSetoresPage } from './pages/SetoresPage';
export {
  AtividadesPage as GestaoAtividadesPage, CertificadosPage as GestaoCertificadosPage, IntimacoesPage as GestaoIntimacoesPage,
  ProcessosPage as GestaoProcessosPage,
} from './pages/OperacionaisPages';

/** Topo: o gestor, ou quem tem subordinado na hierarquia de Setores, alterna entre todos os registros (os
 * seus e os de quem está abaixo) e só os seus; os demais veem só os seus, sem alternador. */
export function GestaoAcoes() {
  const { contexto, escopo, setEscopo } = useGestao();
  if (!contexto) return null;
  if (!contexto.gestor && !contexto.subordinados.length) {
    return <span className="tchip" title="Você vê os registros em que é o responsável">Meus registros</span>;
  }
  return (
    <div className="go-escopo" role="group" aria-label="Registros exibidos">
      <button type="button" className={`fbtn${escopo === 'todos' ? ' on' : ''}`} aria-pressed={escopo === 'todos'} onClick={() => setEscopo('todos')}>
        Todos os registros
      </button>
      <button type="button" className={`fbtn${escopo === 'meus' ? ' on' : ''}`} aria-pressed={escopo === 'meus'} onClick={() => setEscopo('meus')}>
        Meus registros
      </button>
    </div>
  );
}
