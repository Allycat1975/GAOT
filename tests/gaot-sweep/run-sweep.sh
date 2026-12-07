#!/usr/bin/env bash
# Runs the GAOT sweep twice (unprefixed, then /E2E-prefixed), retrying with
# --resume after a kill. Each attempt re-boots a throwaway instance; completed
# routes are reused from report.json.
set -u
export PATH=/home/hermes/.nvm/versions/node/v24.22.3/bin:$HOME/.local/bin:$PATH
cd /home/hermes/gaot || exit 1

run_pass() {
  local stamp="$1" prefix="$2" log="$3"
  for attempt in 1 2 3 4; do
    echo "=== $stamp attempt $attempt $(date +%H:%M:%S) ===" >> "$log"
    GAOT_SWEEP_STAMP="$stamp" GAOT_SWEEP_PREFIX="$prefix" \
      npx playwright test --config tests/gaot-sweep/playwright.config.ts --reporter=line >> "$log" 2>&1
    echo "EXIT=$? attempt=$attempt" >> "$log"
    if python3 - "$stamp" <<'PY'
import json, sys
stamp = sys.argv[1]
try:
    data = json.load(open(f"/home/hermes/gaot/reports/gaot-sweep/{stamp}/report.json"))
except Exception:
    sys.exit(1)
routes = data.get("routes", [])
ok = len(routes) == 86 and all(r.get("renderDone") and r.get("buttonsDone") for r in routes)
sys.exit(0 if ok else 1)
PY
    then
      echo "PASS-COMPLETE $stamp" >> "$log"
      return 0
    fi
    fuser -k 3197/tcp >/dev/null 2>&1
    sleep 5
  done
  echo "PASS-INCOMPLETE $stamp" >> "$log"
  return 1
}

run_pass "2026-12-06_1650_unprefixed" "" /tmp/gaot-sweep-unprefixed.log
run_pass "2026-12-06_1650_prefixed" "/E2E" /tmp/gaot-sweep-prefixed.log
echo ALL_DONE > /tmp/gaot-sweep-all.done
