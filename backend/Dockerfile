# Backend FastAPI. Imagem enxuta; deps pinadas (build reproduzível).
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# curl é usado pelo HEALTHCHECK e para baixar o Instant Client; unzip idem.
# psycopg[binary] já traz o driver do Postgres — sem gcc.
# libaio é exigida pelo Instant Client; no Debian trixie o pacote é libaio1t64 e
# fornece libaio.so.1t64, mas o client procura libaio.so.1 — daí o symlink.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl unzip libaio1t64 \
    && rm -rf /var/lib/apt/lists/* \
    && ln -sf "$(find / -name 'libaio.so.1t64' 2>/dev/null | head -1)" /usr/lib/libaio.so.1 \
    && ldconfig

# Oracle Instant Client (basiclite) -> /opt/oracle/instantclient. Obrigatório: o
# servidor Oracle do Focco usa verificador de senha antigo (0x939) que o oracledb
# só aceita em modo thick (ver app/database_focco.py). Mesmo client do Controle de Despesas.
ARG IC_URL=https://download.oracle.com/otn_software/linux/instantclient/2113000/instantclient-basiclite-linux.x64-21.13.0.0.0dbru.zip
RUN mkdir -p /opt/oracle \
    && curl -fsSL "$IC_URL" -o /tmp/ic.zip \
    && unzip -q /tmp/ic.zip -d /opt/oracle \
    && rm /tmp/ic.zip \
    && mv /opt/oracle/instantclient_* /opt/oracle/instantclient \
    && echo /opt/oracle/instantclient > /etc/ld.so.conf.d/oracle-instantclient.conf \
    && ldconfig

ENV ORACLE_CLIENT_LIB_DIR=/opt/oracle/instantclient \
    LD_LIBRARY_PATH=/opt/oracle/instantclient

# Instala deps primeiro (camada cacheável).
COPY requirements.txt ./
RUN pip install -r requirements.txt

# Código da aplicação.
COPY . .

# Roda como usuário não-root. /data/anexos é o volume dos arquivos de evidência (Fase 6) — precisa existir
# e já ser do appuser ANTES do volume nomeado ser montado (Docker só copia o conteúdo/dono do diretório da
# imagem para o volume na primeira criação dele).
RUN useradd -m appuser && mkdir -p /data/anexos && chown -R appuser /app /data/anexos
USER appuser

EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD curl -fsS http://localhost:3000/health || exit 1

# Migrations idempotentes no boot (análogo ao `prisma migrate deploy`) e sobe a API.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 3000"]
