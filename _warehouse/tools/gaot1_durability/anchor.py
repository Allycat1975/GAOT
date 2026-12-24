#!/usr/bin/env python3
"""anchor.py — anchor a run's head hash OUTSIDE the ledger file.

## Why this exists

A hash chain can only vouch for the **prefix present**. Delete the tail and every
surviving link still verifies, `has_run_end()` returns False, and a finished run looks
resumable — proved in ADVERSARIAL_REVIEW_2026-10-27 §2. The chain cannot detect its own
truncation, because the evidence of length lives in the file being truncated.

The anchor is the second witness: a `(seq, head_hash)` pair persisted **outside the run
directory**, so a truncated or extended ledger disagrees with something it cannot edit.
Verification therefore requires two facts, not one:

    len(entries) == anchor.seq            # the ledger is the length it was when anchored
    entries[-1].entry_hash == anchor.head # the tail is the tail that was anchored

## The two implementations, and why the difference is the whole point

    LocalAnchor     a file on this machine. Witness "local-only", on_chain=False.
                    Defeats tail-deletion by anything that only rewrites the run
                    directory. Does NOT defeat an attacker with write access to the
                    anchor file, and is NOT an external witness. Labelled as such in
                    every record it emits — a local file must never read as on-chain.

    CanisterAnchor  ICP, approved by the Guardian 2026-10-27
                    (root-of-trust-chain-plus-provider-2026-10-27) as the load-bearing
                    witness. NOT DEPLOYED. Every call raises NotConfigured, because a
                    stub that fabricated a plausible hash would be worse than no anchor:
                    it would make a local run look externally attested.

Ruling reference: the canister proves *this record existed, unaltered, at this point in
the chain* — not that the work was good. Provenance, not truth.
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

WITNESS_LOCAL = "local-only"
WITNESS_CANISTER = "ic-canister"
KIND_LOCAL = "local-file"
KIND_CANISTER = "ic-canister"

PHASE_START = "run_start"
PHASE_END = "run_end"

# Named refusals. An anchor finding is never reported as a bare boolean.
ANCHOR_ABSENT = "anchor_absent"
ANCHOR_MISMATCH = "anchor_mismatch"
ANCHOR_FOREIGN = "anchor_foreign"
ANCHOR_PREFIX_ONLY = "anchor_prefix_only"

ANCHOR_PATH_ENV = "GAOT_ANCHOR_PATH"
ANCHOR_CANISTER_ENV = "GAOT_ANCHOR_CANISTER"


class NotConfigured(Exception):
    """Raised by an anchor that is approved but not deployed."""


class AnchorMisplaced(Exception):
    """Raised when an anchor would be stored inside the directory it is meant to bind."""


class AnchorConflict(Exception):
    """Raised when two different heads are published for the same run and phase."""


# ---------------------------------------------------------------------------
# Records and verdicts
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AnchorRecord:
    """One published anchor. `witness` and `on_chain` are declarations, not hopes."""

    run_id: str
    seq: int
    head_hash: str
    published_at: str
    witness: str
    on_chain: bool
    phase: str = PHASE_END
    certified: bool = False
    kind: str = KIND_LOCAL

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "seq": self.seq,
            "head_hash": self.head_hash,
            "published_at": self.published_at,
            "witness": self.witness,
            "on_chain": self.on_chain,
            "phase": self.phase,
            "certified": self.certified,
            "kind": self.kind,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "AnchorRecord":
        return cls(
            run_id=d["run_id"],
            seq=int(d["seq"]),
            head_hash=d["head_hash"],
            published_at=d.get("published_at", ""),
            witness=d.get("witness", "unknown"),
            on_chain=bool(d.get("on_chain", False)),
            phase=d.get("phase", PHASE_END),
            certified=bool(d.get("certified", False)),
            kind=d.get("kind", KIND_LOCAL),
        )


@dataclass(frozen=True)
class AnchorVerdict:
    """Result of comparing a ledger to its anchor. `ok` is never the whole story."""

    ok: bool
    refusal: Optional[str]
    record: Optional[AnchorRecord] = None
    detail: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "refusal": self.refusal,
            "record": self.record.to_dict() if self.record else None,
            "detail": self.detail,
        }


# ---------------------------------------------------------------------------
# The interface
# ---------------------------------------------------------------------------


class Anchor(ABC):
    """Publish and fetch a run's `(seq, head_hash)` outside the run directory."""

    witness: str = "unknown"
    on_chain: bool = False
    certified: bool = False

    @abstractmethod
    def publish(self, run_id: str, seq: int, head_hash: str, *, phase: str = PHASE_END) -> AnchorRecord:
        """Persist the head of a run. Must not invent a hash it was not given."""

    @abstractmethod
    def fetch(self, run_id: str, *, phase: Optional[str] = None) -> Optional[AnchorRecord]:
        """Return the last published record for a run, or None."""

    def describe(self) -> Dict[str, Any]:
        return {"witness": self.witness, "on_chain": self.on_chain,
                "certified": self.certified, "class": type(self).__name__}


