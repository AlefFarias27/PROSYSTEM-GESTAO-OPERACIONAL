# Contrato da API da Gestão Operacional

Acompanhamento do dia a dia da contabilidade e do fiscal: o **fechamento do balancete** (a árvore do plano de
contas do Focco, com a situação de cada conta no mês), o **Planejamento de Atividades** (catálogo canônico de
atividades recorrentes, perfis de empresa, planejamento mensal "De Acordo" e execução das ocorrências, com um
**motor de comprovação fiscal e validação automática** por trás de algumas delas — o MIT é a primeira
configuração) e, ainda num cadastro mais simples e anterior ao Planejamento, **certificados digitais**,
**obrigações fiscais** recorrentes, **processos do Tramita** e **intimações fiscais**. Os registros ficam no
Postgres (tabelas `gestao_*`, migrations `0003_gestao_operacional` em diante); plano de contas vem do Focco, só
leitura. Empresas: as que fecham balancete no Focco (`origem: 'focco'`, só leitura) e as que operam pelo
TopManager e não entram no Focco (`origem: 'topmanager'`, só leitura — `gestao_empresas_service.listar()`
descarta qualquer uma cuja raiz de CNPJ já apareça no Focco), além das cadastradas à mão (`origem: 'avulsa'` —
só essas podem ser excluídas; as do grupo só inativam). O calendário de dias não úteis é deste sistema (veio com
os feriados 2026–2040 do Calendário Padrão Projeart, copiado do ProSystem · Contabilidade em 11/2026).

Rotas sob `/api/gestao`, atrás do gate de sessão; resposta no envelope `{ success, data, error }`. Regra de
negócio violada → `422` com `detail`; registro inexistente **ou fora da visão da pessoa** → `404`; ação sem
permissão de papel (ex. mudar status sem ser o responsável) → `403`; Focco fora do ar nas rotas que leem o plano
→ `502` (sem Oracle configurado, `503`). Datas `AAAA-MM-DD` e competências `AAAA-MM` (no balancete, ano de 1900
a 2199; no Planejamento de Atividades, sem essa restrição de século — data pela metade, como `0202-11-20`, ou
impossível, como `2026-02-31`, sempre `422`). Carimbos `alteradoEm`/`concluidoEm`/`executadoEm`/`enviadoEm` em
ISO-8601 UTC.

## Quem vê o quê

- **Responsável** (e revisor) de cada registro/ocorrência = um usuário **ativo** da Central de Acesso (login).
  Ao gravar, o login é normalizado e conferido (`422` se não for usuário ativo).
- **Gestor** = quem **edita** a tela `utilitarios/gestao/cadastros` (Utilitários › Gestão Operacional ›
  Cadastros) na Central de Acesso, ou administrador (o perfil «Gestor» de fábrica já tem isso). Nada fixo no
  código: liberar a tela com «editar» para a pessoa a torna gestora — vale para **todo** o módulo (balancete,
  cadastros legados e Planejamento de Atividades), não só para o que a tela de Cadastros edita diretamente.
- O gestor vê todos os registros e alterna `escopo=todos|meus`. Os demais veem, por padrão, só os registros em
  que são o responsável (ou, nas ocorrências, também o revisor) — mas quem tem **subordinado** na hierarquia de
  Setores (ver seção própria abaixo) também alterna `escopo`: `todos` passa a significar "eu + meus
  subordinados, diretos ou indiretos, na hierarquia vigente **hoje**" (nunca a vigente na competência do
  registro). Sem subordinado nenhum, pedir `escopo=todos` é devolvido como `meus` (não tem o que alternar).
  Pedir um registro de uma pessoa fora da própria visão → `404`. No balancete, quem não é gestor vê só as contas
  de que é (ou cujo responsável está na sua cascata) no mês, e as contas de cima delas.
- Situação e prazo (vencido, a vencer…) do balancete e dos cadastros legados são calculados no navegador sobre o
  que a API devolveu (`frontend/src/modules/gestao/core/situacao.ts` e `core/balancete.ts`); no Planejamento de
  Atividades, atraso **nunca é status gravado** — é condição calculada em toda leitura (`atrasada` no payload da
  ocorrência, `taxaAtrasoAberto` nos indicadores), sempre a partir do `prazo_interno_efetivo`.

## Fechamento do balancete

Rotas sob `/api/gestao/balancete` (`backend/app/services/gestao_balancete_service.py`).

| Rota | Parâmetros / corpo | `data` |
|---|---|---|
| `GET /` | `empresa`, `competencia`, `escopo=todos\|meus` | `Balancete`: `contas[]` (árvore em ordem de código, cada conta com `totalComentarios`), `diaUtilGeral`, `prazoGeral`, `calendario`, `escopo`, `gerada` |
| `PUT /situacao` | `empresa`, `competencia`, `conta`, `situacao` (`ok`, `andamento`, `na`, `pendente_terceiros` ou `''` = volta a pendente) | a conta atualizada |
| `GET /comentarios` | `empresa`, `competencia`, `conta` | `Comentario[]` da conta no mês, em ordem cronológica |
| `POST /comentarios` | `empresa`, `competencia`, `conta`, `texto`, `respostaA?` (id de outro comentário da mesma conta/mês) | o comentário criado |
| `PUT /comentarios/{id}` | `texto` | o comentário (só o autor edita, `403` senão) |
| `DELETE /comentarios/{id}` | — | — (autor ou gestor, `403` senão) |
| `GET /resumo` | `competencia`, `escopo` | por empresa e responsável: `total`, `concluidas` (OK + não se aplica), `andamento`, `pendentes` (sem marca), `pendentesTerceiros`, `atrasadas`, `proximoPrazo`; `prazoGeral`; `aviso`; `gerada` |
| `GET /regras` | — | `prazos[]`, `responsaveis[]` (com vigência) e `calendarios[]` (Utilitários › Calendário) |
| `PUT /prazos` | `conta` (`''` = geral), `competencia` (vale a partir de), `diaUtil` (1 a 22; `null` numa conta = seguir a regra de cima), `calendario?` (só no geral; `''` = o que cobre o mês) | a regra |
| `DELETE /prazos/{id}` | — | — |
| `PUT /responsaveis` | `empresa` (`''` = todas), `conta` (`''` = geral), `competencia`, `responsavel` (`''` = seguir a regra de cima) | a regra |
| `DELETE /responsaveis/{id}` | — | — |
| `DELETE /regras/{competencia}` | — | `{prazosRemovidos, responsaveisRemovidos}` — apaga de uma vez todos os prazos e responsáveis cadastrados exatamente nesta competência (não mexe nas situações já marcadas nem em outros meses) |
| `POST /competencias/{competencia}/ocultar` | — | — marca a competência como "não gerada": `GET /` e `GET /resumo` passam a devolver `contas`/`empresas` vazios e `gerada: false` (a árvore do Focco continua existindo; não apaga prazos, responsáveis nem situações já marcadas) |
| `POST /competencias/{competencia}/gerar` | — | — desfaz `ocultar`: tudo volta a aparecer, nada foi perdido enquanto esteve oculta |

- **Árvore**: as contas analíticas (nível 5) **ativas** cadastradas na empresa no Focco e as sintéticas de cima
  delas (os códigos de cima são prefixos da analítica). Só a analítica traz prazo, responsável e situação; os
  grupos (níveis 1 a 4) são resumidos no navegador. A tela mostra só os grupos, até o nível 4; dois cliques num
  grupo abrem uma janela com as contas do nível 5 dele.
- **Situação** por empresa, competência e conta analítica: `ok`, `andamento`, `na`, `pendente_terceiros`; sem
  marca = pendente. O grupo fica **OK sozinho** quando todas as contas de baixo estão OK ou não se aplica.
  Marca o **responsável pela conta no mês ou o gestor** (`403` para os demais); conta sintética, inativa ou fora
  do plano da empresa → `422`. `marcadoPor`/`marcadoEm` = quem marcou e quando. Marcar `pendente_terceiros`
  exige pelo menos um **comentário** já existente para a conta no mês (o motivo da pendência, `422` se não
  houver nenhum); `pendenciaResolvidaEm` grava quando a conta saiu dessa situação para qualquer outra (nulo
  enquanto pendente ou se nunca esteve).
