import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import api from '../services/api';

interface Usuario { id: number; username: string; nome: string; role: string; }

interface AuthContextType {
  usuario: Usuario | null;
  logout: () => void;
  carregando: boolean;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [carregando, setCarregando] = useState(true);

  useEffect(() => {
    // A sessão vive num cookie httpOnly (mesma origem via Nginx). Só buscamos o usuário.
    api.get('/api/auth/me')
      .then((r) => { if (r.data?.success) setUsuario(r.data.data); })
      .catch(() => { /* sem sessão: o gate do servidor redireciona ao portal */ })
      .finally(() => setCarregando(false));
  }, []);

  // Encerra a sessão no servidor (limpa o cookie) e volta ao portal.
  function logout() {
    window.location.href = '/logout';
  }

  return (
    <AuthContext.Provider value={{ usuario, logout, carregando }}>
      {children}
    </AuthContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth fora do AuthProvider');
  return ctx;
}
