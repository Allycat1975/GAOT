#!/usr/bin/env python
"""
Warehouse role harness audit.

Scans `_warehouse/avatars/` and `_warehouse/roles/` for certifiability signals defined in
`role-harness-certification-standard.md`, then reports a readiness score and a separate licence
state for each asset.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Tuple


SCRIPT_PATH = Path(__file__).resolve()
WAREHOUSE_ROOT = SCRIPT_PATH.parent.parent
REPO_ROOT = WAREHOUSE_ROOT.parent
AVATAR_DIR = WAREHOUSE_ROOT / "avatars"
ROLE_DIR = WAREHOUSE_ROOT / "roles"
SKILL_DIR = WAREHOUSE_ROOT / "skills"


PROCESS_RE = re.compile(r"_warehouse/processes/([A-Za-z0-9_-]+)\.md")
WORKFLOW_RE = re.compile(r"_warehouse/workflows/([A-Za-z0-9_-]+)\.md")
TOOL_RE = re.compile(r"_warehouse/tools/([A-Za-z0-9_./-]+)")


@dataclass
class AssetAudit:
    asset_id: str
    asset_type: str
    path: str
    readiness_score: int
    licence_state: str
    kb_linked: bool
    kb_exists: bool
    ratification_pending: bool
    skill_count: int
    valid_skill_count: int
    process_count: int
    workflow_count: int
    tool_count: int
    has_authority: bool
    has_identity_scope: bool
    has_evidence_contract: bool
    has_renewal_trigger: bool
    counterpart_exists: bool
    missing_controls: List[str]


def normalize_id(value: str) -> str:
    text = value.strip().lower()
    text = text.replace("-", "_").replace(" ", "_")
    text = re.sub(r"_role$", "", text)
    text = re.sub(r"[^a-z0-9_]+", "", text)
    return text


def read_markdown(path: Path) -> Tuple[Dict[str, object], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}, text

    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text

    frontmatter_text = parts[1]
    body = parts[2]
    data: Dict[str, object] = {}
    current_key: str | None = None

    for raw_line in frontmatter_text.splitlines():
        line = raw_line.rstrip()
        if not line.strip():
            continue

        list_match = re.match(r"^\s*-\s+(.*)$", line)
        if list_match and current_key:
            data.setdefault(current_key, [])
            value = list_match.group(1).strip()
            if isinstance(data[current_key], list):
                data[current_key].append(value)
            continue

        key_match = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", line)
        if not key_match:
            current_key = None
            continue

        key = key_match.group(1)
        value = key_match.group(2).strip()
        current_key = key

        if not value:
            data[key] = []
            continue

        data[key] = value

    return data, body


def resolve_repo_path(value: str) -> Path:
    cleaned = value.strip().strip('"').strip("'")
    # Frontmatter often explains a shared/interim source after the path. The explanation is
    # metadata, not part of the filesystem path.
    cleaned = re.split(r"\s+\(", cleaned, maxsplit=1)[0].strip()
    cleaned = cleaned.replace("\\", "/")
    if cleaned.lower().startswith("genesis_holdings/"):
        cleaned = cleaned.split("/", 1)[1]
    return REPO_ROOT / cleaned


def collect_assets(base_dir: Path, asset_type: str) -> List[Tuple[Path, Dict[str, object], str]]:
    assets: List[Tuple[Path, Dict[str, object], str]] = []
    for path in sorted(base_dir.glob("*.md")):
        if path.name == "CONTEXT.md":
            continue
        frontmatter, body = read_markdown(path)
        assets.append((path, frontmatter, body))
    return assets


def counterpart_index() -> Tuple[set[str], set[str]]:
    avatar_ids = {normalize_id(path.stem) for path in AVATAR_DIR.glob("*.md") if path.name != "CONTEXT.md"}
    role_ids = {normalize_id(path.stem) for path in ROLE_DIR.glob("*.md") if path.name != "CONTEXT.md"}
    return avatar_ids, role_ids


def first_nonempty(frontmatter: Dict[str, object], *keys: str) -> str:
    for key in keys:
        value = frontmatter.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def find_skills(frontmatter: Dict[str, object]) -> List[str]:
    skills: List[str] = []
    for key, value in frontmatter.items():
        if not key.startswith("skills"):
            continue
        if isinstance(value, list):
            skills.extend(item for item in value if isinstance(item, str))
        elif isinstance(value, str) and value:
            skills.append(value)
    return skills


def find_processes(body: str) -> List[str]:
    return _linked_existing(body, PROCESS_RE, WAREHOUSE_ROOT / "processes")


def find_workflows(body: str) -> List[str]:
    return _linked_existing(body, WORKFLOW_RE, WAREHOUSE_ROOT / "workflows")


BARE_TOOL_RE = re.compile(r"`tools/([A-Za-z0-9_./-]+)`")


def find_tools(body: str) -> List[str]:
    """Tool/runtime surfaces cited by this asset that RESOLVE ON DISK.

    Widened 2026-08-18 (Guardian-approved) to the same rule already applied to process
    and workflow links: tolerant of citation FORMAT, strict about citation TRUTH.
    Accepts a full `_warehouse/tools/x` path or a bare `tools/x` in backticks, then
    keeps only what exists. Previously a full path to a non-existent tool counted and a
    bare path to a real one did not — the wrong way round.

    Verified across all 84 assets on the day of the change: one asset (security_auditor)
    used the bare form, all three of its cited tools exist, and no asset lost a tool it
    legitimately had.
    """
    tools_dir = WAREHOUSE_ROOT / "tools"
    cleaned, seen = [], set()
    for match in list(TOOL_RE.finditer(body)) + list(BARE_TOOL_RE.finditer(body)):
        tool = match.group(1).rstrip("`.,)")
        if tool and tool not in seen:
            seen.add(tool)
            cleaned.append(tool)
    return sorted(t for t in cleaned if (tools_dir / t.rstrip("/")).exists())


AUTONOMY_PHRASES = (
    "can act autonomously", "can decide without escalation",
    "can do without escalation", "acts without escalation",
    "may act without escalation", "no escalation required",
    "without escalation:", "decides alone",
)
ESCALATION_PHRASES = (
    "must escalate", "must surface", "escalates to", "escalate to",
    "refer upward", "raises to guardian",
)
PROHIBITION_PHRASES = (
    "cannot decide", "must not decide", "cannot:", "must not:",
    "may not", "never permitted", "is not authorised to", "does not decide",
)


def authority_limbs(body: str) -> Dict[str, bool]:
    """Which of the three authority limbs the asset states. All three are required.

    Widened 2026-08-18 (Guardian-approved). The triad requirement is unchanged and
    non-negotiable; only the accepted WORDING is broader. `security_auditor` stated all
    three boundaries and was scored BLOCKED — and refused at GAOT-1 dispatch — because
    it wrote "Can do without escalation" rather than the literal "can act autonomously".
    See _warehouse/processes/instrument-validity-protocol.md.
    """
    lower = body.lower()
    return {
        "autonomy": any(x in lower for x in AUTONOMY_PHRASES),
        "escalation": any(x in lower for x in ESCALATION_PHRASES),
        "prohibition": any(x in lower for x in PROHIBITION_PHRASES),
    }


BARE_MD_RE = re.compile(r"`([A-Za-z0-9_-]+)\.md`")


def _linked_existing(body: str, full_re: "re.Pattern[str]", directory: Path) -> List[str]:
    """Names cited by this asset that RESOLVE ON DISK in `directory`.

    Accepts both a full `_warehouse/<kind>/name.md` path and a bare `name.md` in
    backticks, then keeps only those that exist. This is deliberately more permissive
    about format and STRICTER about substance: before this change a full path to a
    non-existent file counted as a link. Verified 2026-08-18 across all 84 assets —
    300 cited links, none broken — so no asset loses a link it legitimately had.
    """
    names, seen = [], set()
    for name in list(full_re.findall(body)) + BARE_MD_RE.findall(body):
        if name not in seen:
            seen.add(name)
            names.append(name)
    return sorted(n for n in names if (directory / f"{n}.md").is_file())


def has_authority_contract(body: str) -> bool:
    return all(authority_limbs(body).values())


def has_identity_scope(frontmatter: Dict[str, object], body: str) -> bool:
    lower = body.lower()
    has_frontmatter = bool(first_nonempty(frontmatter, "role", "scope", "stage"))
    has_body = "## identity" in lower or "## role" in lower or "## role & authority" in lower
    return has_frontmatter and has_body


def has_evidence_contract(body: str) -> bool:
    lower = body.lower()
    evidence_keywords = [
        "audit",
        "verification",
        "verify",
        "provenance",
        "evidence",
        "test",
        "output",
        "review gate",
        "decision log",
    ]
    hits = sum(1 for keyword in evidence_keywords if keyword in lower)
    return hits >= 2


def has_renewal_trigger(body: str) -> bool:
    lower = body.lower()
    renewal_keywords = [
        "renewal",
        "re-cert",
        "recert",
        "re-audit",
        "drift",
        "trigger",
        "scope expansion",
        "model",
    ]
    hits = sum(1 for keyword in renewal_keywords if keyword in lower)
    return hits >= 2


def evaluate_asset(
    path: Path,
    asset_type: str,
    frontmatter: Dict[str, object],
    body: str,
    avatar_ids: set[str],
    role_ids: set[str],
) -> AssetAudit:
    asset_id = normalize_id(first_nonempty(frontmatter, "name") or path.stem)
    kb_value = first_nonempty(frontmatter, "kb")
    kb_linked = bool(kb_value)
    kb_exists = resolve_repo_path(kb_value).exists() if kb_linked else False
    status = first_nonempty(frontmatter, "status").lower()
    ratification_pending = "pending guardian ratification" in status or "pending ratification" in status

    skills = find_skills(frontmatter)
    valid_skill_count = sum(1 for skill in skills if (SKILL_DIR / skill).exists())
    processes = find_processes(body)
    workflows = find_workflows(body)
    tools = find_tools(body)

    authority = has_authority_contract(body)
    identity_scope = has_identity_scope(frontmatter, body)
    evidence = has_evidence_contract(body)
    renewal = has_renewal_trigger(body)

    if asset_type == "avatar":
        counterpart_exists = asset_id in role_ids
    else:
        counterpart_exists = asset_id in avatar_ids

    checks = {
        "source_integrity": bool(first_nonempty(frontmatter, "warehouse", "version")),
        "identity_scope": identity_scope,
        "authority": authority,
        "kb": kb_linked and kb_exists,
        "skills": len(skills) > 0,
        "processes": len(processes) > 0,
        "workflows": len(workflows) > 0,
        "tools": len(tools) > 0,
        "evidence": evidence,
        "renewal": renewal,
    }

    readiness_score = int(round(sum(10 for passed in checks.values() if passed)))

    missing_controls: List[str] = []
    if not checks["authority"]:
        missing_controls.append("authority envelope")
    if not checks["kb"]:
        missing_controls.append("KB contract")
    if ratification_pending:
        missing_controls.append("Guardian ratification")
    if not checks["skills"]:
        missing_controls.append("skill contract")
    if not checks["processes"]:
        missing_controls.append("process links")
    if not checks["workflows"]:
        missing_controls.append("workflow links")
    if not checks["tools"]:
        missing_controls.append("tool/runtime links")
    if not checks["evidence"]:
        missing_controls.append("evidence contract")
    if not checks["renewal"]:
        missing_controls.append("renewal triggers")
    if not counterpart_exists:
        missing_controls.append("counterpart role/avatar")

    if not authority or not checks["source_integrity"]:
        licence_state = "BLOCKED"
    elif (
        not ratification_pending
        and all(checks[key] for key in ["authority", "kb", "skills", "processes", "workflows", "tools", "evidence"])
        and readiness_score >= 85
    ):
        licence_state = "FULL"
    elif readiness_score >= 60 and authority and (checks["kb"] or checks["skills"]):
        licence_state = "CONDITIONAL"
    else:
        licence_state = "DRAFT"

    return AssetAudit(
        asset_id=asset_id,
        asset_type=asset_type,
        path=str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
        readiness_score=readiness_score,
        licence_state=licence_state,
        kb_linked=kb_linked,
        kb_exists=kb_exists,
        ratification_pending=ratification_pending,
        skill_count=len(skills),
        valid_skill_count=valid_skill_count,
        process_count=len(processes),
        workflow_count=len(workflows),
        tool_count=len(tools),
        has_authority=authority,
        has_identity_scope=identity_scope,
        has_evidence_contract=evidence,
        has_renewal_trigger=renewal,
        counterpart_exists=counterpart_exists,
        missing_controls=missing_controls,
    )


def build_report() -> Dict[str, object]:
    avatar_ids, role_ids = counterpart_index()
    audits: List[AssetAudit] = []

    for path, frontmatter, body in collect_assets(AVATAR_DIR, "avatar"):
        audits.append(evaluate_asset(path, "avatar", frontmatter, body, avatar_ids, role_ids))

    for path, frontmatter, body in collect_assets(ROLE_DIR, "role"):
        audits.append(evaluate_asset(path, "role", frontmatter, body, avatar_ids, role_ids))

    audits.sort(key=lambda item: (-item.readiness_score, item.asset_type, item.asset_id))

    by_state: Dict[str, int] = {}
    for audit in audits:
        by_state[audit.licence_state] = by_state.get(audit.licence_state, 0) + 1

    top_gap_counts: Dict[str, int] = {}
    for audit in audits:
        for gap in audit.missing_controls:
            top_gap_counts[gap] = top_gap_counts.get(gap, 0) + 1

    top_gaps = sorted(top_gap_counts.items(), key=lambda item: (-item[1], item[0]))

    return {
        "warehouse_root": str(WAREHOUSE_ROOT),
        "asset_count": len(audits),
        "avatars_scanned": sum(1 for audit in audits if audit.asset_type == "avatar"),
        "roles_scanned": sum(1 for audit in audits if audit.asset_type == "role"),
        "licence_state_counts": by_state,
        "top_gaps": top_gaps,
        "assets": [asdict(audit) for audit in audits],
    }


def print_human_report(report: Dict[str, object]) -> None:
    print("ROLE HARNESS AUDIT")
    print(f"warehouse: {report['warehouse_root']}")
    print(
        f"assets scanned: {report['asset_count']} "
        f"(avatars={report['avatars_scanned']}, roles={report['roles_scanned']})"
    )

    state_counts = ", ".join(
        f"{state}={count}" for state, count in sorted(report["licence_state_counts"].items())
    )
    print(f"licence states: {state_counts or 'none'}")

    top_gaps = report["top_gaps"][:8]
    if top_gaps:
        print("\nTop gaps:")
        for gap, count in top_gaps:
            print(f"- {gap}: {count}")

    print("\nAsset summary:")
    for asset in report["assets"]:
        gaps = ", ".join(asset["missing_controls"][:3]) or "none"
        print(
            f"- {asset['asset_id']} [{asset['asset_type']}] "
            f"score={asset['readiness_score']} state={asset['licence_state']} "
            f"kb={int(asset['kb_exists'])} skills={asset['skill_count']} "
            f"proc={asset['process_count']} wf={asset['workflow_count']} "
            f"tools={asset['tool_count']} gaps={gaps}"
        )


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description="Audit Genesis role harness certifiability.")
    parser.add_argument("--json", action="store_true", help="Emit the report as JSON.")
    args = parser.parse_args(argv)

    report = build_report()
    if args.json:
        json.dump(report, sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        print_human_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
