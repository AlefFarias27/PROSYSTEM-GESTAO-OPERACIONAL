import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Em desenvolvimento o Vite faz o papel do Nginx: proxy das rotas do backend na MESMA
// origem, para o cookie httpOnly de sessão funcionar igual ao de produção.
const BACKEND = process.env.VITE_DEV_BACKEND ?? 'http://localhost:3000';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: BACKEND, changeOrigin: false },
      '/sso': { target: BACKEND, changeOrigin: false },
      '/logout': { target: BACKEND, changeOrigin: false },
      '/health': { target: BACKEND, changeOrigin: false },
    },
  },
});
