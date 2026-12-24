"""Independent ledger chain verification.

The kernel's ledger lives in ``gaot1_durability/durability.py`` (RunLedger). We do
NOT import it; we recompute exactly what it computes, from the same inputs:

    body       = json.dumps({"seq","ts_utc","kind","payload"},
                            sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    entry_hash = sha256((prev_hash + body).encode("utf-8")).hexdigest()
    genesis    = "0" * 64

Note the asymmetry the kernel itself relies on: the *line on disk* is written with
``sort_keys=True`` and default separators (spaces), while the *hash* is taken over
the compact canonical form. Re-hashing the file text would therefore fail on an
honest ledger; only recomputation from the parsed fields matches.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

LEDGER_FILENAME = "ledger.jsonl"
GENESIS_HASH = "0" * 64
REQUIRED_FIELDS = ("seq", "ts_utc", "kind", "payload", "prev_hash", "entry_hash")


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def canonical_fingerprint(obj: Any) -> str:
    """Same fingerprint durability.ResumeIndex.manifest_fingerprint produces."""
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def compute_entry_hash(prev_hash: str, seq: int, ts_utc: str, kind: str, payload: Any) -> str:
    body = canonical_json({"seq": seq, "ts_utc": ts_utc, "kind": kind, "payload": payload})
    return hashlib.sha256((prev_hash + body).encode("utf-8")).hexdigest()


def read_ledger(path: Path) -> dict:
    """Parse a ledger file. Returns entries plus torn-tail information."""
    raw = Path(path).read_bytes()
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    entries: list[dict] = []
    parse_error_index: int | None = None
    parse_error: str | None = None
    for index, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError as exc:
            parse_error_index = index
            parse_error = str(exc)
            break
        if not isinstance(data, dict) or any(key not in data for key in REQUIRED_FIELDS):
            parse_error_index = index
            parse_error = "entry is missing one of " + ", ".join(REQUIRED_FIELDS)
            break
        entries.append(data)

    # A torn final line is tolerated and reported, never silently swallowed
    # (durability.RunLedger._load_existing does the same).
    last_content_line = max((i for i, line in enumerate(lines, 1) if line.strip()), default=0)
    torn = parse_error_index is not None and parse_error_index == last_content_line
    return {
        "entries": entries,
        "tornTail": torn,
        "parseErrorIndex": None if torn else parse_error_index,
        "parseError": None if torn else parse_error,
        "rawLineCount": last_content_line,
    }


def verify_entries(entries: list[dict]) -> dict:
    """Recompute the hash chain. Returns chainValid, firstBreakSeq, seqContiguous."""
    prev_hash = GENESIS_HASH
    first_break_seq: int | None = None
    first_break_reason: str | None = None
    seq_break: int | None = None

    for position, entry in enumerate(entries, 1):
        expected = compute_entry_hash(
            prev_hash, entry["seq"], entry["ts_utc"], entry["kind"], entry["payload"]
        )
        if entry.get("entry_hash") != expected:
            first_break_seq = entry["seq"] if isinstance(entry["seq"], int) else position
            first_break_reason = "entry_hash does not match recomputed hash"
            break
        if entry.get("prev_hash") != prev_hash:
            first_break_seq = entry["seq"] if isinstance(entry["seq"], int) else position
            first_break_reason = "prev_hash does not match the previous entry_hash"
            break
        if seq_break is None:
            if not isinstance(entry["seq"], int) or entry["seq"] != position:
                seq_break = entry["seq"] if isinstance(entry["seq"], int) else position
        prev_hash = entry["entry_hash"]

    return {
        "chainValid": first_break_seq is None and first_break_reason is None,
        "firstBreakSeq": first_break_seq,
        "firstBreakReason": first_break_reason,
        "seqContiguous": seq_break is None,
        "seqBreakSeq": seq_break,
    }


def verify_ledger_file(path: Path) -> dict:
    """Full verification report for one ledger.jsonl."""
    parsed = read_ledger(path)
    chain = verify_entries(parsed["entries"])
    kinds = [entry["kind"] for entry in parsed["entries"]]
    chain.update(
        {
            "entries": parsed["entries"],
            "entryCount": len(parsed["entries"]),
            "kinds": kinds,
            "runEndPresent": "run/end" in kinds,
            "runStartPresent": "run/start" in kinds,
            "tornTail": parsed["tornTail"],
            "parseErrorIndex": parsed["parseErrorIndex"],
            "parseError": parsed["parseError"],
        }
    )
    return chain
