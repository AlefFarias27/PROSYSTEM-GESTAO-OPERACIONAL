/**
 * Estado da Gestão Operacional: contexto (quem é a pessoa, se é gestora, usuários da Central e empresas do
 * Focco) e os registros na visão escolhida. Gestor (quem edita os cadastros) alterna «Todos / Meus»; os
 * demais recebem só os seus — a API filtra, então indicadores, buscas e listas já respeitam a visão.
 * Nada é lido antes de abrir uma tela do módulo.
 */
import {
  createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode,
} from 'react';
import { useLocation } from 'react-router-dom';
import type { Contexto, Escopo, Registros } from './core/tipos';
import { gestaoApi, mensagemErro } from './services/gestaoApi';

interface Ctx {
  contexto: Contexto | null;
  registros: Registros | null;
  erro: string | null;
  escopo: Escopo;
  setEscopo: (e: Escopo) => void;
  /** Relê os registros (depois de gravar). */
  recarregar: () => Promise<void>;
  /** Relê o contexto (depois de cadastrar/editar uma empresa — muda `contexto.empresas`). */
  recarregarContexto: () => Promise<void>;
  nomeUsuario: (login: string) => string;
  /** Nome da empresa no Focco; sem Focco, o nome gravado no registro. */
  nomeEmpresa: (chave: string, gravado?: string) => string;
  /** Gestor mexe em tudo; os demais, no que é deles. */
  podeMexer: (responsavel: string) => boolean;
}

const Contexto_ = createContext<Ctx | null>(null);

export function GestaoProvider({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const ativo = pathname === '/gestao' || pathname.startsWith('/gestao/') || pathname.startsWith('/utilitarios/gestao/');
  const [contexto, setContexto] = useState<Contexto | null>(null);
  const [registros, setRegistros] = useState<Registros | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [escopo, setEscopo] = useState<Escopo>('todos');
  const iniciado = useRef(false);

  useEffect(() => {
    if (!ativo || iniciado.current) return;
    iniciado.current = true;
    gestaoApi.contexto().then(setContexto).catch((e) => setErro(mensagemErro(e)));
  }, [ativo]);

  useEffect(() => {
    if (!ativo) return undefined;
    let vivo = true;
    gestaoApi.registros(escopo)
      .then((r) => { if (vivo) { setRegistros(r); setErro(null); } })
      .catch((e) => { if (vivo) setErro(mensagemErro(e)); });
    return () => { vivo = false; };
  }, [ativo, escopo]);

  const recarregar = useCallback(async () => {
    try {
      setRegistros(await gestaoApi.registros(escopo));
    } catch (e) {
      setErro(mensagemErro(e));
    }
  }, [escopo]);

  const recarregarContexto = useCallback(async () => {
    try {
      setContexto(await gestaoApi.contexto());
    } catch (e) {
      setErro(mensagemErro(e));
    }
  }, []);

  const valor = useMemo<Ctx>(() => {
    const nomes = new Map((contexto?.usuarios ?? []).map((u) => [u.username, u.nome]));
    const empresas = new Map((contexto?.empresas ?? []).map((e) => [e.chave, e.nome]));
    return {
      contexto, registros, erro, escopo, setEscopo, recarregar, recarregarContexto,
      nomeUsuario: (login) => nomes.get(login) ?? login ?? '—',
      nomeEmpresa: (chave, gravado) => empresas.get(chave) ?? (gravado || `Empresa ${chave}`),
      podeMexer: (responsavel) => !!contexto && (contexto.gestor || responsavel === contexto.usuario),
    };
  }, [contexto, registros, erro, escopo, recarregar, recarregarContexto]);

  return <Contexto_.Provider value={valor}>{children}</Contexto_.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useGestao(): Ctx {
  const ctx = useContext(Contexto_);
  if (!ctx) throw new Error('useGestao fora do GestaoProvider');
  return ctx;
}
