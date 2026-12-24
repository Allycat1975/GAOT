#!/usr/bin/env python3
"""durability.py — GAOT-1 durability layer v3: keyed chain, anchored head, declared limits.

Implements the no-deletion principle ratified on 2026-08-18:
  Nothing is deleted. Ever. Superseding, reverting, cleaning up and rolling back
  are done by MOVING, never by removing.
  (_warehouse/processes/no-deletion-principle.md)

This module removes nothing. All rollback operations move superseded files to a
quarantine root. The module proves its own compliance via assert_no_removal_calls().

## What v3 changes, and why (ADVERSARIAL_REVIEW_2026-10-27 §2, §11)

1. **The chain is keyed.** v2 hashed with plain SHA-256 over fields that all live in the
   file being edited, so a rewritten `unit/outcome` with every hash recomputed from genesis
   verified. v3 computes `entry_hash = HMAC-SHA256(KEY, prev_hash || body)` and compares
   with `hmac.compare_digest`. The key is resolved from OUTSIDE the run directory — the
   `GAOT_LEDGER_HMAC_KEY` env var, `GAOT_LEDGER_KEY_PATH`, or an explicit argument.
   A keyless chain still verifies, but only when the verifier says `legacy_ok=True`, and it
   is reported as `chain_unkeyed` — never accepted as if it were keyed.

   Honest limit, per the Guardian's ruling (root-of-trust-chain-plus-provider-2026-10-27):
   a key held on the same host is a speed bump, not a seal, because the process that writes
   the ledger can read the key. That is why HMAC is demoted and the anchor is the
   load-bearing second witness.

2. **The head is anchored.** A hash chain can only vouch for the prefix present; delete the
   tail and the prefix still verifies, so a finished run looked resumable. `anchor.py`
   persists `(seq, head_hash)` outside the run directory, and resume requires
   `len(entries) == anchored_seq` AND `entries[-1].entry_hash == anchored_head`.

3. **The manifest is bound.** `RunLedger.manifest_fingerprint()` exposes the fingerprint
   recorded at `run/start`, and the resume path requires it: unbound → `manifest_unbound`,
   different → `manifest_mismatch`.

4. **Capture limits are declared.** A refused capture is no longer a silent partial. The
   limits that applied, the values observed and the name of the breached limit are recorded
   in the ledger (`capture/limits`), because the Guardian's ruling is capture-always,
   restore-by-hand (rollback-capture-always-restore-manually-2026-08-18) — the behaviour is
   correct, the silence was not.

5. **A unit records intent before dispatch.** A resumed run can now say
   `interrupted_before_outcome` for a unit that has an intent and no outcome, instead of
   silently re-running it as though it had never started. This is intent-recording only: it
   does NOT checkpoint mid-unit effects, and a resumed unit whose effects are half applied
   must still be rolled back by hand from quarantine.
"""

from __future__ import annotations

import ast
import base64
import binascii
import collections
import functools
import hashlib
import hmac
import json
import math
import os
import shutil
import sys
import tempfile
import warnings
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import anchor as anchor_mod  # noqa: E402  (sibling module; it does not import durability)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

LEDGER_FILENAME = "ledger.jsonl"
MANIFEST_FILENAME = "MANIFEST.md"
MAX_FILES = 2000
MAX_TOTAL_BYTES = 64_000_000
MAX_FILE_BYTES = 8_000_000

CAPTURE_LIMIT_NAMES = ("max_files", "max_total_bytes", "max_file_bytes")

GENESIS_HASH = "0" * 64
HMAC_SCHEME = "hmac-sha256"
LEGACY_SCHEME = "sha256"

KEY_ENV = "GAOT_LEDGER_HMAC_KEY"             # hex- or base64-encoded key material
KEY_PATH_ENV = "GAOT_LEDGER_KEY_PATH"        # a key file OUTSIDE the run directory
LEGACY_ACCEPT_ENV = "GAOT_LEDGER_LEGACY_OK"  # explicit opt-in to accept an unkeyed chain
MIN_KEY_BYTES = 32

# key_id is a slow KDF over the key, not one hash of it. A bare `sha256(key)[:32]` printed
# on every entry is an offline password-check oracle for a human-chosen key: one hash per
# guess. PBKDF2 makes each guess cost the iteration count. (Review defect 6.)
KDF_NAME = "pbkdf2-hmac-sha256"
KDF_SALT = b"gaot-ledger-key-id-v1-salt"
KDF_ITERATIONS = 210_000
KDF_DKLEN = 16
# A text-supplied key must not be degenerate. This is a floor, not a strength guarantee:
# an English passphrase clears it, which is exactly why the KDF above matters.
MIN_KEY_ENTROPY_BITS = 3.0

# Clock rules for `ts_utc`. An authenticated-but-impossible timestamp is still a lie the
# chain vouches for, so the read path validates it. (Review defect 8.)
MAX_CLOCK_SKEW_SECONDS = 300

# Named refusals. A verdict is never a bare boolean, so a refusal can be reported.
CHAIN_TAMPERED = "chain_tampered"
CHAIN_UNKEYED = "chain_unkeyed"
CHAIN_KEY_MISSING = "chain_key_missing"
CHAIN_KEY_MISMATCH = "chain_key_mismatch"
CHAIN_MIXED_SCHEMES = "chain_mixed_schemes"
CHAIN_EMPTY = "chain_empty"
CHAIN_KEY_SCOPE_LOCAL = "chain_key_scope_local"
CHAIN_SCHEME_CHANGE_REFUSED = "chain_scheme_change_refused"
CHAIN_CORRUPT_MIDFILE = "chain_corrupt_midfile"
CHAIN_TIME_INVALID = "chain_time_invalid"
CHAIN_TIME_NONMONOTONIC = "chain_time_nonmonotonic"

# Key-material refusals (defects 4, 5, 6, 9d).
KEY_AMBIGUOUS_PATH = "key_ambiguous_path"
KEY_NOT_MATERIAL = "key_not_material"
KEY_LOW_ENTROPY = "key_low_entropy"
KEY_PATH_IS_DIRECTORY = "key_path_is_directory"
KEY_PATH_UNREADABLE = "key_path_unreadable"

RUN_ID_MISMATCH = "run_id_mismatch"
RESUME_RUN_START_ABSENT = "run_start_absent"
RESUME_MANIFEST_UNBOUND = "manifest_unbound"
RESUME_MANIFEST_MISMATCH = "manifest_mismatch"
RESUME_RUN_END_PRESENT = "run_end_present"

# `anchor_unchecked` is a REFUSAL, not a declaration: a resume with no anchor is a resume
# with no witness for length or tail. `accept_unanchored=True` is the only way past it, and
# it is recorded as an accepted risk. (Review defect 1.)
ANCHOR_UNCHECKED = "anchor_unchecked"
ANCHOR_UNCHECKED_ACCEPTED = "anchor_unchecked_accepted_risk"

# Outcomes that mean the unit's work is done and must not be re-run on resume. Declared,
# not implicit: an unknown outcome string is NOT treated as success, because doing so would
# silently skip work after a typo or a new failure class.
TERMINAL_SUCCESS_OUTCOMES = frozenset(
    {"completed_unaided", "waived", "escalated_and_resolved"}
)
TERMINAL_FAILURE_OUTCOMES = frozenset(
    {"provider_failure", "invalid_output_contract", "escalated_unanswered",
     "failed", "blocked", "admission_refused"}
)
INTERRUPTED_BEFORE_OUTCOME = "interrupted_before_outcome"

# Forbidden removal calls — the module must never invoke these.
FORBIDDEN_REMOVAL_CALLS = {
    "os.remove",
    "os.unlink",
    "Path.unlink",
    "os.rmdir",
    "os.removedirs",
    "shutil.rmtree",
    "tempfile.TemporaryDirectory",
}

_UNSET = object()

# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class UnsafeRestore(Exception):
    """Raised when a restore operation would be unsafe (e.g., empty capture)."""


class NotResumable(Exception):
    """Raised when a resume request cannot be satisfied.

    Refusing loudly matters more than resuming successfully: a resume onto changed work
    runs the wrong work and reports success.
    """


class LedgerError(Exception):
    """Raised for ledger integrity violations."""


class KeyPlacementError(Exception):
    """Raised when the HMAC key would live somewhere that makes it worthless.

    A key inside the run directory is rewritten by the same edit that forges the ledger, so
    it protects nothing. Refusal code: `key_inside_run_dir`.
    """


class SealedLedger(Exception):
    """Raised when an append is attempted after the run was anchored."""


# ---------------------------------------------------------------------------
# Canonical JSON / digest helpers
# ---------------------------------------------------------------------------


