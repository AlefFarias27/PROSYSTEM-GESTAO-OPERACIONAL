## Contexto do Projeto
Este repositório segue um **playbook corporativo**: backend em **Python + FastAPI** e frontend em **React + TypeScript**. Você, como assistente de IA, **deve gerar código que respeite estritamente essas regras** para manter segurança, padronização e arquitetura limpa.

---

## Stack e Estrutura de Pastas (não desvie)
- **Monorepo**: `backend/` e `frontend/` na raiz.
- Backend: Python 3.12, FastAPI, SQLAlchemy 2.0 + Alembic (PostgreSQL 15).
- Frontend: React 19, Vite, TypeScript, design system corporativo (componentes em `src/components/ui/`).
- Estrutura de pastas conforme template do projeto. **Nunca crie arquivos fora dos diretórios padrão**.

### Backend (dentro de `backend/app/`)
- `routers/` → endpoints (recebem a request, delegam para services). Sem lógica de negócio.
- `services/` → **toda a lógica de negócio** aqui.
- `repositories/` → acesso a dados via SQLAlchemy.
- `security/` → sessão e **gate de SSO** (não altere sem necessidade).
- `sso/` → integração com a Central (exchange do código). **Não altere o contrato.**
- `models/` → modelos ORM (SQLAlchemy); migrations em `alembic/`.
- `schemas.py` → contratos Pydantic (entrada/saída).
- `config.py` / `database.py` → settings (env) e conexão com o banco.

### Frontend (dentro de `frontend/src/`)
- `components/ui/` → **apenas wrappers do design system**, sem estilo customizado.
- `components/feature/` → componentes de negócio.
- `pages/` → telas associadas a rotas.
- `hooks/` → hooks customizados (chamadas à API, estado global).
- `services/` → funções de requisição ao backend (usar axios).
- `context/` → estado global (ex.: AuthContext).
- `utils/` → formatadores, validadores.

---

## Regras de Arquitetura (obrigatórias)
- **Separação por camadas**: router → service → repository. NUNCA coloque lógica de negócio em routers ou rotas.
- **Injeção de dependência**: use o `Depends` do FastAPI (ex.: `get_db`, `usuario_logado`), sem instanciar conexões/serviços hardcoded dentro dos handlers.
- **Autenticação/Autorização**: o **gate de SSO já está pronto** (`security/` + `sso/`). NÃO reimplemente login nem crie tela de login; para proteger uma rota, ela já cai sob o `SessionGuardMiddleware` — leia o usuário via `Depends(usuario_logado)`. Rotas públicas vão no carve-out de `security/gate.py`.
- **APIs RESTful**: use status HTTP corretos, padronize respostas JSON (`{ success, data, error }` — ver `schemas.ApiResponse`).

---

## Segurança (checklist obrigatório em cada resposta)
- **NUNCA** concatene strings para queries SQL. Use SQLAlchemy (ORM seguro) / consultas parametrizadas.
- **NUNCA** armazene secrets, tokens ou senhas no código. Use `app/config.py` (pydantic-settings) + `.env.example` sem valores reais.
- **Sempre** valide entradas com **Pydantic** (backend) ou Zod (frontend). Todo body, query, params devem ser tipados/validados.
- **Sempre** trate erros com exception handlers do FastAPI e respostas JSON padronizadas (`{ success, data, error }`).
- **Sempre** sanitize saídas no React (evite `dangerouslySetInnerHTML`; use JSX padrão).
- **Segurança HTTP**: headers básicos no Nginx (já configurados); CORS só se o front chamar outra origem (no padrão proxy é mesma origem); rate limit com `slowapi` se necessário.
- **Dependências**: use apenas pacotes das listas aprovadas (se não estiver na lista, pergunte). Pacotes adicionais devem ter licença permissiva e estar atualizados.

---

## Design System e Estilo
- Frontend: todos os componentes visuais devem vir de `components/ui/` e seguir o design system. **Nunca crie CSS customizado fora dali**.
- Não use CSS-in-JS fora dos componentes `ui/`.
- Cores, espaçamentos e tipografia devem usar tokens do design system (se existir); caso contrário, mantenha variáveis CSS.
- Sempre mantenha o desing responsivo com prioridade para o computador.

---

## Testes e Qualidade
- Todo serviço de backend deve ter testes unitários (**pytest**) com cobertura > 70%.
- Componentes de frontend devem ter testes básicos de renderização e comportamento.
- Sempre inclua exemplos de teste ao criar funcionalidades.

---

## Variáveis de Ambiente
- Backend: use `pydantic-settings` (`app/config.py`). O `.env.example` deve listar todas as variáveis, com descrição.
- Frontend: use `import.meta.env.VITE_*`. Nunca exponha secrets no frontend (apenas chaves públicas).

---

## Proibições Severas
- `eval`, `exec`, `compile` dinâmico (Python) / `eval()`, `Function()` (JS) — **ZERO TOLERÂNCIA**.
- `innerHTML` ou `dangerouslySetInnerHTML` (a menos que estritamente justificado e revisado).
- Hardcoding de URLs de API (use variáveis de ambiente; no padrão proxy a URL é relativa).
- Senhas, tokens, segredos em qualquer arquivo commitável.
- Ler o corpo/params da request sem validar com Pydantic.
- Chamadas bloqueantes longas dentro de handler `async`: use `def` (roda em threadpool) ou `await`.

---

## Como Responder
- Forneça código completo, pronto para uso, dentro da estrutura de pastas correta.
- Sempre indique em qual arquivo o código deve ser colocado (use comentários ou cabeçalhos).
- Se a tarefa envolver múltiplos arquivos, liste-os na ordem de dependência.
- Quando existir escolha entre várias abordagens, **sempre escolha a que segue o playbook** (segurança e simplicidade).
- Se algo não estiver claro, pergunte e não assuma liberdades que violem as regras.
- Gere as respostas com poucos comentários, apenas o necessário para um leigo no assunto.

---

## Exemplo de Fluxo
Usuário: "Eu gostaria de criar um dashboard com opções de mudar o formato dos gráficos"

Resposta esperada:
1. `backend/app/routers/dashboard.py` (endpoint GET /api/dashboard com query param `format`, protegido pelo gate)
2. `backend/app/schemas.py` (schema Pydantic validando `format` — valores permitidos: bar, line, pie)
3. `backend/app/services/dashboard_service.py` (agrega dados e aplica formato do gráfico)
4. `backend/app/repositories/dashboard_repository.py` (acesso a dados via SQLAlchemy)
5. `backend/tests/test_dashboard_service.py` (testes unitários da lógica de agregação e formatos — pytest)
6. `frontend/src/pages/Dashboard.tsx` (tela principal com seletor de formato e gráfico renderizado)
7. `frontend/src/components/feature/ChartView.tsx` (componente que recebe dados + formato e renderiza o gráfico)
8. `frontend/src/components/ui/ChartWrapper.tsx` (wrapper fino da biblioteca de gráficos, sem estilo customizado)
9. `frontend/src/hooks/useDashboard.ts` (hook que consome a API e gerencia estado de formato)
10. `frontend/src/services/dashboardService.ts` (função `fetchDashboard(format)`)
11. `frontend/tests/pages/Dashboard.test.tsx` (testes de integração com mock da API e troca de formato)

---

Lembre-se: **você é um acelerador, não um piloto automático**. Ajude o desenvolvedor a manter o código limpo, seguro e dentro dos trilhos.