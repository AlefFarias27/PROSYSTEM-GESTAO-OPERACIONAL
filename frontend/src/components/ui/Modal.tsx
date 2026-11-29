import { useEffect, type ReactNode } from 'react';
import { X } from 'lucide-react';

export interface ModalProps {
  aberto: boolean;
  titulo: string;
  sub?: string;
  onFechar: () => void;
  /** Botões do rodapé (classe .modal-f). */
  rodape?: ReactNode;
  largo?: boolean;
  /** Classe extra na caixa (ex.: largura própria de um módulo). */
  classe?: string;
  children: ReactNode;
}

/** Caixa modal sobre a tela (.overlay > .modal). Fecha no Esc e no clique fora. */
export default function Modal({ aberto, titulo, sub, onFechar, rodape, largo, classe, children }: ModalProps) {
  useEffect(() => {
    if (!aberto) return;
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') onFechar(); };
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [aberto, onFechar]);

  if (!aberto) return null;
  return (
    <div className="overlay" onMouseDown={(e) => { if (e.target === e.currentTarget) onFechar(); }}>
      <div className={`modal${largo ? ' wide' : ''}${classe ? ` ${classe}` : ''}`} role="dialog" aria-modal="true" aria-label={titulo}>
        <div className="modal-h">
          <div>
            <h3>{titulo}</h3>
            {sub && <div className="hint">{sub}</div>}
          </div>
          <button className="btn icon ghost" onClick={onFechar} title="Fechar (Esc)" aria-label="Fechar">
            <X size={16} strokeWidth={1.75} />
          </button>
        </div>
        <div className="modal-b">{children}</div>
        {rodape && <div className="modal-f">{rodape}</div>}
      </div>
    </div>
  );
}
