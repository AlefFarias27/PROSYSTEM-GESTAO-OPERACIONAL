# ProSystem · Gestão Operacional

Acompanhamento do dia a dia da contabilidade e do fiscal do Grupo Projeart:

- **Fechamento contábil** — a árvore do plano de contas do Focco por empresa e mês, até o nível 4; dois cliques num
  grupo abrem as contas do nível 5, marcadas OK / Em andamento / Não se aplica. Prazo em Nº dia útil do mês seguinte
  e responsável por conta, com vigência.
- **Certificados digitais**, **obrigações fiscais** recorrentes, **processos do Tramita** e **intimações fiscais**,
  cada um com um responsável; o gestor vê tudo, os demais só o que é seu.
- **Utilitários** — cadastros e calendário de dias não úteis. **Central de Acesso** — quem vê e edita o quê.

## Rodar local

```bash
cp .env.example .env          # preencha SSO, Focco (conta de consulta) e um SESSION_SECRET próprio
docker network create sso-bridge   # uma vez por máquina (rede compartilhada com a Central de Acessos)
docker compose up -d --build
```

Front em `http://localhost:5178` (porta `FRONTEND_PORT`). As migrations rodam no boot do backend.

## Estrutura

- `backend/` — FastAPI + SQLAlchemy + Alembic (Postgres). `app/services/gestao_*` (regras), `app/routers/gestao*`
  (API), `app/services/focco_service.py` (empresas e plano do Focco, só leitura), Central de Acesso e SSO.
- `frontend/` — React + Vite com a casca do kit ProSystem; `src/modules/gestao` e `src/modules/acesso`.
- `docs/` — contrato da API (`gestao-api.md`, `acesso-api.md`), convenções e políticas corporativas.

Veja `CLAUDE.md` para as regras do projeto.
