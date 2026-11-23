#!/usr/bin/env bash
# Start the GAOT + Mycelium two-service development environment.
#
# Verified 26 Oct 2026 on this host. See doc/genesis/BUILD-AND-RUN.md for the
# manual sequence this automates and for the recorded deviations.
#
#   bash scripts/dev-two-service.sh
#
# Overrides:
#   MYCI_DIR           canonical repository (default: ~/Downloads/MYCI Company)
#   PAPERCLIP_HOME     GAOT instance home (default: <repo>/.local-state/gaot-home)
#   GAOT_PORT          default 3100
#   MYCELIUM_API_PORT  default 3200
#   MYCELIUM_API_TOKEN default: the local dev token below (never use outside loopback)
#
# The script is idempotent: an already-running service is reused, the canonical
# database is created only if absent, and applied migrations are skipped by the
# canonical runner's own ledger.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MYCI_DIR="${MYCI_DIR:-$HOME/Downloads/MYCI Company}"
GAOT_PORT="${GAOT_PORT:-3100}"
MYCELIUM_API_PORT="${MYCELIUM_API_PORT:-3200}"
MYCELIUM_API_TOKEN="${MYCELIUM_API_TOKEN:-gaot-local-dev-service-token-0123456789abcdef}"
PAPERCLIP_HOME="${PAPERCLIP_HOME:-$REPO_ROOT/.local-state/gaot-home}"

log() { printf '[two-service] %s\n' "$*"; }
die() { printf '[two-service] ERROR: %s\n' "$*" >&2; exit 1; }

# Native programs (node, pnpm) do not understand MSYS paths such as /c/Users/…
to_win() {
  if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi
}

port_busy() { netstat -ano 2>/dev/null | grep -qE ":${1}[[:space:]].*LISTENING"; }

wait_for() {
  local url="$1" name="$2" headers="${3:-}" i
  for i in $(seq 1 40); do
    if [ -n "$headers" ]; then
      curl -fsS -m 3 -H "$headers" "$url" >/dev/null 2>&1 && return 0
    else
      curl -fsS -m 3 "$url" >/dev/null 2>&1 && return 0
    fi
    sleep 3
  done
  return 1
}

[ -d "$REPO_ROOT/server" ] || die "run from the GAOT repo (server/ not found at $REPO_ROOT)"
[ -d "$MYCI_DIR/apps/mycelium-api" ] || die "canonical repo not found at $MYCI_DIR (set MYCI_DIR)"
[ -d "$MYCI_DIR/node_modules" ] || die "canonical repo is not installed; run: cd \"$MYCI_DIR\" && pnpm install --ignore-scripts"

# ---------------------------------------------------------------- GAOT + its PG
if port_busy "$GAOT_PORT"; then
  log "GAOT already listening on :$GAOT_PORT — reusing"
else
  mkdir -p "$PAPERCLIP_HOME"
  log "starting GAOT on :$GAOT_PORT (boots embedded PostgreSQL on :54329)"
  ( cd "$REPO_ROOT" \
    && PAPERCLIP_HOME="$PAPERCLIP_HOME" \
       PAPERCLIP_TELEMETRY_DISABLED=1 \
       PORT="$GAOT_PORT" SERVE_UI=false \
       MYCELIUM_API_BASE_URL="http://127.0.0.1:$MYCELIUM_API_PORT" \
       MYCELIUM_API_TOKEN="$MYCELIUM_API_TOKEN" \
       nohup pnpm dev:server > "$REPO_ROOT/.local-state/gaot-dev.log" 2>&1 & )
  wait_for "http://127.0.0.1:$GAOT_PORT/api/health" "GAOT" \
    || die "GAOT did not become healthy; see .local-state/gaot-dev.log"
  log "GAOT healthy"
fi

# --------------------------------------------------------------- canonical DB
log "ensuring canonical database 'mycelium' exists"
( cd "$REPO_ROOT/server" && node -e "
const postgres = require('postgres');
(async () => {
  const sql = postgres('postgres://paperclip:paperclip@127.0.0.1:54329/postgres', { max: 1 });
  const exists = await sql\`select 1 from pg_database where datname='mycelium'\`;
  if (!exists.length) { await sql.unsafe('create database mycelium'); console.log('created'); }
  else console.log('present');
  await sql.end();
})().catch((e) => { console.error(e.message); process.exit(1); });
" )

DATABASE_URL="postgres://paperclip:paperclip@127.0.0.1:54329/mycelium"
export DATABASE_URL

if [ "${SKIP_MIGRATE:-0}" != "1" ]; then
  log "applying canonical migrations (pgvector-free development variant)"
  node "$(to_win "$REPO_ROOT/scripts/dev-migrate.mjs")" \
    || die "migrations failed; see the message above. The canonical files are never modified — scripts/dev-migrate.mjs writes patched copies to .local-state/migrations-dev."
fi

# ------------------------------------------------------------------- Mycelium
if port_busy "$MYCELIUM_API_PORT"; then
  log "Mycelium already listening on :$MYCELIUM_API_PORT — reusing"
else
  log "starting Mycelium API on :$MYCELIUM_API_PORT"
  ( cd "$MYCI_DIR" \
    && DATABASE_URL="$DATABASE_URL" \
       MYCELIUM_API_TOKEN="$MYCELIUM_API_TOKEN" \
       MYCELIUM_API_PORT="$MYCELIUM_API_PORT" \
       SUPABASE_JWT_SECRET="${MYCELIUM_JWT_SECRET:-gaot-local-dev-jwt-secret-0123456789abcdef}" \
       nohup pnpm --filter @genesis/mycelium-api dev > /tmp/mycelium-api.log 2>&1 & )
  wait_for "http://127.0.0.1:$MYCELIUM_API_PORT/v1/health" "Mycelium" \
    "Authorization: Bearer $MYCELIUM_API_TOKEN" \
    || die "Mycelium did not answer; see /tmp/mycelium-api.log"
  # A 200 is not health: the endpoint reports "offline" when the schema it reads
  # is missing. Treat anything but "live" as a failure.
  curl -fsS -m 5 -H "Authorization: Bearer $MYCELIUM_API_TOKEN" \
    "http://127.0.0.1:$MYCELIUM_API_PORT/v1/health" | grep -q '"status":"live"' \
    || die "Mycelium answers but is not live — its canonical schema is missing (migrations did not apply)"
  log "Mycelium healthy"
fi

# ------------------------------------------------------------------- evidence
log "seam through GAOT:"
curl -fsS -m 5 "http://127.0.0.1:$GAOT_PORT/api/mycelium/health" || die "GAOT could not read Mycelium"
printf '\n'
log "done — GAOT :$GAOT_PORT  Mycelium :$MYCELIUM_API_PORT  PostgreSQL :54329"
