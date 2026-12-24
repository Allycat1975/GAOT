"""Read-only scheduler health checks with dependency injection for tests."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Callable


TASKS = {
    "Genesis Daily Backup": "_warehouse/tools/backup/daily_backup.ps1",
    "Genesis Morning Briefing": "_warehouse/tools/morning_briefing/run_morning_briefing.ps1",
    "Genesis Stage 05 Monthly": "_warehouse/tools/stage05/run_stage05.ps1",
    "Genesis Knowledge Harvest": "_warehouse/tools/conversation_graph/run_knowledge_harvest.ps1",
    "Genesis Self-Improvement Heartbeat": "_warehouse/tools/system_health/run_self_improvement_heartbeat.ps1",
}


def _query_windows_task(name: str) -> dict:
    exe = shutil.which("schtasks.exe") or shutil.which("schtasks")
    if not exe:
        return {"status": "unknown", "reason": "schtasks executable not found"}
    result = subprocess.run([exe, "/Query", "/TN", name, "/FO", "LIST"], capture_output=True, text=True)
    output = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        unavailable_markers = (
            "cannot find the path specified",
            "the rpc server is unavailable",
            "access is denied",
            "service has not been started",
        )
        if any(marker in output.lower() for marker in unavailable_markers):
            return {
                "status": "unknown",
                "reason": "scheduler query unavailable: " + (output[-300:] or "query failed"),
            }
        return {"status": "missing", "reason": output[-300:] or "query failed"}
    rows = {}
    for line in output.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            rows[key.strip().lower()] = value.strip()
    return {
        "status": "ready" if rows.get("scheduled task state", "").lower() not in {"disabled", ""} else "disabled",
        "enabled": rows.get("scheduled task state", "").lower() != "disabled",
        "runner": rows.get("task to run", ""),
        "last_result": rows.get("last result", ""),
        "last_run": rows.get("last run time", ""),
    }


def inspect_tasks(root: Path, query: Callable[[str], dict] | None = None) -> dict:
    query = query or _query_windows_task
    tasks = {name: query(name) for name in TASKS}
    missing = [name for name, item in tasks.items() if item.get("status") == "missing"]
    unavailable = [name for name, item in tasks.items() if item.get("status") == "unknown"]
    disabled = [name for name, item in tasks.items() if item.get("status") == "disabled" or item.get("enabled") is False]
    mismatched = []
    for name, expected in TASKS.items():
        actual = str(tasks[name].get("runner", "")).replace("\\", "/").lower()
        if tasks[name].get("status") == "ready" and expected.lower() not in actual:
            mismatched.append(name)
    status = "healthy" if not missing and not unavailable and not disabled and not mismatched else "blocked"
    return {
        "status": status,
        "tasks": tasks,
        "missing": missing,
        "unavailable": unavailable,
        "disabled": disabled,
        "mismatched": mismatched,
    }


def main() -> int:
    report = inspect_tasks(Path.cwd())
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "healthy" else 1


if __name__ == "__main__":
    raise SystemExit(main())
