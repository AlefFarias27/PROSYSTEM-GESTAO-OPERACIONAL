/**
 * O menu e os títulos do ProSystem · Gestão Operacional. Separados do Layout porque o
 * react-refresh exige que um arquivo de componente exporte só componentes.
 */
import {
  CheckSquare, ClipboardCheck, FileWarning, Gavel, KeyRound, NotebookPen, ShieldCheck,
} from 'lucide-react';
import type { ItemMenu } from '../casca';
import { UTILITARIOS, utilitarioDaRota } from './utilitarios';

export const ITENS: ItemMenu[] = [
  { id: 'gestao', rotulo: 'Visão geral', Icone: ClipboardCheck, grupo: 'Gestão Operacional',
    dica: 'Prazos vencidos e próximos do balancete, certificados, obrigações, processos e intimações da sua visão' },
  { id: 'gestao/contabeis', rotulo: 'Fechamento contábil', Icone: NotebookPen, grupo: 'Gestão Operacional',
    dica: 'Árvore do plano do Focco: situação de cada conta no fechamento do balancete do mês' },
  { id: 'gestao/certificados', rotulo: 'Certificados digitais', Icone: KeyRound, grupo: 'Gestão Operacional',
    dica: 'Validade dos certificados por empresa: vigente, a vencer ou vencido' },
  { id: 'gestao/tramita', rotulo: 'Processos Tramita', Icone: Gavel, grupo: 'Gestão Operacional',
    dica: 'Processos e protocolos: próximo prazo, situação e observações' },
  { id: 'gestao/intimacoes', rotulo: 'Intimações fiscais', Icone: FileWarning, grupo: 'Gestão Operacional',
    dica: 'Ciência, prazo de resposta e situação das intimações' },
  { id: 'gestao/ocorrencias', rotulo: 'Atividades e ocorrências', Icone: CheckSquare, grupo: 'Gestão Operacional',
    dica: 'Execução das ocorrências liberadas: checklist, evidências, revisão e dependências' },
  // Utilitários: um item por módulo; cada utilitário é uma aba dentro dele (components/layout/utilitarios.ts).
  // `filhos: []` mantém o item destacado nas abas.
  ...UTILITARIOS.map((u): ItemMenu => ({ id: u.id, rotulo: u.rotulo, Icone: u.Icone, grupo: 'Utilitários', dica: u.dica, filhos: [] })),
  { id: 'acesso', rotulo: 'Central de Acesso', Icone: ShieldCheck, grupo: 'Administração',
    dica: 'Usuários, perfis e o que cada pessoa pode ver ou editar' },
];

/** Título e subtítulo da barra do topo por rota (os Utilitários vêm de utilitarios.ts). */
export const TITULOS: Record<string, [string, string]> = {
  '/gestao': ['Gestão Operacional', 'Visão geral · prazos e pendências da sua visão'],
  '/gestao/contabeis': ['Fechamento contábil', 'Gestão Operacional · situação de cada conta do balancete no mês'],
  '/gestao/certificados': ['Certificados digitais', 'Gestão Operacional · validade por empresa'],
  '/gestao/tramita': ['Processos Tramita', 'Gestão Operacional · processos e protocolos'],
  '/gestao/intimacoes': ['Intimações fiscais', 'Gestão Operacional · ciência, prazo e situação'],
  '/gestao/ocorrencias': ['Atividades e ocorrências', 'Gestão Operacional · execução, checklist, evidências e revisão'],
  '/acesso': ['Central de Acesso', 'Administração · quem acessa o sistema e o que pode ver ou editar'],
};

/**
 * Rotas sem item no menu principal, mas ainda roteadas e protegidas pela Central de Acesso — hoje só
 * `gestao/fiscais` (Obrigações fiscais), que migrou para o Planejamento de Atividades e fica só como
 * histórico interno: continua com a mesma permissão de antes, só não aparece mais no menu.
 */
const TELAS_OCULTAS = ['gestao/fiscais'];

/**
 * Tela (id do menu, visível ou oculta) da rota: o id mais longo que casa com o caminho. `null` = rota sem tela.
 */
export function telaDaRota(pathname: string): string | null {
  // Utilitários: a tela (permissão) é a da aba; a raiz do módulo não é tela (abre na primeira aba permitida).
  const util = utilitarioDaRota(pathname);
  if (util) return util.aba?.tela ?? null;
  const rota = pathname.replace(/\/+$/, '');
  let melhor: string | null = null;
  for (const id of [...ITENS.map((i) => i.id), ...TELAS_OCULTAS]) {
    if ((rota === `/${id}` || rota.startsWith(`/${id}/`)) && (!melhor || id.length > melhor.length)) melhor = id;
  }
  return melhor;
}
