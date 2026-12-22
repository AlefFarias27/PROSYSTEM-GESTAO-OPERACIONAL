/**
 * Etiqueta de situação da ocorrência — ícone + texto, nunca só cor (requisito da especificação). Componente
 * próprio da Fase 4, ao lado de `SituacaoTag` (balancete/fiscais legados) — não o substitui, evita regressão
 * visual nas telas já existentes.
 */
import {
  Ban, CheckCircle2, Clock, PauseCircle, PlayCircle, Undo2, XCircle, type LucideIcon,
} from 'lucide-react';
import { ROTULO_SITUACAO_OCORRENCIA, type SituacaoOcorrencia } from '../core/tiposPlanejamento';

const ICONE: Record<SituacaoOcorrencia, LucideIcon> = {
  pendente: Clock, em_andamento: PlayCircle, aguardando_cliente: PauseCircle, aguardando_setor: PauseCircle,
  em_revisao: Clock, devolvida: Undo2, concluida: CheckCircle2, nao_aplicavel: Ban, cancelada: XCircle,
};
const TOM: Record<SituacaoOcorrencia, string> = {
  pendente: '', em_andamento: '', aguardando_cliente: 'warn', aguardando_setor: 'warn', em_revisao: 'warn',
  devolvida: 'warn', concluida: 'ok', nao_aplicavel: '', cancelada: '',
};

export default function StatusOcorrenciaTag({ s, atrasada }: { s: SituacaoOcorrencia; atrasada?: boolean }) {
  const Icone = ICONE[s];
  const tom = atrasada ? 'err' : TOM[s];
  return (
    <span className={`tag${tom ? ` ${tom}` : ''}`}>
      <Icone size={12} strokeWidth={1.75} aria-hidden /> {ROTULO_SITUACAO_OCORRENCIA[s]}{atrasada ? ' · atrasada' : ''}
    </span>
  );
}
