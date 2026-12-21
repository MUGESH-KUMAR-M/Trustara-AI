#!/usr/bin/env bash
# Trustara local development stack — no Docker.
#
#   dev/local-stack.sh setup      one-time: data dirs, secrets, Postgres cluster, systemd user services
#   dev/local-stack.sh start      start everything (Postgres, Redis, API, worker, frontend)
#   dev/local-stack.sh stop       stop everything
#   dev/local-stack.sh restart    stop + start (e.g. after pulling new code)
#   dev/local-stack.sh status     what is running and healthy
#   dev/local-stack.sh logs [svc] follow logs (postgres|redis|api|worker|frontend)
#   dev/local-stack.sh build      rebuild the frontend production bundle, then restart it
#
# Data and secrets live outside the repository in $TRUSTARA_HOME (default ~/trustara-dev).
# Python comes from the `trustai` conda environment. Postgres and Redis are either the system
# services (USE_SYSTEM_POSTGRES / USE_SYSTEM_REDIS = 1 in stack.env: 5432 / 6379) or private
# conda copies (5433 / 6380). Object storage is a local MinIO (S3 API 9000, console 9001),
# built from source into $TRUSTARA_HOME/bin/minio. API 8000, frontend 3000.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOME_DIR="${TRUSTARA_HOME:-$HOME/trustara-dev}"
CONDA_ENV="${TRUSTARA_CONDA_ENV:-$HOME/miniconda3/envs/trustai}"
BIN="$CONDA_ENV/bin"
ENV_FILE="$HOME_DIR/stack.env"
UNIT_DIR="$HOME/.config/systemd/user"
ALL_SERVICES=(postgres redis minio api worker frontend)
if [[ -f "$ENV_FILE" ]]; then set -a; source "$ENV_FILE"; set +a; fi
SERVICES=()
for s in "${ALL_SERVICES[@]}"; do
  [[ $s == postgres && "${USE_SYSTEM_POSTGRES:-0}" == 1 ]] && continue
  [[ $s == redis && "${USE_SYSTEM_REDIS:-0}" == 1 ]] && continue
  SERVICES+=("$s")
done
MINIO="$HOME_DIR/bin/minio"
PG_PORT=5433
REDIS_PORT=6380
API_PORT=8000
WEB_PORT=3000

say() { printf '\033[1m==>\033[0m %s\n' "$*"; }
die() { printf '\033[31merror:\033[0m %s\n' "$*" >&2; exit 1; }

need_setup() { [[ -f "$ENV_FILE" && -d "$HOME_DIR/pg/data" ]] || die "run '$0 setup' first"; }

write_env() {
  [[ -f "$ENV_FILE" ]] && { say "keeping existing $ENV_FILE"; return; }
  say "generating secrets into $ENV_FILE"
  local secret master
  local minio_pw
  minio_pw="$("$BIN/python" -c 'import secrets; print(secrets.token_urlsafe(24))')"
  secret="$("$BIN/python" -c 'import secrets; print(secrets.token_urlsafe(64))')"
  master="$("$BIN/python" -c 'import base64, os; print(base64.b64encode(os.urandom(32)).decode())')"
  umask 077
  cat > "$ENV_FILE" <<EOF
# Trustara local stack settings (generated $(date -I)). Keep private; never commit.
ENVIRONMENT=development
LOG_FORMAT=console
SECRET_KEY=$secret
APP_MASTER_KEY=$master
DATABASE_URL=postgresql+asyncpg://trustai@localhost:$PG_PORT/trustai_db
REDIS_URL=redis://localhost:$REDIS_PORT/0
ALLOWED_ORIGINS=http://localhost:$WEB_PORT
PUBLIC_API_URL=http://localhost:$API_PORT
PUBLIC_APP_URL=http://localhost:$WEB_PORT
# Local MinIO (S3-compatible). Console: http://localhost:9001 (user/password below)
MINIO_ROOT_USER=trustara
MINIO_ROOT_PASSWORD=$minio_pw
STORAGE_BACKEND=s3
S3_BUCKET_NAME=trustara
S3_ENDPOINT_URL=http://localhost:9000
S3_PUBLIC_ENDPOINT_URL=http://localhost:9000
S3_REGION=us-east-1
AWS_ACCESS_KEY_ID=trustara
AWS_SECRET_ACCESS_KEY=$minio_pw
# Set to 1 to use the system services instead of the private conda copies:
USE_SYSTEM_POSTGRES=0
USE_SYSTEM_REDIS=0
MAIL_BACKEND=console
REQUIRE_EMAIL_VERIFICATION=true
CPU_WORKER_THREADS=4
# Real email instead of the dev outbox (http://localhost:$API_PORT/v1/dev/outbox):
# MAIL_BACKEND=smtp
# SMTP_HOST=smtp.gmail.com
# SMTP_PORT=587
# SMTP_USERNAME=you@gmail.com
# SMTP_PASSWORD=<app password>
# MAIL_FROM=Trustara <you@gmail.com>
EOF
}

