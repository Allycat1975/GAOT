#!/usr/bin/env bash
set -euo pipefail

HERMES_HOME="${HERMES_HOME:-/opt/hermes}"
PROFILE_NAME="${PROFILE_NAME:-genesis-paperclip-pilot}"
PROFILE_CWD="${PROFILE_CWD:-/opt/paperclip/paperclip-src}"
SKILLS_DIR="${SKILLS_DIR:-/opt/hermes/genesis-skills-v1}"
MODEL_NAME="${MODEL_NAME:-anthropic/claude-sonnet-4}"

export HERMES_HOME
export PATH="${HOME}/.local/bin:${PATH}"

if ! command -v hermes >/dev/null 2>&1; then
  echo "hermes command not found on PATH"
  exit 1
fi

mkdir -p "${SKILLS_DIR}"

if ! hermes profile list 2>/dev/null | tr -d '\r' | awk '{$1=$1; print}' | grep -Fxq "${PROFILE_NAME}"; then
  hermes profile create "${PROFILE_NAME}" --no-skills --description "Paperclip-managed Genesis pilot worker for bounded technical and research tasks."
fi

PROFILE_HOME="${HERMES_HOME}/profiles/${PROFILE_NAME}"
mkdir -p "${PROFILE_HOME}"

cat > "${PROFILE_HOME}/config.yaml" <<EOF
model: ${MODEL_NAME}

terminal:
  backend: local
  cwd: ${PROFILE_CWD}
  timeout: 300
  home_mode: auto

skills:
  external_dirs:
    - ${SKILLS_DIR}
EOF

python3 - <<'PY'
import os
from pathlib import Path

source = Path("/opt/paperclip/.env")
target = Path(os.environ["HERMES_HOME"]) / "profiles" / "genesis-paperclip-pilot" / ".env"
keys = [
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
    "NOUS_API_KEY",
    "XAI_API_KEY",
]

existing = {}
if target.exists():
    for line in target.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            existing[k.strip()] = v

copied = {}
if source.exists():
    for line in source.read_text().splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        if k in keys and v.strip():
            copied[k] = v.strip()

merged = {**copied, **existing}
target.write_text("".join(f"{k}={v}\n" for k, v in merged.items()))
print("PROFILE_ENV_KEYS=" + ",".join(sorted(merged.keys())))
PY

hermes -p "${PROFILE_NAME}" memory off || true
hermes -p "${PROFILE_NAME}" config check || true
hermes profile show "${PROFILE_NAME}"
