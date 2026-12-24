#!/usr/bin/env bash
# Nightly GAOT verification — the digest runs fast; the sweep is launched detached.
#
# The first version ran the whole console sweep inline and was killed by the scheduler at
# 3600 s. A job that cannot finish is not a digest. So:
#   1. launch the sweep detached (it takes ~40-60 min and must outlive this script),
#   2. fold whatever the previous complete sweep, the kernel and the harness wrote into one
#      findings document and register it with the review-gated loop.
set -u
ROOT=/home/hermes/gaot-verify
CONSOLE=/home/hermes/gaot
STAMP=$(date +%Y-%m-%d)
export PATH=/home/hermes/.nvm/versions/node/v24.22.3/bin:$HOME/.local/bin:$PATH
mkdir -p "$ROOT/reports"
LOG="$ROOT/reports/NIGHTLY-$STAMP.log"

{
  echo "=== nightly $STAMP $(date -u +%H:%M:%S)"
  if pgrep -f "gaot-sweep/playwright.config" >/dev/null; then
    echo "sweep: already running, not launching a second"
  else
    rm -f /home/hermes/sweep-nightly.done
    ( cd "$CONSOLE" && setsid nohup bash -c \
        "GAOT_SWEEP_STAMP=nightly-$STAMP GAOT_SWEEP_PREFIX=/E2E \
         npx playwright test --config tests/gaot-sweep/playwright.config.ts --reporter=line \
         > /home/hermes/sweep-nightly.log 2>&1; touch /home/hermes/sweep-nightly.done" \
        >/dev/null 2>&1 </dev/null & )
    echo "sweep: launched detached, stamp nightly-$STAMP"
  fi
  cd "$ROOT" && PYTHONPATH=$ROOT python3 _warehouse/tools/gaot_selfcheck.py \
      --console "$CONSOLE" --register
  echo "=== done $STAMP $(date -u +%H:%M:%S)"
} >> "$LOG" 2>&1

tail -15 "$LOG"
