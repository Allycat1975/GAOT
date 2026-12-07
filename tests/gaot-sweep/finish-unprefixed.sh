#!/usr/bin/env bash
# Finishes the unprefixed pass on port 3198 (3197 is used by another sweep).
set -u
export PATH=/home/hermes/.nvm/versions/node/v24.22.3/bin:$HOME/.local/bin:$PATH
cd /home/hermes/gaot || exit 1
stamp=2026-12-06_1650_unprefixed
for attempt in 1 2 3 4 5; do
  echo "=== $stamp attempt $attempt $(date +%H:%M:%S) ===" >> /tmp/gaot-sweep-unprefixed.log
  GAOT_SWEEP_PORT=3198 GAOT_SWEEP_STAMP="$stamp" \
    npx playwright test --config tests/gaot-sweep/playwright.config.ts --reporter=line >> /tmp/gaot-sweep-unprefixed.log 2>&1
  echo "EXIT=$? attempt=$attempt" >> /tmp/gaot-sweep-unprefixed.log
  if python3 - "$stamp" <<'PY'
import json, sys
stamp = sys.argv[1]
try:
    data = json.load(open(f"/home/hermes/gaot/reports/gaot-sweep/{stamp}/report.json"))
except Exception:
    sys.exit(1)
routes = data.get("routes", [])
sys.exit(0 if len(routes) == 86 and all(r.get("renderDone") and r.get("buttonsDone") for r in routes) else 1)
PY
  then
    echo "PASS-COMPLETE $stamp" >> /tmp/gaot-sweep-unprefixed.log
    exit 0
  fi
  fuser -k 3198/tcp >/dev/null 2>&1
  sleep 5
done
echo "PASS-INCOMPLETE $stamp" >> /tmp/gaot-sweep-unprefixed.log
