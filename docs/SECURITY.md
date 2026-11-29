# Diretrizes de Segurança do Backend

Este documento descreve as diretrizes de segurança fundamentais que devem ser rigorosamente seguidas no desenvolvimento do backend deste projeto (**Python 3.12 + FastAPI + SQLAlchemy 2.0**). O objetivo é garantir a integridade, confidencialidade e disponibilidade da aplicação, seguindo as melhores práticas do mercado, como as recomendadas pelo OWASP.

## 1. Prevenção de Injeção de SQL

- **NUNCA** concatene strings para construir queries SQL (f-string, `%`, `.format()` e `+` também contam).
- **SEMPRE** utilize SQLAlchemy (ORM ou Core) para todas as interações com o banco de dados, dentro de `repositories/`. O SQLAlchemy envia os valores como parâmetros, o que previne injeção de SQL.
- Se for inevitável usar SQL literal, use `text()` com parâmetros nomeados (`text("SELECT ... WHERE id = :id")`) e passe os valores à parte. **NUNCA** interpole valores dentro do `text()`.
- Nomes de tabela, coluna ou ordenação vindos do cliente só entram na query depois de comparados com uma lista fixa de valores permitidos.

## 2. Gerenciamento de Segredos

- **NUNCA** armazene segredos, tokens, senhas ou qualquer outra informação sensível diretamente no código-fonte (`hardcoding`).
- **SEMPRE** carregue informações sensíveis por variáveis de ambiente, lidas apenas em `app/config.py` com `pydantic-settings`. O resto do código importa `settings`, sem chamar `os.environ` diretamente.
- **SEMPRE** mantenha um arquivo `.env.example` na raiz do projeto, listando todas as variáveis de ambiente necessárias com descrição, mas sem valores reais. O arquivo `.env` deve estar no `.gitignore`.
- **NUNCA** escreva segredo, token, cookie ou CPF em log, nem em mensagem de erro devolvida ao cliente.
- Compare tokens e assinaturas com `hmac.compare_digest`, nunca com `==`. Gere tokens com o módulo `secrets`, nunca com `random`.

## 3. Validação de Entradas (Input Validation)

- **SEMPRE** valide todas as entradas de dados provenientes do cliente (`body`, `query`, `params`, `headers`, uploads). Não confie em nenhum dado recebido.
- **SEMPRE** utilize **Pydantic v2** para criar os esquemas de validação (em `schemas.py`), com restrições explícitas: tipos, `Field(min_length, max_length, ge, le)`, `Literal`/`Enum` para valores fixos.
- Declare body, query e params como parâmetros tipados do handler FastAPI, para que a validação aconteça antes de a regra de negócio rodar. **NUNCA** leia o corpo cru de `Request` (`await request.json()`) sem validar em seguida com um modelo Pydantic.
- **NUNCA** use `assert` para validar entrada ou checar permissão: ele é removido quando o Python roda com `-O`.
- Uploads: valide o tipo real do conteúdo (não só a extensão), limite o tamanho e ignore o nome enviado pelo cliente, gerando um nome próprio. Resolva o caminho final e confirme que ele continua dentro da pasta de destino (prevenção de *path traversal*).
- **NUNCA** passe dado do cliente que não foi validado para a camada `services/`.

## 4. Autenticação e Autorização

- O **gate de SSO já está pronto** (`security/` + `sso/`). **NÃO** reimplemente login, não crie tela de login e não altere o contrato do `sso/`.
- Toda rota sob `/api/*` já cai no `SessionGuardMiddleware`. Para ler o usuário, use `Depends(usuario_logado)`.
- Rota pública só entra no carve-out de `security/gate.py`, com justificativa. **NUNCA** desative ou contorne o `SessionGuardMiddleware`.
- Autorização (quem pode o quê) é checada no servidor, em cada rota. Esconder o botão no frontend não é controle de acesso.
- A sessão vive em cookie `httpOnly`. **NUNCA** guarde token de sessão em `localStorage` ou exponha-o ao JavaScript.
- Ao decodificar JWT (`pyjwt`), informe sempre `algorithms=[...]` e valide assinatura e expiração. **NUNCA** use `verify_signature=False`.