def canonical_json(obj: Any) -> str:
    """Serialize to canonical JSON (sorted keys, no spaces)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_hex(data: bytes) -> str:
    """SHA-256 hex digest."""
    return hashlib.sha256(data).hexdigest()


def hmac_sha256_hex(key: bytes, data: bytes) -> str:
    """HMAC-SHA256 hex digest — the keyed successor to sha256_hex for ledger entries."""
    return hmac.new(key, data, hashlib.sha256).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_ts(value: Any) -> Optional[datetime]:
    """Parse `ts_utc` as ISO-8601 WITH an explicit UTC offset, or None.

    `datetime.fromisoformat("9999-13-45T99:99:99+99:99")` raises, which is the point: an
    authenticated-but-impossible timestamp is a lie the chain vouches for. (Defect 8.)
    """
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed


def _time_problem(ts_value: Any, previous: Optional[datetime]) -> Optional[Dict[str, Any]]:
    """Name the clock defect in one entry, or None when it is acceptable.

    Three rules, all of them cheap and all of them on the READ path, because the writer is
    the party that would lie: parseable ISO-8601 with an offset, non-decreasing against the
    previous entry, and not in the future beyond MAX_CLOCK_SKEW_SECONDS.
    """
    parsed = _parse_ts(ts_value)
    if parsed is None:
        return {"refusal": CHAIN_TIME_INVALID,
                "why": "ts_utc is not ISO-8601 with an explicit UTC offset — an impossible "
                       "date, or no timezone at all, so no ordering can be derived from it"}
    if previous is not None and parsed < previous:
        return {"refusal": CHAIN_TIME_NONMONOTONIC,
                "previous_ts_utc": previous.isoformat(),
                "why": "ts_utc goes backwards: entries are appended, so their timestamps "
                       "cannot precede their own predecessor"}
    horizon = datetime.now(timezone.utc) + timedelta(seconds=MAX_CLOCK_SKEW_SECONDS)
    if parsed > horizon:
        return {"refusal": CHAIN_TIME_INVALID,
                "max_clock_skew_seconds": MAX_CLOCK_SKEW_SECONDS,
                "why": "ts_utc is in the future beyond the declared clock skew; a future "
                       "timestamp reorders the whole run and buys a resumed run work it "
                       "has not done"}
    return None


def _legacy_default(legacy_ok: Optional[bool]) -> bool:
    """`legacy_ok` defaults to False; an explicit env opt-in is the one migration lever."""
    if legacy_ok is None:
        return os.environ.get(LEGACY_ACCEPT_ENV) == "1"
    return bool(legacy_ok)


# ---------------------------------------------------------------------------
# Key resolution — outside the run directory, or not at all
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class KeyMaterial:
    """A resolved key. `key_id` identifies which key without disclosing it."""

    key: bytes
    scope: str                      # "env" | "explicit" | "external_file" | "repo_file"
    key_id: str
    path: Optional[Path] = None
    kdf: str = KDF_NAME
    kdf_iterations: int = KDF_ITERATIONS

    def describe(self) -> Dict[str, Any]:
        return {"key_id": self.key_id, "scope": self.scope,
                "path": str(self.path) if self.path else None,
                "bytes": len(self.key),
                "kdf": self.kdf, "kdf_iterations": self.kdf_iterations,
                "external": self.scope in ("env", "explicit", "external_file")}


@functools.lru_cache(maxsize=64)
def _key_id(key: bytes) -> str:
    """Identify the key by a SLOW KDF, never by one hash of the key (defect 6).

    `sha256("gaot-ledger-key-id:" + key)[:32]` published on every entry is a free offline
    password check: one hash per guess. Cached in-process because it is deliberately
    expensive (210k iterations) and the answer for a given key never changes.
    """
    return hashlib.pbkdf2_hmac("sha256", key, KDF_SALT, KDF_ITERATIONS, dklen=KDF_DKLEN).hex()


def _entropy_bits_per_byte(data: bytes) -> float:
    """Shannon entropy of the byte distribution — a floor check, not a strength proof."""
    if not data:
        return 0.0
    counts = collections.Counter(data)
    total = len(data)
    bits = -sum((c / total) * math.log2(c / total) for c in counts.values())
    return max(0.0, bits)


def _looks_like_a_path(text: str) -> bool:
    """True when a string is a filesystem path that was passed where material belongs.

    The review forged a chain by passing `key='C:/Users/x/ledger.key'`: hex-decoding failed
    and the 42-character PATH became the key. A path is not material, and this refuses it
    even when the file is absent. (Defect 5.)
    """
    if not text:
        return False
    if "/" in text or "\\" in text:
        return True
    try:
        if Path(text).exists():
            return True
    except (OSError, ValueError):
        pass
    return False


def _decode_material(text: str) -> bytes:
    """Key material is hex or base64 — not free text (defect 5)."""
    candidate = "".join(text.split())          # tolerate wrapped hex/base64 in a key file
    try:
        return bytes.fromhex(candidate)
    except ValueError:
        pass
    try:
        return base64.b64decode(candidate, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError(
            f"{KEY_NOT_MATERIAL}: key material must be hex or base64, got {len(text)} "
            "characters of neither. A passphrase is not key material: pass a hex/base64 "
            "encoding of a generated key (e.g. os.urandom(32).hex())."
        ) from None


def _parse_key(value: Any) -> bytes:
    """Parse key material. Refuses a path, refuses free text, refuses a degenerate key."""
    from_text = not isinstance(value, (bytes, bytearray))
    if isinstance(value, (bytes, bytearray)):
        key = bytes(value)
    else:
        text = str(value).strip()
        # ORDER MATTERS. Decode first: a base64 key legitimately contains "/", so sniffing
        # for a path before decoding refused real key material -- the same "control that
        # tests a spelling" mistake this whole review exists to remove. Only a string that
        # is NOT material can be a path, and then the path diagnostic is the useful error.
        try:
            key = _decode_material(text)
        except ValueError:
            if _looks_like_a_path(text):
                raise ValueError(
                    f"{KEY_AMBIGUOUS_PATH}: {text!r} looks like a filesystem path. Passing a "
                    "key file's PATH as `key=` would use the path string itself as the key. "
                    "Use `key_path=` for a file, or `key=` for hex/base64 material."
                ) from None
            raise
    if len(key) < MIN_KEY_BYTES:
        raise ValueError(
            f"key_too_short: {len(key)} bytes; HMAC-SHA256 needs at least {MIN_KEY_BYTES}"
        )
    if from_text:
        bits = _entropy_bits_per_byte(key)
        if bits < MIN_KEY_ENTROPY_BITS:
            raise ValueError(
                f"{KEY_LOW_ENTROPY}: text-supplied key material has {bits:.2f} bits/byte "
                f"(floor {MIN_KEY_ENTROPY_BITS}). A hex-encoded passphrase or a repeated "
                "byte is not a key: it is guessable, and a recovered key forges ledgers "
                "that verify as keyed. Use os.urandom(32).hex()."
            )
    return key


def _repo_root_for(path: Path) -> Optional[Path]:
    try:
        start = path.resolve()
    except OSError:
        return None
    for candidate in [start, *start.parents]:
        if (candidate / ".git").exists():
            return candidate
    return None


def _material_from_path(path: Path, run_dir: Optional[Path], *,
                        require_external_key: bool = False) -> KeyMaterial:
    path = path.expanduser()
    if run_dir is not None:
        try:
            inside = path.resolve().is_relative_to(Path(run_dir).resolve())
        except (OSError, ValueError):
            inside = False
        if inside:
            raise KeyPlacementError(
                f"key_inside_run_dir: {path} is inside the run directory {run_dir}. "
                "A key stored beside the ledger is rewritten by the same edit that forges "
                "it, so it is not a key. Put it outside the run directory."
            )
    if path.exists() and path.is_dir():
        raise KeyPlacementError(
            f"{KEY_PATH_IS_DIRECTORY}: key_path {path} is a directory, not a key file. "
            "Refusing before the OS raises IsADirectoryError/PermissionError and the "
            "reason is lost."
        )
    if not path.exists():
        raise KeyPlacementError(f"key_path_missing: {path} does not exist")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, PermissionError) as e:
        raise KeyPlacementError(
            f"{KEY_PATH_UNREADABLE}: key_path {path} could not be read "
            f"({type(e).__name__}: {e})"
        ) from None
    material = _parse_key(text)
    scope = "repo_file" if _repo_root_for(path) is not None else "external_file"
    if scope == "repo_file" and require_external_key:
        repo_root = _repo_root_for(path)
        raise KeyPlacementError(
            f"{CHAIN_KEY_SCOPE_LOCAL}: key {path} is inside the repository ({repo_root}). "
            "A repo-local key is inside the blast radius of every edit, commit and clone "
            "that touches the repository, so it is a speed bump on the same host, not a "
            "key. Move it outside the repo, or pass require_external_key=False to accept "
            "that explicitly."
        )
    return KeyMaterial(key=material, scope=scope, key_id=_key_id(material), path=path)


def resolve_key(key: Any = _UNSET, key_path: Optional[Path] = None, *,
                run_dir: Optional[Path] = None,
                require_external_key: bool = False) -> Optional[KeyMaterial]:
    """Resolve the ledger key: explicit material > explicit file > env key > env file.

    Returns None when no key is configured, which produces a LEGACY (unkeyed) chain that
    verification refuses unless the verifier explicitly says `legacy_ok=True`.

    `require_external_key` defaults to False HERE (this function is mechanical); the
    callers that write and verify ledgers default it to True. (Defect 4.)
    """
    if key is None:
        return None                                    # explicit: no key for this ledger
    if key is not _UNSET:
        material = _parse_key(key)
        return KeyMaterial(key=material, scope="explicit", key_id=_key_id(material))
    if key_path is not None:
        return _material_from_path(Path(key_path), run_dir,
                                   require_external_key=require_external_key)

    env_key = os.environ.get(KEY_ENV)
    if env_key:
        material = _parse_key(env_key)
        return KeyMaterial(key=material, scope="env", key_id=_key_id(material))

    env_path = os.environ.get(KEY_PATH_ENV)
    if env_path:
        return _material_from_path(Path(env_path), run_dir,
                                   require_external_key=require_external_key)
    return None


# ---------------------------------------------------------------------------
# Chain verdict
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ChainVerdict:
    """Outcome of verifying a ledger chain.

    `ok` says whether this verifier accepts the chain under its policy. `status` says what
    the chain IS, which is the part that must never be lost: an accepted legacy chain is
    `chain_unkeyed`, never `chain_keyed`.
    """

    ok: bool
    status: str                      # chain_keyed | chain_unkeyed | chain_mixed | chain_empty
    scheme: str                      # keyed | unkeyed | mixed | empty
    refusal: Optional[str]
    entries: int = 0
    key_id: Optional[str] = None
    key_scope: Optional[str] = None
    detail: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "status": self.status,
            "scheme": self.scheme,
            "refusal": self.refusal,
            "entries": self.entries,
            "key_id": self.key_id,
            "key_scope": self.key_scope,
            "detail": self.detail,
        }


# ---------------------------------------------------------------------------
# RunLedger — append-only, hash-chained JSONL
# ---------------------------------------------------------------------------


@dataclass
class LedgerEntry:
    seq: int
    ts_utc: str
    kind: str
    payload: Dict[str, Any]
    prev_hash: str
    entry_hash: str
    scheme: Optional[str] = LEGACY_SCHEME
    key_id: Optional[str] = None


class RunLedger:
    """Append-only JSONL ledger at run_dir/ledger.jsonl.

    Keyed entries hash as `HMAC-SHA256(key, prev_hash || body)`; legacy entries keep the v2
    `SHA-256(prev_hash || body)` so an existing ledger stays readable — and is reported as
    unkeyed. append() flushes and fsyncs on every write. There is no update, delete or
    truncate method, and append() refuses after `seal()`.
    """

    def __init__(self, run_dir: Path, key: Any = _UNSET,
                 key_path: Optional[Path] = None, *,
                 require_external_key: bool = True):
        self.run_dir = Path(run_dir)
        self.ledger_path = self.run_dir / LEDGER_FILENAME
        self.require_external_key = require_external_key
        self.key_material: Optional[KeyMaterial] = resolve_key(
            key, key_path, run_dir=self.run_dir,
            require_external_key=require_external_key,
        )
        self._entries: List[LedgerEntry] = []
        self._prev_hash = GENESIS_HASH
        self._sealed = False
        self._seal_reason = ""
        self._torn_tail: Optional[str] = None
        self._midfile_corruption: Optional[Dict[str, Any]] = None
        self._load_existing()

    # -- loading ----------------------------------------------------------
    def _read_lines(self) -> List[str]:
        if not self.ledger_path.exists():
            return []
        with open(self.ledger_path, "r", encoding="utf-8") as f:
            return f.readlines()

    def _parse_line(self, raw: str) -> LedgerEntry:
        data = json.loads(raw)
        return LedgerEntry(
            seq=data["seq"],
            ts_utc=data["ts_utc"],
            kind=data["kind"],
            payload=data["payload"],
            prev_hash=data["prev_hash"],
            entry_hash=data["entry_hash"],
            scheme=data.get("scheme", LEGACY_SCHEME),
            key_id=data.get("key_id"),
        )

    def _load_existing(self) -> None:
        """Load entries, tolerating a tear at EOF and NOTHING else.

        A single unparseable line with parseable content after it is a redaction, not a
        crash: it hides every entry after it while the prefix still verifies. That is
        `chain_corrupt_midfile` and a refusal. (Review defect 3.)
        """
        lines = self._read_lines()
        for index, raw in enumerate(lines):
            stripped = raw.strip()
            if not stripped:
                continue
            try:
                entry = self._parse_line(stripped)
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                after = [l for l in lines[index + 1:] if l.strip()]
                if after:
                    self._midfile_corruption = {
                        "line": index + 1, "raw": stripped[:120],
                        "entries_after": len(after),
                        "why": "an unparseable line with parseable content after it — "
                               "entries were hidden, not torn by a crash",
                    }
                else:
                    self._torn_tail = stripped
                return
            self._entries.append(entry)
            self._prev_hash = entry.entry_hash

    # -- sealing ----------------------------------------------------------
    def seal(self, reason: str = "the run was anchored to an external witness") -> None:
        """Make this ledger read-only for the rest of the process.

        The seal lives HERE, not only on the façade: `dur.ledger.append(...)` is a public
        path (runner.py uses it), and an entry written after the anchor silently moves the
        head past the anchored seq. (Review defect 7.)
        """
        self._sealed = True
        self._seal_reason = reason

    @property
    def is_sealed(self) -> bool:
        return self._sealed

    # -- writing ----------------------------------------------------------
    def append(self, kind: str, payload: Dict[str, Any]) -> LedgerEntry:
        """Append a new entry, flush, and fsync."""
        if self._sealed:
            raise SealedLedger(
                "run is sealed: " + (self._seal_reason or "the ledger was sealed")
                + ". Appending now would move the head past the anchored seq and "
                  "invalidate the only witness for this ledger's length."
            )
        seq = len(self._entries) + 1
        ts_utc = _now()
        if self.key_material is not None:
            scheme, key_id = HMAC_SCHEME, self.key_material.key_id
        else:
            scheme, key_id = LEGACY_SCHEME, None
        self._refuse_scheme_change(scheme, key_id)

        if scheme == HMAC_SCHEME:
            body = canonical_json(
                {"seq": seq, "ts_utc": ts_utc, "kind": kind, "payload": payload,
                 "scheme": scheme, "key_id": key_id}
            )
            entry_hash = hmac_sha256_hex(
                self.key_material.key, (self._prev_hash + body).encode("utf-8")
            )
        else:
            body = canonical_json(
                {"seq": seq, "ts_utc": ts_utc, "kind": kind, "payload": payload}
            )
            entry_hash = sha256_hex((self._prev_hash + body).encode("utf-8"))

        entry = LedgerEntry(
            seq=seq, ts_utc=ts_utc, kind=kind, payload=payload,
            prev_hash=self._prev_hash, entry_hash=entry_hash,
            scheme=scheme, key_id=key_id,
        )
        line = json.dumps(
            {
                "seq": seq,
                "ts_utc": ts_utc,
                "kind": kind,
                "payload": payload,
                "prev_hash": self._prev_hash,
                "entry_hash": entry_hash,
                "scheme": scheme,
                "key_id": key_id,
            },
            sort_keys=True,
        )
        with open(self.ledger_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
            os.fsync(f.fileno())
        self._entries.append(entry)
        self._prev_hash = entry_hash
        return entry

    def _refuse_scheme_change(self, scheme: str, key_id: Optional[str]) -> None:
        """A half-migrated run must not write a file that nothing can verify.

        append() used to pick the scheme from whatever key the writer happened to hold, so
        a second writer with different key material produced a permanently unverifiable
        file (`chain_mixed_schemes` on every future read). (Review defect 9c.)
        """
        if not self._entries:
            return
        last = self._entries[-1]
        existing = last.scheme or LEGACY_SCHEME
        if existing != scheme:
            raise LedgerError(
                f"{CHAIN_SCHEME_CHANGE_REFUSED}: the ledger's last entry is `{existing}` "
                f"and this writer would append `{scheme}`. A scheme change mid-file is "
                "permanently unverifiable: open the ledger with the key it was written "
                "with, or start a new run directory."
            )
        if scheme == HMAC_SCHEME and last.key_id != key_id:
            raise LedgerError(
                f"{CHAIN_SCHEME_CHANGE_REFUSED}: the ledger is keyed with key_id "
                f"{last.key_id} and this writer holds {key_id}. Appending under a "
                "different key produces a chain nothing can verify."
            )

    # -- verification -----------------------------------------------------
    def verify(self, *, key: Any = _UNSET, key_path: Optional[Path] = None,
               legacy_ok: Optional[bool] = None, allow_empty: bool = False,
               require_external_key: bool = True,
               anchor: Optional["anchor_mod.Anchor"] = None,
               run_id: Optional[str] = None) -> ChainVerdict:
        """Verify the chain under an explicit policy.

        - a keyed chain needs the key that produced it (`chain_key_missing` when none was
          supplied, `chain_key_mismatch` for the wrong one);
        - an unkeyed chain is accepted ONLY with `legacy_ok=True`, and is still reported as
          `chain_unkeyed` — never as keyed;
        - mixing keyed and unkeyed entries in one file is `chain_mixed_schemes`, because
          that is what truncate-then-append looks like;
        - `ts_utc` must be ISO-8601 with a UTC offset, non-decreasing, and not in the
          future beyond MAX_CLOCK_SKEW_SECONDS;
        - the chain must belong to THIS directory and, when given, to the caller's run_id;
        - when `anchor` is supplied, its `(seq, head_hash)` become part of this verdict
          rather than a separate courtesy check.
        """
        if key is _UNSET and key_path is None:
            km = self.key_material
        else:
            km = resolve_key(key, key_path, run_dir=self.run_dir,
                             require_external_key=False)
        accept_legacy = _legacy_default(legacy_ok)

        n = len(self._entries)
        base = dict(entries=n,
                    key_id=km.key_id if km else None,
                    key_scope=km.scope if km else None)

        if self._midfile_corruption is not None:
            return ChainVerdict(
                ok=False, status="chain_corrupt", scheme="corrupt",
                refusal=CHAIN_CORRUPT_MIDFILE, **base,
                detail=dict(self._midfile_corruption),
            )
        if n == 0:
            return ChainVerdict(
                ok=False, status="chain_empty", scheme="empty",
                refusal=CHAIN_EMPTY, **base,
                detail={"why": "an empty chain proves nothing — not length, not content",
                        "allow_empty_requested": bool(allow_empty),
                        "allow_empty_ignored": "an empty chain is never ok: accepting it "
                                               "would certify a file that does not exist"},
            )
        if require_external_key and km is not None and km.scope == "repo_file":
            return ChainVerdict(
                ok=False, status="chain_keyed", scheme="keyed",
                refusal=CHAIN_KEY_SCOPE_LOCAL, **base,
                detail={"key_path": str(km.path),
                        "why": "a key inside the repository is inside the blast radius"},
            )
        id_problem = self._run_id_problem(run_id)
        if id_problem is not None:
            return ChainVerdict(
                ok=False, status="chain_keyed" if km else "chain_unkeyed",
                scheme="keyed" if km else "unkeyed",
                refusal=RUN_ID_MISMATCH, **base, detail=id_problem,
            )

        prev = GENESIS_HASH
        prev_ts: Optional[datetime] = None
        keyed_seen = False
        legacy_seen = False
        for entry in self._entries:
            declared = entry.scheme or LEGACY_SCHEME
            if declared == HMAC_SCHEME:
                if legacy_seen:
                    return ChainVerdict(
                        ok=False, status="chain_mixed", scheme="mixed",
                        refusal=CHAIN_MIXED_SCHEMES, **base,
                        detail={"seq": entry.seq,
                                "why": "a keyed entry follows an unkeyed one — a partially "
                                       "migrated ledger, or truncate-then-append"},
                    )
                keyed_seen = True
                if km is None:
                    return ChainVerdict(
                        ok=False, status="chain_keyed", scheme="keyed",
                        refusal=CHAIN_KEY_MISSING, **base,
                        detail={"seq": entry.seq,
                                "why": "this chain is keyed and no key was supplied; set "
                                       f"{KEY_ENV} or {KEY_PATH_ENV}"},
                    )
                if entry.key_id != km.key_id:
                    return ChainVerdict(
                        ok=False, status="chain_keyed", scheme="keyed",
                        refusal=CHAIN_KEY_MISMATCH, **base,
                        detail={"seq": entry.seq, "entry_key_id": entry.key_id},
                    )
                body = canonical_json(
                    {"seq": entry.seq, "ts_utc": entry.ts_utc, "kind": entry.kind,
                     "payload": entry.payload, "scheme": entry.scheme,
                     "key_id": entry.key_id}
                )
                expected = hmac_sha256_hex(km.key, (prev + body).encode("utf-8"))
            else:
                if keyed_seen:
                    return ChainVerdict(
                        ok=False, status="chain_mixed", scheme="mixed",
                        refusal=CHAIN_MIXED_SCHEMES, **base,
                        detail={"seq": entry.seq,
                                "why": "an unkeyed entry follows a keyed one — the keyed "
                                       "tail was cut and a legacy tail appended"},
                    )
                legacy_seen = True
                body = canonical_json(
                    {"seq": entry.seq, "ts_utc": entry.ts_utc, "kind": entry.kind,
                     "payload": entry.payload}
                )
                expected = sha256_hex((prev + body).encode("utf-8"))

            status, scheme = (("chain_keyed", "keyed") if keyed_seen and not legacy_seen
                              else (("chain_unkeyed", "unkeyed")))
            time_problem = _time_problem(entry.ts_utc, prev_ts)
            if time_problem is not None:
                return ChainVerdict(
                    ok=False, status=status, scheme=scheme,
                    refusal=time_problem["refusal"], **base,
                    detail={"seq": entry.seq, "ts_utc": entry.ts_utc, **time_problem},
                )
            prev_ts = _parse_ts(entry.ts_utc)
            if not hmac.compare_digest(expected, str(entry.entry_hash)):
                return ChainVerdict(
                    ok=False, status=status, scheme=scheme, refusal=CHAIN_TAMPERED,
                    **base,
                    detail={"seq": entry.seq, "kind": entry.kind,
                            "why": "entry hash does not match its content"},
                )
            if not hmac.compare_digest(str(entry.prev_hash), prev):
                return ChainVerdict(
                    ok=False, status=status, scheme=scheme, refusal=CHAIN_TAMPERED,
                    **base,
                    detail={"seq": entry.seq, "kind": entry.kind,
                            "why": "broken prev_hash link"},
                )
            prev = entry.entry_hash

        if legacy_seen:
            verdict = ChainVerdict(
                ok=bool(accept_legacy), status="chain_unkeyed", scheme="unkeyed",
                refusal=None if accept_legacy else CHAIN_UNKEYED, **base,
                detail={"why": "this chain is unkeyed: every hash in it is recomputable from "
                               "the file itself, so a forgery that recomputes from genesis is "
                               "indistinguishable from the original",
                        "legacy_ok": bool(accept_legacy)},
            )
        else:
            verdict = ChainVerdict(ok=True, status="chain_keyed", scheme="keyed",
                                   refusal=None, **base, detail={})

        if anchor is not None:
            rid = run_id or self.run_dir.name
            anchor_verdict = anchor_mod.verify_anchor(rid, self._entries, anchor.fetch(rid))
            detail = dict(verdict.detail)
            detail["anchor"] = anchor_verdict.to_dict()
            if not anchor_verdict.ok:
                return ChainVerdict(
                    ok=False, status=verdict.status, scheme=verdict.scheme,
                    refusal=anchor_verdict.refusal, entries=verdict.entries,
                    key_id=verdict.key_id, key_scope=verdict.key_scope, detail=detail,
                )
            detail["anchored_seq"] = anchor_verdict.record.seq if anchor_verdict.record else None
            verdict = ChainVerdict(ok=verdict.ok, status=verdict.status,
                                   scheme=verdict.scheme, refusal=verdict.refusal,
                                   entries=verdict.entries, key_id=verdict.key_id,
                                   key_scope=verdict.key_scope, detail=detail)
        return verdict

    def _run_id_problem(self, caller_run_id: Optional[str]) -> Optional[Dict[str, Any]]:
        """Is this ledger the ledger of THIS run, in THIS directory? (Review defect 2.)

        Copying run A's `ledger.jsonl` into run B's directory used to verify: `run/start`
        records `run_id` and nothing compared it with the directory it sits in.
        """
        payload = self.get_run_start_payload() or {}
        recorded_id = payload.get("run_id")
        recorded_dir = payload.get("run_dir_name")
        observed_dir = self.run_dir.name
        if recorded_dir is not None:
            if str(recorded_dir) != observed_dir:
                return {
                    "recorded_run_dir_name": str(recorded_dir),
                    "observed_run_dir_name": observed_dir,
                    "why": "this ledger was written in a different run directory — a "
                           "spliced ledger borrows another run's history",
                }
        elif recorded_id is not None and caller_run_id is None:
            # Written before run_dir_name was recorded: the run id is all we have, and it
            # has to name this directory or we cannot tell a rename from a splice.
            if str(recorded_id) != observed_dir:
                return {
                    "recorded_run_id": str(recorded_id),
                    "observed_run_dir_name": observed_dir,
                    "why": "legacy run/start records a run_id that is not this directory",
                }
        if caller_run_id is not None and recorded_id is not None:
            if str(recorded_id) != str(caller_run_id):
                return {
                    "recorded_run_id": str(recorded_id),
                    "caller_run_id": str(caller_run_id),
                    "why": "the caller asked about a different run than this ledger records",
                }
        return None

    def verify_chain(self, *, legacy_ok: Optional[bool] = None, **kwargs: Any) -> bool:
        """Boolean form. Fail-closed: an unkeyed chain returns False unless told legacy."""
        return self.verify(legacy_ok=legacy_ok, **kwargs).ok

    # -- reading ----------------------------------------------------------
    def read_all(self) -> Tuple[List[LedgerEntry], Optional[str]]:
        """Read all entries. Returns (entries, torn_tail).

        `torn_tail` is set ONLY for a tear at end-of-file — the crash case. A bad line with
        parseable content after it is recorded as mid-file corruption instead (and is
        available as `self.midfile_corruption`), because reporting it as a benign tail tear
        is exactly how one inserted line redacts the rest of a ledger.
        """
        if not self.ledger_path.exists():
            return [], None
        with open(self.ledger_path, "r", encoding="utf-8") as f:
            content = f.read()
        entries: List[LedgerEntry] = []
        truncated_tail: Optional[str] = None
        lines = content.split("\n")
        for index, line in enumerate(lines):
            if not line.strip():
                continue
            try:
                entries.append(self._parse_line(line))
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                after = [l for l in lines[index + 1:] if l.strip()]
                if after:
                    self._midfile_corruption = {
                        "line": index + 1, "raw": line.strip()[:120],
                        "entries_after": len(after),
                        "why": "an unparseable line with parseable content after it — "
                               "entries were hidden, not torn by a crash",
                    }
                    truncated_tail = None
                else:
                    truncated_tail = line
                break
        return entries, truncated_tail

    @property
    def midfile_corruption(self) -> Optional[Dict[str, Any]]:
        """The mid-file redaction (if any) found by the last load or read_all()."""
        if self._midfile_corruption is not None:
            return dict(self._midfile_corruption)
        return None

    def has_run_end(self) -> bool:
        """Check if run/end was recorded."""
        return any(e.kind == "run/end" for e in self._entries)

    def get_run_start_payload(self) -> Optional[Dict[str, Any]]:
        for e in self._entries:
            if e.kind == "run/start":
                return e.payload
        return None

    def manifest_fingerprint(self) -> Optional[str]:
        """The manifest fingerprint recorded at run/start, or None if unbound.

        Exposed so the resume path and the run verifier can REQUIRE the binding instead of
        leaving the recorded fingerprint unread (review §2, manifest swap).
        """
        payload = self.get_run_start_payload()
        if payload is None:
            return None
        value = payload.get("manifest_fingerprint")
        return value if isinstance(value, str) and value else None

    def head(self) -> Optional[str]:
        return self._entries[-1].entry_hash if self._entries else None

    def __len__(self) -> int:
        return len(self._entries)

    # -- anchoring --------------------------------------------------------
    def verify_anchor(self, anchor: "anchor_mod.Anchor",
                      run_id: Optional[str] = None) -> "anchor_mod.AnchorVerdict":
        """Compare this ledger to the head persisted outside it."""
        rid = run_id or self.run_dir.name
        return anchor_mod.verify_anchor(rid, self._entries, anchor.fetch(rid))

    def anchor_head(self, anchor: "anchor_mod.Anchor", run_id: Optional[str] = None,
                    *, phase: str = anchor_mod.PHASE_END
                    ) -> "anchor_mod.AnchorRecord":
        """Publish this ledger's length and head. Call after the final append."""
        if not self._entries:
            raise LedgerError("cannot anchor an empty ledger")
        rid = run_id or self.run_dir.name
        return anchor.publish(rid, len(self._entries), self._entries[-1].entry_hash,
                              phase=phase)


