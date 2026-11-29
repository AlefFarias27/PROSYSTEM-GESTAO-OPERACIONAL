/**
 * Abas dos Utilitários: logo abaixo do topo, as abas do módulo que a pessoa pode ver (Central de Acesso).
 * Com uma aba só, não aparecem (o título já diz qual é). `InicioUtilitario` abre o módulo na primeira aba
 * permitida.
 */
import { Navigate, NavLink, useLocation } from 'react-router-dom';
import { useAcesso } from '../../context/AcessoContext';
import SemAcesso from './SemAcesso';
import { UTILITARIOS, utilitarioDaRota } from './utilitarios';

export default function AbasUtilitario() {
  const { pathname } = useLocation();
  const { pode } = useAcesso();
  const achado = utilitarioDaRota(pathname);
  if (!achado) return null;
  const abas = achado.util.abas.filter((a) => pode(a.tela));
  if (abas.length < 2) return null;
  return (
    <nav className="tabs util-abas" aria-label={`Utilitários · ${achado.util.rotulo}`}>
      {abas.map((a) => (
        <NavLink key={a.rota} to={`/${a.rota}`} className={({ isActive }) => (isActive ? 'on' : '')}>
          <a.Icone size={14} strokeWidth={1.75} aria-hidden /> {a.rotulo}
        </NavLink>
      ))}
    </nav>
  );
}

export function InicioUtilitario({ id }: { id: string }) {
  const { pode, carregando } = useAcesso();
  if (carregando) return null;
  const util = UTILITARIOS.find((u) => u.id === id);
  const aba = util?.abas.find((a) => pode(a.tela));
  return aba ? <Navigate to={`/${aba.rota}`} replace /> : <SemAcesso />;
}
