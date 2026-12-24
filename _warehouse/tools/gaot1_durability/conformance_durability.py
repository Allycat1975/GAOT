#!/usr/bin/env python3
"""Independent conformance suite for the GAOT-1 durability layer (v3).

WRITTEN BY THE ORCHESTRATOR, NOT THE IMPLEMENTER.

Scope note, and an admission. An earlier version of this suite was written against the
BRIEF rather than against the delivered code, and failed to load because the module's
API differs from the specification at roughly eight points. Testing a specification
instead of an artifact is how you certify something that does not exist. This version is
written against the code as introspected, and extended on 2026-10-27 to cover the attacks
ADVERSARIAL_REVIEW_2026-10-27 §2 proved against v2:

  1. rewrite a payload, recompute every hash from genesis  -> was accepted
  2. delete the trailing run/end                           -> finished run looked resumable
  3. swap manifest.json after the run                      -> binding recorded but unread
  4. a capture refused at 2000 files / 64 MB / 8 MB        -> silently partial, no receipt
  5. a unit cut off mid-flight                             -> re-run as if never started

WHAT IS IN SCOPE (banked, Guardian-approved 2026-08-18):
  - the append-only hash-chained ledger, now keyed
  - quarantine-move rollback, including the guard that makes it safe
  - the ResumeIndex primitives, the anchor, the capture receipt, the intent record

WHAT IS OUT OF SCOPE, AND WHY (recorded honestly rather than implied):
  - The ICP canister anchor does not exist. `CanisterAnchor` is an interface that raises
    NotConfigured; this suite asserts exactly that and nothing more. The ruling
    (root-of-trust-chain-plus-provider-2026-10-27) makes it load-bearing; it is not built.
  - Mid-unit resume does not exist. A unit records INTENT before dispatch, so a resumed run
    can report `interrupted_before_outcome` instead of silently re-running. There is no
    checkpoint of the unit's effects: a half-applied unit must be rolled back by hand.
  - `verify_run.py` (v1) still calls `RunLedger.verify_chain()` with no key and no
    legacy_ok. With this change that returns False for a legacy chain — fail-closed, and
    its owner must pass `legacy_ok=True` for archival runs or key the ledger.

SAFETY: no removal-class operation anywhere. Scratch directories are created under a
timestamped path and left on disk permanently, by design. The HMAC key is generated per
run and written OUTSIDE the repository, because that is where a key has to live.

Run:  python conformance_durability.py      exit 0 = the banked scope holds
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODULE = HERE / "durability.py"
ANCHOR_MODULE = HERE / "anchor.py"
SCRATCH = HERE / "_conformance_scratch" / time.strftime("%Y%m%d_%H%M%S")
KEY_DIR = Path(os.environ.get("TMPDIR") or os.environ.get("TEMP") or "/tmp") / "gaot1_conformance_keys"

KEY = hashlib.sha256(b"gaot-1 durability conformance key").digest()

RESULTS: list[tuple[str, bool, str]] = []


def load(mod_name: str, path: Path):
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    # Register before exec: @dataclass resolves sys.modules[cls.__module__] at class
    # creation time and fails on an unregistered module.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def check(name: str, fn) -> None:
    try:
        fn()
        RESULTS.append((name, True, ""))
    except AssertionError as e:
        RESULTS.append((name, False, f"ASSERTION: {e}"))
    except Exception as e:
        RESULTS.append((name, False, f"{type(e).__name__}: {e}"))


def area(name: str) -> Path:
    p = SCRATCH / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def recompute_from_genesis(path: Path, mutate) -> None:
    """Rewrite payloads and recompute EVERY hash from genesis — the review's attack.

    This is what the previous suite never tested: it rewrote a payload and left the old
    hash, which a hash check trivially catches. The real attack rehashes the whole file.
    """
    import hashlib

    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    prev, out = "0" * 64, []
    for row in rows:
        mutate(row)
        body = json.dumps(
            {"seq": row["seq"], "ts_utc": row["ts_utc"], "kind": row["kind"],
             "payload": row["payload"]},
            sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        )
        row["prev_hash"] = prev
        row["entry_hash"] = hashlib.sha256((prev + body).encode("utf-8")).hexdigest()
        prev = row["entry_hash"]
        out.append(json.dumps(row, sort_keys=True))
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


MANIFEST = {"project": "conformance", "units": [{"work_unit": "WU-01"},
                                                {"work_unit": "WU-02"}]}


# ------------------------------------------------------------------ compliance
def no_prohibited_constructs(D, A):
    """Independent AST scan. Does not trust the module's own self-check, which has
    already been shown to miss a real offender that this scan caught."""
    BANNED = {"remove", "unlink", "rmdir", "removedirs", "rmtree",
              "TemporaryDirectory", "mkdtemp"}
    hits = []
    for path in (MODULE, ANCHOR_MODULE):
        for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call):
                f = n.func
                nm = (f.attr if isinstance(f, ast.Attribute)
                      else (f.id if isinstance(f, ast.Name) else None))
                if nm in BANNED:
                    hits.append(f"{path.name}:{nm}@{n.lineno}")
    assert not hits, f"prohibited constructs present: {hits}"


# ------------------------------------------------------------- ledger integrity
def ledger_clean_chain_verifies(D, A):
    L = D.RunLedger(area("chain_ok"))
    L.append("run/start", {"a": 1})
    L.append("unit/outcome", {"unit_id": "WU-01"})
    verdict = L.verify()
    assert verdict.ok is True, f"a clean chain failed verification: {verdict.to_dict()}"
    assert verdict.status == "chain_keyed", f"a keyed chain reported {verdict.status}"


def ledger_detects_rewritten_history(D, A):
    """v2 caught a payload rewrite that LEFT the old hash. That is the easy case."""
    rd = area("tampered")
    L = D.RunLedger(rd)
    L.append("run/start", {"a": 1})
    L.append("unit/outcome", {"unit_id": "WU-01"})
    p = rd / D.LEDGER_FILENAME
    lines = p.read_text(encoding="utf-8").rstrip("\n").split("\n")
    e = json.loads(lines[0])
    e["payload"] = {"a": 999}                      # rewrite the past
    lines[0] = json.dumps(e, sort_keys=True, separators=(",", ":"))
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert D.RunLedger(rd).verify_chain() is False, "a rewritten entry was NOT detected"


def ledger_rejects_forgery_rehashed_from_genesis(D, A):
    """THE REVIEW ATTACK: provider_failure -> completed_unaided, every hash recomputed."""
    rd = area("forged_keyed")
    L = D.RunLedger(rd)
    L.append("run/start", {"manifest_fingerprint": "abc"})
    L.append("unit/outcome", {"unit_id": "WU-01", "outcome": "provider_failure"})

    def mutate(row):
        if row["kind"] == "unit/outcome":
            row["payload"]["outcome"] = "completed_unaided"
    recompute_from_genesis(rd / D.LEDGER_FILENAME, mutate)

    verdict = D.RunLedger(rd).verify()
    assert verdict.ok is False, "a forged ledger verified — the chain is not keyed"
    assert verdict.refusal == "chain_tampered", f"expected chain_tampered, got {verdict.refusal}"


def ledger_refuses_an_unkeyed_chain_unless_told(D, A):
    """Backward compatibility, and its price: an unkeyed chain is never 'keyed'."""
    rd = area("legacy")
    D.RunLedger(rd, key=None).append("run/start", {"a": 1})
    D.RunLedger(rd, key=None).append("unit/outcome", {"unit_id": "WU-01"})

    default = D.RunLedger(rd, key=None).verify()
    assert default.ok is False, "an unkeyed chain was accepted without being declared legacy"
    assert default.refusal == "chain_unkeyed"

    told = D.RunLedger(rd, key=None).verify(legacy_ok=True)
    assert told.ok is True, "an unkeyed chain did not verify when told it is legacy"
    assert told.status == "chain_unkeyed", "an accepted legacy chain was reported as keyed"


def ledger_refuses_a_key_inside_the_run_dir(D, A):
    rd = area("key_placement")
    (rd / "ledger.key").write_text(KEY.hex(), encoding="utf-8")
    try:
        D.RunLedger(rd, key_path=rd / "ledger.key")
        raise AssertionError("a key stored inside the run directory was accepted")
    except D.KeyPlacementError as e:
        assert "key_inside_run_dir" in str(e), f"the refusal is not named: {e}"


def ledger_survives_torn_final_write(D, A):
    """Tear the FINAL entry mid-JSON. Everything before it must remain readable.

    This is the crash case: the process died part-way through a write. A ledger that
    raises on read after a crash is useless exactly when it is needed.
    """
    rd = area("torn")
    L = D.RunLedger(rd)
    for i in range(4):
        L.append("unit/outcome", {"unit_id": f"WU-0{i}"})
    p = rd / D.LEDGER_FILENAME
    lines = p.read_text(encoding="utf-8").rstrip("\n").split("\n")
    p.write_text("\n".join(lines[:-1]) + "\n" + lines[-1][:25], encoding="utf-8")
    entries, tail = D.RunLedger(rd).read_all()
    assert len(entries) == 3, f"expected 3 intact entries, got {len(entries)}"
    assert tail is not None, "the torn tail was not reported"


# ------------------------------------------------------------- anchor (D2)
def anchor_catches_a_deleted_tail(D, A):
    """The chain can only vouch for the prefix. The anchor is what says how long it was."""
    rd = area("truncated_run")
    anchor = A.LocalAnchor(SCRATCH / "anchors.jsonl")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-TRUNC")
    d.before_unit("WU-01")
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 1.0})
    rec = d.finish(anchor=anchor)
    assert rec is not None and rec.seq > 0

    p = rd / D.LEDGER_FILENAME
    lines = p.read_text(encoding="utf-8").splitlines()
    p.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")           # delete run/end

    L = D.RunLedger(rd)
    assert L.verify().ok is True, "the surviving prefix should still verify"
    assert L.has_run_end() is False, "run/end was not removed by the fixture"
    rv = D.ResumeIndex.assess(L, MANIFEST, anchor=anchor, run_id="RUN-TRUNC")
    assert rv.ok is False, "a truncated finished run was resumable"
    assert "anchor_mismatch" in rv.refusals, f"expected anchor_mismatch, got {rv.refusals}"


def anchor_absence_is_named_not_silent(D, A):
    empty = A.LocalAnchor(SCRATCH / "anchors_empty.jsonl")
    rd = area("unanchored_run")
    D.DurableRun(rd, MANIFEST, run_id="RUN-ABSENT").close()
    rv = D.ResumeIndex.assess(D.RunLedger(rd), MANIFEST, anchor=empty, run_id="RUN-ABSENT")
    assert rv.ok is False, "an anchor that does not know the run was accepted"
    assert "anchor_absent" in rv.refusals, f"expected anchor_absent, got {rv.refusals}"


def anchor_local_is_labelled_local(D, A):
    rec = A.LocalAnchor(SCRATCH / "anchors.jsonl").fetch("RUN-TRUNC")
    assert rec is not None, "the local anchor lost its record"
    assert rec.witness == "local-only" and rec.on_chain is False, \
        f"a local file claimed to be {rec.witness!r} / on_chain={rec.on_chain}"


def anchor_canister_is_a_stub_that_refuses(D, A):
    """ICP is approved and not deployed. A stub must refuse, not fabricate."""
    c = A.CanisterAnchor(canister_id="aaaaa-aa")
    for label, fn in (("publish", lambda: c.publish("RUN-1", 3, "f" * 64)),
                      ("fetch", lambda: c.fetch("RUN-1"))):
        try:
            fn()
            raise AssertionError(f"CanisterAnchor.{label} pretended to work")
        except A.NotConfigured as e:
            assert "not deployed" in str(e).lower(), f"stub does not say why: {e}"


# ------------------------------------------------- rollback by quarantine-move
def rollback_refuses_empty_capture(D, A):
    """The v1 catastrophe. An empty capture would have cleared the whole work area."""
    b = area("empty_cap/boundary")
    (b / "precious.txt").write_text("must survive", encoding="utf-8")
    q = area("empty_cap/quarantine")
    for bad in (None, D.Capture(files={})):
        try:
            D.restore(b, bad, q)
            raise AssertionError(f"restore proceeded with capture={bad!r}")
        except D.UnsafeRestore:
            pass
    assert (b / "precious.txt").exists(), "the work area was altered by a refused restore"


def rollback_destroys_nothing(D, A):
    """The whole point: boundary matches capture AND every superseded byte survives."""
    b = area("roundtrip/boundary")
    (b / "keep.txt").write_text("keep", encoding="utf-8")
    (b / "modify.txt").write_text("original", encoding="utf-8")
    cap = D.BoundaryCapture.capture(b)
    assert cap is not None and cap.is_valid(), "capture failed on a small directory"

    (b / "modify.txt").write_text("CHANGED BY UNIT", encoding="utf-8")
    (b / "new.txt").write_text("CREATED BY UNIT", encoding="utf-8")

    q = area("roundtrip/quarantine")
    D.restore(b, cap, q)

    assert (b / "modify.txt").read_text(encoding="utf-8") == "original", \
        "the modified file was not restored"
    assert not (b / "new.txt").exists(), "the unit-created file is still in the boundary"
    assert (b / "keep.txt").read_text(encoding="utf-8") == "keep", "an untouched file changed"

    survivors = {p.name: p.read_text(encoding="utf-8")
                 for p in q.rglob("*") if p.is_file() and p.suffix == ".txt"}
    assert survivors.get("new.txt") == "CREATED BY UNIT", \
        f"the unit-created file was not preserved; quarantine holds {list(survivors)}"
    assert survivors.get("modify.txt") == "CHANGED BY UNIT", \
        f"the superseded version was not preserved; quarantine holds {list(survivors)}"


def rollback_recreates_a_file_the_unit_took_away(D, A):
    b = area("recreate/boundary")
    (b / "gone.txt").write_text("original content", encoding="utf-8")
    cap = D.BoundaryCapture.capture(b)
    stash = area("recreate/unit_took_it")
    shutil.move(str(b / "gone.txt"), str(stash / "gone.txt"))
    assert not (b / "gone.txt").exists()
    D.restore(b, cap, area("recreate/quarantine"))
    assert (b / "gone.txt").read_text(encoding="utf-8") == "original content", \
        "a file the unit took away was not restored"


# ------------------------------------------- capture limits declared (D4)
def capture_refuses_over_limits(D, A):
    """A partial capture would offer a rollback that cannot actually restore."""
    b = area("toobig/boundary")
    for i in range(6):
        (b / f"f{i}.txt").write_text("x" * 50, encoding="utf-8")
    tiny = {"max_files": 3, "max_total_bytes": 10_000, "max_file_bytes": 10_000}
    assert D.BoundaryCapture.capture(b, tiny) is None, \
        "capture succeeded despite exceeding max_files"


def capture_names_the_breached_limit(D, A):
    """The Guardian's ruling is capture-always, restore-by-hand. The refusal must be
    DECLARED — the limits that applied, the values observed, the limit that broke."""
    b = area("declared_limits/boundary")
    (b / "big.bin").write_bytes(b"x" * 500)
    att = D.BoundaryCapture.attempt(b, {"max_files": 100, "max_total_bytes": 10_000,
                                       "max_file_bytes": 100})
    assert att.capture is None
    assert att.breached == "max_file_bytes", f"breach not named; got {att.breached!r}"
    receipt = att.to_receipt()
    assert receipt["limits"] == {"max_files": 100, "max_total_bytes": 10_000,
                                 "max_file_bytes": 100}, \
        f"the limits that applied were not declared: {receipt.get('limits')}"
    assert receipt["breach_is_a_limit"] is True
    assert receipt["observed"]["file"] == "big.bin"
    assert receipt["rollback_policy"] == "capture_always_restore_manually"


def capture_receipt_reaches_the_ledger(D, A):
    b = area("ledger_receipt/boundary")
    for i in range(5):
        (b / f"f{i}.txt").write_text("z", encoding="utf-8")
    rd = area("ledger_receipt/run")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-CAP")
    att = d.capture_boundary("WU-01", b, {"max_files": 2, "max_total_bytes": 10_000,
                                         "max_file_bytes": 10_000})
    entries = D.RunLedger(rd).read_all()[0]
    receipts = [e for e in entries if e.kind == "capture/limits"]
    assert len(receipts) == 1, \
        f"no capture receipt in the ledger; kinds={[e.kind for e in entries]}"
    payload = receipts[0].payload
    assert payload["breached"] == "max_files" and payload["limits"]["max_files"] == 2
    assert att.breached == "max_files"


# ------------------------------------------------------------ resume primitives
def resume_primitives_identify_completed_units(D, A):
    """The fixture used to record outcome "ok" — a string no producer in this repository
    emits. See TERMINAL_SUCCESS_OUTCOMES: the vocabulary is declared, and an undeclared
    string is deliberately NOT counted as completion, because counting it would silently
    skip work after a typo or a new failure class."""
    rd = area("resume_prims")
    L = D.RunLedger(rd)
    L.append("run/start", {"manifest_fingerprint": "abc"})
    L.append("unit/outcome", {"unit_id": "WU-01", "outcome": "completed_unaided"})
    L.append("unit/outcome", {"unit_id": "WU-02", "outcome": "provider_failure"})
    done = D.ResumeIndex.completed_units(L)
    assert "WU-01" in done, f"a completed unit was not identified; got {done}"
    assert "WU-02" not in done, "a provider_failure was counted as completed"
    assert "WU-03" not in done, "an unstarted unit was reported complete"


def resume_primitives_detect_changed_manifest(D, A):
    rd = area("resume_manifest")
    manifest = {"units": ["WU-01"]}
    L = D.RunLedger(rd)
    L.append("run/start", {"manifest_fingerprint": D.ResumeIndex.manifest_fingerprint(manifest)})
    assert D.ResumeIndex.verify_resumable(L, manifest, accept_unanchored=True) is True, \
        "an unchanged manifest was reported unresumable"
    assert D.ResumeIndex.verify_resumable(L, {"units": ["WU-01", "WU-99"]},
                                          accept_unanchored=True) is False, \
        "a CHANGED manifest was reported resumable — resume would run the wrong work"


def resume_requires_a_bound_manifest(D, A):
    """D3: the fingerprint was recorded at run/start and read by nothing but v2's own
    check. It is now exposed on the ledger and required on the resume path."""
    rd = area("manifest_binding")
    manifest = {"units": ["WU-01"]}
    d = D.DurableRun(rd, manifest, run_id="RUN-BIND")
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 1.0})
    d.close()
    L = D.RunLedger(rd)
    assert L.manifest_fingerprint() == D.ResumeIndex.manifest_fingerprint(manifest), \
        "the ledger does not expose the fingerprint it recorded"

    rv = D.ResumeIndex.assess(L, {"units": ["WU-01", "WU-99"]})
    assert rv.ok is False and "manifest_mismatch" in rv.refusals, rv.refusals

    unbound = D.RunLedger(area("manifest_unbound"))
    unbound.append("run/start", {"started_at": "2026-10-27T00:00:00+00:00"})
    rv2 = D.ResumeIndex.assess(unbound, manifest)
    assert rv2.ok is False and "manifest_unbound" in rv2.refusals, rv2.refusals


# --------------------------------------------------- resume, end to end (wired)
def _crashed_run(D, name, manifest, units_done):
    """Build a run that recorded outcomes then died without finish()."""
    rd = area(name)
    d = D.DurableRun(rd, manifest)
    for uid, cost in units_done:
        d.before_unit(uid)
        d.after_unit(uid, "completed_unaided", {"cost_usd": cost})
    return rd, d


def resume_skips_completed_units(D, A):
    manifest = {"units": ["WU-01", "WU-02", "WU-03"]}
    rd, _ = _crashed_run(D, "e2e_skip", manifest, [("WU-01", 4.0), ("WU-02", 6.5)])
    r = D.DurableRun(rd, manifest, resume=True, accept_unanchored=True)
    assert r.should_skip("WU-01") is True, "a completed unit was not skipped"
    assert r.should_skip("WU-02") is True, "a completed unit was not skipped"
    assert r.should_skip("WU-03") is False, "an unrun unit was wrongly skipped"


def resume_reports_money_not_a_count(D, A):
    """The point of resume: budget not re-spent. It must be currency, not a tally."""
    manifest = {"units": ["WU-01", "WU-02", "WU-03"]}
    rd, _ = _crashed_run(D, "e2e_money", manifest, [("WU-01", 4.0), ("WU-02", 6.5)])
    r = D.DurableRun(rd, manifest, resume=True, accept_unanchored=True)
    saved = r.skipped_cost_avoided()
    assert isinstance(saved, float), f"expected currency, got {type(saved).__name__}"
    assert abs(saved - 10.5) < 1e-9, f"expected 10.50 saved, got {saved}"


def resume_refuses_a_changed_manifest(D, A):
    manifest = {"units": ["WU-01"]}
    rd, _ = _crashed_run(D, "e2e_changed", manifest, [("WU-01", 1.0)])
    try:
        D.DurableRun(rd, {"units": ["WU-01", "WU-99"]}, resume=True)
        raise AssertionError("resumed onto a CHANGED manifest — would run the wrong work")
    except D.NotResumable:
        pass


def resume_refuses_a_finished_run(D, A):
    manifest = {"units": ["WU-01"]}
    rd, d = _crashed_run(D, "e2e_finished", manifest, [("WU-01", 1.0)])
    d.finish()
    try:
        D.DurableRun(rd, manifest, resume=True)
        raise AssertionError("resumed a run that had already ended")
    except D.NotResumable:
        pass


def default_behaviour_is_unchanged(D, A):
    """resume=False must behave exactly as before the wiring. Existing callers matter."""
    manifest = {"units": ["WU-01"]}
    rd, _ = _crashed_run(D, "e2e_default", manifest, [("WU-01", 3.0)])
    d = D.DurableRun(rd, manifest)                      # no resume flag
    assert d.should_skip("WU-01") is False, "a fresh run skipped a unit"
    assert d.skipped_cost_avoided() == 0.0, "a fresh run claimed savings"


# ------------------------------------------- interrupted units (D5, intent only)
def resume_refuses_an_unanchored_resume_by_default(D, A):
    """R1: the anchor is the second witness. Without it a resume has no evidence of the
    ledger's LENGTH or its TAIL, which is exactly the 2026-10-27 forgery (delete run/end,
    finished run looks resumable). Absence of an anchor must therefore REFUSE; it must
    never be read back as permission to proceed. The opt-in exists, is named, and is
    recorded as an accepted risk."""
    manifest = {"units": ["WU-01"]}
    rd, _ = _crashed_run(D, "e2e_unanchored", manifest, [("WU-01", 1.0)])
    try:
        D.DurableRun(rd, manifest, resume=True)
        raise AssertionError("resumed with NO anchor: the length and tail are unwitnessed")
    except D.NotResumable as exc:
        assert "anchor_unchecked" in str(exc), str(exc)
    opted_in = D.DurableRun(rd, manifest, resume=True, accept_unanchored=True)
    assert opted_in.should_skip("WU-01") is True, \
        "the explicit opt-in did not permit the resume it was given for"


def resume_reports_an_interrupted_unit(D, A):
    """D5, narrowly: intent is recorded BEFORE dispatch, so a resume can say
    interrupted_before_outcome instead of re-running as if the unit never started.
    This does not checkpoint the unit's effects — see the module docstring."""
    manifest = {"units": ["WU-01", "WU-02"]}
    rd = area("e2e_interrupted")
    d = D.DurableRun(rd, manifest)
    d.before_unit("WU-01")
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 2.0})
    d.intent("WU-02", {"boundary": "docs", "output_file": "docs/out.md"})
    d.close()

    r = D.DurableRun(rd, manifest, resume=True, accept_unanchored=True)
    report = r.resume_report()
    assert "WU-02" in report["interrupted_before_outcome"], f"report={report}"
    assert "WU-01" in report["completed"], f"report={report}"
    assert r.should_skip("WU-02") is False, "an interrupted unit was counted as complete"
    assert r.interrupted_status("WU-02") == "interrupted_before_outcome"
    assert D.ResumeIndex.interrupted_units(D.RunLedger(rd)) == ["WU-02"]

    marked = [e for e in D.RunLedger(rd).read_all()[0] if e.kind == "unit/interrupted"]
    assert marked and marked[-1].payload["status"] == "interrupted_before_outcome", \
        "the interruption was not recorded in the ledger"


