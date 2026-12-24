"""Machine-readable owner routing for Genesis deliverables."""
from __future__ import annotations

import json
from pathlib import Path


REGISTRY = Path(__file__).resolve().parents[2] / "config" / "owner_routing.json"


def load_registry(root: Path | None = None) -> dict:
    path = (root or REGISTRY.parent.parent.parent) / "_warehouse/config/owner_routing.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("version") != 1 or not data.get("default_owner") or not data.get("routes"):
        raise ValueError("owner routing registry is missing required fields")
    return data


def route_path(root: Path, path: str, workspace_default: str | None = None) -> dict:
    registry = load_registry(root)
    normalised = "\\" + str(path).replace("/", "\\").strip("\\").lower() + "\\"
    matches = []
    for rule in registry["routes"]:
        for token in rule.get("contains", []):
            token = token.replace("/", "\\").lower()
            if token in normalised:
                matches.append((len(token), rule, token))
    owners = sorted({rule["owner"] for _, rule, _ in matches})
    if len(owners) > 1:
        return {
            "owner": None,
            "status": "ambiguous",
            "matched_rule": "ambiguous",
            "owners": owners,
            "matched_rules": sorted({rule["id"] for _, rule, _ in matches}),
            "evidence": "path matches multiple owner routes; dispatch must stop for explicit resolution",
        }
    if matches:
        _, rule, token = max(matches, key=lambda item: item[0])
        return {
            "owner": rule["owner"],
            "status": "matched",
            "matched_rule": rule["id"],
            "evidence": f"path contains registry token {token!r}",
        }
    return {
        "owner": workspace_default or registry["default_owner"],
        "status": "default",
        "matched_rule": "default",
        "evidence": "no more-specific registry rule matched",
    }


def dispatch_owner(route: dict, expected_owner: str | None = None) -> str:
    """Return an owner only when the registry result is dispatch-safe.

    The registry may retain a default owner for read/reporting compatibility, but a default
    must never silently instantiate an active CEO identity. A dispatcher must bind that default
    explicitly in its manifest (or use a specific matched route).
    """
    status = route.get("status")
    if status == "ambiguous":
        raise PermissionError("ambiguous owner route requires explicit owner")
    owner = route.get("owner")
    if not owner:
        raise PermissionError("owner route has no dispatch owner")
    if status == "default" and expected_owner != owner:
        raise PermissionError("default route requires an explicit owner")
    if expected_owner and expected_owner != owner:
        raise PermissionError("explicit owner does not match registry owner")
    return owner


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Resolve one Genesis path through the owner registry")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--path", required=True)
    parser.add_argument("--workspace-default")
    args = parser.parse_args()
    result = route_path(args.root, args.path, args.workspace_default)
    print(json.dumps(result, sort_keys=True))
    return 1 if result.get("status") == "ambiguous" else 0


if __name__ == "__main__":
    raise SystemExit(main())
