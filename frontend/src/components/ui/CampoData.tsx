/**
 * Campo de data (AAAA-MM-DD) ou de mês (AAAA-MM) que só avisa a tela quando o valor está completo e é
 * plausível — para campo que grava no servidor ou relê dados a cada mudança.
 *
 * O campo nativo muda a cada tecla: ao digitar o ano 2026 ele passa por 0002, 0020, 0202 e 2026. Tela que
 * gravava (ou lia o Focco) em cada mudança gravava datas erradas, desabilitava o campo no meio da digitação
 * e o valor voltava ou pulava (Acompanhamento do Fechamento, nov/2026). Aqui:
 *   - digitando, o aviso sai `esperaMs` depois da última tecla; ao sair do campo ou com Enter, na hora;
 *   - ano fora de 1900–2199 não sai; apagar a data só vale ao sair do campo e com `permiteVazio`;
 *   - saiu do campo com a data pela metade: o campo volta ao valor atual;
 *   - valor que muda de fora (gravou, trocou o registro) aparece, a menos que a pessoa esteja digitando.
 * Campo de formulário que só grava no botão «Salvar» pode continuar com o `<input type="date">` comum.
 */
import { useEffect, useRef, type InputHTMLAttributes } from 'react';

type Base = Omit<InputHTMLAttributes<HTMLInputElement>, 'type' | 'value' | 'defaultValue' | 'onChange'>;

export interface CampoDataProps extends Base {
  /** AAAA-MM-DD (data) ou AAAA-MM (mês); '' = vazio. */
  value: string;
  /** Só com valor completo e plausível (ou '' ao apagar, com `permiteVazio`). */
  onChange: (valor: string) => void;
  tipo?: 'date' | 'month';
  permiteVazio?: boolean;
  /** Pausa na digitação antes de avisar (padrão 700 ms). */
  esperaMs?: number;
}

const COMPLETO = {
  date: /^(\d{4})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/,
  month: /^(\d{4})-(0[1-9]|1[0-2])$/,
};

export default function CampoData({
  value, onChange, tipo = 'date', permiteVazio = false, esperaMs = 700, onBlur, onKeyDown, ...resto
}: CampoDataProps) {
  const ref = useRef<HTMLInputElement>(null);
  const timer = useRef<number | undefined>(undefined);
  const atual = useRef(value);
  const enviado = useRef<string | null>(null);
  const avisar = useRef(onChange);

  useEffect(() => { avisar.current = onChange; }, [onChange]);
  useEffect(() => {
    atual.current = value;
    enviado.current = null;
    const el = ref.current;
    if (el && document.activeElement !== el && el.value !== value) el.value = value;
  }, [value]);
  useEffect(() => () => window.clearTimeout(timer.current), []);

  const valido = (v: string) => {
    const m = COMPLETO[tipo].exec(v);
    if (!m) return false;
    const ano = Number(m[1]);
    return ano >= 1900 && ano <= 2199;
  };
  const aceita = (v: string) => valido(v) || (v === '' && permiteVazio);
  const confirma = (v: string) => {
    window.clearTimeout(timer.current);
    if (v === atual.current || v === enviado.current || !aceita(v)) return;
    enviado.current = v;
    avisar.current(v);
  };
  const sair = () => {
    const el = ref.current;
    if (!el) return;
    const v = el.value;
    if (aceita(v)) confirma(v);
    else { window.clearTimeout(timer.current); el.value = enviado.current ?? atual.current; }
  };

  return (
    <input
      ref={ref}
      type={tipo}
      defaultValue={value}
      {...resto}
      onChange={(e) => {
        const v = e.target.value;
        window.clearTimeout(timer.current);
        if (valido(v)) timer.current = window.setTimeout(() => confirma(v), esperaMs);
      }}
      onBlur={(e) => { sair(); onBlur?.(e); }}
      onKeyDown={(e) => { if (e.key === 'Enter') sair(); onKeyDown?.(e); }}
    />
  );
}