# ---------------------------------------------------------------------------
# Resume assessment
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ResumeVerdict:
    """Why a resume is allowed or refused, as named codes rather than a boolean.

    `refusals` block. `declarations` are facts the caller must surface which do not by
    themselves block — chiefly `anchor_unchecked` when the caller supplied no anchor at all.
    """

    ok: bool
    refusals: List[str] = field(default_factory=list)
    declarations: List[str] = field(default_factory=list)
    detail: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "refusals": list(self.refusals),
                "declarations": list(self.declarations), "detail": self.detail}


class ResumeIndex:
    """Manifest binding, completion, interruption, and resume verification."""

    @staticmethod
    def manifest_fingerprint(manifest: Dict[str, Any]) -> str:
        """SHA-256 of canonical JSON of the manifest."""
        return sha256_hex(canonical_json(manifest).encode("utf-8"))

    @staticmethod
    def _outcome_entries(ledger: RunLedger) -> List[LedgerEntry]:
        return [e for e in ledger._entries if e.kind == "unit/outcome"]

    @staticmethod
    def completed_units(ledger: RunLedger) -> List[str]:
        """Units with a DECLARED terminal successful outcome.

        Failed, interrupted, provider-blocked, escalation-unanswered and unknown outcomes
        remain resumable. An outcome string outside the declared vocabulary is not treated
        as success — that would silently skip work after a typo or a new failure class.
        """
        done: List[str] = []
        for e in ResumeIndex._outcome_entries(ledger):
            if e.payload.get("outcome") in TERMINAL_SUCCESS_OUTCOMES:
                uid = e.payload.get("unit_id")
                if uid and uid not in done:
                    done.append(uid)
        return done

    @staticmethod
    def unknown_outcomes(ledger: RunLedger) -> List[Tuple[str, str]]:
        """(unit_id, outcome) pairs whose outcome is outside the declared vocabulary."""
        known = (TERMINAL_SUCCESS_OUTCOMES | TERMINAL_FAILURE_OUTCOMES
                 | {INTERRUPTED_BEFORE_OUTCOME})
        return [
            (e.payload.get("unit_id"), e.payload.get("outcome"))
            for e in ResumeIndex._outcome_entries(ledger)
            if e.payload.get("outcome") not in known
        ]

    @staticmethod
    def interrupted_units(ledger: RunLedger) -> List[str]:
        """Units with an intent record and no outcome — dispatched, then cut off.

        This is the narrow primitive that removes the silent re-run: the intent says the
        unit started, so a resumed run reports `interrupted_before_outcome` instead of
        treating the unit as never dispatched.
        """
        intents: Dict[str, int] = {}
        outcomes = {e.payload.get("unit_id") for e in ResumeIndex._outcome_entries(ledger)}
        for e in ledger._entries:
            if e.kind == "unit/intent":
                uid = e.payload.get("unit_id")
                if uid and uid not in intents:
                    intents[uid] = e.seq
        return [uid for uid in intents if uid not in outcomes]

    @staticmethod
    def assess(ledger: RunLedger, manifest: Dict[str, Any], *,
               anchor: Optional["anchor_mod.Anchor"] = None,
               run_id: Optional[str] = None,
               legacy_ok: Optional[bool] = None,
               require_anchor: Optional[bool] = None,
               accept_unanchored: bool = False,
               require_external_key: bool = True) -> ResumeVerdict:
        """Decide resumability, naming every refusal.

        Supplying an anchor makes it REQUIRED: if you hand the verifier a witness, the
        witness must know this run and agree with the ledger.

        Supplying NONE is a refusal, `anchor_unchecked`, unless the caller passes
        `accept_unanchored=True` — which is recorded in `declarations` as
        `anchor_unchecked_accepted_risk` and in `detail`. It is never the default, because
        a resume with no anchor has no witness for the ledger's length or its tail: that
        is precisely the 2026-10-27 forgery, measured end to end. (Defect 1.)
        """
        refusals: List[str] = []
        declarations: List[str] = []
        detail: Dict[str, Any] = {}
        rid = run_id or ledger.run_dir.name
        explicit_anchor_policy = require_anchor
        if require_anchor is None:
            require_anchor = anchor is not None
        # `require_anchor=False` is the older spelling of "I accept an unanchored resume",
        # but only when the CALLER said so. Deriving require_anchor from the ABSENCE of an
        # anchor and then reading that derivation back as permission accepted every
        # unanchored resume by default -- the 2026-10-27 forgery, still open. The derived
        # value is a default, not a decision, so it can never authorise the risk.
        if explicit_anchor_policy is False:
            accept_unanchored = True

        def refuse(code: str) -> None:
            if code not in refusals:
                refusals.append(code)

        # The chain verdict carries length and head too when an anchor is supplied, so
        # there is ONE verdict rather than a chain check plus a courtesy anchor check.
        chain = ledger.verify(legacy_ok=legacy_ok, anchor=anchor, run_id=rid,
                              require_external_key=require_external_key)
        detail["chain"] = chain.to_dict()
        if chain.refusal:
            refuse(chain.refusal)
        if chain.status == "chain_unkeyed":
            declarations.append(CHAIN_UNKEYED)

        if ledger.get_run_start_payload() is None:
            refuse(RESUME_RUN_START_ABSENT)

        recorded_fp = ledger.manifest_fingerprint()
        current_fp = ResumeIndex.manifest_fingerprint(manifest)
        detail["manifest_fingerprint_recorded"] = recorded_fp
        detail["manifest_fingerprint_current"] = current_fp
        if recorded_fp is None:
            refuse(RESUME_MANIFEST_UNBOUND)
        elif recorded_fp != current_fp:
            refuse(RESUME_MANIFEST_MISMATCH)

        if ledger.has_run_end():
            refuse(RESUME_RUN_END_PRESENT)

        if anchor is None:
            detail["anchor_unchecked"] = True
            if accept_unanchored:
                detail["anchor_unchecked_accepted"] = True
                declarations.append(ANCHOR_UNCHECKED_ACCEPTED)
            else:
                detail["anchor_unchecked_accepted"] = False
                declarations.append(ANCHOR_UNCHECKED)
                refuse(ANCHOR_UNCHECKED)
        else:
            verdict = ledger.verify_anchor(anchor, rid)
            detail["anchor"] = verdict.to_dict()
            if verdict.refusal == anchor_mod.ANCHOR_ABSENT:
                # An anchor that does not know this run cannot vouch for its prefix.
                if require_anchor:
                    refuse(anchor_mod.ANCHOR_ABSENT)
                else:
                    declarations.append(anchor_mod.ANCHOR_ABSENT)
            elif verdict.refusal:
                refuse(verdict.refusal)
            elif verdict.record is not None and verdict.record.phase == anchor_mod.PHASE_START:
                declarations.append(anchor_mod.ANCHOR_PREFIX_ONLY)

        detail["run_id"] = rid
        detail["interrupted_before_outcome"] = ResumeIndex.interrupted_units(ledger)
        detail["unknown_outcomes"] = ResumeIndex.unknown_outcomes(ledger)
        return ResumeVerdict(ok=not refusals, refusals=refusals,
                             declarations=declarations, detail=detail)

    @staticmethod
    def verify_resumable(ledger: RunLedger, manifest: Dict[str, Any], *,
                         anchor: Optional["anchor_mod.Anchor"] = None,
                         run_id: Optional[str] = None,
                         legacy_ok: Optional[bool] = None,
                         accept_unanchored: bool = False) -> bool:
        """Boolean form of `assess`, kept for existing callers."""
        return ResumeIndex.assess(
            ledger, manifest, anchor=anchor, run_id=run_id, legacy_ok=legacy_ok,
            accept_unanchored=accept_unanchored,
        ).ok


