# Contrato da API da Gestão Operacional

Acompanhamento do dia a dia da contabilidade e do fiscal: o **fechamento do balancete** (a árvore do plano de
contas do Focco, com a situação de cada conta no mês), **certificados digitais**, **obrigações fiscais**
recorrentes (por empresa e obrigação), **processos do Tramita** e **intimações fiscais**. Os registros ficam no
Postgres (tabelas `gestao_*`, migration `0003_gestao_operacional`); empresas e plano de contas vêm do Focco, só
leitura; o calendário de dias não úteis é deste sistema (veio com os feriados 2026–2040 do Calendário Padrão
Projeart, copiado do ProSystem · Contabilidade em 11/2026).

Rotas sob `/api/gestao`, atrás do gate de sessão; resposta no envelope `{ success, data, error }`. Regra de
negócio violada → `422` com `detail`; registro inexistente **ou fora da visão da pessoa** → `404`; Focco fora do
ar nas rotas que leem o plano → `502` (sem Oracle configurado, `503`). Datas `AAAA-MM-DD` que existem no
calendário e competências `AAAA-MM`, ano de 1900 a 2199 (data pela metade, como `0202-11-20`, ou impossível,
como `2026-02-31` → `422`). Carimbos `alteradoEm` / `concluidoEm` / `marcadoEm` em ISO-8601 UTC.

## Quem vê o quê

- **Responsável** de cada registro = um usuário **ativo** da Central de Acesso (login). Ao gravar, o login é
  normalizado e conferido (`422` se não for usuário ativo).
- **Gestor** = quem **edita** a tela `utilitarios/gestao/cadastros` (Utilitários › Gestão Operacional ›
  Cadastros) na Central de Acesso, ou administrador (o perfil «Gestor» de fábrica já tem isso). Nada fixo no código: liberar a tela com «editar» para a
  pessoa a torna gestora.
- O gestor vê todos os registros e alterna `escopo=todos|meus`; os demais veem **só os registros em que são o
  responsável** (o `escopo` é ignorado). Pedir um registro de outra pessoa sem ser gestor → `404`. No balancete,
  quem não é gestor vê só as contas de que é responsável no mês (e as contas de cima delas).
- Situação e prazo (vencido, a vencer…) são calculados no navegador sobre o que a API devolveu
  (`frontend/src/modules/gestao/core/situacao.ts` e `core/balancete.ts`), então indicadores e listas respeitam a visão.

## Fechamento do balancete

Rotas sob `/api/gestao/balancete` (`backend/app/services/gestao_balancete_service.py`).

| Rota | Parâmetros / corpo | `data` |
|---|---|---|
| `GET /` | `empresa`, `competencia`, `escopo=todos\|meus` | `Balancete`: `contas[]` (árvore em ordem de código), `diaUtilGeral`, `prazoGeral`, `calendario`, `escopo` |
| `PUT /situacao` | `empresa`, `competencia`, `conta`, `situacao` (`ok`, `andamento`, `na` ou `''` = volta a pendente), `obs?` | a conta atualizada |
| `GET /resumo` | `competencia`, `escopo` | por empresa e responsável: `total`, `concluidas` (OK + não se aplica), `andamento`, `pendentes`, `atrasadas`, `proximoPrazo`; `prazoGeral`; `aviso` |
| `GET /regras` | — | `prazos[]`, `responsaveis[]` (com vigência) e `calendarios[]` (Utilitários › Calendário) |
| `PUT /prazos` | `conta` (`''` = geral), `competencia` (vale a partir de), `diaUtil` (1 a 22; `null` numa conta = seguir a regra de cima), `calendario?` (só no geral; `''` = o que cobre o mês) | a regra |
| `DELETE /prazos/{id}` | — | — |
| `PUT /responsaveis` | `empresa` (`''` = todas), `conta` (`''` = geral), `competencia`, `responsavel` (`''` = seguir a regra de cima) | a regra |
| `DELETE /responsaveis/{id}` | — | — |

- **Árvore**: as contas analíticas (nível 5) **ativas** cadastradas na empresa no Focco e as sintéticas de cima
  delas (os códigos de cima são prefixos da analítica). Só a analítica traz prazo, responsável e situação; os grupos
  (níveis 1 a 4) são resumidos no navegador. A tela mostra só os grupos, até o nível 4; dois cliques num grupo
  abrem uma janela com as contas do nível 5 dele.
- **Situação** por empresa, competência e conta analítica: `ok`, `andamento`, `na`; sem marca = pendente. O grupo
  fica **OK sozinho** quando todas as contas de baixo estão OK ou não se aplica. Marca o **responsável pela conta no
  mês ou o gestor** (`403` para os demais); conta sintética, inativa ou fora do plano da empresa → `422`.
  `marcadoPor` / `marcadoEm` = quem marcou e quando.
