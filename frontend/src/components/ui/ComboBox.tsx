import { useEffect, useMemo, useRef, useState } from 'react';
import { Eye, EyeOff, Plus } from 'lucide-react';
import { semAcento } from '../../utils/formato';

export interface ComboBoxOpcao { id: number; valor: string; ativo: boolean }

export interface ComboBoxProps {
  valor: string;
  onChange: (valor: string) => void;
  opcoes: ComboBoxOpcao[];
  /** Cria um valor novo (a partir do texto digitado) e devolve a opção criada. */
  onCriar: (valor: string) => Promise<ComboBoxOpcao>;
  onInativar: (id: number) => Promise<void>;
  onReativar: (id: number) => Promise<void>;
  placeholder?: string;
  id?: string;
  desabilitado?: boolean;
}

/**
 * Lista suspensa de seleção única (.dd de ui.css) com busca e criação de valor novo na hora — para campos de
 * categoria livre (departamento, órgão, referência normativa). Cada opção pode ser inativada/reativada sem
 * excluir: o valor já gravado no registro continua aparecendo mesmo que a opção vire inativa.
 */
export default function ComboBox({ valor, onChange, opcoes, onCriar, onInativar, onReativar, placeholder, id, desabilitado }: ComboBoxProps) {
  const [aberto, setAberto] = useState(false);
  const [texto, setTexto] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!aberto) return;
    const fora = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setAberto(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setAberto(false); };
    document.addEventListener('mousedown', fora);
    document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', fora); document.removeEventListener('keydown', esc); };
  }, [aberto]);

  const visiveis = useMemo(() => {
    const q = semAcento(texto.trim());
    // A opção do valor já gravado aparece mesmo inativa (nunca some o que já está no registro).
    const base = opcoes.filter((o) => o.ativo || o.valor === valor);
    return q ? base.filter((o) => semAcento(o.valor).includes(q)) : base;
  }, [opcoes, texto, valor]);

  const bateExato = visiveis.some((o) => o.valor.toLowerCase() === texto.trim().toLowerCase());
  const podeCriar = texto.trim().length > 0 && !bateExato;

  const escolher = (v: string) => { onChange(v); setAberto(false); setTexto(''); };

  const criar = async () => {
    const v = texto.trim();
    if (!v || ocupado) return;
    setOcupado(true);
    try {
      const nova = await onCriar(v);
      escolher(nova.valor);
    } finally {
      setOcupado(false);
    }
  };

  const alternarAtivo = async (o: ComboBoxOpcao) => {
    setOcupado(true);
    try {
      if (o.ativo) await onInativar(o.id); else await onReativar(o.id);
    } finally {
      setOcupado(false);
    }
  };

  return (
    <div className="dd combo" ref={ref}>
      <input
        id={id}
        className="input"
        value={aberto ? texto : valor}
        placeholder={placeholder}
        disabled={desabilitado}
        onFocus={() => { setTexto(valor); setAberto(true); }}
        onChange={(e) => setTexto(e.target.value)}
      />
      {aberto && (
        <div className="dd-panel combo-panel">
          <div className="dd-list">
            {visiveis.map((o) => (
              <div key={o.id} className={`dd-opt combo-opt${o.valor === valor ? ' on' : ''}`}>
                <button type="button" className="combo-opt-valor" onClick={() => escolher(o.valor)}>
                  {o.valor}{!o.ativo && <span className="hint"> (inativa)</span>}
                </button>
                <button type="button" className="btn icon ghost small" disabled={ocupado}
                  title={o.ativo ? 'Inativar (some das sugestões, sem afetar registros já gravados)' : 'Reativar'}
                  onClick={() => { void alternarAtivo(o); }}>
                  {o.ativo ? <EyeOff size={12} strokeWidth={1.75} aria-hidden /> : <Eye size={12} strokeWidth={1.75} aria-hidden />}
                </button>
              </div>
            ))}
            {podeCriar && (
              <button type="button" className="dd-opt combo-criar" disabled={ocupado} onClick={() => { void criar(); }}>
                <Plus size={12} strokeWidth={1.75} aria-hidden /> Criar «{texto.trim()}»
              </button>
            )}
            {!visiveis.length && !podeCriar && <div className="dd-opt muted">Nada encontrado.</div>}
          </div>
        </div>
      )}
    </div>
  );
}