- **Comentários**: valem para **qualquer conta em qualquer situação** (não só `pendente_terceiros`) — histórico
  livre de quem comentou o quê e quando (`GestaoComentario`, compartilhado com Atividades e Ocorrências — ver
  essas seções). Lista sempre em ordem cronológica, nunca aninhada; `respostaA` é o id de outro comentário da
  mesma conta/mês quando é uma resposta (o front mostra "em resposta a fulano"). Editar é só de quem escreveu;
  excluir é de quem escreveu ou do gestor.
- **Prazo** = o Nº **dia útil do mês seguinte** à competência: segunda a sexta fora dos dias não úteis do
  calendário (o escolhido no prazo geral; sem escolha, o primeiro cuja vigência cobre o mês). Pedido além do
  último dia útil, fica no último. Vale a regra da conta mais específica (o código mais longo que é prefixo da
  analítica), senão o prazo geral; `origemPrazo` = `conta`, `grupo` ou `geral`. Sem prazo geral, a conta fica
  sem prazo.
- **Responsável**: a regra da conta mais específica; na mesma conta, a da empresa vale antes da de todas;
  `origemResponsavel` como no prazo.
- **Vigência**: prazo e responsável valem **a partir de uma competência**, até outra regra da mesma linha
  começar — o responsável pode mudar de um mês para o outro sem mexer nos meses anteriores. Gravar de novo a
  mesma linha e competência substitui a regra. Conta que não existe no plano → `422` (com o Focco fora do ar,
  grava mantendo a descrição que já havia); calendário inexistente → `422`; prazo geral sem dia útil → `422`.
- **Em atraso** = pendente ou em andamento com o prazo já passado.

Este módulo é compartilhado com o Planejamento de Atividades de um jeito específico: uma atividade do catálogo
pode ter `vinculoModuloLegado = "balancete"`, e a conta analítica vira a "chave" do vínculo (ver a seção
**Vínculo com o legado** mais abaixo) — marcar a situação da conta aqui reflete automaticamente na ocorrência
correspondente, nunca o contrário.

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
- A instalação (migration `0003`) cria o «Calendário Padrão Projeart» (`id = padrao`, 2026-01 a 2040-12) com os
  225 feriados e dias não úteis do Cronograma de Fechamento do ProSystem · Contabilidade.
- O catálogo do Planejamento de Atividades (`calendarioInternoId`/`calendarioLegalId` de uma atividade-modelo)
  usa os mesmos calendários cadastrados aqui; internamente ele sabe compor um calendário "em camadas" via
  `base_calendario_id` (um calendário herdando os dias não úteis de outro), mas isso não tem tela própria hoje
  — é só uma capacidade do motor, não um campo exposto nesta API.

## Planejamento de Atividades

Desenho em camadas que separa o que é **canônico** (catálogo), o que é **específico de um grupo de empresas**
(perfil), o que é **específico de uma empresa** (exceção pontual) e o que é **uma execução concreta** (ocorrência
de um mês, numa empresa). Cada campo sobreponível (periodicidade, regra de prazo interno/legal, calendário,
responsável/revisor padrão, revisão/evidência obrigatória, e se a atividade é aplicável) resolve nessa ordem:
**exceção de empresa vigente → perfil(is) vigente(s) da empresa → modelo do catálogo**. Campo ausente numa
camada (`null`) = "não informado, herda da de cima"; presente, mesmo que `false`/`{"tipo":"nenhum"}`, é uma
decisão explícita daquela camada. Dois ou mais perfis vigentes da mesma empresa que discordem num campo (sem
exceção que desempate) geram um **conflito**: o valor do modelo prevalece até uma exceção de empresa resolver, e
o conflito fica visível (`conflitos[]`, `ConflitoRegra`) em qualquer cálculo que passe por ali.

### Catálogo de atividades

Rotas sob `/api/gestao/atividades-modelo` (`backend/app/services/gestao_catalogo_service.py`).

| Rota | Corpo / parâmetros | `data` |
|---|---|---|
| `GET /atividades-modelo` | — | lista de `AtivModelo` |
| `POST /atividades-modelo` (201), `PUT /atividades-modelo/{id}` | `AtivModeloIn` (ver abaixo) | o modelo |
| `DELETE /atividades-modelo/{id}` | — | — (`422` se vinculado a algum perfil) |
| `GET /atividades-modelo/{id}/pre-visualizar` | `empresa`, `competencia` | `PreVisualizacaoOcorrencia`: prazo legal/interno nominal e efetivo, origem de cada regra, conflitos |

`AtivModeloIn`: `nome` (único vira `codigo` gerado a partir dele, slug estável — nunca muda depois), `descricao`,
`departamento` (lista editável, Utilitários), `tipo` (`legal`|`interna`), `periodicidade` (`diaria`, `semanal`,
`quinzenal`, `mensal`, `bimestral`, `trimestral`, `semestral`, `anual`, `personalizada`, `eventual`),
`regraInterna` (obrigatória), `regraLegal` (opcional — pode ser explicitamente "nenhum", diferente de não
informar), `deslocamentoMesLegal`/`deslocamentoMesInterno` (0 a 11: em qual mês relativo à competência o prazo
cai), `calendarioInternoId`/`calendarioLegalId`, `responsavelPadrao`/`revisorPadrao`, `revisaoObrigatoria`,
`evidenciaObrigatoria`, `porEstabelecimento` (gera uma ocorrência por estabelecimento cadastrado da empresa —
`gestao_empresa_estabelecimentos` — em vez de uma por empresa; empresa sem nenhum estabelecimento cadastrado
simplesmente não gera nada para este modelo; ex.: SPED ICMS/IPI, um recibo por filial), `referenciaNormativa`
(lista editável), `vinculoModuloLegado` (`''`, `balancete`,
`certificado`, `atividade_fiscal`, `processo_tramita`, `intimacao`), `vigenciaInicio`/`vigenciaFim`, `ativo`,
`checklist[]` (texto + obrigatório, template que toda ocorrência liberada herda), `dependencias[]` (ids de outro
modelo — predecessora recorrente; `422` se criar ciclo).

- **Regra de vencimento** é um objeto com `tipo` discriminando a forma de calcular: `dia_fixo_mes` (dia 1-31,
  com política para dia inexistente no mês e ajuste de dia não útil), `dia_util_mes` (Nº dia útil a partir do
  início ou do fim do mês — já cai em dia útil por construção), `dia_semana_ocorrencia` (dia da semana + Nª
  ocorrência do mês, `-1` = a última), `offset_dias` (N dias corridos ou úteis antes/depois do início ou fim da
  competência), `derivado_do_legal` (só para o prazo interno: igual ao legal, ou N dias antes dele) e `nenhum`
  (sem prazo nesta camada — só faz sentido para o legal). `ajuste` (`antecipar`/`postergar`/`manter`) resolve
  cair num dia não útil, quando a regra não já calcula direto em dia útil.
- **Ordem de cálculo**: mês do prazo legal (competência deslocada) → regra legal → mês do prazo interno
  (competência deslocada, podendo ser outro mês) → regra interna (pode depender do legal já calculado, via
  `derivado_do_legal`).
- Excluir uma atividade com perfil vinculado, ou criar uma dependência cíclica → `422`; dependência ou
  calendário inexistente → `422`.

### Perfis de empresa e vínculo com empresas

Rotas sob `/api/gestao/perfis` e `/api/gestao/empresas` (mesmo service do catálogo).

