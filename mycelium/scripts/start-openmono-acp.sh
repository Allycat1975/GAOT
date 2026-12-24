#!/usr/bin/env bash
# Start the workspace ACP agent with a supervised restart policy.
# Run from WSL; the launcher starts the local Ollama relay automatically.
set -euo pipefail

NAME="${OPENMONO_CONTAINER_NAME:-openmono-agent-myci}"
MODEL="${OPENMONO_MODEL:-deepseek-v4-flash:cloud}"
PORT="${OPENMONO_ACP_PORT:-7476}"
WORKSPACE="${OPENMONO_HOST_WORKSPACE:-/mnt/c/Users/Laurien/Downloads/MYCI COMPANY}"
WINDOWS_ENDPOINT="${OPENMONO_WINDOWS_ENDPOINT:-http://172.17.32.1:11435}"
RELAY_BIND="${OPENMONO_RELAY_BIND:-172.18.0.1}"
RELAY_PORT="${OPENMONO_RELAY_PORT:-11436}"
ENDPOINT="${OPENMONO_ENDPOINT:-http://${RELAY_BIND}:${RELAY_PORT}}"
RELAY_SCRIPT="${OPENMONO_RELAY_SCRIPT:-$WORKSPACE/scripts/wsl-ollama-relay.py}"
HOST_WORKSPACE_PATH="${HOST_WORKSPACE_PATH:-$(wslpath -w "$WORKSPACE" 2>/dev/null || printf '%s' 'C:\\Users\\Laurien\\Downloads\\MYCI COMPANY')}"

mkdir -p "$WORKSPACE/.openmono-workers"
if ! curl -fsS --connect-timeout 2 --max-time 5 "${ENDPOINT%/}/api/tags" >/dev/null 2>&1; then
  nohup python3 "$RELAY_SCRIPT" --bind "$RELAY_BIND" --port "$RELAY_PORT" --target "$WINDOWS_ENDPOINT" \
    >"$WORKSPACE/.openmono-workers/ollama-relay.log" 2>&1 &
  echo $! >"$WORKSPACE/.openmono-workers/ollama-relay.pid"
  for _ in $(seq 1 20); do
    curl -fsS --connect-timeout 1 --max-time 2 "${ENDPOINT%/}/api/tags" >/dev/null 2>&1 && break
    sleep 1
  done
fi

tags="$(curl -fsS --connect-timeout 3 --max-time 10 "${ENDPOINT%/}/api/tags" 2>/dev/null || true)"
if [[ -z "$tags" ]]; then
  echo "Cannot reach Ollama through the WSL relay at $ENDPOINT." >&2
  exit 1
fi
if ! grep -Fq "\"$MODEL\"" <<<"$tags"; then
  echo "Ollama is reachable, but model $MODEL is not available at $ENDPOINT." >&2
  exit 1
fi

docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --restart unless-stopped \
  --name "$NAME" \
  -p "127.0.0.1:${PORT}:7475" \
  --user 1000:1000 \
  -e HOME=/home/agent \
  -e OPENMONO_ENDPOINT="$ENDPOINT" \
  -e OPENMONO_MODEL="$MODEL" \
  -e OLLAMA_HOST="$ENDPOINT" \
  -e OLLAMA_MODEL="$MODEL" \
  -e OPENMONO_WORKSPACE=/workspace \
  -e OPENMONO_HOST_WORKSPACE="$WORKSPACE" \
  -e OPENMONO_DATA_DIR=/workspace/.openmono \
  -e OPENMONO_ACP_ENABLED=1 \
  -e ACP_AGENT_ID="${ACP_AGENT_ID:-agt_myci_202609112230}" \
  -e HOST_ACP_PORT="$PORT" \
  -e HOST_WORKSPACE_PATH="$HOST_WORKSPACE_PATH" \
  -e ASPNETCORE_URLS=http://0.0.0.0:7475 \
  -v "$WORKSPACE:/workspace" \
  -v /home/alastair/.openmono:/home/agent/.openmono \
  -v /home/alastair/.code-review-graph:/home/agent/.code-review-graph \
  openmono-agent:latest --acp-only --acp-port 7475

echo "Started $NAME on localhost:$PORT using $MODEL"
