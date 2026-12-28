import { useEffect } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { useAcesso } from './context/AcessoContext';
import { useAuth } from './context/AuthContext';
import { ITENS } from './components/layout/menu';
import Layout from './components/layout/Layout';
import { InicioUtilitario } from './components/layout/AbasUtilitario';
import { REDIRECIONAMENTOS, UTILITARIOS } from './components/layout/utilitarios';
import {
  GestaoAtividadesPage, GestaoBalancetePage, GestaoCadastrosPage, GestaoCalendarioPage, GestaoCatalogoPage,
  GestaoCertificadosPage, GestaoIntimacoesPage, GestaoOcorrenciasPage, GestaoPerfisPage, GestaoPlanejamentoPage,
  GestaoProcessosPage, GestaoValidacoesPage, GestaoVinculosPage, GestaoVisaoGeralPage,
} from './modules/gestao';
import { AcessoPage } from './modules/acesso';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { usuario, carregando } = useAuth();

  // Sem sessão (o gate do servidor normalmente já barra): reinicia o SSO. Sem código,
  // o backend redireciona ao login do portal.
  useEffect(() => {
    if (!carregando && !usuario) window.location.href = '/sso';
  }, [carregando, usuario]);

  if (carregando || !usuario) return null;
  return <>{children}</>;
}

/** Início: a primeira tela do menu que a pessoa pode ver (a Visão geral para quem tem tudo). */
function Inicio() {
  const { pode, carregando } = useAcesso();
  if (carregando) return null;
  const ve = (id: string) => {
    const util = UTILITARIOS.find((u) => u.id === id);
    return util ? util.abas.some((a) => pode(a.tela)) : pode(id);
  };
  const primeira = ITENS.find((i) => ve(i.id))?.id;
  return <Navigate to={primeira ? `/${primeira}` : '/sem-acesso'} replace />;
}

export default function AppRoutes() {
  return (
    <ProtectedRoute>
      <Layout>
        <Routes>
          <Route path="/" element={<Inicio />} />
          <Route path="/gestao" element={<GestaoVisaoGeralPage />} />
          <Route path="/gestao/contabeis" element={<GestaoBalancetePage />} />
          <Route path="/gestao/certificados" element={<GestaoCertificadosPage />} />
          <Route path="/gestao/fiscais" element={<GestaoAtividadesPage />} />
          <Route path="/gestao/tramita" element={<GestaoProcessosPage />} />
          <Route path="/gestao/intimacoes" element={<GestaoIntimacoesPage />} />
          <Route path="/gestao/ocorrencias" element={<GestaoOcorrenciasPage />} />
          {/* Utilitários: /utilitarios/<módulo> abre na primeira aba permitida. */}
          <Route path="/utilitarios" element={<Navigate to="/utilitarios/gestao" replace />} />
          {UTILITARIOS.map((u) => <Route key={u.id} path={`/${u.id}`} element={<InicioUtilitario id={u.id} />} />)}
          <Route path="/utilitarios/gestao/cadastros" element={<GestaoCadastrosPage />} />
          <Route path="/utilitarios/gestao/calendario" element={<GestaoCalendarioPage />} />
          <Route path="/utilitarios/gestao/catalogo" element={<GestaoCatalogoPage />} />
          <Route path="/utilitarios/gestao/perfis" element={<GestaoPerfisPage />} />
          <Route path="/utilitarios/gestao/validacoes" element={<GestaoValidacoesPage />} />
          <Route path="/utilitarios/gestao/vinculos" element={<GestaoVinculosPage />} />
          <Route path="/utilitarios/gestao/planejamento" element={<GestaoPlanejamentoPage />} />
          {REDIRECIONAMENTOS.map(([antiga, nova]) => <Route key={antiga} path={`/${antiga}`} element={<Navigate to={`/${nova}`} replace />} />)}
          <Route path="/acesso" element={<AcessoPage />} />
          <Route path="/sem-acesso" element={null} />
          <Route path="*" element={<Inicio />} />
        </Routes>
      </Layout>
    </ProtectedRoute>
  );
}