| Rota | Corpo / parâmetros | `data` |
|---|---|---|
| `GET /perfis` | — | lista de `Perfil` |
| `POST /perfis` (201), `PUT /perfis/{id}` | `nome`, `descricao`, `ativo`, `regimeTributario?` | o perfil |
| `DELETE /perfis/{id}` | — | — (`422` se vinculado a alguma empresa) |
| `GET /perfis/{id}/atividades` | — | lista de `PerfilAtividade` (atividade + sobrescrita) |
| `PUT /perfis/{id}/atividades` | `modeloId` + campos de `SobrescritaAtividade` (todos opcionais) | lista atualizada |
| `DELETE /perfis/{id}/atividades/{rid}` | — | lista atualizada |
| `GET /perfis/pendencias` | — | vínculos empresa↔perfil sugeridos automaticamente, aguardando decisão |
| `GET /empresas` | — | cadastro de empresas (grupo Focco/TopManager + avulsas) |
| `POST /empresas` (201), `PUT /empresas/{id}` | `nome`, `cnpj?`, `regimeTributario?`, `ativo`, `obs?` | a empresa |
| `DELETE /empresas/{id}` | — | `422` se for do grupo Focco/TopManager (só inativa) ou se estiver em uso |
| `GET /empresas/{empresa}/perfis` | — | lista de `EmpresaPerfil` |
| `PUT /empresas/{empresa}/perfis` | `perfilId`, `vigenciaInicio?`, `vigenciaFim?` | lista atualizada (nasce `vinculada`) |
| `DELETE /empresas/{empresa}/perfis/{rid}` | — | lista atualizada |
| `PUT /empresas/{empresa}/perfis/{rid}/decisao` | `status` (`vinculada`\|`nao_aplica`) | lista atualizada |
| `GET /empresas/{empresa}/excecoes` | — | lista de `EmpresaExcecao` |
| `PUT /empresas/{empresa}/excecoes` | `modeloId`, campos de `SobrescritaAtividade`, `vigenciaInicio?`, `vigenciaFim?`, `motivo?` | lista atualizada |
| `DELETE /empresas/{empresa}/excecoes/{rid}` | — | lista atualizada |

- **Perfil "dono" de um regime tributário**: no máximo um perfil por `regimeTributario` (`422` se já houver
  outro). Ao gravar esse perfil, ou ao gravar/alterar uma empresa com esse regime, o sistema **vincula
  automaticamente** (`status: "pendente"`) as empresas ativas com aquele regime que ainda não têm vínculo
  decidido — o gestor confirma (`vinculada`) ou rejeita (`nao_aplica`, e a automação não sugere mais aquele par)
  em `/empresas/{empresa}/perfis/{rid}/decisao` ou pela lista de `GET /perfis/pendencias`. Um vínculo criado
  manualmente pelo gestor (`PUT /empresas/{empresa}/perfis`) já nasce `vinculada` — nunca pendente.
  `status: "pendente"` nunca entra na resolução de hierarquia nem na geração da prévia mensal.
- **Exceção de empresa**: além de sobrescrever campos, pode marcar `aplicavel: false` (a atividade herdada de um
  perfil não se aplica a esta empresa) ou `aplicavel: true` (a atividade passa a se aplicar mesmo sem nenhum
  perfil vinculado que a traga).
- Vigência de vínculo empresa↔perfil e de exceção funciona como no balancete: vale a partir de uma competência,
  até a próxima linha da mesma chave começar.

### Planejamento mensal (De Acordo)

Rotas sob `/api/gestao/planejamento` (`backend/app/services/gestao_planejamento_service.py`). Um planejamento
por competência, cobrindo todas as empresas — a aprovação é em lote sobre o conjunto inteiro. Ciclo: sem linha
→ `em_elaboracao` → `aguardando_aprovacao` → `aprovado` → `liberado`, com devolução → `em_ajuste` → nova
submissão; `versao-complementar` registra uma mudança material pós-aprovação/liberação sem desfazer nada.

| Rota | Corpo / parâmetros | `data` |
|---|---|---|
| `POST /gerar` | `competencia` (query) | `PlanejamentoMensal` (gera a linha se não existir; idempotente) |
| `GET /{competencia}` | — | cabeçalho (`situacao`, `versaoAtual`, carimbos de cada transição, `totalItens`, `totalConflitos`, `empresas[]`) |
| `GET /{competencia}/itens` | — | itens da prévia (`PlanejamentoItem`) |
| `PUT /{competencia}/itens/{id}` | `prazoInternoEfetivo?`, `prazoLegalEfetivo?`, `responsavel?`, `revisor?` | o item (`ajusteManual: true` daí em diante) |
| `POST /{competencia}/submeter` | — | `em_elaboracao\|em_ajuste` → `aguardando_aprovacao` |
| `POST /{competencia}/aprovar` | `observacao?` | `aguardando_aprovacao` → `aprovado` (bloqueado por pendências) |
| `POST /{competencia}/devolver` | `motivo?` | `aguardando_aprovacao` → `em_ajuste` |
| `POST /{competencia}/liberar` | — | `aprovado` → `liberado` (cria as ocorrências) |
| `POST /{competencia}/versao-complementar` | `motivo` | registra nova versão, mantém a situação |
| `POST /{competencia}/gerar-complementar` | `empresa?`, `modeloIds?` | cria só o que falta (ver abaixo); qualquer situação, inclusive `liberado` |
| `DELETE /{competencia}` | — | apaga a competência inteira (ver abaixo) |

- **Geração da prévia**: para cada empresa ativa e cada atividade aplicável a ela (catálogo → perfil → exceção),
  calcula a competência de referência cujo prazo interno efetivo cai no mês planejado — recorrências
  sub-mensais (periodicidade >1 mês) só entram nos meses do seu ciclo a partir de uma âncora (`vigenciaInicio` da
  atividade, ou o próprio mês se não houver vigência); `eventual` nunca entra. **Idempotente**: gerar de novo
  atualiza os itens existentes e remove os que deixaram de se aplicar, mas nunca sobrescreve um item com
  `ajusteManual: true` (ajuste pontual do `PUT /itens/{id}`). **Limitação conhecida**: o deslocamento de mês
  usado para achar a competência candidata é sempre o do modelo bruto — se perfil/exceção sobrescrever o
  deslocamento, o item simplesmente fica de fora da prévia daquele mês (detectado e descartado, nunca gerado
  errado); periodicidades diária/semanal/quinzenal geram no máximo uma ocorrência agregada por mês.
- **Submeter/aprovar**: aprovar bloqueia (`422`, até 5 problemas listados) se houver item com conflito de regra
  não resolvido, sem prazo interno ou sem responsável, ou se a prévia estiver vazia.
- **Liberar**: cria uma `GestaoOcorrencia` por item (pulando os que já têm — liberar de novo é seguro), com o
  checklist instanciado a partir do template do modelo (editar o catálogo depois não afeta ocorrências já
  criadas) e, se a atividade tiver `vinculoModuloLegado`, o vínculo com o registro legado mapeado. **Bloqueia a
  liberação inteira** (`422`, até 5 pendências listadas) se alguma atividade vinculada ao legado não tiver
  mapeamento cadastrado para a empresa (ver **Vínculo com o legado**) — sem isso a ocorrência nunca seria
  sincronizada.
- Cada transição de estado grava uma nova versão sequencial (histórico completo, não só de mudança de escopo).
- **Gerar ocorrências complementares**: para destravar uma combinação modelo×empresa vinculada (ou uma mudança
  de catálogo) depois que o mês já saiu de `em_elaboracao`/`em_ajuste` — `gerar`/`regerar` fica bloqueada nesse
  caso. Filtro opcional por `empresa` e/ou `modeloIds` (vazio = todas). Regra de segurança (nunca perde trabalho
  real): item/ocorrência que ainda não existe → cria; ocorrência **pendente** → atualiza no lugar (mesmo id,
  prazo/responsável recalculados, evidências e checklist preservados); qualquer outra situação (em andamento,
  concluída, não aplicável, cancelada, pendente de liberação) ou item com `ajusteManual: true` **nunca é
  tocado**. Já estando `liberado`,
  cria a ocorrência na hora (mesma checagem de vínculo com o legado da liberação); nos demais estados só cria o
  item da prévia.
