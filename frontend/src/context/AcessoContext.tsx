/**
 * Permissões da sessão (Central de Acesso): o que o usuário logado vê ou edita.
 * Lê `GET /api/acesso/me` depois do login. O backend é quem barra de verdade (403); aqui só
 * se esconde o que a pessoa não pode usar — menu, telas e botões de gravação.
 *
 *   useAcesso()        { acesso, carregando, pode(tela, nivel) }
 *   usePodeEditar()    pode editar a tela da rota atual?
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useLocation } from 'react-router-dom';

import { telaDaRota } from '../components/layout/menu';
import api from '../services/api';
import { useAuth } from './AuthContext';

export type Nivel = 'ver' | 'editar';

export interface MeuAcesso {
  username: string;
  nome: string;
  admin: boolean;
  situacao: 'ativo' | 'inativo' | 'pendente';
  perfil: string | null;
  permissoes: Record<string, Nivel>;
}

interface Valor {
  acesso: MeuAcesso | null;
  carregando: boolean;
  erro: string | null;
  pode: (tela: string, nivel?: Nivel) => boolean;
  recarregar: () => void;
}

const ORDEM: Record<Nivel, number> = { ver: 1, editar: 2 };
const Ctx = createContext<Valor | null>(null);

export function AcessoProvider({ children }: { children: ReactNode }) {
  const { usuario, carregando: lendoSessao } = useAuth();
  const [acesso, setAcesso] = useState<MeuAcesso | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [versao, setVersao] = useState(0);
  const [lido, setLido] = useState<number | null>(null);

  useEffect(() => {
    if (!usuario) return undefined;
    let vivo = true;
    api.get('/api/acesso/me')
      .then((r) => { if (vivo && r.data?.success) { setAcesso(r.data.data); setErro(null); } })
      .catch(() => { if (vivo) setErro('Não foi possível ler as suas permissões.'); })
      .finally(() => { if (vivo) setLido(versao); });
    return () => { vivo = false; };
  }, [usuario, versao]);

  const pode = useCallback((tela: string, nivel: Nivel = 'ver') => {
    const n = acesso?.permissoes[tela];
    return !!n && ORDEM[n] >= ORDEM[nivel];
  }, [acesso]);

  const recarregar = useCallback(() => setVersao((v) => v + 1), []);
  // Só termina depois da sessão E das permissões: quem depende disto (DRE, menu) não pode
  // decidir «sem acesso» enquanto o login ainda carrega.
  const carregando = lendoSessao || (!!usuario && lido !== versao);
  const valor = useMemo(() => ({ acesso, carregando, erro, pode, recarregar }), [acesso, carregando, erro, pode, recarregar]);
  return <Ctx.Provider value={valor}>{children}</Ctx.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAcesso(): Valor {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error('useAcesso fora do AcessoProvider');
  return ctx;
}

/** A pessoa pode editar a tela da rota atual? (botões de gravar, excluir, importar…) */
// eslint-disable-next-line react-refresh/only-export-components
export function usePodeEditar(): boolean {
  const { pathname } = useLocation();
  const { pode } = useAcesso();
  const tela = telaDaRota(pathname);
  return !!tela && pode(tela, 'editar');
}
