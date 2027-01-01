# ProSystem · Gestão Operacional

Sistema do parque ProSystem (Projeart) para o acompanhamento do dia a dia da contabilidade e do fiscal: **fechamento
do balancete** (árvore do plano de contas do Focco com a situação de cada conta no mês), **certificados digitais**,
**planejamento de atividades fiscais** (catálogo de atividades reutilizável → perfil de empresa → planejamento
mensal aprovado em lote (De Acordo) → ocorrências executadas, com motor de comprovação fiscal opcional por
documento — substituiu as antigas "obrigações fiscais" recorrentes), **processos do Tramita** e **intimações
fiscais**, cada registro com um responsável. Monorepo `backend/` (FastAPI) + `frontend/` (React + Vite), casca
visual do kit ProSystem.

Nasceu dentro do ProSystem · Contabilidade (pasta vizinha `prosystem-contabilidade`) e foi separado em 24/11/2026:
login SSO, gate de sessão, Central de Acesso, casca e leitura do Focco são cópias de lá; daqui em diante cada sistema
evolui sozinho.

Leia antes de mexer:
- `docs/AGENT.md` — playbook corporativo (camadas router → service → repository, segurança,
  proibições: eval/Function/innerHTML, segredos no código).
- `docs/FRONTEND.md` — convenções do frontend, vocabulário de classes, o que não editar.
- `docs/gestao-api.md` — contrato da API (registros, fechamento do balancete, calendário).
- `docs/acesso-api.md` — Central de Acesso. **Toda rota nova da API precisa de regra em
  `backend/app/services/acesso_telas.py` (`ROTAS`)** — sem regra ela é negada e o teste falha;
  tela nova no menu entra em `TELAS`. No front, botões de gravação usam `usePodeEditar()`.
- Utilitários: no menu, um item por módulo e cada utilitário é uma aba (`frontend/src/components/layout/utilitarios.ts`,
  `/utilitarios/<módulo>/<aba>`): hoje Gestão Operacional › Cadastros, Calendário, Catálogo de atividades, Perfis
  de empresa e Planejamento mensal.
- `frontend/src/components/casca` e `frontend/src/styles/{casca,tokens}.css` são cópias
  verbatim do kit da casca ProSystem: **não editar**. Única exceção (herdada do Contabilidade, out/2026): seções do
  menu recolhíveis (`Sidebar.tsx` + bloco no fim de `casca.css`, marcados «ALTERAÇÃO LOCAL»). Ao atualizar o kit,
  reaplique esse trecho.

Dados: tabelas `gestao_*` no Postgres (migration `0003_gestao_operacional`, sem registros semeados — exemplos só nos
testes). Empresas e plano de contas lidos do Focco (Oracle, conta de consulta, só SELECT, cache de 10 min:
`services/focco_service.py`); nada é gravado no Focco. Responsáveis = usuários ativos da Central de Acesso; gestor (vê
todos e cadastra) = quem edita a tela `utilitarios/gestao/cadastros`. O contábil é o fechamento do balancete: situação
por conta analítica e mês (`gestao_bal_situacoes`), prazo em Nº dia útil do mês seguinte e responsável, os dois com
vigência (`gestao_bal_prazos`, `gestao_bal_responsaveis`). O calendário de dias não úteis é deste sistema
(`gestao_calendarios`, `gestao_calendario_dias`; a instalação traz os feriados 2026–2040 do Calendário Padrão Projeart).

Portas locais (`.env`): banco 5440, backend 3007, frontend 5178 — o Contabilidade usa outras, e os dois sobem lado a
lado. Sub-rede docker 172.16.31.0/24 (o Contabilidade usa 172.16.30.0/24).

Comandos: `cd frontend && npm run build && npm run lint`; backend
`docker run --rm -v "$PWD":/app -w /app/backend -e DATABASE_URL=sqlite:// python:3.12-slim sh -c "pip install -q -r requirements.txt && pytest -q"`
(monta o monorepo inteiro, não só `backend/`: `test_acesso_api.py` cruza `acesso_telas.py` com
`frontend/src/components/layout/utilitarios.ts` para achar tela de Utilitários sem aba correspondente — o bug
que bloqueava `utilitarios/gestao/vinculos` para todo mundo, inclusive admin); subir local: `docker compose up -d --build`.