- **Apagar competência**: remove de uma vez os itens da prévia e as ocorrências liberadas do mês inteiro (todas
  as empresas) — mesma régua de segurança do `gerar-complementar`: **bloqueia** (`422`) se qualquer ocorrência
  tiver saído de `pendente` (trabalho real registrado nunca é perdido). Sem bloqueio, some também o cabeçalho do
  planejamento — a competência fica livre pra `gerar` do zero.

### Execução de ocorrências

Rotas sob `/api/gestao/ocorrencias` (`backend/app/services/gestao_execucao_service.py`). Uma ocorrência é a
tarefa concreta de um mês, numa empresa, para uma atividade do catálogo — nasce só na liberação do planejamento
mensal (nunca antes).

| Rota | Corpo / parâmetros | `data` |
|---|---|---|
| `GET /` | `escopo=todos\|meus` | lista (gestor: todos ou só os seus — responsável **ou** revisor; demais: sempre só os seus) |
| `GET /{id}` | — | uma `Ocorrencia` |
| `PUT /{id}/status` | `situacao`, `observacao?` | transição de situação (bloqueios na conclusão, ver abaixo) |
| `PUT /{id}/checklist/{item}` | `concluido` (query) | marca/desmarca um item do checklist |
| `POST /{id}/checklist/{item}/iniciar` | — | marca o início da etapa (idempotente — não refaz o carimbo) |
| `POST /{id}/evidencias` (201) | `descricao`, `referencia?` | anexa evidência (referência textual/link) |
| `POST /{id}/evidencias/{eid}/anexos` (201) | multipart: `arquivo`, `tipoDocumentoCodigo?` | anexa um arquivo à evidência |
| `GET /{id}/evidencias/{eid}/anexos/{aid}/arquivo` | — | baixa o arquivo (binário, autenticado — nunca servido como estático) |
| `POST /{id}/evidencias/{eid}/validar` (201) | `motivoRetificacao?`, `resultadoIrpj?`, `resultadoCsll?` (query, `""`\|`"lucro"`\|`"prejuizo"`) | roda o motor de validação — ver seção seguinte |
| `GET /{id}/evidencias/{eid}/validacoes` | — | histórico de execuções de validação |
| `POST /{id}/evidencias/{eid}/validacoes/{vid}/liberar` | `motivo` | gestor aprova uma validação reprovada (conclui de fato, `concluidaComRessalva=true`) |
| `POST /{id}/evidencias/{eid}/validacoes/{vid}/recusar` | `motivo` | gestor recusa (volta para `pendente`) |
| `POST /{id}/revisao` | `aceita`, `observacao?` | revisor aceita ou recusa |
| `PUT /{id}/dependencias` | `predecessoraOcorrenciaId`, `obrigatoria` | adiciona/atualiza uma dependência (só gestor) |
| `DELETE /{id}/dependencias/{did}` | — | remove uma dependência (só gestor) |
| `GET /{id}/comentarios` | — | `Comentario[]` da ocorrência, em ordem cronológica (mesmo modelo do balancete — ver acima) |
| `POST /{id}/comentarios` (201) | `texto`, `respostaA?` | o comentário criado |
| `PUT /{id}/comentarios/{cid}` | `texto` | o comentário (só o autor edita) |
| `DELETE /{id}/comentarios/{cid}` | — | — (autor ou gestor) |

- **Situação**: `pendente`, `em_andamento`, `aguardando_setor`,
  `pendente_liberacao`, `concluida`, `nao_aplicavel`, `cancelada`. `pendente_liberacao` só é atingida
  automaticamente (ver guarda de validação abaixo) — não é uma opção de transição manual. **Atraso não é
  status** — é a condição `atrasada` calculada em toda leitura (`prazo_interno_efetivo` já passou e a
  ocorrência ainda não está num dos três estados finais).
- Mudar status/checklist/evidência/validação é do **responsável ou do gestor**; aceitar/recusar revisão é do
  **revisor designado ou do gestor** (`403` para os demais, e sem revisor designado, `422`); configurar
  dependências entre ocorrências é **só do gestor**.
- **Conclusão bloqueada** (`422`, lista todos os bloqueios encontrados) por qualquer uma destas guardas, na
  ordem em que fazem sentido para quem executa: dependência obrigatória ainda não concluída → item obrigatório
  do checklist pendente → evidência obrigatória ausente (`evidenciaObrigatoria` do modelo, e precisa de ao menos
  uma evidência, não necessariamente com anexo) → revisão obrigatória sem aceite → atividade com regras de
  validação ativas sem nenhuma execução rodada. Reabrir uma ocorrência concluída limpa `concluidaEm`/`concluidaPor`.
- **Última validação `reprovado` e não liberada NÃO bloqueia** — tentar concluir manda a ocorrência para
  `pendente_liberacao` em vez de travar (quem pediu já fica gravado em `concluidaPor`). Dali, o gestor decide
  pelas rotas de liberar/recusar (ver próxima seção): aprovar conclui de fato (`concluidaComRessalva=true` daí
  em diante); recusar devolve para `pendente` e grava o motivo em `observacao`.
- **Ocorrência vinculada ao legado não pode ser concluída por aqui** (`422`) — a conclusão de verdade acontece
  na tela legada (balancete/atividade fiscal/processo/intimação), que sincroniza esta ocorrência automaticamente
  (ver **Vínculo com o legado**); permitir concluir nos dois lugares reabriria risco de ciclo.
- **Evidência** pode ter só descrição/link (`referencia`), e pode acumular **anexos de arquivo** por cima —
  `anexos[]` dentro de cada evidência, cada um com `tipoDocumentoCodigo` (vazio se não corresponde a nenhum tipo
  configurado no motor), `versao` (um reenvio do mesmo tipo de documento na mesma evidência **nunca substitui o
  anterior**, sempre uma versão nova — histórico de retificação) e hash para detectar duplicidade entre
  empresas/competências diferentes.

### Vínculo com o legado

Rotas sob `/api/gestao/vinculos` (`backend/app/services/gestao_sync_service.py`). Vínculo **estritamente
unidirecional, legado → novo**: este serviço só lê os services legados (balancete, certificados, atividades
fiscais, processos, intimações), nunca escreve neles.

| Rota | Parâmetros / corpo | `data` |
|---|---|---|
| `GET /mapeamento` | `empresa` | mapeamentos (empresa + atividade do catálogo → registro legado) cadastrados |
| `PUT /mapeamento` | `empresa` (query), `modeloId`, `moduloLegado`, `registroLegadoId` | lista atualizada |
| `DELETE /mapeamento/{id}` | `empresa` (query) | lista atualizada |
| `GET /` | `empresa?` | vínculos já criados (um por ocorrência liberada que usa o mapeamento) |
| `POST /reconciliar` | `empresa?` | relê o estado atual do legado e reaplica (idempotente) — `{ atualizados, total }` |

- **Mapeamento** é cadastro manual (nunca por descrição): associa, para uma empresa, a atividade do catálogo a
  um registro legado concreto (conta do balancete, certificado, atividade fiscal, processo ou intimação).
  `moduloLegado` do mapeamento tem que bater com `vinculoModuloLegado` da atividade (`422` senão).
- **Vínculo** (1 por ocorrência) nasce automaticamente na liberação do planejamento mensal, a partir do
  mapeamento vigente na hora.
- **Sincronização** tem dois gatilhos: um hook síncrono chamado pelos próprios services legados logo após eles
  committarem (dentro de um `try/except` que só loga — a ação no legado vale mesmo que a sincronização falhe), e
  a reconciliação pull (`POST /reconciliar`), determinística (estado do legado → situação da ocorrência, nunca
  um delta), que converge em qualquer quantidade de execuções, sem duplicar.