- **Prazo** = o Nº **dia útil do mês seguinte** à competência: segunda a sexta fora dos dias não úteis do
  calendário (o escolhido no prazo geral; sem escolha, o primeiro cuja vigência cobre o mês). Pedido além do último
  dia útil, fica no último. Vale a regra da conta mais específica (o código mais longo que é prefixo da analítica),
  senão o prazo geral; `origemPrazo` = `conta`, `grupo` ou `geral`. Sem prazo geral, a conta fica sem prazo.
- **Responsável**: a regra da conta mais específica; na mesma conta, a da empresa vale antes da de todas;
  `origemResponsavel` como no prazo.
- **Vigência**: prazo e responsável valem **a partir de uma competência**, até outra regra da mesma linha começar —
  o responsável pode mudar de um mês para o outro sem mexer nos meses anteriores. Gravar de novo a mesma linha e
  competência substitui a regra. Conta que não existe no plano → `422` (com o Focco fora do ar, grava mantendo a
  descrição que já havia); calendário inexistente → `422`; prazo geral sem dia útil → `422`.
- **Em atraso** = pendente ou em andamento com o prazo já passado.

## Calendário de dias não úteis

Rotas sob `/api/gestao/calendarios` (`backend/app/services/gestao_calendario_service.py`). Todas as gravações
devolvem a lista atualizada.

| Rota | Corpo | `data` |
|---|---|---|
| `GET /` | — | calendários: `id`, `nome`, `inicio`, `fim` (competências em que vale; vazio = sem limite), `descricao`, `dias[]` (`data`, `descricao`, `tipo`), `emUso` (prazos do balancete que o usam), `alteradoEm`, `alteradoPor` |
| `POST /` (201) | `nome`, `inicio?`, `fim?`, `descricao?`, `copiarDe?` (id de outro calendário: copia os dias) | lista |
| `PUT /{id}` | `nome`, `inicio?`, `fim?`, `descricao?` | lista |
| `DELETE /{id}` | — | lista (`422` se algum prazo do balancete usa o calendário) |
| `PUT /{id}/dias` | `data`, `descricao?`, `tipo?` (inclui ou altera) | lista |
| `DELETE /{id}/dias/{data}` | — | lista (`404` se o dia não está no calendário) |

- Sábados e domingos são não úteis sempre; o calendário guarda só feriados e dias não úteis adicionais.
- O `id` sai do nome (sem acento, minúsculas, hífens); nome repetido (sem diferenciar maiúsculas) ou fim antes do
  início → `422`.
- A instalação (migration `0003`) cria o «Calendário Padrão Projeart» (`id = padrao`, 2026-01 a 2040-12) com os 225
  feriados e dias não úteis do Cronograma de Fechamento do ProSystem · Contabilidade.

## Contexto e registros

| Rota | Parâmetros | `data` |
|---|---|---|
| `GET /contexto` | — | `usuario` (login), `gestor` (bool), `usuarios[]` (`username`, `nome`: ativos da Central), `empresas[]`, `aviso` |
| `GET /registros` | `escopo=todos\|meus` (padrão `todos`) | `escopo` efetivo, `obrigacoes[]`, `certificados[]`, `atividades[]` (fiscais), `processos[]`, `intimacoes[]` |
| `GET /atividades/{id}/conclusoes` | — | histórico de conclusões, da mais nova para a mais antiga |

- `empresas[]`: matriz + filiais pela raiz do CNPJ (`chave` = código da matriz, `nome`, `cnpj`, `empresas[]` = os
  códigos do grupo), como nas Demonstrações do ProSystem · Contabilidade.
- Focco fora do ar: `empresas` vem vazio, `aviso` explica, e os registros continuam acessíveis (cada registro guarda
  o nome da empresa da época em que foi gravado, `empresaNome`).

## Acompanhamento (responsável ou gestor)

| Rota | Corpo | `data` |
|---|---|---|
| `POST /atividades/{id}/concluir` | `obs?` | atividade atualizada |
| `POST /atividades/{id}/desfazer` | — | atividade atualizada |
| `PUT /processos/{id}/acompanhamento` | `situacao`, `prazo?`, `obs?` | processo |
| `PUT /intimacoes/{id}/acompanhamento` | `situacao`, `obs?` | intimação |

- **Concluir** grava a ocorrência (vencimento, quem, quando, observação) e passa o `proximoVencimento` para o
  período seguinte. **Desfazer** apaga a última conclusão e o vencimento dela volta a ser o próximo (`422` se
  não há conclusão).
- Recorrência: `Semanal` soma 7 dias; `Mensal`, `Bimestral`, `Trimestral`, `Semestral`, `Anual` somam 1, 2, 3, 6 e
  12 meses voltando ao **dia do primeiro vencimento** quando o mês o tem (31/01 → 28/02 → 31/03).
