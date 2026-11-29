import { BrowserRouter } from 'react-router-dom';
import { AcessoProvider } from './context/AcessoContext';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './components/ui';
import { GestaoProvider } from './modules/gestao';
import AppRoutes from './routes';

/** O provedor do módulo fica ACIMA das rotas: contexto e registros sobrevivem à troca de tela. As permissões
 *  (AcessoProvider) vêm antes: o módulo só lê a API das telas que a pessoa pode ver. */
function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AcessoProvider>
          <ToastProvider>
            <GestaoProvider>
              <AppRoutes />
            </GestaoProvider>
          </ToastProvider>
        </AcessoProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