init_postgres() {
  if [[ -d "$HOME_DIR/pg/data" ]]; then say "Postgres cluster exists"; return; fi
  say "initialising Postgres cluster in $HOME_DIR/pg/data"
  # Local-only: listens on 127.0.0.1 and a private socket; no remote connections.
  "$BIN/initdb" -D "$HOME_DIR/pg/data" -U trustai --auth=trust -E UTF8 >/dev/null
  cat >> "$HOME_DIR/pg/data/postgresql.conf" <<EOF
listen_addresses = '127.0.0.1'
port = $PG_PORT
unix_socket_directories = '$HOME_DIR/pg'
EOF
}

write_units() {
  say "writing systemd user services to $UNIT_DIR"
  mkdir -p "$UNIT_DIR"
  local common="EnvironmentFile=$ENV_FILE
Restart=on-failure
RestartSec=3"
  cat > "$UNIT_DIR/trustara-postgres.service" <<EOF
[Unit]
Description=Trustara dev PostgreSQL ($PG_PORT)
PartOf=trustara.target
[Service]
ExecStart=$BIN/postgres -D $HOME_DIR/pg/data
StandardOutput=append:$HOME_DIR/logs/postgres.log
StandardError=append:$HOME_DIR/logs/postgres.log
Restart=on-failure
[Install]
WantedBy=trustara.target
EOF
  cat > "$UNIT_DIR/trustara-redis.service" <<EOF
[Unit]
Description=Trustara dev Redis ($REDIS_PORT)
PartOf=trustara.target
[Service]
ExecStart=$BIN/redis-server --port $REDIS_PORT --bind 127.0.0.1 --dir $HOME_DIR/redis --appendonly yes --save 60 1
StandardOutput=append:$HOME_DIR/logs/redis.log
StandardError=append:$HOME_DIR/logs/redis.log
Restart=on-failure
[Install]
WantedBy=trustara.target
EOF
  cat > "$UNIT_DIR/trustara-minio.service" <<UNIT
[Unit]
Description=Trustara dev MinIO (S3 API 9000, console 9001)
PartOf=trustara.target
[Service]
EnvironmentFile=$ENV_FILE
ExecStart=$MINIO server $HOME_DIR/minio --address 127.0.0.1:9000 --console-address 127.0.0.1:9001
Restart=on-failure
RestartSec=3
StandardOutput=append:$HOME_DIR/logs/minio.log
StandardError=append:$HOME_DIR/logs/minio.log
[Install]
WantedBy=trustara.target
UNIT
  cat > "$UNIT_DIR/trustara-api.service" <<EOF
[Unit]
Description=Trustara dev API ($API_PORT)
PartOf=trustara.target
After=trustara-postgres.service trustara-redis.service trustara-minio.service
[Service]
WorkingDirectory=$REPO/backend
ExecStartPre=$REPO/dev/local-stack.sh wait-db
ExecStart=$BIN/python -m uvicorn app.main:app --host 127.0.0.1 --port $API_PORT
$common
StandardOutput=append:$HOME_DIR/logs/api.log
StandardError=append:$HOME_DIR/logs/api.log
[Install]
WantedBy=trustara.target
EOF
  cat > "$UNIT_DIR/trustara-worker.service" <<EOF
[Unit]
Description=Trustara dev Celery worker (heavy, light, llm)
PartOf=trustara.target
After=trustara-api.service
[Service]
WorkingDirectory=$REPO/backend
ExecStart=$BIN/celery -A app.workers.celery_app worker -Q heavy,light,llm -c 2 --loglevel INFO
$common
StandardOutput=append:$HOME_DIR/logs/worker.log
StandardError=append:$HOME_DIR/logs/worker.log
[Install]
WantedBy=trustara.target
EOF
  local npx; npx="$(command -v npx)" || die "npx not found on PATH"
  cat > "$UNIT_DIR/trustara-frontend.service" <<EOF
[Unit]
Description=Trustara dev frontend ($WEB_PORT)
PartOf=trustara.target
After=trustara-api.service
[Service]
WorkingDirectory=$REPO/frontend
Environment=PATH=$(dirname "$npx"):/usr/bin:/bin
Environment=NEXT_TELEMETRY_DISABLED=1
ExecStart=$npx next start -p $WEB_PORT
Restart=on-failure
RestartSec=3
StandardOutput=append:$HOME_DIR/logs/frontend.log
StandardError=append:$HOME_DIR/logs/frontend.log
[Install]
WantedBy=trustara.target
EOF
  cat > "$UNIT_DIR/trustara.target" <<EOF
[Unit]
Description=Trustara local development stack
Wants=$(printf 'trustara-%s.service ' "${SERVICES[@]}")
[Install]
WantedBy=default.target
EOF
  systemctl --user daemon-reload
  systemctl --user enable trustara.target >/dev/null
  for s in "${ALL_SERVICES[@]}"; do systemctl --user disable "trustara-$s.service" >/dev/null 2>&1 || true; done
  for s in "${SERVICES[@]}"; do systemctl --user enable "trustara-$s.service" >/dev/null; done
}

