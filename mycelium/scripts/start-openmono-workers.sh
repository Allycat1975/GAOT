#!/usr/bin/env bash
# Start three continuously supervised DeepSeek/OpenMono workers for one
# workspace: planner, builder, and critic. The launcher starts the WSL relay
# automatically, so Windows firewall access to Ollama is not required.
set -euo pipefail

WORKSPACE="${OPENMONO_HOST_WORKSPACE:-/mnt/c/Users/Laurien/Downloads/MYCI COMPANY}"
MODEL="${OPENMONO_MODEL:-deepseek-v4-flash:cloud}"
WINDOWS_ENDPOINT="${OPENMONO_WINDOWS_ENDPOINT:-http://172.17.32.1:11435}"
RELAY_BIND="${OPENMONO_RELAY_BIND:-172.18.0.1}"
RELAY_PORT="${OPENMONO_RELAY_PORT:-11436}"
ENDPOINT="${OPENMONO_ENDPOINT:-http://${RELAY_BIND}:${RELAY_PORT}}"
GRAPH_DIR="${OPENMONO_GRAPH_DIR:-/home/alastair/.code-review-graph}"
RELAY_SCRIPT="${OPENMONO_RELAY_SCRIPT:-$WORKSPACE/scripts/wsl-ollama-relay.py}"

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

launch() {
  local role="$1" port="$2" id="$3"
  local name="openmono-${role}"
  local data_dir="$WORKSPACE/.openmono-workers/$role"
  mkdir -p "$data_dir"
  docker rm -f "$name" >/dev/null 2>&1 || true
  docker run -d --restart unless-stopped \
    --name "$name" \
    -p "127.0.0.1:${port}:7475" \
    --user 1000:1000 \
    -e HOME=/home/agent \
    -e OPENMONO_ENDPOINT="$ENDPOINT" \
    -e OPENMONO_MODEL="$MODEL" \
    -e OLLAMA_HOST="$ENDPOINT" \
    -e OLLAMA_MODEL="$MODEL" \
    -e OPENMONO_ROLE="$role" \
    -e OPENMONO_WORKSPACE=/workspace \
    -e OPENMONO_HOST_WORKSPACE="$WORKSPACE" \
    -e OPENMONO_DATA_DIR="/workspace/.openmono-workers/$role" \
    -e OPENMONO_ACP_ENABLED=1 \
    -e ACP_AGENT_ID="$id" \
    -e HOST_ACP_PORT="$port" \
    -e ASPNETCORE_URLS=http://0.0.0.0:7475 \
    -v "$WORKSPACE:/workspace" \
    -v "$data_dir:/home/agent/.openmono" \
    -v "$GRAPH_DIR:/home/agent/.code-review-graph" \
    openmono-agent:latest --acp-only --acp-port 7475
  echo "Started $name on localhost:$port using $MODEL"
}

launch planner 7476 agt_myci_planner
launch builder 7477 agt_myci_builder
launch critic 7478 agt_myci_critic