- Front-end: a tela correspondente (`VinculosPage.tsx`) existe no código mas **ainda não está registrada** no
  menu de Utilitários nem nas rotas do app — hoje só é acessível via chamada direta à API.

### Indicadores

Rota `GET /api/gestao/indicadores` (`backend/app/services/gestao_indicadores_service.py`), parâmetros
`mesExecucao` (obrigatório — a competência do planejamento mensal em que a ocorrência foi liberada, não a
competência de referência dela), `competencia?` e `empresa?` (filtros independentes), `escopo=todos|meus`.
Reaproveita a tela "Visão geral" (`gestao`) — sem tela própria na Central de Acesso.

- Tudo calculado sobre `prazo_interno_efetivo` — o prazo legal é só informativo, nunca entra nas fórmulas (nem
  aparece aqui). Canceladas e não aplicáveis ficam fora do denominador. Denominador zero devolve `null` (não
  `0%` — `0%` é um resultado real, zero acertos; `null` é "sem base de cálculo").
- Devolve `totalOcorrencias`, `concluidas`, `concluidasNoPrazo`, `concluidasEmAtraso`, `abertasVencidas`,
  `abertasNoPrazo`, `taxaPontualidade`, `taxaExecucao`, `taxaAtrasoAberto`, `porResponsavel[]` e `reincidencia[]`
  (pares empresa+atividade com 2 ou mais ocorrências em atraso, as 20 piores).

### Listas (combobox com criação)

Rotas sob `/api/gestao/listas/{categoria}` (`backend/app/services/gestao_listas_service.py`) —
`departamento`/`referencia_normativa` (campos do Catálogo) e `orgao` (campo de Intimações, cadastro legado).
`GET`/`POST /{categoria}`, `PUT`/`DELETE /{categoria}/{id}`; toda gravação aceita criar um valor novo na hora
(usado pelo `ComboBox` do front).

## Motor de comprovação fiscal e validação automática

Infraestrutura genérica, reaproveitável por qualquer atividade do catálogo que precise anexar documentos e ter
alguns deles validados automaticamente antes de liberar a conclusão — **nenhuma parte dela é específica do
MIT**; o MIT é só a primeira configuração concreta (tipos de documento + regras semeados pela migration
`0015_mit_seed.py`). Uma atividade fiscal nova (ex. SPED) só precisa de um novo conjunto de tipo de
documento/regras, reaproveitando as mesmas operações.

### Tipos de documento e campos

Rotas sob `/api/gestao/atividades-modelo/{modeloId}/tipos-documento` (mesma permissão do Catálogo —
`backend/app/services/gestao_validacao_cadastro_service.py`).

| Rota | Corpo | `data` |
|---|---|---|
| `GET /tipos-documento` | — | lista de `TipoDocumento` (com `campos[]`) |
| `PUT /tipos-documento/{id}` (`id=0` = criar) | `codigo` (só na criação — `[a-z0-9_]+`, único globalmente), `nome`, `formato` (`xml`\|`pdf`), `obrigatorio`, `ativo`, `campos[]` | o tipo (campos são sempre substituídos por inteiro — apaga e recria os da lista enviada) |
| `DELETE /tipos-documento/{id}` | — | — |

Cada campo (`TipoDocumentoCampoIn`) tem um nome lógico (`campo`) e, conforme o formato do documento:
- **XML**: `xpath` (campo simples) ou `repeticaoXpath` (lista — ex. `DebitosApurados/DebitoApurado`, para um
  valor repetido por item; `tipoDado = lista_decimal` soma um sub-xpath de cada item, `lista_registros` traz
  cada item inteiro como um dict, para checar/filtrar por um subcampo além de somar outro).
- **PDF**: `rotuloAncora` (texto de referência no documento, ex. "Total Apurado:" — tolerante a quebra de linha
  no meio do rótulo) e `captura` (`''`/`depois` = pega o valor depois do rótulo, `antes` = antes dele). Extração
  via `pdfplumber`, sem OCR: PDF/imagem sem texto extraível (digitalização) nunca trava a validação — o campo
  (e qualquer regra que dependa dele) vira `nao_verificado` com "confira manualmente".
- `tipoDado`: `texto`, `data_mmaaaa`, `data_aaaammdd`, `decimal` (aceita tanto `1.234,56` pt-BR quanto `4163.31`
  já no padrão do XML — sempre em `Decimal`, nunca `float`), `lista_decimal`, `lista_registros`, `flag_presente`
  (só confirma que o rótulo existe no texto).

### Regras de validação

Rotas sob `/api/gestao/atividades-modelo/{modeloId}/regras-validacao` (mesmo padrão).

| Rota | Corpo | `data` |
|---|---|---|
| `GET /regras-validacao` | — | lista de `RegraValidacao` |
| `PUT /regras-validacao/{id}` (`id=0` = criar) | `codigo` (só na criação, único na atividade), `categoria`, `descricao`, `severidade` (`erro`\|`alerta`), `operacao`, `parametros` (objeto — DSL por operação, ver abaixo), `ordem`, `ativo` | a regra |
| `DELETE /regras-validacao/{id}` | — | — |

`operacao` é uma destas (implementadas em `gestao_regras_service.py`, puras sobre um contexto já montado —
nunca acessam o banco diretamente):