build_frontend() {
  say "building the frontend (API at http://localhost:$API_PORT)"
  (cd "$REPO/frontend" && [[ -d node_modules ]] || npm ci --no-audit --no-fund)
  (cd "$REPO/frontend" && NEXT_PUBLIC_API_URL="http://localhost:$API_PORT" NEXT_TELEMETRY_DISABLED=1 npm run build >/dev/null)
}

case "${1:-}" in
  setup)
    [[ -x "$BIN/postgres" && -x "$BIN/redis-server" ]] || die "conda env $CONDA_ENV lacks postgres/redis (conda install -n trustai -c conda-forge postgresql=16 redis-server)"
    [[ -x "$MINIO" ]] || die "MinIO binary missing at $MINIO (build: GOBIN=$HOME_DIR/bin go install github.com/minio/minio@RELEASE.2025-04-22T22-12-26Z)"
    mkdir -p "$HOME_DIR"/{pg,redis,minio,objects,logs}
    chmod 700 "$HOME_DIR"
    write_env
    init_postgres
    write_units
    set -a; source "$ENV_FILE"; set +a
    systemctl --user start trustara-minio.service
    [[ "${USE_SYSTEM_POSTGRES:-0}" == 1 ]] || systemctl --user start trustara-postgres.service
    [[ "${USE_SYSTEM_REDIS:-0}" == 1 ]] || systemctl --user start trustara-redis.service
    "$0" init-bucket
    "$0" wait-db
    if [[ "${USE_SYSTEM_POSTGRES:-0}" != 1 ]]; then
      for db in trustai_db trustai_test; do
        "$BIN/psql" -h localhost -p $PG_PORT -U trustai -d postgres -Atqc "SELECT 1 FROM pg_database WHERE datname='$db'" | grep -q 1 \
          || "$BIN/createdb" -h localhost -p $PG_PORT -U trustai "$db"
      done
    fi
    [[ -f "$REPO/frontend/.next/BUILD_ID" ]] || build_frontend
    say "setup done — run '$0 start'"
    ;;
  start)   need_setup; systemctl --user start trustara.target; sleep 2; "$0" status ;;
  stop)    systemctl --user stop trustara.target "${ALL_SERVICES[@]/#/trustara-}" 2>/dev/null || true; say "stopped" ;;
  restart) "$0" stop; "$0" start ;;
  build)   need_setup; build_frontend; systemctl --user restart trustara-frontend.service; say "frontend rebuilt" ;;
  wait-db)
    port=$PG_PORT; [[ "${USE_SYSTEM_POSTGRES:-0}" == 1 ]] && port=5432
    for _ in $(seq 1 60); do "$BIN/pg_isready" -q -h localhost -p "$port" && exit 0; sleep 0.5; done
    die "Postgres did not become ready on port $port" ;;
  init-bucket)
    say "creating bucket ${S3_BUCKET_NAME:-trustara} in MinIO"
    for _ in $(seq 1 60); do curl -fs http://localhost:9000/minio/health/live >/dev/null && break; sleep 0.5; done
    "$BIN/python" "$REPO/dev/minio_bucket.py" ;;
  set-env)   # set-env KEY VALUE : set one key in stack.env
    if grep -q "^$2=" "$ENV_FILE"; then sed -i "s|^$2=.*|$2=$3|" "$ENV_FILE"; else echo "$2=$3" >> "$ENV_FILE"; fi ;;
  status)
    for s in "${SERVICES[@]}"; do printf '  %-9s %s\n' "$s" "$(systemctl --user is-active "trustara-$s.service" 2>/dev/null || true)"; done
    printf '  %-9s %s\n' "api" "$(curl -fsS "http://localhost:$API_PORT/v1/readyz" 2>/dev/null || echo 'not ready yet')"
    printf '  %-9s %s\n' "storage" "$(curl -fs http://localhost:9000/minio/health/live >/dev/null && echo 'MinIO up (console http://localhost:9001)' || echo 'MinIO down')"
    printf '  %-9s %s\n' "db" "$([[ "${USE_SYSTEM_POSTGRES:-0}" == 1 ]] && echo 'system PostgreSQL, port 5432' || echo "private copy, port $PG_PORT")"
    printf '  %-9s %s\n' "cache" "$([[ "${USE_SYSTEM_REDIS:-0}" == 1 ]] && echo 'system Redis, port 6379' || echo "private copy, port $REDIS_PORT")"
    printf '  %-9s http://localhost:%s\n' "app" "$WEB_PORT"
    printf '  %-9s %s\n' "data" "$HOME_DIR"
    ;;
  logs)    tail -n 50 -F "$HOME_DIR/logs/${2:-api}.log" ;;
  *)       sed -n '2,14p' "$0"; exit 1 ;;
esac
