import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from 'react';

export type TomToast = 'info' | 'ok' | 'err';
interface Toast { id: number; texto: string; tom: TomToast; }
interface ToastCtx { toast: (texto: string, tom?: TomToast) => void; }

const Ctx = createContext<ToastCtx | null>(null);

/** Aviso curto no canto inferior direito (classe .toast de ui.css). Some sozinho em 3,5 s. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [atual, setAtual] = useState<Toast | null>(null);
  const seq = useRef(0);
  const timer = useRef<number | undefined>(undefined);

  const toast = useCallback((texto: string, tom: TomToast = 'info') => {
    window.clearTimeout(timer.current);
    const id = ++seq.current;
    setAtual({ id, texto, tom });
    timer.current = window.setTimeout(() => setAtual((t) => (t?.id === id ? null : t)), 3500);
  }, []);

  return (
    <Ctx.Provider value={{ toast }}>
      {children}
      {atual && (
        <div className={`toast${atual.tom === 'info' ? '' : ' ' + atual.tom}`} role="status">
          {atual.texto}
        </div>
      )}
    </Ctx.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useToast(): ToastCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error('useToast fora do ToastProvider');
  return ctx;
}