| Operação | O que checa |
|---|---|
| `arquivo_presente` | o tipo de documento foi anexado nesta evidência |
| `campo_presente` | um campo extraído não está vazio |
| `campos_iguais` | dois campos (do mesmo documento ou de documentos diferentes) são iguais — com modo de comparação opcional: `competencia` (normaliza `MMAAAA` × "Mês/AAAA"), `somenteDigitos`, `ignorarZerosEsquerda`, `decimal` (com `tolerancia`) |
| `soma_igual` | a soma de uma lista (ou de um sub-campo de uma `lista_registros`) bate com um total informado em outro campo, dentro de `tolerancia` |
| `campo_em_tabela` | um código (ou cada item de uma lista) está cadastrado em `gestao_mit_codigos` — não mapeado vira **alerta**, nunca presumido |
| `campo_igual_cadastro` | o código informado (traduzido via `gestao_mit_codigos`) bate com o regime tributário cadastrado da empresa |
| `dentro_do_prazo` | a data de encerramento está dentro do dia-limite cadastrado em `gestao_mit_prazos` para a competência |
| `dentro_do_prazo_ocorrencia` | uma data extraída (ex. protocolo de transmissão) está dentro do prazo interno já calculado desta própria ocorrência — genérico, qualquer atividade (diferente de `dentro_do_prazo`, específico do MIT) |
| `periodo_bate_competencia` | uma data extraída (dia/mês/ano) cai no mês esperado para a competência da ocorrência, com `deslocamentoMeses` opcional (documento entregue N meses após o período que apura) |
| `referencia_bate_competencia` | uma referência "MM/AAAA" extraída é o mês cadastrado como competência da ocorrência — mesma ideia de `periodo_bate_competencia`, formato "MM/AAAA" em vez de data completa |
| `comparacao_historica` | o valor de um campo é o mesmo usado em execuções de outros meses do mesmo ano (mesma atividade/empresa) |
| `hash_duplicado` | o arquivo anexado (por hash sha256) já foi usado noutra empresa/competência |
| `manual_necessario` | sempre `nao_verificado` com uma mensagem — fallback explícito para o que o sistema não tem como cruzar (ex. EFD-Contribuições, LALUR/LACS: nenhuma integração lê essas fontes hoje) |
| `sem_movimento_informativo` | ausência de movimento e de `formaTributacao` no mês é, ela mesma, uma informação válida (não falha) |
| `sem_repeticao` | nenhum valor de um sub-campo se repete dentro de uma lista |
| `subcampo_igual_a_campo` | todo item de uma lista tem um sub-campo igual a um campo de referência (ex. período de cada débito = período da apuração) |
| `zerado_em_mes_exige_justificativa` | num mês/regime configurado, um grupo de códigos não pode somar zero sem justificativa |
| `versao_menor_bloqueia` | numa retificação (versão > 1), o total não pode ser igual, menor ou zerado em relação à versão anterior sem aprovação do gestor |
| `exigir_motivo_retificacao` | uma retificação de verdade (a ocorrência já foi concluída alguma vez antes — validar de novo ainda pendente, mesmo repetidas vezes, não conta) precisa do `motivoRetificacao` informado ao rodar a validação |
| `cnpj_bate_cadastro` | o CNPJ extraído (raiz, 8 primeiros dígitos) é o da empresa cadastrada nesta ocorrência — pega o caso de anexar o documento de outra empresa |
| `cnpj_completo_bate_estabelecimento` | o CNPJ completo extraído (com sufixo de filial) é o cadastrado para o estabelecimento da regra (`parametros.apelido`, ver `gestao_empresa_estabelecimentos`; se omitido, usa o estabelecimento da própria ocorrência — modelo `porEstabelecimento`) — pega o caso de anexar o recibo de outro estabelecimento da mesma empresa |
| `inscricao_bate_cadastro` | a inscrição estadual extraída é a cadastrada da empresa para a UF da regra (`parametros.uf`), a vigente na competência (`gestao_empresa_inscricoes` tem histórico por vigência, igual a parametrização tributária) |
| `apuracao_icms_bate_focco` / `apuracao_ipi_bate_focco` | os 4 valores do quadro de apuração do recibo (débito, crédito, a recolher, saldo credor) batem com o cálculo feito a partir do Focco (`focco_service.apuracao_icms_mensal`/`apuracao_ipi_mensal`) para o estabelecimento da regra (`parametros.apelido`, mesma regra de fallback acima) e competência — sem dado do Focco disponível vira `nao_verificado`, nunca presume |
| `sem_movimento_coerente` | a flag "sem movimento" do documento é coerente com a presença de débito em qualquer tributo (`parametros.listas`) — declarado sem movimento com débito apurado vira **erro**, declarado com movimento sem nenhum débito vira **alerta** |
| `codigo_receita_bate_parametrizacao` | checagem secundária do MIT: o código de receita declarado nos débitos de um tributo (`parametros.tributo`) bate com o esperado pela parametrização tributária vigente da empresa (`gestao_empresa_parametrizacao_tributaria` × `gestao_codigos_receita`, regime × enquadramento × momento de apuração — dezembro decide ajuste anual) — exceção cadastrada da empresa tem prioridade; sem parametrização/catálogo nunca falha sozinha, vira `nao_verificado`/`alerta` |
| `faturamento_bate_enquadramento` | o enquadramento no Lucro Real (parametrização tributária) é coerente com a receita bruta do ano-calendário **anterior** lida do Focco (`focco_service.faturamento_anual`, mesma métrica do relatório Focco "Faturamento") frente ao limite do Presumido (Lei 9.718/98 art. 14, hoje R$ 78 milhões/ano, `parametros.limitePresumido` sobrescreve) — acima do limite sem estar em Lucro Real/obrigatório vira **erro**; abaixo do limite com enquadramento obrigatório vira **alerta** (confirme se é opção); Focco indisponível vira `nao_verificado` |
| `debito_bate_apuracao_pis_cofins` | o débito de PIS/COFINS declarado no documento (`parametros.tributo`, mais `parametros.listaRef` — soma de lista, caso do MIT — ou `parametros.ref` — valor único já extraído — ou `parametros.refs` — lista de valores únicos somados, caso do recibo do SPED Contribuições: ele sempre traz as seções "regime não-cumulativo" e "regime cumulativo", só uma vem preenchida, então o campo é extraído das duas e a regra soma — sem precisar saber de antemão qual regime a empresa usa) é coerente com o valor a recolher apurado no Focco pro mês (`focco_service.apuracao_pis_cofins_mensal`, réplica do relatório oficial "Apuração PIS/COFINS") — há recolher sem débito declarado vira **erro**; o valor também é comparado (`parametros.tolerancia`, padrão R$ 3), mas só como **alerta** — a apuração do Focco não cobre ajuste feito só dentro do SPED Contribuições; Focco indisponível vira `nao_verificado` |
| `resultado_periodo_coerente` | o resultado do período (lucro/prejuízo) de IRPJ ou CSLL (`parametros.tributo`), informado manualmente ao rodar a validação (não há apuração mensal/trimestral de Lucro Real automatizável no Focco — só a ECF, anual e fechada bem depois) é coerente com a presença de débito do tributo no documento (`parametros.listaRef`) — prejuízo com débito declarado vira **erro**; lucro sem débito vira **alerta**; não informado vira `nao_verificado` |

- **Nunca presume OK**: campo ausente, documento não anexado, ou configuração sem dado de comparação (ex. sem
  mapeamento de conta) sempre vira `nao_verificado`, nunca `ok`.
- **CPF e telefone nunca aparecem em claro** no relatório — qualquer campo cujo nome lógico contenha "cpf" ou
  "telefone"/"fone" é mascarado (`***.***.***-XX`, final preservado) antes de entrar em `valorEsperado`/
  `valorEncontrado`.

### Rodar validação, histórico e exceção do gestor

`POST /api/gestao/ocorrencias/{id}/evidencias/{eid}/validar` (ver tabela de Ocorrências acima): extrai os
documentos anexados mais recentes da evidência (um por tipo de documento configurado, a última versão de cada),
monta o contexto (cadastro da empresa, mapeamentos do MIT, execuções anteriores do mesmo ano, documentos da
execução anterior nesta mesma evidência — para `versao_menor_bloqueia`) e roda todas as regras ativas do
modelo, gravando uma `ValidacaoExecucao` com um `ValidacaoItem` por regra.

- `resultadoGeral`: `reprovado` se qualquer item deu `erro`; senão `aprovado_ressalva` se algum item deu
  `alerta` **ou** `nao_verificado`; só `aprovado` se todos os itens deram `ok`. Na prática, uma atividade com
  regras `manual_necessario` (sempre `nao_verificado`) nunca chega a `aprovado` puro — fica, na melhor hipótese,
  `aprovado_ressalva`, por desenho.
- `GET .../validacoes` lista o histórico (mais recente primeiro, `versao` sequencial por evidência).
- `POST .../validacoes/{vid}/liberar` — **só o gestor**, com `motivo` obrigatório — grava `liberadoPor`/
  `liberadoMotivo`/`liberadoEm` numa execução reprovada e, se a ocorrência estiver `pendente_liberacao` (ou
  seja, alguém já tinha tentado concluir), conclui de fato ali mesmo.
- `POST .../validacoes/{vid}/recusar` — **só o gestor**, com `motivo` obrigatório — não libera; se a ocorrência
  estiver `pendente_liberacao`, devolve para `pendente` e grava o motivo em `observacao`.
- Rodar a validação sem nenhuma regra ativa cadastrada para o modelo → `422`.

### MIT — primeira configuração do motor

Semeado pela migration `0015_mit_seed.py` e evoluído depois (`mit_xml` passou a guardar o JSON real exportado
do MIT, não XML — nome do código mantido por compatibilidade): a atividade-modelo "MIT — Módulo de Inclusão de
Tributos", 2 tipos de documento (`mit_xml` — JSON do MIT; `mit_pdf` — PDF da aba "Encerramento") com os campos a
extrair, e um conjunto de regras (códigos internos A1..J2 — numeração própria deste motor, não necessariamente
a de qualquer especificação de origem) cobrindo identificação cruzada JSON×PDF, prazo, faturamento×enquadramento,
coerência de regime/movimento/resultado do período, código de receita e apuração de PIS/COFINS no Focco. Três
cadastros de apoio, editáveis em Utilitários › Gestão Operacional › Motor de validação (`/api/gestao/mit/...`,
rotas em tela própria):