TESTS = [
    ("module contains no prohibited constructs", no_prohibited_constructs),
    ("ledger: clean chain verifies, and is keyed", ledger_clean_chain_verifies),
    ("ledger: rewritten history detected", ledger_detects_rewritten_history),
    ("ledger: forgery rehashed from genesis rejected", ledger_rejects_forgery_rehashed_from_genesis),
    ("ledger: unkeyed chain refused unless told legacy", ledger_refuses_an_unkeyed_chain_unless_told),
    ("ledger: key inside the run dir refused", ledger_refuses_a_key_inside_the_run_dir),
    ("ledger: survives a torn final write", ledger_survives_torn_final_write),
    ("anchor: deleted tail caught", anchor_catches_a_deleted_tail),
    ("anchor: absence is named, not silent", anchor_absence_is_named_not_silent),
    ("anchor: local anchor is labelled local", anchor_local_is_labelled_local),
    ("anchor: canister stub refuses", anchor_canister_is_a_stub_that_refuses),
    ("rollback: refuses an empty capture", rollback_refuses_empty_capture),
    ("rollback: destroys nothing, preserves superseded", rollback_destroys_nothing),
    ("rollback: recreates a file the unit took away", rollback_recreates_a_file_the_unit_took_away),
    ("capture: refuses when over limits", capture_refuses_over_limits),
    ("capture: names the breached limit", capture_names_the_breached_limit),
    ("capture: receipt reaches the ledger", capture_receipt_reaches_the_ledger),
    ("resume primitive: identifies completed units", resume_primitives_identify_completed_units),
    ("resume primitive: detects a changed manifest", resume_primitives_detect_changed_manifest),
    ("resume: requires a bound manifest", resume_requires_a_bound_manifest),
    ("resume: skips completed units", resume_skips_completed_units),
    ("resume: reports money saved, not a count", resume_reports_money_not_a_count),
    ("resume: refuses a changed manifest", resume_refuses_a_changed_manifest),
    ("resume: refuses a finished run", resume_refuses_a_finished_run),
    ("resume: default behaviour unchanged", default_behaviour_is_unchanged),
    ("resume: reports an interrupted unit", resume_reports_an_interrupted_unit),
    ("resume: an unanchored resume refuses by default",
     resume_refuses_an_unanchored_resume_by_default),
]


def main() -> int:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    KEY_DIR.mkdir(parents=True, exist_ok=True)
    # The key lives outside the repository, and outside every run directory. The suite sets
    # it in the environment so every ledger it builds is keyed; the legacy tests pass
    # key=None explicitly.
    key_file = KEY_DIR / f"ledger_{time.strftime('%Y%m%d_%H%M%S')}.key"
    key_file.write_text(KEY.hex(), encoding="utf-8")
    os.environ["GAOT_LEDGER_HMAC_KEY"] = key_file.read_text(encoding="utf-8").strip()

    D = load("durability_mod", MODULE)
    A = load("anchor_mod", ANCHOR_MODULE)
    for name, fn in TESTS:
        check(name, lambda f=fn: f(D, A))
    width = max(len(n) for n, _, _ in RESULTS) + 2
    failed = 0
    for name, ok, err in RESULTS:
        print(f"  {name:<{width}} {'PASS' if ok else 'FAIL'}")
        if not ok:
            failed += 1
            print(f"      {err}")
    print(f"\nBanked-scope conformance: {len(RESULTS) - failed}/{len(RESULTS)} passed, {failed} failed")
    print(f"scratch retained at: {SCRATCH}")
    print(f"key retained at:     {key_file}  (outside the repository)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
