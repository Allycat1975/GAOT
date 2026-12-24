"""Read-only audit of active worker entrypoints against the governed RLM kernel contract."""
from __future__ import annotations

from pathlib import Path
from typing import Any


ACTIVE_ADAPTERS: dict[str, str] = {
    "stage05": "_warehouse/tools/stage05/stage05_runner.py",
    "morning_briefing": "_warehouse/tools/morning_briefing/morning_briefing_runner.py",
    "gaot1": "_warehouse/tools/gaot1/runner.py",
    "mycelium": "_warehouse/tools/genesis_mycelium/pilot.py",
    "harvest_conversion": "_warehouse/tools/conversation_graph/harvest_convert_ollama.py",
    "knowledge_graph_conversion": "_warehouse/tools/conversation_graph/kg_convert_worker.py",
    "principles_extraction": "_warehouse/tools/conversation_graph/extract_principles.py",
    "standalone_rlm_adapter": "_warehouse/tools/system_health/rlm_adapter.py",
    "hermes_task": "_warehouse/tools/hermes_phase1/hermes_task.py",
    "delegated_worker": "_warehouse/tools/hermes_phase1/ceo_delegated_task.py",
    "buyer_discovery": "_warehouse/tools/genesis_mycelium/deepseek_buyer_discovery.py",
    "genie_gap_closure": "_warehouse/tools/genesis_mycelium/deepseek_genie_gap_closure.py",
}


def audit_rlm_sources(root: Path) -> dict[str, Any]:
    """Check source-level evidence without importing or executing worker entrypoints."""
    root = root.resolve()
    adapters: list[dict[str, Any]] = []
    for name, relative in ACTIVE_ADAPTERS.items():
        path = root / relative
        if not path.is_file():
            adapters.append({"name": name, "path": relative, "status": "missing", "missing": [relative]})
            continue
        source = path.read_text(encoding="utf-8", errors="replace")
        missing: list[str] = []
        shared_wrapper = "run_bounded_material" in source
        for token in ("run_hermes_rlm", "create_session", "append_message"):
            if token not in source and not (shared_wrapper and token in {"run_hermes_rlm", "create_session", "append_message"}):
                missing.append(token)
        if not any(token in source for token in ("make_packet", "run_bounded_material")):
            missing.append("make_packet|run_bounded_material")
        if not any(token in source for token in ("role_activation", "activate_role", "role_marker")):
            missing.append("role activation marker")
        if not any(token in source for token in ("context_variables", "context_refs", "context-variable", "variable_name")):
            missing.append("named context variable contract")
        adapters.append({
            "name": name,
            "path": relative,
            "status": "blocked" if missing else "healthy",
            "missing": missing,
            "legacy_compatibility_gate": "allow-legacy" in source,
        })
    blocked = [item for item in adapters if item["status"] != "healthy"]
    return {
        "status": "blocked" if blocked else "healthy",
        "contract": {
            "provider": "Hermes/RLM",
            "durable_session_layer": "Beads",
            "context_mode": "named on-demand variables",
            "role_mode": "explicit runtime marker",
        },
        "adapter_count": len(adapters),
        "healthy_count": sum(item["status"] == "healthy" for item in adapters),
        "blocked_count": len(blocked),
        "adapters": adapters,
    }


def main() -> int:
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Audit active Genesis RLM adapter contracts")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    args = parser.parse_args()
    report = audit_rlm_sources(args.root)
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "healthy" else 1


if __name__ == "__main__":
    raise SystemExit(main())