- Na intimação o responsável muda situação e observações; o prazo de resposta é do órgão (só o cadastro altera).
- Situações: processo `Em andamento`, `Aguardando retorno`, `Concluído`, `Arquivado`; intimação `Em análise`,
  `Em atendimento`, `Respondida`, `Arquivada`. As duas últimas de cada lista encerram o registro.

## Cadastros (gestor)

| Rota | Corpo |
|---|---|
| `POST /obrigacoes` (201), `PUT /obrigacoes/{id}`, `DELETE /obrigacoes/{id}` | `nome`, `esfera` (`Federal`, `Estadual`, `Municipal`) |
| `POST /certificados` (201), `PUT /certificados/{id}`, `DELETE /certificados/{id}` | `empresa`, `nome`, `tipo` (`A1`, `A3`, `Outro`), `validade`, `responsavel`, `obs?` |
| `POST /atividades` (201), `PUT /atividades/{id}`, `DELETE /atividades/{id}` | `empresa`, `descricao`, `obrigacaoId`, `responsavel`, `periodicidade`, `primeiroVencimento`, `obs?` |
| `POST /processos` (201), `PUT /processos/{id}`, `DELETE /processos/{id}` | `empresa`, `numero`, `assunto`, `prazo?`, `situacao`, `responsavel`, `obs?` |
| `POST /intimacoes` (201), `PUT /intimacoes/{id}`, `DELETE /intimacoes/{id}` | `empresa`, `orgao`, `numero`, `assunto`, `ciencia`, `prazo`, `situacao`, `responsavel`, `obs?` |

- Atividades são **fiscais** (de uma obrigação do cadastro; `422` se ela não existe). O lado contábil é o
  fechamento do balancete.
- Obrigação: nome único sem diferenciar maiúsculas (`422`); excluir uma obrigação usada por atividade → `422`.
- Alterar primeiro vencimento ou periodicidade **refaz a agenda**: o próximo vencimento é o primeiro avançado pelo
  número de conclusões já feitas. Excluir a atividade apaga o histórico de conclusões dela.
- Intimação: `prazo` anterior à `ciencia` → `422`.
- Todo cadastro grava `alteradoPor` (login) e `alteradoEm`.

## Permissões (Central de Acesso)

Telas: `gestao` (Visão geral), `gestao/contabeis` (Fechamento contábil), `gestao/certificados`, `gestao/fiscais`,
`gestao/tramita`, `gestao/intimacoes` (grupo «Gestão Operacional»), `utilitarios/gestao/cadastros` e
`utilitarios/gestao/calendario` (Utilitários › Gestão Operacional › Cadastros / Calendário) e `acesso` (Central de
Acesso). Regras em `backend/app/services/acesso_telas.py`:

- leitura (`contexto`, `registros`, `conclusoes`, `balancete/resumo`): **ver** qualquer uma das telas acima;
- árvore do balancete: **ver** o Fechamento contábil ou os Cadastros; marcar a situação: **editar** o Fechamento
  contábil (e ser o responsável pela conta no mês ou o gestor);
- concluir/desfazer: **editar** Obrigações fiscais; acompanhamento: **editar** Processos Tramita / Intimações fiscais
  (e o registro precisa estar na visão da pessoa);
- regras do balancete e todos os cadastros: a tela de Cadastros (**ver** para ler as regras, **editar** para gravar
  e excluir);
- calendário: **ver** o Calendário ou os Cadastros para ler; **editar** o Calendário para gravar.

## Telas

| Rota do front | O que faz |
|---|---|
| `/gestao` | Indicadores (inclui as contas do balancete do mês anterior em atraso), prazos vencidos e dos próximos 30 dias de todos os tipos (o balancete entra uma linha por empresa e responsável); para o gestor vendo todos, pendências por responsável |
| `/gestao/contabeis` | Fechamento contábil: árvore do plano por empresa e competência, até o nível 4; dois cliques num grupo abrem a janela com as contas do nível 5, onde se marca OK / Em andamento / N/A (e a observação) |
| `/gestao/certificados` | Validade: vencido, a vencer (até 30 dias), vigente |
| `/gestao/fiscais` | Rotinas fiscais recorrentes: concluir, histórico (desfazer a última), situação (em atraso, vence hoje, a vencer em 7 dias, programada) |
| `/gestao/tramita`, `/gestao/intimacoes` | Situação, prazo e observações; «Atualizar» para o responsável |
| `/utilitarios/gestao/cadastros` | Empresas (só leitura, do Focco); Fechamento do balancete (prazo geral e, na árvore, prazo e responsável por conta ou grupo, a partir de uma competência); obrigações, certificados, atividades fiscais, processos e intimações |
| `/utilitarios/gestao/calendario` | Calendários de dias não úteis: feriados por ano, incluir e tirar dia, novo calendário (opcionalmente copiando outro) |