| Rota | Corpo | Uso |
|---|---|---|
| `GET /mit/codigos`, `PUT /mit/codigos/{id}` (`id=0`=criar), `DELETE /mit/codigos/{id}` | `campo` (`formaTributacao`\|`crvm`\|`regimePisCofins`\|`qualificacaoPj`\|`codTrib`), `codigo`, `significado`, `regimeRelacionado?`, `ativo` | tradução de código → significado (e, para `formaTributacao`, o regime tributário correspondente, usado por `campo_igual_cadastro`) |
| `GET /mit/prazos`, `PUT /mit/prazos/{id}`, `DELETE /mit/prazos/{id}` | `competencia`, `diaLimiteInterno?`, `diaLimiteLegal?` | dia-limite do encerramento por competência, usado por `dentro_do_prazo` |

- Códigos já confirmados na instalação: `formaTributacao=1` → "Real Trimestral" (regime "Lucro Real"), `crvm=2`
  → "Regime de Competência", `regimePisCofins=1` → "Não cumulativo", `qualificacaoPj=8` → "PJ em geral", e os
  `codTrib` de PIS/COFINS não-cumulativo (`691201`/`585601`) confirmados a partir de dado real; os demais
  `codTrib` semeados vêm da especificação original sem `regimeRelacionado` preenchido (checagem de coerência
  código×regime, mais profunda que a simples presença na tabela, deliberadamente fora desta primeira versão).
- EFD-Contribuições (PIS/COFINS) ganhou checagem automatizada (`debito_bate_apuracao_pis_cofins`, regras I1/I2,
  comparando o débito do MIT com `focco_service.apuracao_pis_cofins_mensal`) e IRPJ/CSLL ganharam uma checagem
  semi-manual (`resultado_periodo_coerente`, regras J1/J2 — o resultado do período é informado ao rodar a
  validação, já que não há apuração mensal/trimestral de Lucro Real automatizável no Focco, só a ECF anual) —
  E1/E2 (antigas, genéricas, "confira manualmente") ficaram inativas. O saldo real do fechamento (E3) e a
  confirmação do código de `formaTributacao` (E4) continuam `manual_necessario`, sem fonte automatizada.

## Cadastros legados (certificados, obrigações fiscais, processos, intimações)

Sistema de controle de atividades recorrentes anterior ao Planejamento de Atividades, ainda em uso para quatro
domínios que não migraram: **certificados digitais**, **obrigações fiscais** (uma atividade fiscal simples,
vinculada a um tipo de obrigação, sem o catálogo/perfis/planejamento mensal do módulo novo), **processos do
Tramita** e **intimações fiscais**. Rotas sob `/api/gestao` (`backend/app/services/gestao_service.py`), fora do
prefixo `/atividades-modelo`/`/ocorrencias` do módulo novo.

| Rota | Parâmetros | `data` |
|---|---|---|
| `GET /contexto` | — | `usuario` (login), `gestor` (bool), `usuarios[]` (`username`, `nome`: ativos da Central), `empresas[]`, `aviso`, `setores[]` (`id`, `nome`, `membros[]` — usernames vigentes hoje, p/ filtro "Setor"), `subordinados[]` (usernames abaixo de mim hoje) |
| `GET /registros` | `escopo=todos\|meus` (padrão `todos`) | `escopo` efetivo, `obrigacoes[]`, `certificados[]`, `atividades[]` (fiscais), `processos[]`, `intimacoes[]` |
| `GET /atividades/{id}/conclusoes` | — | histórico de conclusões, da mais nova para a mais antiga |
| `POST /atividades/{id}/concluir` | `obs?` | atividade atualizada |
| `POST /atividades/{id}/desfazer` | — | atividade atualizada |
| `PUT /processos/{id}/acompanhamento` | `situacao`, `prazo?`, `obs?` | processo |
| `PUT /intimacoes/{id}/acompanhamento` | `situacao`, `obs?` | intimação |
| `POST`/`PUT /{id}`/`DELETE /{id}` em `/obrigacoes`, `/certificados`, `/atividades`, `/processos`, `/intimacoes` | ver cada cadastro | o registro |
| `GET /atividades/{id}/comentarios` | — | `Comentario[]` da atividade, em ordem cronológica (mesmo modelo do balancete — ver acima) |
| `POST /atividades/{id}/comentarios` (201) | `texto`, `respostaA?` | o comentário criado |
| `PUT /atividades/{id}/comentarios/{cid}` | `texto` | o comentário (só o autor edita) |
| `DELETE /atividades/{id}/comentarios/{cid}` | — | — (autor ou gestor) |

- **Concluir** grava a ocorrência (vencimento, quem, quando, observação) e passa o `proximoVencimento` para o
  período seguinte. **Desfazer** apaga a última conclusão e o vencimento dela volta a ser o próximo (`422` se
  não há conclusão).
- Recorrência: `Semanal` soma 7 dias; `Mensal`, `Bimestral`, `Trimestral`, `Semestral`, `Anual` somam 1, 2, 3, 6
  e 12 meses voltando ao **dia do primeiro vencimento** quando o mês o tem (31/01 → 28/02 → 31/03).
- Na intimação o responsável muda situação e observações; o prazo de resposta é do órgão (só o cadastro altera).
- Situações: processo `Em andamento`, `Aguardando retorno`, `Concluído`, `Arquivado`; intimação `Em análise`,
  `Em atendimento`, `Respondida`, `Arquivada`. As duas últimas de cada lista encerram o registro.
- Obrigação: nome único sem diferenciar maiúsculas (`422`); excluir uma obrigação usada por atividade → `422`.
- Alterar primeiro vencimento ou periodicidade de uma atividade **refaz a agenda**: o próximo vencimento é o
  primeiro avançado pelo número de conclusões já feitas. Excluir a atividade apaga o histórico de conclusões.
- Intimação: `prazo` anterior à `ciencia` → `422`. Todo cadastro grava `alteradoPor` (login) e `alteradoEm`.

## Setores (organograma) e responsável pela empresa

Rotas `backend/app/services/gestao_setor_service.py`. Organograma simples (hierarquia de pessoas por setor) que
**cascateia visibilidade** (ver **Quem vê o quê** acima) e um cadastro à parte de responsável pela empresa
(pessoa, com vigência).

| Rota | Corpo / parâmetros | `data` |
|---|---|---|
| `GET /api/gestao/setores` | — | lista de `Setor` (`id`, `nome`, `ativo`, `membros[]`) |
| `POST /api/gestao/setores`, `PUT /api/gestao/setores/{id}` | `nome`, `ativo` | o setor (sem `membros` — recarregar a lista pra ver) |
| `DELETE /api/gestao/setores/{id}` | — | — (remove os vínculos do setor junto, `ondelete=CASCADE`) |
| `PUT /api/gestao/setores/membros` | `setorId`, `usuario`, `cargo?`, `superior?` (vazio = topo da hierarquia), `vigenciaInicio?`, `vigenciaFim?` | o vínculo (`SetorMembro`) |
| `DELETE /api/gestao/setores/membros/{id}` | — | — |
| `GET /api/gestao/empresas/{empresa}/responsaveis` | — | lista de `EmpresaResponsavel` (`id`, `empresa`, `responsavel`, vigência) |
| `PUT /api/gestao/empresas/{empresa}/responsaveis` | `responsavel`, `vigenciaInicio?`, `vigenciaFim?` | lista atualizada (upsert por `empresa`+`vigenciaInicio`) |
| `DELETE /api/gestao/empresas/{empresa}/responsaveis/{id}` | — | lista atualizada |

- **Vínculo** (`GestaoSetorMembro`) é `usuario` → `superior`, com vigência — igual ao padrão de
  `gestao_bal_prazos`/`gestao_bal_responsaveis`: trocar de cargo ou de superior nunca edita a linha, cria uma
  nova. **Sem** restrição de um vínculo ativo por pessoa: ter dois vínculos vigentes ao mesmo tempo, cada um com
  um superior diferente, é como se cadastra uma **exceção de subordinação múltipla** — os dois superiores
  passam a enxergar os registros dessa pessoa. `usuario`/`superior` têm que ser usuários **ativos** da Central
  de Acesso (`422` senão); uma pessoa não pode ser superior dela mesma (`422`).
