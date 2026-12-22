# Módulo Gestão Operacional

Fechamento do balancete (a árvore do plano de contas do Focco com a situação de cada conta no mês), certificados
digitais, obrigações fiscais recorrentes, processos do Tramita e intimações fiscais, cada um com um responsável
(usuário da Central de Acesso). Feito a partir do protótipo `Gestao_Operacional.html` (nov/2026) dentro do ProSystem ·
Contabilidade e separado num sistema próprio em 24/11/2026; o lado contábil virou a árvore do balancete a pedido do
usuário. Contrato da API em `docs/gestao-api.md`.

## Telas

| Rota | O que faz |
|---|---|
| `/gestao` | Visão geral: indicadores, prazos vencidos e dos próximos 30 dias de todos os tipos (o balancete do mês anterior entra uma linha por empresa e responsável); filtros empresa, tipo e, para o gestor, responsável; pendências por responsável quando o gestor vê todos |
| `/gestao/contabeis` | Fechamento contábil: empresa e competência; a árvore mostra só os grupos, até o nível 4, e **dois cliques** num grupo abrem uma **janela** com as contas do nível 5 dele, onde se marca **OK / Em andamento / N/A** (clicar de novo volta a pendente) e a observação. O grupo fica OK sozinho quando tudo embaixo concluiu; resumo, progresso e atrasos por grupo |
| `/gestao/certificados` | Validade e situação (vencido, a vencer até 30 dias, vigente) |
| `/gestao/tramita` | Processos: «Atualizar» situação, próximo prazo e observações |
| `/gestao/intimacoes` | Intimações: «Atualizar» situação e observações (o prazo de resposta é do cadastro) |
| `/utilitarios/gestao/cadastros` (menu Utilitários › Gestão Operacional › Cadastros) | Abas Empresas (do Focco, com acesso a Perfis e exceções por empresa), **Fechamento do balancete** (prazo geral em Nº dia útil do mês seguinte, com o calendário de dias não úteis; na árvore, «Definir» prazo e responsável de um grupo ou conta a partir de uma competência), Certificados, Processos e Intimações |
| `/utilitarios/gestao/calendario` (menu Utilitários › Gestão Operacional › Calendário) | Feriados e dias não úteis por ano (incluir, tirar), novo calendário copiando outro; o prazo geral do balancete escolhe o calendário |

Planejamento de Atividades (catálogo, perfis, vínculo com o legado, planejamento mensal e execução de ocorrências) —
ver `PROJETO_GESTAO_ATIVIDADES.md`. Rotinas fiscais recorrentes (`/gestao/fiscais`, antigo cadastro de obrigações e
atividades fiscais) migraram para lá; a tela antiga continua existindo só como histórico interno, sem item no menu.

Gestor = quem **edita** a tela de Cadastros na Central de Acesso: vê todos os registros, alterna «Todos / Meus
registros» na barra do topo (`GestaoAcoes`) e cadastra. Os demais veem só os registros (e as contas do balancete)
em que são o responsável — a API já devolve filtrado — e um selo «Meus registros».

## Organização

- `core/tipos.ts` — espelho de `backend/app/schemas_gestao.py`.
- `core/situacao.ts` — situação e prazo de cada tipo, «há 3 dias / em 5 dias», filtro de prazo.
- `core/balancete.ts` — árvore do plano a partir da lista da API (pelo prefixo do código), resumo dos grupos,
  situação da conta e do grupo, filtros, linhas da árvore (só grupos) e contas da janela do grupo, competência.
- `core/filtros.ts` — busca, empresa, situação, prazo e responsável das listas.
- `services/gestaoApi.ts` — chamadas `/api/gestao/...` e `/api/gestao/balancete/...`.
- `GestaoContext.tsx` — contexto (empresas, usuários, gestor), registros do escopo, nomes; só carrega em
  `/gestao*` e nos Cadastros. A árvore do balancete e o resumo são lidos pela própria tela.
- `components/ArvoreBalancete.tsx` (árvore de grupos e `JanelaGrupo`, a janela dos dois cliques, usadas no Fechamento contábil e nas regras),
  `RegrasBalancete.tsx` (aba dos Cadastros), `Comuns.tsx` (selo de situação, prazo, barra de filtros),
  `FormularioModal.tsx` (cadastros), `AcoesModais.tsx` (concluir, histórico, atualizar).
- `pages/` — `VisaoGeralPage`, `BalancetePage`, `OperacionaisPages` (certificados, obrigações fiscais, Tramita,
  intimações), `CadastrosPage` e `CalendarioPage`.

Datas: os formulários só gravam no «Salvar», então usam o `<input type="date">`/`month` comum; a competência das
telas que releem dados usa o `CampoData`. O backend recusa data impossível ou pela metade (ano fora de 1900–2199).
