#!/usr/bin/env bash
# Switch the local stack from the private conda Postgres/Redis to the system services.
# Prerequisites (one-time, need admin rights):
#   1. Run ~/trustara-dev/setup-system-postgres.sql in pgAdmin (creates the `trustai` login).
#   2. sudo apt install -y redis-server        (system Redis on 127.0.0.1:6379)
# Then:  dev/use-system-services.sh
#
# If the system trustai_db has no Trustara users yet, the current data is copied into it.
# If it already has data, that data is kept and simply migrated forward (nothing is overwritten).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOME_DIR="${TRUSTARA_HOME:-$HOME/trustara-dev}"
BIN="${TRUSTARA_CONDA_ENV:-$HOME/miniconda3/envs/trustai}/bin"
ENV_FILE="$HOME_DIR/stack.env"
STACK="$REPO/dev/local-stack.sh"

say() { printf '\033[1m==>\033[0m %s\n' "$*"; }
die() { printf '\033[31merror:\033[0m %s\n' "$*" >&2; exit 1; }

set -a; source "$ENV_FILE"; set +a
[[ -n "${SYSTEM_DATABASE_URL:-}" ]] || die "SYSTEM_DATABASE_URL missing in $ENV_FILE"
SYS_URL="${SYSTEM_DATABASE_URL/postgresql+asyncpg:/postgresql:}"
TEST_URL="${SYS_URL%/trustai_db}/trustai_test"

say "checking the system PostgreSQL (port 5432)"
"$BIN/psql" "$SYS_URL" -Atqc "select 1" >/dev/null 2>&1 \
  || die "cannot log in as trustai on port 5432 — run ~/trustara-dev/setup-system-postgres.sql in pgAdmin first"
say "checking the system Redis (port 6379)"
redis_ok=0
if command -v redis-cli >/dev/null && redis-cli -p 6379 ping 2>/dev/null | grep -q PONG; then redis_ok=1
elif "$BIN/redis-cli" -p 6379 ping 2>/dev/null | grep -q PONG; then redis_ok=1; fi
[[ $redis_ok == 1 ]] || die "no Redis on port 6379 — run: sudo apt install -y redis-server"

users=$("$BIN/psql" "$SYS_URL" -Atqc "select count(*) from users" 2>/dev/null || echo none)
if [[ "$users" == "none" || "$users" == "0" ]]; then
  if [[ "${USE_SYSTEM_POSTGRES:-0}" != 1 ]] && "$BIN/pg_isready" -q -h localhost -p 5433; then
    say "system trustai_db is empty — copying the current data into it"
    dump="$HOME_DIR/to-system-$(date +%Y%m%d-%H%M%S).dump"
    "$BIN/pg_dump" -h localhost -p 5433 -U trustai -Fc trustai_db -f "$dump"
    "$BIN/pg_restore" -d "$SYS_URL" --no-owner --role=trustai "$dump"
  else
    say "system trustai_db is empty — the API will create the schema on start"
  fi
else
  say "system trustai_db already has $users user(s) — keeping that data; it is migrated forward on start"
fi

say "switching stack.env to the system services"
"$STACK" set-env DATABASE_URL "$SYSTEM_DATABASE_URL"
"$STACK" set-env REDIS_URL "redis://localhost:6379/0"
"$STACK" set-env USE_SYSTEM_POSTGRES 1
"$STACK" set-env USE_SYSTEM_REDIS 1

say "stopping the private copies and restarting"
"$STACK" stop >/dev/null
"$STACK" setup >/dev/null
"$STACK" start
echo
say "done. Test database for pytest: trustai_test on port 5432 (full URL: SYSTEM_DATABASE_URL in stack.env, database trustai_test)"
say "to go back:  dev/local-stack.sh set-env USE_SYSTEM_POSTGRES 0; ... (see dev/local-stack.sh)"
