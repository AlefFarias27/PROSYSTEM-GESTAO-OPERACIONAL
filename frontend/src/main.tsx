import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
// ORDEM DE CARGA: a casca entra ANTES da folha do projeto (regra 3 do kit).
import './styles/casca.css';
import './styles/ui.css';
import App from './App.tsx';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