- **Cascata** (`subordinados_de`): busca em largura sobre os vínculos **vigentes hoje** (nunca pela competência
  do registro sendo olhado), a partir da pessoa, na direção "quem me tem como superior, direta ou
  indiretamente" — com proteção contra ciclo. `Contexto.subordinados` traz o resultado pra quem está logado; é
  isso que decide, no front, se a pessoa ganha o alternador `escopo=todos|meus` mesmo sem ser gestora.
- **Responsável pela empresa** (`GestaoEmpresaResponsavel`) é só cadastro/consulta nesta entrega — **não**
  preenche sozinho o campo `responsavel` de um registro novo, nem entra na cascata de visibilidade. Resolve pela
  linha de `vigenciaInicio` mais recente que já começou (`vigenciaFim` é só informativo, não entra na
  resolução) — `UniqueConstraint(empresa, vigenciaInicio)`.
- Fora do escopo desta entrega: catálogo de "Cargo" (hoje é texto livre por vínculo) e organograma visual
  (caixas e linhas) — a tela de cadastro é tabela simples.

## Permissões (Central de Acesso)

Telas (`backend/app/services/acesso_telas.py`, `TELAS`): `gestao` (Visão geral), `gestao/contabeis` (Fechamento
contábil), `gestao/certificados`, `gestao/fiscais` (Obrigações fiscais — cadastro legado), `gestao/tramita`,
`gestao/intimacoes`, `gestao/ocorrencias` (Atividades e ocorrências — Planejamento de Atividades) — grupo
«Gestão Operacional»; em Utilitários: `utilitarios/gestao/cadastros`, `utilitarios/gestao/calendario`,
`utilitarios/gestao/catalogo`, `utilitarios/gestao/perfis`, `utilitarios/gestao/vinculos` (vínculo com o
legado — removido do menu, sem nenhum modelo usando hoje; rota e tela continuam existindo), `gestao/planejamento`
(Planejamento mensal De Acordo — id de tela mantido por compatibilidade, embora a página tenha virado uma aba de
Utilitários) e `utilitarios/gestao/setores` (Setores — organograma); e `acesso` (Central de Acesso, grupo
«Administração»).

Regras (`ROTAS`, uma entrada por rota, nunca por tela — rota sem regra é negada e `test_acesso_api.py` falha):

- Leitura geral da Gestão Operacional (`contexto`, `registros`, `conclusoes`, `balancete/resumo`, `empresas`):
  **ver** qualquer uma das telas operacionais do módulo ou os Cadastros.
- Árvore do balancete: **ver** o Fechamento contábil ou os Cadastros; marcar a situação: **editar** o Fechamento
  contábil (e ser o responsável pela conta no mês ou o gestor).
- Concluir/desfazer atividade legada: **editar** Obrigações fiscais; acompanhamento de processo/intimação:
  **editar** a tela correspondente (e o registro precisa estar na visão da pessoa).
- Comentários (balancete, atividade legada, ocorrência): mesma regra de **ver**/**editar** do registro comentado
  (Fechamento contábil, Obrigações fiscais, Atividades e ocorrências); além da tela, o registro precisa estar na
  visão da pessoa (senão `404`), e editar/excluir um comentário específico é só de quem escreveu (excluir também
  pelo gestor, `403` senão).
- Regras do balancete e todos os cadastros legados (`obrigacoes`, `certificados`, `atividades`, `processos`,
  `intimacoes`): a tela de Cadastros (**ver** para ler, **editar** para gravar e excluir).
- Calendário: **ver** o Calendário ou os Cadastros para ler; **editar** o Calendário para gravar.
- Catálogo, perfis, empresas (perfis/exceções) e o motor de validação do catálogo (tipos de documento/regras por
  modelo): **ver**/**editar** o Catálogo **ou** Perfis — as duas telas compartilham a mesma permissão (se
  referenciam o tempo todo; separar deixaria o cadastro inconsistente). Cadastro de empresa em si (criar/
  editar/excluir) é da tela de Cadastros.
- Cadastros de apoio do MIT (`mit/codigos`, `mit/prazos`): mesma tela do Catálogo (cadastro movido para
  dentro de "Documentos e validação" do modelo MIT; não é mais uma tela própria de Utilitários).
- Valores de lista (`listas/{categoria}`): `orgao` pela tela de Cadastros; `departamento`/`referencia_normativa`
  pelo Catálogo/Perfis.
- Planejamento mensal (gerar, ler, ajustar item, submeter, aprovar, devolver, liberar, versão complementar):
  tudo **editar**/**ver** a mesma tela `gestao/planejamento`.
- Ocorrências: leitura para quem **vê** a tela; mudar status/checklist/evidência/anexo/validação/revisão exige
  **editar** a tela — a checagem fina (é o responsável? é o revisor? é gestor?) acontece no service, não aqui.
- Vínculo com o legado (mapeamento e reconciliar): tela própria "Vínculo com o legado", **ver** para ler,
  **editar** para gravar/reconciliar.
- Indicadores: reaproveita a tela "gestao" (Visão geral) — sem tela nova.
- Setores e responsável pela empresa: tela própria "Setores", **ver** para ler, **editar** para gravar/excluir
  (setor, vínculo e responsável da empresa — as três rotas de responsável ficam no mesmo router de Cadastros,
  mas a regra de acesso é a de Cadastros, não a de Setores).

## Telas

| Rota do front | O que faz |
|---|---|
| `/gestao` | Indicadores (inclui as contas do balancete do mês anterior em atraso), prazos vencidos e dos próximos 30 dias de todos os tipos (o balancete entra uma linha por empresa e responsável); para o gestor vendo todos, pendências por responsável |
| `/gestao/contabeis` | Fechamento contábil: árvore do plano por empresa e competência, até o nível 4; dois cliques num grupo abrem a janela com as contas do nível 5, onde se marca OK / Em andamento / N/A (e a observação) |
| `/gestao/certificados` | Validade: vencido, a vencer (até 30 dias), vigente (cadastro legado) |
| `/gestao/fiscais` | Rotinas fiscais recorrentes (cadastro legado): concluir, histórico (desfazer a última), situação (em atraso, vence hoje, a vencer em 7 dias, programada) |
| `/gestao/tramita`, `/gestao/intimacoes` | Situação, prazo e observações; «Atualizar» para o responsável (cadastro legado) |
| `/gestao/ocorrencias` | Planejamento de Atividades — execução: lista de ocorrências (minhas/todas), detalhe com checklist, evidências/anexos, motor de validação (quando a atividade tem regras configuradas) e histórico, mudança de status, revisão |
| `/utilitarios/gestao/cadastros` | Empresas (só leitura, do Focco); Fechamento do balancete (prazo geral e, na árvore, prazo e responsável por conta ou grupo, a partir de uma competência); obrigações, certificados, atividades fiscais, processos e intimações (cadastro legado) |
| `/utilitarios/gestao/calendario` | Calendários de dias não úteis: feriados por ano, incluir e tirar dia, novo calendário (opcionalmente copiando outro) |
| `/utilitarios/gestao/catalogo` | Catálogo de atividades: cadastro da atividade-modelo (periodicidade, regra de prazo, checklist, dependências, vínculo com o legado), pré-visualização de prazo por empresa/competência, e — por atividade — "Documentos e validação" (tipos de documento com seus campos a extrair, e as regras de validação do motor; no modelo MIT, mais duas abas: "Códigos MIT" e "Prazos do MIT", cadastro de apoio que muda com o uso) |
| `/utilitarios/gestao/perfis` | Perfis de empresa (ex. Simples Nacional): atividades aplicáveis e suas sobrescritas por perfil |
| `/utilitarios/gestao/planejamento` | Planejamento mensal (De Acordo): gerar/ver a prévia do mês, ajustar item pontualmente, submeter, aprovar/devolver em lote, liberar (cria as ocorrências) |
