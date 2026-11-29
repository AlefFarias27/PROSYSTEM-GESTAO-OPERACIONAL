/**
 * MÓDULO CENTRAL DE ACESSO — usuários (logins do SSO), perfis e permissões por tela
 * (Sem acesso · Visualizar · Editar). As permissões da SESSÃO ficam em
 * `src/context/AcessoContext.tsx` (usadas pelo Layout e pelos outros módulos); aqui só a tela
 * de administração.
 *
 * Contrato com as rotas (não renomear): AcessoPage.
 */
import './acesso.css';

export { default as AcessoPage } from './pages/AcessoPage';
