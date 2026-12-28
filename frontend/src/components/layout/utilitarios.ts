/**
 * Utilitários: no menu, um item por módulo; dentro dele, cada utilitário é uma aba (`AbasUtilitario`).
 * Endereço `/utilitarios/<módulo>/<aba>`. A permissão é por aba: `tela` é o id da Central de Acesso
 * (`backend/app/services/acesso_telas.py`). O item do módulo aparece no menu se a pessoa pode ver ao menos
 * uma aba, e abre na primeira que ela pode ver.
 */
import {
  BadgeCheck, CalendarCheck2, CalendarDays, ClipboardList, FileCheck2, Link2, ListTree, UsersRound, type LucideIcon,
} from 'lucide-react';

export interface AbaUtilitario {
  /** Rota sem a barra inicial. */
  rota: string;
  /** Tela da Central de Acesso (permissão). */
  tela: string;
  rotulo: string;
  /** Subtítulo da barra do topo. */
  sub: string;
  Icone: LucideIcon;
  /** Endereço anterior, se houver (redireciona para `rota`). */
  antiga?: string;
}

export interface Utilitario {
  /** Rota do módulo nos utilitários (abre na primeira aba permitida). */
  id: string;
  rotulo: string;
  Icone: LucideIcon;
  dica: string;
  abas: AbaUtilitario[];
}

export const UTILITARIOS: Utilitario[] = [
  {
    id: 'utilitarios/gestao', rotulo: 'Gestão Operacional', Icone: BadgeCheck,
    dica: 'Cadastros (quem edita é gestor: vê tudo) e o calendário de dias não úteis do prazo do balancete',
    abas: [
      { rota: 'utilitarios/gestao/cadastros', tela: 'utilitarios/gestao/cadastros', rotulo: 'Cadastros', Icone: ClipboardList,
        sub: 'empresas, fechamento do balancete, obrigações, certificados, atividades, processos e intimações' },
      { rota: 'utilitarios/gestao/calendario', tela: 'utilitarios/gestao/calendario', rotulo: 'Calendário', Icone: CalendarDays,
        sub: 'feriados e dias não úteis usados no prazo em dia útil do balancete' },
      { rota: 'utilitarios/gestao/catalogo', tela: 'utilitarios/gestao/catalogo', rotulo: 'Catálogo de atividades', Icone: ListTree,
        sub: 'atividade canônica, periodicidade, regra de prazo interno/legal, calendário e vínculo com o legado' },
      { rota: 'utilitarios/gestao/perfis', tela: 'utilitarios/gestao/perfis', rotulo: 'Perfis de empresa', Icone: UsersRound,
        sub: 'perfil reutilizável (ex.: Simples Nacional) com as atividades aplicáveis e suas sobrescritas' },
      { rota: 'utilitarios/gestao/validacoes', tela: 'utilitarios/gestao/validacoes', rotulo: 'Motor de validação (MIT)', Icone: FileCheck2,
        sub: 'códigos confirmados, conta × tributo (cruzamento com o balancete) e prazos do MIT por competência' },
      { rota: 'utilitarios/gestao/vinculos', tela: 'utilitarios/gestao/vinculos', rotulo: 'Vínculo com o legado', Icone: Link2,
        sub: 'mapeamento empresa + atividade → registro legado (balancete, certificado, atividade fiscal, processo, intimação) e reconciliação' },
      { rota: 'utilitarios/gestao/planejamento', tela: 'gestao/planejamento', rotulo: 'Planejamento mensal', Icone: CalendarCheck2,
        sub: 'prévia do mês a partir do catálogo e dos perfis, aprovação em lote (De Acordo) e liberação das atividades',
        antiga: 'gestao/planejamento' },
    ],
  },
];

const semBarra = (rota: string) => rota.replace(/^\/+|\/+$/g, '');

/** Módulo dos utilitários e aba da rota (null = não é utilitário). Na raiz do módulo, `aba` é null. */
export function utilitarioDaRota(pathname: string): { util: Utilitario; aba: AbaUtilitario | null } | null {
  const r = semBarra(pathname);
  for (const util of UTILITARIOS) {
    if (r === util.id) return { util, aba: null };
    const aba = util.abas.find((a) => r === a.rota || r.startsWith(`${a.rota}/`));
    if (aba) return { util, aba };
  }
  return null;
}

/** Endereço antigo → novo (para as rotas de redirecionamento). */
export const REDIRECIONAMENTOS: [string, string][] = UTILITARIOS.flatMap((u) => u.abas
  .filter((a) => a.antiga).map((a): [string, string] => [a.antiga as string, a.rota]));