# ---------------------------------------------------------------------------
# BoundaryCapture — capture files under a boundary, declaring its limits
# ---------------------------------------------------------------------------


@dataclass
class Capture:
    """Immutable snapshot of files under a boundary."""

    files: Dict[str, Tuple[str, bytes]]  # relative_path -> (sha256, bytes)

    def __post_init__(self):
        if not isinstance(self.files, dict):
            raise TypeError("files must be a dict")

    def is_valid(self) -> bool:
        """Return False when empty — the guard v1 lacked."""
        return len(self.files) > 0


@dataclass(frozen=True)
class CaptureLimits:
    """The limits that applied to a capture. Declared in every receipt."""

    max_files: int = MAX_FILES
    max_total_bytes: int = MAX_TOTAL_BYTES
    max_file_bytes: int = MAX_FILE_BYTES

    def to_dict(self) -> Dict[str, int]:
        return {"max_files": self.max_files,
                "max_total_bytes": self.max_total_bytes,
                "max_file_bytes": self.max_file_bytes}

    @classmethod
    def resolve(cls, limits: Optional[Any] = None) -> "CaptureLimits":
        if limits is None:
            return cls()
        if isinstance(limits, CaptureLimits):
            return limits
        allowed = {k: int(v) for k, v in dict(limits).items() if k in CAPTURE_LIMIT_NAMES}
        return cls(**{**cls().to_dict(), **allowed})