class LocalAnchor(Anchor):
    """A file outside the run directory. LOCAL ONLY — it is not a third party.

    Labelled honestly: every record it writes carries witness="local-only" and
    on_chain=False. It stops a ledger-only truncation; it does not stop an attacker who
    can write this file, and it is not evidence to anyone who does not trust this host.
    """

    witness = WITNESS_LOCAL
    on_chain = False

    def __init__(self, path: Path | str, run_dir: Optional[Path | str] = None):
        self.path = Path(path).expanduser()
        if run_dir is not None:
            rd = Path(run_dir).expanduser().resolve()
            try:
                inside = self.path.resolve().is_relative_to(rd)
            except (OSError, ValueError):
                inside = False
            if inside:
                raise AnchorMisplaced(
                    f"anchor_inside_run_dir: {self.path} is inside {rd}. An anchor stored "
                    "beside the ledger it binds is truncated by the same edit and proves nothing."
                )
        self.run_dir = Path(run_dir) if run_dir is not None else None
        self.path.parent.mkdir(parents=True, exist_ok=True)

    # -- io ---------------------------------------------------------------
    def _read(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        out: List[Dict[str, Any]] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                break           # torn final append: report nothing beyond it
        return out

    def publish(self, run_id: str, seq: int, head_hash: str, *,
                phase: str = PHASE_END) -> AnchorRecord:
        if not isinstance(head_hash, str) or len(head_hash) != 64:
            raise ValueError(f"head_hash must be 64 hex chars, got {head_hash!r}")
        for rec in self._read():
            if rec.get("run_id") == run_id and rec.get("phase", PHASE_END) == phase:
                if int(rec["seq"]) != int(seq) or rec["head_hash"] != head_hash:
                    raise AnchorConflict(
                        f"run {run_id} already anchored {phase} at seq={rec['seq']} "
                        f"head={rec['head_hash'][:12]}…; refusing to publish "
                        f"seq={seq} head={head_hash[:12]}… (a second, different head for the "
                        "same run and phase is a fork, not a retry)"
                    )
                return AnchorRecord.from_dict(rec)      # idempotent re-publish
        record = AnchorRecord(
            run_id=run_id,
            seq=int(seq),
            head_hash=head_hash,
            published_at=datetime.now(timezone.utc).isoformat(),
            witness=self.witness,
            on_chain=False,
            phase=phase,
            certified=False,
            kind=KIND_LOCAL,
        )
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record.to_dict(), sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())
        return record

    def fetch(self, run_id: str, *, phase: Optional[str] = None) -> Optional[AnchorRecord]:
        found: Optional[AnchorRecord] = None
        for rec in self._read():
            if rec.get("run_id") != run_id:
                continue
            if phase is not None and rec.get("phase", PHASE_END) != phase:
                continue
            found = AnchorRecord.from_dict(rec)
        return found

    def history(self, run_id: str) -> List[AnchorRecord]:
        return [AnchorRecord.from_dict(r) for r in self._read() if r.get("run_id") == run_id]


