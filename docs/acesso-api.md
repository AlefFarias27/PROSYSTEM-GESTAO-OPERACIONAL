# Central de Acesso — permissões por tela

O login continua sendo o SSO da Central de Acessos (gate de sessão). A Central de Acesso do
ProSystem · Gestão Operacional decide **o que** cada login vê ou edita: tabelas `acesso_perfis` e
`acesso_usuarios` (migration `0002_acesso`).

## Regras

- **Níveis por tela:** sem acesso · `ver` (consulta e exporta) · `editar` (inclui ver; cadastra,
  altera, exclui, valida, importa).
- **Telas:** os ids do menu (`frontend/src/components/layout/menu.ts`), catalogados em
  `backend/app/services/acesso_telas.py` (`TELAS`).
- **Administrador:** papel do SSO em `ACESSO_PAPEIS_ADMIN` (padrão `admin,administrador`) ou login
  em `ACESSO_ADMINS` — acesso total, mesmo sem cadastro. É quem libera os demais.
- **Sem cadastro = sem acesso.** A primeira visita grava o login como **pedido pendente**, que o
  administrador vê no topo da lista de usuários.
- **Usuário ativo:** modo `perfil` (permissões do perfil) ou modo `tela` (permissões próprias).
  `inativo` = sem acesso.
- **Perfis de fábrica:** Administrador (não se exclui e mantém sempre a Central), Consulta, Gestor (edita
  tudo menos a Central: vê todos os registros e cadastra) e Operacional (edita as telas operacionais: vê e
  atualiza só o que é seu). Perfil em uso não se exclui.

## Trava no backend

`app/routers/permissao.py` (dependência aplicada aos routers dos módulos em `main.py`) procura
a rota em `acesso_telas.ROTAS` — `"MÉTODO /caminho/{param}": (telas, nível)` — e exige UMA das
telas no nível pedido; senão `403` com a mensagem para o usuário. **Rota sem regra é negada**, e
`tests/test_acesso_api.py` falha apontando qualquer rota da API sem regra (ou regra sem rota).

Rota nova: inclua a regra em `ROTAS`. Tela nova no menu: inclua em `TELAS` (e, se for o caso,
nos perfis padrão) — o front lê o catálogo de `GET /api/acesso/telas`.

Exceção liberada a qualquer usuário logado: `GET /api/acesso/me`.

## Rotas (`/api/acesso`)

| Rota | Corpo | `data` |
|---|---|---|
| `GET /me` | — | `{ username, nome, admin, situacao, perfil, permissoes }` da sessão (registra o último acesso e o pedido) |
| `GET /telas` | — | `[{ id, nome, grupo }]` |
| `GET /usuarios` | — | usuários (pendentes primeiro): `username, nome, email, situacao, modo, perfilId, perfil, permissoes, ultimoAcesso, alteradoEm, alteradoPor` |
| `PUT /usuarios/{login}` | `nome, email, situacao (ativo\|inativo), modo (perfil\|tela), perfilId, permissoes` | lista atualizada (cria se não existe) |
| `DELETE /usuarios/{login}` | — | lista atualizada |
| `GET /perfis` | — | `id, nome, descricao, permissoes, sistema, usuarios, alteradoEm, alteradoPor` |
| `POST /perfis` (201) · `PUT /perfis/{id}` | `nome, descricao, permissoes` | lista atualizada |
| `DELETE /perfis/{id}` | — | lista atualizada |

`permissoes` = `{ "<tela>": "ver" | "editar" }`; tela fora do catálogo → `422`. Todas exigem a
tela `acesso` (ver para ler, editar para gravar), exceto `/me`.

## No front

`src/context/AcessoContext.tsx`: `useAcesso().pode(tela, nivel)` e `usePodeEditar()` (tela da rota
atual). O Layout filtra o menu, troca o conteúdo por «sem acesso» e mostra o aviso de «somente
visualização»; as telas escondem os botões de gravação. O backend barra de qualquer forma.