@dataclass
class CaptureAttempt:
    """A capture attempt, and the reason it did or did not produce a usable capture."""

    boundary: str
    limits: CaptureLimits
    capture: Optional[Capture]
    breached: Optional[str] = None            # named limit, e.g. "max_file_bytes"
    observed: Dict[str, Any] = field(default_factory=dict)
    reason: str = ""

    @property
    def ok(self) -> bool:
        return self.capture is not None

    def to_receipt(self) -> Dict[str, Any]:
        """The receipt: limits that applied, values observed, breached limit by name."""
        return {
            "captured": self.ok,
            "boundary": self.boundary,
            "limits": self.limits.to_dict(),
            "breached": self.breached,
            "breach_is_a_limit": self.breached in CAPTURE_LIMIT_NAMES,
            "observed": dict(self.observed),
            "reason": self.reason,
            "rollback_policy": "capture_always_restore_manually",
        }


class BoundaryCapture:
    """Capture files under a boundary, never partially, always declaring the limits."""

    @staticmethod
    def attempt(boundary: Path, limits: Optional[Any] = None) -> CaptureAttempt:
        boundary = Path(boundary)
        resolved = CaptureLimits.resolve(limits)
        observed: Dict[str, Any] = {"files": 0, "total_bytes": 0, "largest_file_bytes": 0}
        if not boundary.exists():
            return CaptureAttempt(boundary=str(boundary), limits=resolved, capture=None,
                                  reason="boundary_missing", observed=observed)

        files: Dict[str, Tuple[str, bytes]] = {}
        total_bytes = 0
        for path in sorted(boundary.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(boundary).as_posix()
            # Size FIRST, then read. Reading an 8 GB file to discover it is over an 8 MB
            # limit is how a capture turns into an OOM instead of a refusal. (Defect 9e.)
            try:
                size = path.stat().st_size
            except OSError as e:
                return CaptureAttempt(
                    boundary=str(boundary), limits=resolved, capture=None,
                    observed={**observed, "files": len(files), "total_bytes": total_bytes,
                              "file": rel, "error": type(e).__name__},
                    reason=f"{rel} could not be stat'ed ({type(e).__name__}), so its size "
                           "is unknown and the capture would be partial",
                )
            observed["largest_file_bytes"] = max(observed["largest_file_bytes"], size)
            if size > resolved.max_file_bytes:
                return CaptureAttempt(
                    boundary=str(boundary), limits=resolved, capture=None,
                    breached="max_file_bytes",
                    observed={**observed, "files": len(files), "total_bytes": total_bytes,
                              "file": rel, "file_bytes": size},
                    reason=f"{rel} is {size} bytes, over max_file_bytes="
                           f"{resolved.max_file_bytes}",
                )
            if total_bytes + size > resolved.max_total_bytes:
                return CaptureAttempt(
                    boundary=str(boundary), limits=resolved, capture=None,
                    breached="max_total_bytes",
                    observed={**observed, "files": len(files),
                              "total_bytes": total_bytes + size, "file": rel},
                    reason=f"total would exceed max_total_bytes={resolved.max_total_bytes} "
                           f"at {rel}",
                )
            if len(files) + 1 > resolved.max_files:
                return CaptureAttempt(
                    boundary=str(boundary), limits=resolved, capture=None,
                    breached="max_files",
                    observed={**observed, "files": len(files) + 1,
                              "total_bytes": total_bytes, "file": rel},
                    reason=f"more than max_files={resolved.max_files} files",
                )
            data = path.read_bytes()
            if len(data) > resolved.max_file_bytes or total_bytes + len(data) > resolved.max_total_bytes:
                # The file grew between stat and read; the limits still bind.
                return CaptureAttempt(
                    boundary=str(boundary), limits=resolved, capture=None,
                    breached="max_file_bytes" if len(data) > resolved.max_file_bytes
                             else "max_total_bytes",
                    observed={**observed, "files": len(files), "total_bytes": total_bytes,
                              "file": rel, "file_bytes": len(data)},
                    reason=f"{rel} grew past the limits between stat and read",
                )
            size = len(data)
            observed["largest_file_bytes"] = max(observed["largest_file_bytes"], size)
            total_bytes += size
            files[rel] = (sha256_hex(data), data)

        observed.update(files=len(files), total_bytes=total_bytes)
        if not files:
            return CaptureAttempt(boundary=str(boundary), limits=resolved, capture=None,
                                  reason="boundary_empty", observed=observed)
        return CaptureAttempt(boundary=str(boundary), limits=resolved,
                              capture=Capture(files=files), observed=observed,
                              reason="captured")

    @staticmethod
    def capture(boundary: Path, limits: Optional[Any] = None) -> Optional[Capture]:
        """Compatibility form: the capture, or None. Use `attempt()` for the receipt."""
        return BoundaryCapture.attempt(boundary, limits).capture


# ---------------------------------------------------------------------------
# RestoreReport / Restore — quarantine-move rollback
# ---------------------------------------------------------------------------


@dataclass
class RestoreReport:
    quarantined: int = 0
    modified: int = 0
    recreated: int = 0
    quarantine_path: Optional[Path] = None


def _unique_dest(dest: Path) -> Path:
    """Return a unique path by appending numeric suffix if needed."""
    if not dest.exists():
        return dest
    stem = dest.stem
    suffix = dest.suffix
    parent = dest.parent
    i = 1
    while True:
        candidate = parent / f"{stem}_{i}{suffix}"
        if not candidate.exists():
            return candidate
        i += 1


def restore(boundary: Path, capture: Optional[Capture], quarantine_root: Path) -> RestoreReport:
    """Restore boundary to match capture, moving superseded files to quarantine."""
    if capture is None or not capture.is_valid():
        raise UnsafeRestore("Refusing restore: capture is None or empty")

    boundary = Path(boundary)
    quarantine_root = Path(quarantine_root)
    report = RestoreReport()

    work_unit = boundary.name if boundary.name else "work_unit"
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    quarantine_dir = quarantine_root / f"{date_str}_rollback_{work_unit}"
    quarantine_dir.mkdir(parents=True, exist_ok=True)

    manifest_lines: List[str] = []
    manifest_lines.append(f"# Rollback Manifest — {datetime.now(timezone.utc).isoformat()}")
    manifest_lines.append(f"Work unit: {work_unit}")
    manifest_lines.append(f"Boundary: {boundary}")
    manifest_lines.append("Reason: Rollback to capture point")
    manifest_lines.append("")

    if boundary.exists():
        for path in sorted(boundary.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(boundary).as_posix()
            if rel not in capture.files:
                dest = quarantine_dir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest = _unique_dest(dest)
                shutil.move(str(path), str(dest))
                report.quarantined += 1
                manifest_lines.append(f"QUARANTINED: {rel} -> {dest.relative_to(quarantine_root)}")

    for rel, (expected_hash, data) in capture.files.items():
        current_path = boundary / rel
        if current_path.exists():
            current_data = current_path.read_bytes()
            if sha256_hex(current_data) != expected_hash:
                dest = quarantine_dir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest = _unique_dest(dest)
                shutil.move(str(current_path), str(dest))
                report.modified += 1
                manifest_lines.append(f"MODIFIED: {rel} -> {dest.relative_to(quarantine_root)}")
                current_path.parent.mkdir(parents=True, exist_ok=True)
                current_path.write_bytes(data)
        else:
            current_path.parent.mkdir(parents=True, exist_ok=True)
            current_path.write_bytes(data)
            report.recreated += 1
            manifest_lines.append(f"RECREATED: {rel}")

    manifest_path = quarantine_dir / MANIFEST_FILENAME
    manifest_path.write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")

    report.quarantine_path = quarantine_dir
    return report


# ---------------------------------------------------------------------------
# DurableRun — façade
# ---------------------------------------------------------------------------


class DurableRun:
    """Façade for durable run management."""

    def __init__(self, run_dir: Path, manifest: Dict[str, Any], resume: bool = False, *,
                 key: Any = _UNSET, key_path: Optional[Path] = None,
                 anchor: Optional["anchor_mod.Anchor"] = None,
                 run_id: Optional[str] = None,
                 legacy_ok: Optional[bool] = None,
                 require_anchor: Optional[bool] = None,
                 accept_unanchored: bool = False,
                 require_external_key: bool = True):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id or self.run_dir.name
        self.ledger = RunLedger(self.run_dir, key=key, key_path=key_path,
                                require_external_key=require_external_key)
        self.manifest = manifest
        self.anchor = anchor
        self.accept_unanchored = bool(accept_unanchored or require_anchor is False)
        self._closed = False
        self._sealed = False
        self._anchored: Optional["anchor_mod.AnchorRecord"] = None
        self.verdict: Optional[ResumeVerdict] = None
        self._reported_interrupted: List[str] = []
        self.declarations: List[str] = []
        # An unkeyed ledger is writable, and that is the defect: it used to be written with
        # NO warning at write time, so the only notice came at the next verify — possibly
        # months later. Warn now, and record it in run/start. (Defect 9b.)
        self.unkeyed = self.ledger.key_material is None
        if self.unkeyed:
            warnings.warn(
                f"{CHAIN_UNKEYED}: this run's ledger is being written UNKEYED. Every hash "
                "in it is recomputable from the file itself, so a forgery that recomputes "
                f"from genesis is indistinguishable from the original. Set {KEY_ENV} "
                f"(hex/base64, >= {MIN_KEY_BYTES} bytes) or {KEY_PATH_ENV} to key it.",
                UserWarning, stacklevel=2,
            )
            self.declarations.append(CHAIN_UNKEYED)

        if resume:
            verdict = ResumeIndex.assess(
                self.ledger, manifest, anchor=anchor, run_id=self.run_id,
                legacy_ok=legacy_ok, require_anchor=require_anchor,
                accept_unanchored=self.accept_unanchored,
                require_external_key=require_external_key,
            )
            self.verdict = verdict
            if not verdict.ok:
                raise NotResumable(
                    "Cannot resume: " + ", ".join(verdict.refusals)
                    + (" | declarations: " + ", ".join(verdict.declarations)
                       if verdict.declarations else "")
                )
            self.declarations = list(verdict.declarations)
            self._completed = set(ResumeIndex.completed_units(self.ledger))
        else:
            self._completed = set()

        if not self.ledger.get_run_start_payload():
            entry = self.ledger.append(
                "run/start",
                {
                    "manifest_fingerprint": ResumeIndex.manifest_fingerprint(manifest),
                    "started_at": _now(),
                    "run_id": self.run_id,
                    # The directory this ledger was written in. Without it, a ledger copied
                    # into another run's directory is indistinguishable from a real one.
                    "run_dir_name": self.run_dir.name,
                    "unkeyed": self.unkeyed,
                    "key_scope": (self.ledger.key_material.scope
                                  if self.ledger.key_material else None),
                    "key_id": (self.ledger.key_material.key_id
                               if self.ledger.key_material else None),
                },
            )
            if anchor is not None:
                self._anchored = anchor.publish(
                    self.run_id, entry.seq, entry.entry_hash, phase=anchor_mod.PHASE_START
                )

    # -- internal ---------------------------------------------------------
    def _append(self, kind: str, payload: Dict[str, Any]) -> LedgerEntry:
        if self._sealed:
            raise SealedLedger(
                "run is sealed: it was anchored to an external witness, and appending "
                "after the anchor would silently invalidate the anchored head"
            )
        return self.ledger.append(kind, payload)

    # -- units ------------------------------------------------------------
    def intent(self, unit_id: str, details: Optional[Dict[str, Any]] = None) -> LedgerEntry:
        """Write the intent record BEFORE dispatch.

        A unit with an intent and no outcome was cut off mid-flight. Recording this makes
        that state visible on resume; it does NOT checkpoint the unit's effects.
        """
        return self._append("unit/intent", {"unit_id": unit_id, "recorded_at": _now(),
                                            "details": details or {}})

    def skip(self, unit_id: str, reason: str = "") -> None:
        """Record a skipped unit."""
        self._append("unit/skipped", {"unit_id": unit_id, "reason": reason})

    def should_skip(self, unit_id: str) -> bool:
        """True when resuming and this unit already reached a declared terminal success."""
        if unit_id in self._completed:
            self.skip(unit_id, reason="already completed")
            return True
        return False

    def before_unit(self, unit_id: str) -> None:
        """Record unit start."""
        self._append("unit/start", {"unit_id": unit_id})

    def after_unit(self, unit_id: str, outcome: str,
                   details: Optional[Dict[str, Any]] = None) -> LedgerEntry:
        """Record unit outcome."""
        return self._append("unit/outcome",
                            {"unit_id": unit_id, "outcome": outcome,
                             "details": details or {}})

    def interrupted_status(self, unit_id: str) -> Optional[str]:
        """`interrupted_before_outcome` for a unit with intent and no outcome, else None."""
        if unit_id in ResumeIndex.interrupted_units(self.ledger):
            return INTERRUPTED_BEFORE_OUTCOME
        return None

    def report_interrupted(self) -> List[str]:
        """Report units interrupted before an outcome, recording the finding once each."""
        interrupted = ResumeIndex.interrupted_units(self.ledger)
        already = {e.payload.get("unit_id")
                   for e in self.ledger._entries if e.kind == "unit/interrupted"}
        for uid in interrupted:
            if uid in already or uid in self._reported_interrupted:
                continue
            self._append("unit/interrupted", {
                "unit_id": uid,
                "status": INTERRUPTED_BEFORE_OUTCOME,
                "reported_at": _now(),
                "note": "an intent was recorded and no outcome followed: the unit was "
                        "dispatched and cut off. Its effects are NOT checkpointed and must "
                        "be rolled back from quarantine or re-run deliberately.",
            })
            self._reported_interrupted.append(uid)
        return interrupted

    def resume_report(self) -> Dict[str, Any]:
        """What a resumed run knows before it dispatches anything."""
        return {
            "run_id": self.run_id,
            "resumable": True,
            "completed": sorted(self._completed),
            "interrupted_before_outcome": self.report_interrupted(),
            "declarations": list(self.verdict.declarations) if self.verdict else [],
            "refusals": list(self.verdict.refusals) if self.verdict else [],
            "money_saved_usd": self.skipped_cost_avoided(),
        }

    # -- capture / rollback ----------------------------------------------
    def record_capture(self, unit_id: str, attempt: CaptureAttempt) -> None:
        """Record the capture receipt — including the limits and any breached limit."""
        self._append("capture/limits", {"unit_id": unit_id, **attempt.to_receipt()})

    def capture_boundary(self, unit_id: str, boundary: Path,
                         limits: Optional[Any] = None) -> CaptureAttempt:
        """Capture a unit's boundary and record the receipt either way."""
        attempt = BoundaryCapture.attempt(boundary, limits)
        self.record_capture(unit_id, attempt)
        return attempt

    def rollback_unit(self, unit_id: str, boundary: Path, capture: Optional[Capture],
                      quarantine_root: Path, *,
                      attempt: Optional[CaptureAttempt] = None) -> RestoreReport:
        """Perform rollback for a unit, or record why it is unavailable."""
        if capture is None:
            payload: Dict[str, Any] = {
                "unit_id": unit_id,
                "reason": "capture_unavailable",
                "rollback_policy": "capture_always_restore_manually",
            }
            if attempt is not None:
                payload.update(attempt.to_receipt())
            self._append("rollback/unavailable", payload)
            raise UnsafeRestore(
                f"rollback unavailable for {unit_id}: no capture"
                + (f" (breached {attempt.breached})" if attempt and attempt.breached else "")
            )
        report = restore(boundary, capture, quarantine_root)
        self._append("rollback/performed", {
            "unit_id": unit_id,
            "quarantined": report.quarantined,
            "modified": report.modified,
            "recreated": report.recreated,
            "quarantine_path": str(report.quarantine_path) if report.quarantine_path else None,
        })
        return report

    # -- lifecycle --------------------------------------------------------
    def finish(self, anchor: Optional["anchor_mod.Anchor"] = None,
               run_id: Optional[str] = None) -> Optional["anchor_mod.AnchorRecord"]:
        """Record run/end, then anchor the head. Anchoring is the terminal act."""
        if self._closed:
            return self._anchored
        entry = self._append("run/end", {"ended_at": _now(), "run_id": self.run_id})
        self._closed = True
        target = anchor or self.anchor
        if target is not None:
            self._anchored = target.publish(run_id or self.run_id, entry.seq,
                                           entry.entry_hash, phase=anchor_mod.PHASE_END)
            # Seal the LEDGER, not just the façade: `run.ledger.append(...)` is a public
            # path (runner.py uses it) and it used to walk straight past this seal.
            self.ledger.seal(
                "run is sealed: it was anchored at seq "
                f"{entry.seq}, and appending after the anchor would silently invalidate "
                "the anchored head"
            )
            self._sealed = True
        return self._anchored

    @property
    def anchor_record(self) -> Optional["anchor_mod.AnchorRecord"]:
        return self._anchored

    def skipped_cost_avoided(self) -> float:
        """Money saved by not re-running completed units.

        GAOT-1 records cost per unit under `details.cost_usd` on its `unit/outcome` events;
        this sums those for units the resume skipped. An UNMEASURED cost is None, not 0.0:
        it contributes nothing to the saved total rather than being absorbed as zero.

        Counted ONCE per unit, from that unit's last terminal-successful outcome. Summing
        every matching entry double-counted a unit that recorded an outcome twice — the
        cold-run flake that reported 21.0 where 10.5 was right.
        """
        per_unit: Dict[str, float] = {}
        for entry in self.ledger.read_all()[0]:
            if entry.kind != "unit/outcome":
                continue
            payload = entry.payload
            uid = payload.get("unit_id")
            if uid not in self._completed or payload.get("outcome") not in TERMINAL_SUCCESS_OUTCOMES:
                continue
            value = payload.get("details", {}).get("cost_usd")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                per_unit[uid] = float(value)          # last successful attempt wins
            else:
                per_unit.pop(uid, None)               # unmeasured, not zero
        return sum(per_unit.values())

    def close(self) -> None:
        """Close the run without recording run/end (simulates crash)."""
        self._closed = True


# ---------------------------------------------------------------------------
# Self-compliance check
# ---------------------------------------------------------------------------


def assert_no_removal_calls(path: Optional[Path] = None) -> List[str]:
    """Scan THIS source file for forbidden removal calls. Empty list means compliant."""
    if path is None:
        path = Path(__file__)
    tree = ast.parse(path.read_text(encoding="utf-8"))

    offenders: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = ""
            if isinstance(func, ast.Name):
                name = func.id
            elif isinstance(func, ast.Attribute):
                parts = []
                current = func
                while isinstance(current, ast.Attribute):
                    parts.append(current.attr)
                    current = current.value
                if isinstance(current, ast.Name):
                    parts.append(current.id)
                name = ".".join(reversed(parts))
            if name in FORBIDDEN_REMOVAL_CALLS:
                offenders.append(f"{name}:{node.lineno}")
    return offenders


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------


def _make_test_manifest() -> Dict[str, Any]:
    return {"project": "test", "version": "1.0", "units": ["u1", "u2", "u3"]}


def _run_self_test() -> None:
    """Run self-tests, printing PASS/FAIL each."""
    results: List[Tuple[str, bool]] = []
    scratch_root = Path(tempfile.gettempdir()) / "gaot1_durability_selftest"
    scratch_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    scratch = scratch_root / stamp
    scratch.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(b"gaot1-durability-selftest-key").digest()

    def record(name: str, fn) -> None:
        try:
            ok = bool(fn())
        except Exception as e:                       # noqa: BLE001 - report, never crash
            print(f"  Error: {type(e).__name__}: {e}")
            ok = False
        results.append((name, ok))

    record("assert_no_removal_calls returns empty",
           lambda: len(assert_no_removal_calls()) == 0)

    def torn() -> bool:
        run_dir = scratch / "torn_ledger"
        run_dir.mkdir(parents=True, exist_ok=True)
        ledger = RunLedger(run_dir, key=key)
        for i in range(3):
            ledger.append("unit/outcome", {"unit_id": f"u{i}"})
        p = run_dir / LEDGER_FILENAME
        content = p.read_text(encoding="utf-8")
        lines = content.rstrip("\n").split("\n")
        p.write_text(content[:len(content) - len(lines[-1]) + 20], encoding="utf-8")
        entries, truncated = RunLedger(run_dir, key=key).read_all()
        return len(entries) == 2 and truncated is not None
    record("Ledger survives a torn final write", torn)

    def forgery() -> bool:
        run_dir = scratch / "forged"
        run_dir.mkdir(parents=True, exist_ok=True)
        ledger = RunLedger(run_dir, key=key)
        ledger.append("run/start", {"a": 1})
        ledger.append("unit/outcome", {"unit_id": "u1", "outcome": "provider_failure"})
        p = run_dir / LEDGER_FILENAME
        rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        prev, out = GENESIS_HASH, []
        for row in rows:
            if row["kind"] == "unit/outcome":
                row["payload"]["outcome"] = "completed_unaided"
            body = canonical_json({"seq": row["seq"], "ts_utc": row["ts_utc"],
                                   "kind": row["kind"], "payload": row["payload"]})
            row["prev_hash"] = prev
            row["entry_hash"] = sha256_hex((prev + body).encode("utf-8"))
            prev = row["entry_hash"]
            out.append(json.dumps(row, sort_keys=True))
        p.write_text("\n".join(out) + "\n", encoding="utf-8")
        verdict = RunLedger(run_dir, key=key).verify()
        return verdict.ok is False and verdict.refusal == CHAIN_TAMPERED
    record("Keyed chain rejects a recomputed forgery", forgery)

    def legacy() -> bool:
        run_dir = scratch / "legacy"
        run_dir.mkdir(parents=True, exist_ok=True)
        RunLedger(run_dir, key=None).append("run/start", {"a": 1})
        default = RunLedger(run_dir, key=None).verify()
        told = RunLedger(run_dir, key=None).verify(legacy_ok=True)
        return (default.ok is False and default.refusal == CHAIN_UNKEYED
                and told.ok is True and told.status == "chain_unkeyed")
    record("Unkeyed chain needs an explicit legacy_ok", legacy)

    def truncated_tail() -> bool:
        run_dir = scratch / "truncated"
        run_dir.mkdir(parents=True, exist_ok=True)
        anchor = anchor_mod.LocalAnchor(scratch / "anchors.jsonl")
        manifest = _make_test_manifest()
        dur = DurableRun(run_dir, manifest, key=key, run_id="RUN-SELFTEST")
        dur.intent("u1", {"boundary": "."})
        dur.after_unit("u1", "completed_unaided", {"cost_usd": 1.0})
        rec = dur.finish(anchor=anchor)
        p = run_dir / LEDGER_FILENAME
        lines = p.read_text(encoding="utf-8").splitlines()
        p.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
        ledger = RunLedger(run_dir, key=key)
        rv = ResumeIndex.assess(ledger, manifest, anchor=anchor, run_id="RUN-SELFTEST")
        return (rec is not None and ledger.verify().ok is True
                and not ledger.has_run_end()
                and rv.ok is False and "anchor_mismatch" in rv.refusals)
    record("Deleted tail is caught by the anchor", truncated_tail)

    def resume() -> bool:
        run_dir = scratch / "resume_crash"
        run_dir.mkdir(parents=True, exist_ok=True)
        manifest = _make_test_manifest()
        run = DurableRun(run_dir, manifest, key=key)
        run.before_unit("u1")
        run.after_unit("u1", "completed_unaided", {"cost_usd": 4.0})
        run.before_unit("u2")
        run.after_unit("u2", "completed_unaided", {"cost_usd": 6.5})
        run.close()
        resumed = DurableRun(run_dir, manifest, resume=True, key=key)
        return (resumed.should_skip("u1") and resumed.should_skip("u2")
                and abs(resumed.skipped_cost_avoided() - 10.5) < 1e-9)
    record("Resume skips completed units and reports money", resume)

    def changed_manifest() -> bool:
        run_dir = scratch / "resume_changed"
        run_dir.mkdir(parents=True, exist_ok=True)
        manifest = _make_test_manifest()
        run = DurableRun(run_dir, manifest, key=key)
        run.after_unit("u1", "completed_unaided")
        run.close()
        changed = dict(manifest)
        changed["version"] = "2.0"
        try:
            DurableRun(run_dir, changed, resume=True, key=key)
            return False
        except NotResumable:
            return True
    record("Resume refuses a changed manifest", changed_manifest)

    def interrupted() -> bool:
        run_dir = scratch / "interrupted"
        run_dir.mkdir(parents=True, exist_ok=True)
        manifest = _make_test_manifest()
        run = DurableRun(run_dir, manifest, key=key)
        run.intent("u2", {"boundary": "."})
        run.close()
        resumed = DurableRun(run_dir, manifest, resume=True, key=key)
        report = resumed.resume_report()
        return ("u2" in report["interrupted_before_outcome"]
                and resumed.should_skip("u2") is False)
    record("Interrupted unit reported before re-run", interrupted)

    def empty_capture() -> bool:
        boundary = scratch / "restore_empty"
        boundary.mkdir(parents=True, exist_ok=True)
        (boundary / "file.txt").write_text("hello", encoding="utf-8")
        quarantine = scratch / "quarantine_empty"
        for bad in (None, Capture(files={})):
            try:
                restore(boundary, bad, quarantine)
                return False
            except UnsafeRestore:
                pass
        return True
    record("Restore with empty/None capture raises UnsafeRestore", empty_capture)

    def roundtrip() -> bool:
        boundary = scratch / "restore_full"
        boundary.mkdir(parents=True, exist_ok=True)
        (boundary / "keep.txt").write_text("original keep", encoding="utf-8")
        (boundary / "modify.txt").write_text("original modify", encoding="utf-8")
        cap = BoundaryCapture.capture(boundary)
        assert cap is not None
        (boundary / "modify.txt").write_text("changed modify", encoding="utf-8")
        (boundary / "new.txt").write_text("new file", encoding="utf-8")
        report = restore(boundary, cap, scratch / "quarantine_full")
        return ((boundary / "modify.txt").read_text(encoding="utf-8") == "original modify"
                and not (boundary / "new.txt").exists()
                and report.quarantined == 1 and report.modified == 1)
    record("Restore matches capture and superseded in quarantine", roundtrip)

    def limits() -> bool:
        boundary = scratch / "limits"
        boundary.mkdir(parents=True, exist_ok=True)
        for i in range(5):
            (boundary / f"f{i}.txt").write_text("x" * 20, encoding="utf-8")
        attempt = BoundaryCapture.attempt(
            boundary, {"max_files": 2, "max_total_bytes": 10_000, "max_file_bytes": 10_000}
        )
        return (attempt.capture is None and attempt.breached == "max_files"
                and attempt.to_receipt()["limits"]["max_files"] == 2)
    record("Capture breach is named in the receipt", limits)

    print("\n=== SELF-TEST RESULTS ===")
    all_pass = True
    for name, passed in results:
        print(f"{'PASS' if passed else 'FAIL'}: {name}")
        if not passed:
            all_pass = False

    if not all_pass:
        print("\nSELF-TEST FAILED")
        sys.exit(1)
    print("\nALL TESTS PASSED")
    print(f"Scratch directory left in place: {scratch}")


if __name__ == "__main__":
    _run_self_test()
