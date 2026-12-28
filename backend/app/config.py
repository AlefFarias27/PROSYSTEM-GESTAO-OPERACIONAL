"""Configuração central (lida de variáveis de ambiente / .env).

Equivalente ao `config/env.ts` do padrão Node. Nunca coloque segredos no código:
todos os valores sensíveis vêm do ambiente. O `.env.example` lista o contrato.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- App ---
    port: int = 3000
    env: str = "development"

    # --- Banco (SQLAlchemy + psycopg3). Aponta para o host da rede docker (db:5432). ---
    database_url: str = "postgresql+psycopg://appuser:apppassword@db:5432/appdb"

    # --- SSO (handoff por código de uso único com a Central de Acessos) ---
    # Segredo COMPARTILHADO com a Central, usado só server-a-server (nunca no browser).
    sso_client_secret: str = ""
    # Base p/ o exchange, via rede interna docker (ex.: http://central_vibe_backend:3000).
    portal_url: str = ""
    # Front do portal, p/ redirecionar quem não tem sessão (URL do browser).
    portal_login_url: str = ""

    # --- Sessão local ---
    # Segredo PRÓPRIO da app que assina o cookie de sessão (JWT httpOnly). Nunca vai ao browser.
    session_secret: str = "dev_secret_inseguro_trocar_em_producao"

    # --- Desenvolvimento local SEM a Central ---
    # True cria uma sessão local de desenvolvedor em GET /sso quando o SSO NÃO está
    # configurado. Nunca ligue em produção: com SSO_* presentes a opção é ignorada.
    dev_login_sem_sso: bool = False

    # CORS: só usado se o front chamar o backend em outra origem. No padrão BFF/Nginx-proxy
    # (mesma origem) fica vazio e o CORS nem entra em ação.
    cors_origin: str = ""

    # --- Central de Acesso ---
    # Papéis do SSO (campo `role` do portal) que entram como administrador: acesso total e
    # gestão da Central, mesmo sem cadastro. Lista separada por vírgula, sem diferença de caixa.
    acesso_papeis_admin: str = "admin,administrador"
    # Logins (username do SSO) administradores, além dos papéis acima — rede de segurança para
    # não ficar sem ninguém que libere acessos. Lista separada por vírgula.
    acesso_admins: str = ""

    # --- Fonte Oracle (Focco): empresas e plano de contas, SÓ LEITURA ---
    # Conta de CONSULTA (read-only no servidor). O servidor usa verificador de senha antigo
    # (0x939), incompatível com o modo thin do oracledb: a conexão exige o Instant Client
    # (modo thick), que a imagem instala (ver Dockerfile). Sem estas variáveis as rotas que
    # leem o Focco respondem 503 (os registros da Gestão continuam acessíveis).
    focco_host: str = ""
    focco_port: int = 1521
    focco_service_name: str = ""
    focco_username: str = ""
    focco_password: str = ""
    # Diretório do Instant Client (a imagem define via ENV; vazio = modo thin).
    oracle_client_lib_dir: str = ""

    # --- Fonte SQL Server (TopManager): empresas do grupo que não fecham balancete no Focco
    # (Triple 3, AJDS, Aroeira 333, Isatrê, 333 Empreendimentos/Engenharia/Participações, DVH, AJ Gestão
    # Imobiliária), SÓ LEITURA. Sem estas variáveis a fonte é só ignorada (nenhuma rota depende dela).
    topmanager_host: str = ""
    topmanager_port: int = 1433
    topmanager_database: str = ""
    topmanager_username: str = ""
    topmanager_password: str = ""
    # Dev/teste: devolve uma lista de empresas fictícias (sem conectar em nada) — nunca ligar em produção.
    topmanager_mock: bool = False

    # --- Anexos (comprovação fiscal, Fase 6) ---
    # Raiz em disco dos arquivos anexados às evidências — volume Docker próprio (nunca o código da aplicação).
    anexos_dir: str = "/data/anexos"

    @property
    def sso_configurado(self) -> bool:
        """True quando as credenciais de SSO estão presentes (ativa o gate real)."""
        return bool(self.sso_client_secret and self.portal_url)

    @property
    def focco_configurado(self) -> bool:
        """True quando dá para abrir conexão com o Oracle do Focco."""
        return bool(self.focco_host and self.focco_service_name
                    and self.focco_username and self.focco_password)

    @property
    def topmanager_configurado(self) -> bool:
        """True quando dá para abrir conexão com o SQL Server do TopManager."""
        return bool(self.topmanager_host and self.topmanager_database
                    and self.topmanager_username and self.topmanager_password)


settings = Settings()
