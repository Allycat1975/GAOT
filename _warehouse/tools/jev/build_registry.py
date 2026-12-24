#!/usr/bin/env python3
"""Generate `_warehouse/config/jev_candidates.json` from the Warehouse itself.

The point of generating rather than hand-writing the candidate set is that a classifier which
invents its own view of the organisation is a second source of truth. This script reads:

* `_warehouse/tools/role_harness_audit.py --json` — licence state, readiness, missing controls
* `_warehouse/avatars/*.md`, `_warehouse/roles/*_role.md` — skills tiers, role title, scope
* `_warehouse/skills/*/SKILL.md` — skill name, heading, documented status
* `_warehouse/config/owner_routing.json` — owner routes and the default owner
* `_warehouse/tools/gaot1/runs/*/manifest.json` — historical per-role outcomes, when present

It writes ONLY the JSON. It never edits an avatar, role, skill or run.

Honesty notes, repeated in the emitted file:
  * `health` for roles is the certification register's readiness/licence evidence, not a live
    runtime probe. `health_basis` says which.
  * `health` for engines is "entrypoint present and module compiles". That is syntax health,
    not runtime health, and is labelled as such.
  * `cost_hint` is a DECLARED relative posture (0 = free, 1 = expensive), not measured spend.
  * `success_rate` is only written when a completed GAOT run actually contains outcomes for
    that role. Otherwise it is null and the engine applies its declared unknown-prior.

Usage:
    python _warehouse/tools/jev/build_registry.py            # write
    python _warehouse/tools/jev/build_registry.py --check    # exit 1 if the file would change
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
WAREHOUSE = HERE.parents[1]
ROOT = WAREHOUSE.parent
AVATARS = WAREHOUSE / "avatars"
ROLES = WAREHOUSE / "roles"
SKILLS = WAREHOUSE / "skills"
AUDIT = WAREHOUSE / "tools" / "role_harness_audit.py"
OWNER_ROUTING = WAREHOUSE / "config" / "owner_routing.json"
GAOT_RUNS = WAREHOUSE / "tools" / "gaot1" / "runs"
OUT = WAREHOUSE / "config" / "jev_candidates.json"

EXCLUDED_STEMS = {"CONTEXT", "README", "KB_INDEX"}

STOP = set("""
a an and are as at be been by can for from has have how in into is it its may must not of on
or our should so than that the their them then there these this to was we were what when where
which while who why will with within without you your all any each every no nor own same
""".split())

# Declared engine postures. There is no engine registry in this repository yet, so these are
# hand-declared and say so. When one exists, this block is replaced by a read of it.
ENGINES = [
    {
        "id": "gaot_harness",
        "capabilities": ["execute", "dispatch", "work unit", "evidence", "ledger", "receipt",
                         "autonomous run", "role harness", "dry run"],
        "cost_hint": 0.55,
        "entrypoint": "_warehouse/tools/gaot1/runner.py",
        "summary": "GAOT-1 kernel: licensed role dispatch, write boundary, breakers, hash-chained ledger.",
    },
    {
        "id": "genie",
        "capabilities": ["environment", "operations", "work unit", "capability route",
                         "recommendation", "authority", "project", "receipt projection"],
        "cost_hint": 0.35,
        "entrypoint": "genie/services/jev_policy.py",
        "summary": "GENIE environment: capability routes, action authorities, receipt projections. Holds references, not canonical evidence.",
    },
]


def tokens(text: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", str(text).lower()) if len(w) >= 3 and w not in STOP]


def parse_frontmatter(path: Path) -> dict:
    """Minimal YAML-subset reader: top-level `key: value` and `key:` + `- item` lists.

    A full YAML dependency for six fields would be a larger surface than the problem. Anything
    it cannot parse is ignored rather than guessed, and the caller records the absence.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    data: dict = {}
    key = None
    for line in text[3:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.lstrip().startswith("- ") and key:
            data.setdefault(key, [])
            if isinstance(data[key], list):
                data[key].append(line.lstrip()[2:].strip().strip('"').strip("'"))
            continue
        match = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", line)
        if match:
            key = match.group(1)
            value = match.group(2).strip().strip('"').strip("'")
            data[key] = value if value else []
    return data


def audit_assets():
    proc = subprocess.run([sys.executable, str(AUDIT), "--json"],
                          capture_output=True, text=True, cwd=str(ROOT))
    if proc.returncode != 0:
        raise SystemExit(f"role_harness_audit.py failed ({proc.returncode}): {proc.stderr[:800]}")
    return json.loads(proc.stdout).get("assets", [])


def licence_by_id(assets) -> dict[str, list[tuple[str, str]]]:
    """asset_id -> every (asset_type, licence_state) seen. Mirrors GAOT's most-restrictive rule."""
    out: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for asset in assets:
        out[asset["asset_id"]].append((asset.get("asset_type", "?"), asset["licence_state"]))
    return dict(out)


def most_restrictive(entries) -> str:
    states = [state for _kind, state in entries]
    for candidate in ("BLOCKED", "CONDITIONAL", "UNKNOWN"):
        if candidate in states:
            return candidate
    return states[0] if states else "UNKNOWN"


def health_from_audit(entry: dict | None, licence_state: str) -> tuple[str, str]:
    if entry is None:
        return "unknown", "not_present_in_certification_register"
    missing = entry.get("missing_controls") or []
    if licence_state != "FULL":
        return "degraded", f"licence_state={licence_state} (ratification_pending={entry.get('ratification_pending')})"
    if missing:
        return "degraded", f"missing_controls={missing}"
    return "healthy", f"licence FULL, readiness_score={entry.get('readiness_score')}, no missing controls"


def role_success_rates() -> tuple[dict[str, float], dict[str, dict]]:
    """Historical per-role outcome rates from completed GAOT runs, if any exist.

    Only units that actually reached a worker count as samples: a licence refusal says nothing
    about the role's competence and must not be scored as a failure.
    """
    wins: dict[str, int] = Counter()
    totals: dict[str, int] = Counter()
    source: dict[str, dict] = {}
    for manifest_path in sorted(GAOT_RUNS.glob("*/manifest.json")):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for unit in manifest.get("units", []):
            role = unit.get("role")
            outcome = unit.get("outcome")
            if not role or outcome in {None, "dry_run_wiring", "refused_licence", "skipped_resume",
                                       "route_ambiguous", "route_refused", "control_mismatch"}:
                continue
            totals[role] += 1
            if outcome in {"completed_unaided", "waived", "escalated_and_resolved"}:
                wins[role] += 1
            source[role] = {"runs": source.get(role, {}).get("runs", 0) + 1,
                            "manifest": str(manifest_path.relative_to(ROOT)).replace("\\", "/")}
    rates = {role: round(wins[role] / totals[role], 4) for role in totals if totals[role]}
    return rates, source


def build() -> dict:
    assets = audit_assets()
    per_id = licence_by_id(assets)
    entry_by_id: dict[str, dict] = {}
    for asset in assets:
        # Prefer the avatar entry for readiness detail; the licence state is taken most-restrictive.
        entry_by_id.setdefault(asset["asset_id"], asset)

    success, success_source = role_success_rates()

    # ---- roles: union of avatars and role packages, keyed by the id GAOT dispatches
    by_id: dict[str, dict] = {}
    for path in sorted(AVATARS.glob("*.md")):
        if path.stem in EXCLUDED_STEMS:
            continue
        fm = parse_frontmatter(path)
        if not fm:
            # A directory-level CONTEXT.md or a stray note is not an avatar. Skipping it keeps
            # the candidate set honest: JEV must never offer a candidate the certifier cannot see.
            continue
        cid = path.stem
        by_id[cid] = {
            "id": cid,
            "kind": "avatar",
            "capabilities": [],
            "declared_by": [],
            "metadata": {
                "engine": "gaot_harness",
                "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                "role_title": fm.get("role") or "",
                "stage": fm.get("stage") or "",
                "scope": fm.get("scope") or "",
                "skills_tier1": fm.get("skills_tier1") or [],
                "skills_tier2": fm.get("skills_tier2") or [],
                "reports_to": fm.get("reports_to") or "",
                "scopes": [],
            },
        }
    for path in sorted(ROLES.glob("*_role.md")):
        fm = parse_frontmatter(path)
        cid = path.name[: -len("_role.md")]
        record = by_id.setdefault(cid, {
            "id": cid, "kind": "role", "capabilities": [], "declared_by": [],
            "metadata": {"engine": "gaot_harness", "scopes": []},
        })
        record["metadata"]["role_path"] = str(path.relative_to(ROOT)).replace("\\", "/")
        record["metadata"]["role_name"] = fm.get("role") or ""
        record["metadata"].setdefault("skills_tier1", fm.get("skills_tier1") or [])
        record["metadata"].setdefault("skills_tier2", fm.get("skills_tier2") or [])

    roles = []
    for cid, record in sorted(by_id.items()):
        entries = per_id.get(cid)
        state = most_restrictive(entries) if entries else "MISSING"
        health, basis = health_from_audit(entry_by_id.get(cid), state)
        meta = record["metadata"]
        caps = set()
        # Only fields that actually distinguish one role from another. `scope` and `stage` are
        # near-identical prose across every role package ("role-specific operating scope within
        # Genesis Holdings"), so including them gave every candidate the same tokens and flattened
        # the ranking into ties. A capability that every candidate has carries no information.
        for field in ("role_title", "role_name"):
            caps.update(tokens(meta.get(field) or ""))
        for skill in list(meta.get("skills_tier1") or []) + list(meta.get("skills_tier2") or []):
            caps.update(tokens(skill))
        identity = set(tokens(cid.replace("_", " "))) | set(tokens(meta.get("role_title") or ""))
        caps.update(identity)
        roles.append({
            "id": cid,
            "capabilities": sorted(caps),
            "identity_capabilities": sorted(identity),
            "health": health,
            "health_basis": basis,
            "cost_hint": 0.40,
            "cost_basis": "declared posture for a role dispatch; not measured spend",
            "authority_required": False,
            "licence_state": state,
            "availability": bool(entries),
            "success_rate": success.get(cid),
            "success_source": success_source.get(cid),
            "declared_by": [],
            "kind": record["kind"],
            "metadata": meta,
            "source_path": meta.get("path") or meta.get("role_path"),
        })

    # ---- skills
    skill_declared: dict[str, list[str]] = defaultdict(list)
    for role in roles:
        for skill in list(role["metadata"].get("skills_tier1") or []) + \
                     list(role["metadata"].get("skills_tier2") or []):
            skill_declared[skill].append(role["id"])

    skills = []
    skill_packages = sorted(p for p in SKILLS.iterdir() if p.is_dir() and p.name not in EXCLUDED_STEMS)
    for package in skill_packages:
        name = package.name
        main = package / "SKILL.md"
        if main.is_file():
            text = main.read_text(encoding="utf-8", errors="replace")
            source = main
            package_note = ""
        else:
            alternatives = sorted(package.glob("*.md"))
            if not alternatives:
                continue
            text = alternatives[0].read_text(encoding="utf-8", errors="replace")
            source = alternatives[0]
            package_note = (f"package has no SKILL.md; capabilities read from {source.name} "
                            f"({len(alternatives)} documents in this package)")
        heading = next((line.lstrip("# ").strip() for line in text.splitlines()
                        if line.startswith("## ")), "")
        status = "unknown"
        match = re.search(r"^###?\s*Status:\s*(.+)$", text, re.MULTILINE)
        if match:
            status = match.group(1).strip()
        else:
            fm_status = re.search(r"^status:\s*(.+)$", text[:400], re.MULTILINE)
            if fm_status:
                status = fm_status.group(1).strip()
        active = status.lower().startswith("active")
        body_counts = Counter(tokens(text[:8000]))
        body_caps = [word for word, count in body_counts.most_common(40)
                     if count >= 3 and len(word) >= 5][:10]
        caps = sorted(set(tokens(name.replace("-", " "))) | set(tokens(heading)) | set(body_caps))
        basis = (f"documented Status: {status}" if status != "unknown"
                 else "no Status line declared in SKILL.md")
        skills.append({
            "id": name,
            "capabilities": caps,
            "identity_capabilities": sorted(set(tokens(name.replace("-", " "))) | set(tokens(heading))),
            "health": "healthy" if active else "degraded",
            "health_basis": f"{basis}; {package_note}" if package_note else basis,
            "cost_hint": 0.15,
            "cost_basis": "declared load cost for a skill package; not measured spend",
            "authority_required": False,
            "licence_state": "FULL",
            "availability": True,
            "success_rate": None,
            "declared_by": sorted(set(skill_declared.get(name, []))),
            "metadata": {"path": str(source.relative_to(ROOT)).replace("\\", "/"),
                         "status": status, "heading": heading},
        })

    # ---- licence assets (mirror pool for gaot.licence_admission)
    licence_assets = []
    for asset in sorted(assets, key=lambda a: (a["asset_id"], a.get("asset_type", ""))):
        licence_assets.append({
            "id": f"{asset.get('asset_type', '?')}:{asset['asset_id']}",
            "capabilities": sorted(set(tokens(asset["asset_id"].replace("_", " ")))
                                  | {asset.get("asset_type", "")}),
            "identity_capabilities": sorted(set(tokens(asset["asset_id"].replace("_", " ")))
                                            | {asset.get("asset_type", "")}),
            "health": health_from_audit(asset, asset["licence_state"])[0],
            "health_basis": health_from_audit(asset, asset["licence_state"])[1],
            "cost_hint": 0.0,
            "authority_required": False,
            "licence_state": asset["licence_state"],
            "availability": True,
            "success_rate": None,
            "declared_by": [],
            "metadata": {
                "asset_id": asset["asset_id"],
                "asset_type": asset.get("asset_type"),
                "readiness_score": asset.get("readiness_score"),
                "ratification_pending": asset.get("ratification_pending"),
                "missing_controls": asset.get("missing_controls") or [],
                "path": asset.get("path"),
            },
        })

    # ---- owners (mirror pool for gaot.owner_route)
    routing = json.loads(OWNER_ROUTING.read_text(encoding="utf-8"))
    default_owner = routing["default_owner"]
    owner_caps: dict[str, list[str]] = defaultdict(list)
    owner_rules: dict[str, list[str]] = defaultdict(list)
    for rule in routing["routes"]:
        for token in rule.get("contains", []):
            owner_caps[rule["owner"]].extend(tokens(token))
            owner_rules[rule["owner"]].append(rule["id"])
    owners = []
    for owner in sorted(set(list(owner_caps) + [default_owner])):
        owners.append({
            "id": owner,
            "capabilities": sorted(set(owner_caps.get(owner, []))),
            "identity_capabilities": sorted(set(owner_caps.get(owner, []))),
            "health": "healthy",
            "health_basis": "registry entry present in owner_routing.json",
            "cost_hint": 0.0,
            "authority_required": False,
            "licence_state": "FULL",
            "availability": True,
            "success_rate": None,
            "declared_by": [],
            "metadata": {"rules": sorted(set(owner_rules.get(owner, []))),
                         "default": owner == default_owner},
        })

    # ---- engines
    engines = []
    for spec in ENGINES:
        entry = ROOT / spec["entrypoint"]
        compile_ok = False
        if entry.is_file() and entry.suffix == ".py":
            try:
                compile(entry.read_text(encoding="utf-8"), str(entry), "exec")
                compile_ok = True
            except SyntaxError:
                compile_ok = False
        engines.append({
            "id": spec["id"],
            "capabilities": spec["capabilities"],
            "identity_capabilities": sorted(set(tokens(spec["id"].replace("_", " ")))
                                            | set(tokens(spec.get("identity") or ""))),
            "health": "healthy" if entry.is_file() and compile_ok else
                      ("degraded" if entry.is_file() else "unknown"),
            "health_basis": ("entrypoint present and module compiles (syntax health, not runtime health)"
                             if compile_ok else "entrypoint missing or does not compile"),
            "cost_hint": spec["cost_hint"],
            "cost_basis": "declared relative cost posture; not measured spend",
            "authority_required": False,
            "licence_state": "FULL",
            "availability": entry.is_file(),
            "success_rate": None,
            "declared_by": [],
            "metadata": {"entrypoint": spec["entrypoint"], "summary": spec["summary"],
                         "engine": spec["id"]},
        })

    return {
        "version": 1,
        "classifier_version": "jev-rules-1.0.0",
        "generated_from": ["_warehouse/avatars/*.md", "_warehouse/roles/*_role.md",
                           "_warehouse/skills/*/SKILL.md",
                           "_warehouse/tools/role_harness_audit.py --json",
                           "_warehouse/config/owner_routing.json",
                           "_warehouse/tools/gaot1/runs/*/manifest.json"],
        "honesty": [
            "v1 is rule-based weighted scoring over this declared candidate set. Not a learned model.",
            "confidence is the top-two score margin, never a probability.",
            "health is derived evidence, not a live runtime probe; health_basis states which evidence.",
            "cost_hint and success_rate are declared postures; success_rate is null where no run exists.",
            "A candidate's capabilities are tokenised from Warehouse frontmatter and prose, not hand-labelled.",
        ],
        "counts": {"engines": len(engines), "roles": len(roles), "skills": len(skills),
                   "licence_assets": len(licence_assets), "owners": len(owners)},
        "engines": engines,
        "roles": roles,
        "skills": skills,
        "licence_assets": licence_assets,
        "owners": owners,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="compare without writing; exit 1 if the file would change")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()

    payload = build()
    text = json.dumps(payload, indent=2, sort_keys=False) + "\n"
    if args.check:
        current = args.out.read_text(encoding="utf-8") if args.out.exists() else ""
        if current != text:
            print(f"DRIFT: {args.out} does not match the Warehouse")
            return 1
        print(f"OK: {args.out} matches the Warehouse")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"wrote {args.out}  {payload['counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