class CanisterAnchor(Anchor):
    """ICP canister anchor — APPROVED, NOT DEPLOYED. Every call raises NotConfigured.

    The interface is here so the call sites and the verifier path can be built and
    tested against a real shape. The implementation is deliberately absent: ICP is
    approved by ruling root-of-trust-chain-plus-provider-2026-10-27 but no canister
    exists, and a stub returning a plausible hash would launder a local run into an
    externally attested one.
    """

    witness = WITNESS_CANISTER
    on_chain = True
    certified = False            # no certified response without a deployed canister

    def __init__(self, canister_id: Optional[str] = None, *,
                 gateway: Optional[str] = None, root_key: Optional[str] = None):
        self.canister_id = canister_id or os.environ.get(ANCHOR_CANISTER_ENV)
        self.gateway = gateway
        self.root_key = root_key

    def _refuse(self, op: str) -> None:
        raise NotConfigured(
            f"CanisterAnchor.{op}: the ICP anchor is not deployed. "
            "The Guardian approved an on-chain head anchor "
            "(ruling root-of-trust-chain-plus-provider-2026-10-27), but no canister exists "
            "yet, no canister id is configured, and this build has no certification check. "
            "Publishing or fetching here would fabricate an external witness. "
            "Use LocalAnchor (witness=local-only, on_chain=False) and read its label."
        )

    def publish(self, run_id: str, seq: int, head_hash: str, *,
                phase: str = PHASE_END) -> AnchorRecord:
        self._refuse("publish")

    def fetch(self, run_id: str, *, phase: Optional[str] = None) -> Optional[AnchorRecord]:
        self._refuse("fetch")


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------


def _pairs(entries: Iterable[Any]) -> List[tuple]:
    out = []
    for e in entries:
        if isinstance(e, tuple):
            out.append((int(e[0]), str(e[1])))
        else:
            out.append((int(e.seq), str(e.entry_hash)))
    return out


def verify_anchor(run_id: str, entries: Iterable[Any],
                  record: Optional[AnchorRecord]) -> AnchorVerdict:
    """The ledger must BE the anchored prefix: same length, same tail hash.

    Both facts are required. Length alone lets a rewritten tail pass; the head hash alone
    lets entries be deleted from the middle as long as the last one is reproduced.
    """
    pairs = _pairs(entries)
    if record is None:
        return AnchorVerdict(
            ok=False, refusal=ANCHOR_ABSENT, record=None,
            detail={"run_id": run_id, "entries": len(pairs),
                    "why": "no anchor record for this run; the ledger's length and tail are "
                           "vouched for by nothing outside the file"},
        )
    if record.run_id != run_id:
        return AnchorVerdict(
            ok=False, refusal=ANCHOR_FOREIGN, record=record,
            detail={"run_id": run_id, "anchor_run_id": record.run_id},
        )
    observed_seq = len(pairs)
    observed_head = pairs[-1][1] if pairs else None
    if observed_seq != record.seq:
        return AnchorVerdict(
            ok=False, refusal=ANCHOR_MISMATCH, record=record,
            detail={"anchored_seq": record.seq, "observed_seq": observed_seq,
                    "anchored_head": record.head_hash, "observed_head": observed_head,
                    "why": "the ledger is not the length it was when anchored — entries "
                           "were removed or appended after the anchor"},
        )
    if observed_head != record.head_hash:
        return AnchorVerdict(
            ok=False, refusal=ANCHOR_MISMATCH, record=record,
            detail={"anchored_seq": record.seq, "observed_seq": observed_seq,
                    "anchored_head": record.head_hash, "observed_head": observed_head,
                    "why": "the tail hash differs from the anchored head"},
        )
    return AnchorVerdict(ok=True, refusal=None, record=record,
                         detail={"anchored_seq": record.seq, "observed_seq": observed_seq,
                                 "phase": record.phase, "witness": record.witness,
                                 "on_chain": record.on_chain})


def default_anchor() -> Optional[Anchor]:
    """Anchor from the environment, or None. Never silently invents one."""
    if os.environ.get(ANCHOR_CANISTER_ENV):
        return CanisterAnchor()
    path = os.environ.get(ANCHOR_PATH_ENV)
    if path:
        return LocalAnchor(path)
    return None
