#!/usr/bin/env bash
set -uo pipefail

# This wrapper is invoked by the Windows logon task. Keep all workspace and
# relay paths explicit so the agent identity survives launches from any cwd.
ROOT='/mnt/c/Users/Laurien/Downloads/MYCI COMPANY'
export OPENMONO_HOST_WORKSPACE='/mnt/c/Users/Laurien/Downloads/genesis_holdings'
export OPENMONO_CONTAINER_NAME='openmono-agent-genesis-holdings'
export OPENMONO_ACP_PORT='7476'
export ACP_AGENT_ID='agt_genesis_holdings'
export OPENMONO_RELAY_SCRIPT="$ROOT/scripts/wsl-ollama-relay.py"

cd "$ROOT"

relay_ready() {
    curl -fsS --connect-timeout 2 --max-time 5 \
        'http://172.18.0.1:11436/api/tags' >/dev/null 2>&1
}

ensure_relay() {
    local attempt
    for attempt in $(seq 1 90); do
        docker info >/dev/null 2>&1 || true
        if relay_ready; then
            return 0
        fi
        if ! pgrep -f '[w]sl-ollama-relay.py' >/dev/null 2>&1; then
            mkdir -p "$OPENMONO_HOST_WORKSPACE/.openmono-workers"
            nohup python3 "$OPENMONO_RELAY_SCRIPT" \
                --bind 172.18.0.1 --port 11436 \
                --target http://172.17.32.1:11435 \
                --cloud-target https://ollama.com \
                > "$OPENMONO_HOST_WORKSPACE/.openmono-workers/ollama-relay.log" 2>&1 &
        fi
        sleep 1
    done
    return 1
}

ensure_agent() {
    local running
    running="$(docker inspect --format '{{.State.Running}}' openmono-agent-genesis-holdings 2>/dev/null || true)"
    if [[ "$running" != 'true' ]]; then
        bash scripts/start-openmono-acp.sh || return 1
    fi
}

write_agent_lock() {
    local container_id
    container_id="$(docker ps -q --filter 'name=^/openmono-agent-genesis-holdings$' | head -n 1)"
    [[ -n "$container_id" ]] || return 0

    local lock_dir="$OPENMONO_HOST_WORKSPACE/.openmono"
    local lock_path="$lock_dir/agent.lock"
    local temporary_path="$lock_dir/.agent.lock.$$.tmp"
    mkdir -p "$lock_dir"
    printf '{\n  "version": "1.0.0",\n  "agent_id": "agt_genesis_holdings",\n  "host_workspace": "C:\\\\Users\\\\Laurien\\\\Downloads\\\\genesis_holdings",\n  "port": 7476,\n  "container_id": "%s",\n  "started_at": "%s"\n}\n' \
        "$container_id" "$(date -u +%Y-%m-%dT%H:%M:%S.000Z)" > "$temporary_path"
    mv -f "$temporary_path" "$lock_path"
}

ensure_relay || true
ensure_agent || true
write_agent_lock

# Keep the bridge supervised for the whole WSL session. A Docker/WSL restart
# can remove the bridge while leaving the ACP container running.
while true; do
    ensure_relay || true
    ensure_agent || true
    write_agent_lock
    sleep 5
done
