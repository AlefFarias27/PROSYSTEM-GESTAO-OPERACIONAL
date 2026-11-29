# Política Corporativa de Uso de IA no Desenvolvimento

# Objetivo
Esta política define as regras obrigatórias para uso de ferramentas de Inteligência Artificial no desenvolvimento de software da organização.
A IA é considerada um acelerador de produtividade, NÃO um substituto de engenharia, revisão técnica, segurança ou arquitetura.
Todo código gerado por IA deve seguir os padrões corporativos definidos neste repositório.

---

# Escopo

Esta política se aplica a:

- ChatGPT
- Claude
- Gemini
- Copilot
- Cursor
- Windsurf
- Continue.dev
- Qualquer ferramenta de geração automática de código

Aplica-se a:

- Backend
- Frontend
- Banco de dados
- Scripts
- Testes
- Documentação técnica

---

# Regras Gerais

## 1. Código gerado por IA NÃO é confiável por padrão

Todo código produzido por IA deve:

- obedecer regras arquiteturais
- obedecer requisitos de segurança

---

## 2. A IA NÃO pode decidir arquitetura

A IA pode:

- implementar features
- gerar boilerplate
- acelerar refactors
- criar testes
- sugerir melhorias
- passar por revisão humana

A IA NÃO pode:

- alterar arquitetura principal
- trocar stack tecnológica
- criar novos padrões internos
- redefinir convenções

Sem aprovação explícita da equipe técnica.

---

## 3. Toda geração deve seguir o AGENT.md

O arquivo `AGENT.md` é a fonte oficial de comportamento esperado para ferramentas de IA.

Qualquer código fora das regras do playbook deve ser rejeitado.

---

# Segurança

## 4. Proibições absolutas

A IA NÃO pode gerar:

Execução dinâmica de código:
- Python: `eval()`, `exec()`, `compile()` com input externo, `__import__()` dinâmico
- JavaScript: `eval()`, `Function()`, `setTimeout`/`setInterval` com string
- `subprocess` com `shell=True`, `os.system()`, `os.popen()` ou comando montado com input externo
- desserialização insegura: `pickle.load(s)`, `marshal.load(s)`, `yaml.load()` sem `SafeLoader` (usar `yaml.safe_load()`)

Banco de dados:
- SQL concatenado manualmente (inclui f-string, `%`, `.format()` e `+`)
- `text()` do SQLAlchemy com valores interpolados (usar parâmetros nomeados: `text("... :id")`)

Segredos e criptografia:
- secrets hardcoded
- tokens no código
- senhas no código
- `random` para token, senha ou identificador de sessão (usar `secrets`)
- `md5`/`sha1` para senha (usar `argon2` ou `bcrypt`)
- comparação de token/assinatura com `==` (usar `hmac.compare_digest`)

Autenticação, rede e configuração:
- bypass de autenticação
- bypass de autorização
- `jwt.decode()` sem verificar assinatura, expiração e algoritmo (`verify_signature=False`, `algorithms` omitido)
- `verify=False` em `httpx`/`requests` (desativa a validação de TLS)
- `allow_origins=["*"]` combinado com `allow_credentials=True`
- `debug=True`, `reload=True` ou `/docs` exposto em produção sem justificativa
- desativação de validações
- desativação de rate limit
- desativação de logs
- desativação de middlewares de segurança (inclui o `SessionGuardMiddleware`)

Outros:
- `assert` como validação de input ou checagem de permissão (é removido com `python -O`)
- `except:` / `except Exception: pass` que engole erro em silêncio
- `innerHTML` e `dangerouslySetInnerHTML` sem justificativa e revisão
- caminho de arquivo montado com input externo sem normalização (path traversal)
- log de senha, token, cookie, CPF ou qualquer dado sensível

---

## 5. Validação obrigatória

Todo input externo deve ser validado:

Backend (Python):
- Pydantic v2 (modelos em `schemas.py`, tipados e com restrições: `Field`, `Literal`, `Enum`, limites de tamanho)
- body, params e query declarados como parâmetros tipados do FastAPI, nunca lidos de `request` cru
- dados nunca chegam validados "pela metade" a `services/`: a validação acontece no router

Frontend:
- Zod

Inclui:
- body
- params
- query
- headers
- uploads (validar tipo real, tamanho máximo e sanitizar o nome do arquivo; nunca gravar com o nome enviado pelo cliente)

---

## 6. Dependências externas

A IA NÃO pode adicionar dependências sem:

- aprovação humana
- verificação de licença
- análise de vulnerabilidade
- validação de manutenção ativa

Toda nova dependência deve:

- possuir licença permissiva
- ter manutenção ativa
- não possuir CVEs críticos
- estar documentada em `approved-packages.md`

Regras específicas:

- Python: versão pinada com `==` em `backend/requirements.txt`; nunca `pip install` solto sem registrar o pacote
- Python: verificar com `pip-audit` antes de aprovar
- Python: cuidado com *typosquatting* (nome parecido com pacote conhecido); conferir o nome exato no PyPI
- Python: nunca instalar a partir de URL, repositório git ou índice alternativo (`--extra-index-url`)
- Frontend: versão pinada em `package.json` e verificada com `npm audit`

---

## 7. Segredos

É proibido:

- gerar `.env` com valores reais
- expor credenciais
- expor tokens
- expor API keys
- expor connection strings

A IA deve usar apenas:

```env
EXAMPLE_VARIABLE=
```

No backend, as variáveis são lidas por `pydantic-settings` (`app/config.py`), nunca por `os.environ` espalhado pelo código. Toda variável nova entra no `.env.example` com descrição e sem valor real. O `.env` real fica no `.gitignore`.
