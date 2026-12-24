"""Create explicit, hash-bound local approval manifests for cloud harvest conversion."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path


def create_export_approval(queue_file: Path, *, reviewer: str, approve: bool) -> dict:
    if not approve or not reviewer.strip():
        raise PermissionError("an explicit reviewer and approval flag are required")
    queue_file = queue_file.resolve()
    if not queue_file.exists() or queue_file.suffix.lower() != ".md":
        raise FileNotFoundError(f"queue markdown file not found: {queue_file}")
    digest = hashlib.sha256(queue_file.read_bytes()).hexdigest()
    manifest_path = queue_file.with_suffix(queue_file.suffix + ".export-approved.json")
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        if existing.get("sha256") != digest:
            raise ValueError("existing export approval hash does not match queue file")
        return existing
    manifest = {
        "approved": True,
        "approved_by": reviewer.strip(),
        "approved_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "sha256": digest,
        "queue_file": str(queue_file),
        "scope": "bounded harvest conversion; sanitisation still required",
    }
    temporary = manifest_path.with_suffix(manifest_path.suffix + ".tmp")
    temporary.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(manifest_path)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a hash-bound export approval manifest")
    parser.add_argument("queue_file", type=Path)
    parser.add_argument("--approve", action="store_true")
    parser.add_argument("--reviewer", required=True)
    args = parser.parse_args()
    print(json.dumps(create_export_approval(args.queue_file, reviewer=args.reviewer, approve=args.approve), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