## 5. Tratamento de Erros

- **SEMPRE** use exception handlers do FastAPI (`@app.exception_handler`) para centralizar o tratamento de erros e responder no formato padrão `{ success, data, error }` (`schemas.ApiResponse`).
- Em produção, o cliente recebe apenas uma mensagem genérica. Stack trace e detalhe interno vão para o log, nunca para a resposta.
- **NUNCA** engula erro com `except:` ou `except Exception: pass`. Capture a exceção específica, registre e responda com o status HTTP correto.
- `debug=True` e `reload=True` são só para desenvolvimento local, nunca em produção.
- Em handler `async`, **NUNCA** faça chamada bloqueante longa (banco síncrono, `requests`, `time.sleep`). Use `def` (roda em threadpool) ou `await`.

## 6. Segurança de Dependências

- **SEMPRE** utilize apenas pacotes de fontes confiáveis, em versões atualizadas e sem vulnerabilidades conhecidas, e que estejam na lista aprovada (`approved-packages.md`). Se não estiver na lista, pergunte antes.
- Todas as versões ficam pinadas com `==` em `backend/requirements.txt`, para build reproduzível.
- Verifique regularmente as dependências com `pip-audit` (backend) e `npm audit` (frontend), e aplique as correções sugeridas.
- Confira o nome exato do pacote no PyPI antes de instalar (*typosquatting*). **NUNCA** instale a partir de URL, repositório git ou índice alternativo (`--extra-index-url`).
- Considere ferramentas automatizadas como Dependabot do GitHub ou Snyk para monitoramento contínuo.

## 7. Configurações de Segurança da Aplicação

- **Cabeçalhos HTTP:** os headers de segurança (`X-Frame-Options`, `X-Content-Type-Options` etc.) já são aplicados pelo Nginx do frontend. Não remova.
- **CORS:** no padrão proxy (Nginx) o browser enxerga uma origem só, então o CORS fica desligado. Só habilite (`CORS_ORIGIN` no `.env`) se o frontend chamar outra origem, e informe sempre uma origem explícita. **NUNCA** use `allow_origins=["*"]` junto com `allow_credentials=True`.
- **Rate limit:** use `slowapi` em rotas sensíveis (login, exportação, envio de e-mail) quando necessário. Por ser dependência nova, passa pela aprovação da seção 6. **NUNCA** desative um rate limit existente.
- **TLS:** **NUNCA** use `verify=False` em chamadas `httpx`/`requests`. Defina sempre `timeout` em chamadas a serviços externos.
- **Documentação da API:** `/docs` e `/openapi.json` não devem ficar expostos em produção sem justificativa.
- **Senhas:** quando houver senha própria (o padrão é usar a Central), use `argon2` ou `bcrypt`. **NUNCA** `md5`/`sha1`.

## 8. Proibições e Práticas a Evitar

- **ZERO TOLERÂNCIA** para funções perigosas:
  - Python: `eval()`, `exec()`, `compile()` com input externo, `__import__()` dinâmico.
  - Python: `subprocess` com `shell=True`, `os.system()`, `os.popen()` ou comando montado com input externo. Se precisar de subprocesso, passe uma lista de argumentos.
  - Python: `pickle.load(s)`, `marshal.load(s)` e `yaml.load()` sem `SafeLoader` (use `yaml.safe_load()`).
  - JavaScript (frontend): `eval()`, `Function()`, `innerHTML` e `dangerouslySetInnerHTML` sem justificativa e revisão.
- **NUNCA** monte caminho de arquivo com input do cliente sem normalizar e conferir o diretório final.
- **NUNCA** faça requisição a URL informada pelo cliente sem validar o destino (SSRF): permita só domínios conhecidos.

---

Ao seguir estas diretrizes, você contribui para a construção de um software mais robusto e seguro.
