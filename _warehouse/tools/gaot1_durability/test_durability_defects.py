#!/usr/bin/env python3
"""Red-first tests for the five durability defects in ADVERSARIAL_REVIEW_2026-10-27 §2.

Each test names the attack from the review, not the implementation:

  D1  unkeyed chain is forgeable — rewrite payload, recompute every hash from genesis
  D2  deleting the tail makes a finished run resumable
  D3  the manifest can be swapped after the run
  D4  a refused capture is a silent partial — the limits are not declared
  D5  resume re-runs a whole unit because there is no intent record

Run:  python test_durability_defects.py        exit 0 = all five closed
Written before the fix. Every test in this file failed on the 2026-10-27 code.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Unique per INVOCATION, not per second. A same-second re-run used to reuse the previous
# run's ledger files and double-count the same outcomes ("expected 10.50 saved, got 21.0").
STAMP = time.strftime("%Y%m%d_%H%M%S") + f"_{os.getpid()}"
SCRATCH = HERE / "_defect_scratch" / STAMP
# The key lives OUTSIDE the run directory, and outside the repo. Tests prove both.
KEY_ROOT = Path(os.environ.get("TMPDIR") or os.environ.get("TEMP") or "/tmp") / "gaot1_defect_keys"
KEY_FILE = KEY_ROOT / f"ledger_{STAMP}.key"
# The anchor also lives OUTSIDE every run directory, and is scoped per test run so a
# repeated run does not re-publish a different head for the same run id (AnchorConflict).
ANCHOR_FILE = SCRATCH / "anchors.jsonl"
KEY = hashlib.sha256(b"gaot-1 durability defect suite key").digest()

RESULTS: list[tuple[str, bool, str, str]] = []


def load(mod_name: str, filename: str):
    spec = importlib.util.spec_from_file_location(mod_name, HERE / filename)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def check(defect: str, name: str, fn, D, A) -> None:
    try:
        fn(D, A)
        RESULTS.append((defect, name, True, ""))
    except AssertionError as e:
        RESULTS.append((defect, name, False, f"ASSERTION: {e}"))
    except Exception as e:
        RESULTS.append((defect, name, False, f"{type(e).__name__}: {e}"))


def area(name: str) -> Path:
    p = SCRATCH / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def rewrite_ledger(path: Path, new_payload_for) -> None:
    """Rewrite payloads and recompute EVERY hash from genesis — the review's attack."""
    lines = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    prev = "0" * 64
    out = []
    for entry in lines:
        new = new_payload_for(entry)
        if new is not None:
            entry["payload"] = new
        body = json.dumps(
            {"seq": entry["seq"], "ts_utc": entry["ts_utc"], "kind": entry["kind"],
             "payload": entry["payload"]},
            sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        )
        import hashlib
        entry["prev_hash"] = prev
        entry["entry_hash"] = hashlib.sha256((prev + body).encode("utf-8")).hexdigest()
        prev = entry["entry_hash"]
        out.append(json.dumps(entry, sort_keys=True))
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


MANIFEST = {"project": "test", "units": [{"work_unit": "WU-01"}, {"work_unit": "WU-02"}]}


# ---------------------------------------------------------------- D1 forgery
def d1_keyed_chain_rejects_recomputed_forgery(D, A):
    """The exact review attack: provider_failure -> completed_unaided, all hashes recomputed."""
    rd = area("d1_forge")
    L = D.RunLedger(rd, key=KEY)
    L.append("run/start", {"manifest_fingerprint": D.ResumeIndex.manifest_fingerprint(MANIFEST)})
    L.append("unit/outcome", {"unit_id": "WU-01", "outcome": "provider_failure", "details": {}})
    assert L.verify().ok is True, "a freshly written keyed chain failed to verify"

    rewrite_ledger(rd / D.LEDGER_FILENAME,
                   lambda e: ({"unit_id": "WU-01", "outcome": "completed_unaided", "details": {}}
                              if e["kind"] == "unit/outcome" else None))

    v = D.RunLedger(rd, key=KEY).verify()
    assert v.ok is False, "a forged ledger verified — the chain is still unkeyed"
    assert v.refusal == "chain_tampered", f"expected chain_tampered, got {v.refusal!r}"


def d1_downgrade_to_unkeyed_is_reported(D, A):
    """Stripping the scheme field must not launder a keyed chain into a pass."""
    rd = area("d1_downgrade")
    L = D.RunLedger(rd, key=KEY)
    L.append("run/start", {"a": 1})
    p = rd / D.LEDGER_FILENAME
    lines = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    for e in lines:
        e.pop("scheme", None)
        e.pop("key_id", None)
    p.write_text("\n".join(json.dumps(e, sort_keys=True) for e in lines) + "\n", encoding="utf-8")
    rewrite_ledger(p, lambda e: None)              # consistent sha256 chain, no scheme
    v = D.RunLedger(rd, key=KEY).verify()
    assert v.ok is False, "a keyed chain downgraded to unkeyed was accepted"
    assert v.refusal == "chain_unkeyed", f"expected chain_unkeyed, got {v.refusal!r}"


def d1_legacy_chain_verifies_only_when_told(D, A):
    rd = area("d1_legacy")
    L = D.RunLedger(rd, key=None)                  # explicit: no key
    L.append("run/start", {"a": 1})
    L.append("unit/outcome", {"unit_id": "WU-01", "outcome": "completed_unaided"})

    v = D.RunLedger(rd, key=None).verify()
    assert v.ok is False, "a keyless chain was accepted without being told it is legacy"
    assert v.refusal == "chain_unkeyed"

    v2 = D.RunLedger(rd, key=None).verify(legacy_ok=True)
    assert v2.ok is True, "a keyless chain did not verify when the verifier said 'legacy'"
    assert v2.status == "chain_unkeyed", "an accepted legacy chain was reported as keyed"
    assert v2.scheme == "unkeyed"

    assert D.RunLedger(rd, key=None).verify_chain() is False
    assert D.RunLedger(rd, key=None).verify_chain(legacy_ok=True) is True


def d1_wrong_key_is_not_a_tamper_verdict(D, A):
    rd = area("d1_wrongkey")
    D.RunLedger(rd, key=KEY).append("run/start", {"a": 1})
    v = D.RunLedger(rd, key=b"\x01" * 32).verify()
    assert v.ok is False
    assert v.refusal == "chain_key_mismatch", f"expected chain_key_mismatch, got {v.refusal!r}"


def d1_key_inside_run_dir_is_refused(D, A):
    rd = area("d1_keyplace")
    bad = rd / "ledger.key"
    bad.write_text(KEY.hex(), encoding="utf-8")
    try:
        D.RunLedger(rd, key_path=bad)
        raise AssertionError("a key stored inside the run directory was accepted")
    except D.KeyPlacementError as e:
        assert "key_inside_run_dir" in str(e), f"refusal not named: {e}"


# ------------------------------------------------------------------ D2 anchor
def d2_deleted_tail_is_detected_by_the_anchor(D, A):
    rd = area("d2_truncate")
    anchor = A.LocalAnchor(ANCHOR_FILE)
    run_id = "RUN-TRUNC-01"
    d = D.DurableRun(rd, MANIFEST, run_id=run_id)
    d.before_unit("WU-01")
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 1.0})
    d.before_unit("WU-02")
    d.after_unit("WU-02", "completed_unaided", {"cost_usd": 2.0})
    rec = d.finish(anchor=anchor, run_id=run_id)
    assert rec.seq == 6 and rec.head_hash, f"unexpected anchor record {rec}"

    p = rd / D.LEDGER_FILENAME
    lines = p.read_text(encoding="utf-8").splitlines()
    p.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")      # delete run/end

    L = D.RunLedger(rd, key=KEY)
    assert L.verify().ok is True, "the surviving prefix should still verify"
    assert L.has_run_end() is False

    rv = D.ResumeIndex.assess(L, MANIFEST, anchor=anchor, run_id=run_id)
    assert rv.ok is False, "a truncated finished run was resumable"
    assert "anchor_mismatch" in rv.refusals, f"expected anchor_mismatch, got {rv.refusals}"
    assert D.ResumeIndex.verify_resumable(L, MANIFEST, anchor=anchor, run_id=run_id) is False


def d2_missing_anchor_is_a_named_refusal_never_a_pass(D, A):
    rd = area("d2_absent")
    empty_anchor = A.LocalAnchor(SCRATCH / "anchors_empty.jsonl")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-ABSENT-01")
    d.close()                                        # crashed, never finished, never anchored
    rv = D.ResumeIndex.assess(D.RunLedger(rd, key=KEY), MANIFEST,
                              anchor=empty_anchor, run_id="RUN-ABSENT-01")
    assert "anchor_absent" in rv.refusals, f"expected anchor_absent, got {rv.refusals}"
    assert rv.ok is False


def d2_local_anchor_says_it_is_local(D, A):
    rec = A.LocalAnchor(ANCHOR_FILE).fetch("RUN-TRUNC-01")
    assert rec is not None, "the local anchor lost its record"
    assert rec.witness == "local-only", f"a local anchor claimed {rec.witness!r}"
    assert rec.on_chain is False, "a local file anchor claimed to be on-chain"
    assert rec.to_dict()["on_chain"] is False


def d2_local_anchor_refuses_a_path_in_the_run_dir(D, A):
    rd = area("d2_place")
    try:
        A.LocalAnchor(rd / "anchor.jsonl", run_dir=rd)
        raise AssertionError("the anchor was allowed inside the run directory it binds")
    except A.AnchorMisplaced as e:
        assert "anchor_inside_run_dir" in str(e), f"refusal not named: {e}"


def d2_canister_anchor_is_an_honest_stub(D, A):
    c = A.CanisterAnchor(canister_id="aaaaa-aa")
    for fn in (lambda: c.publish("RUN-1", 3, "f" * 64), lambda: c.fetch("RUN-1")):
        try:
            fn()
            raise AssertionError("the canister anchor pretended to work")
        except A.NotConfigured as e:
            assert "not deployed" in str(e).lower(), f"stub does not say why it is a stub: {e}"


# --------------------------------------------------------------- D3 manifest
def d3_manifest_binding_is_required(D, A):
    rd = area("d3_swap")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-SWAP-01")
    d.before_unit("WU-01")
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 1.0})
    d.close()

    L = D.RunLedger(rd, key=KEY)
    assert L.manifest_fingerprint() == D.ResumeIndex.manifest_fingerprint(MANIFEST), \
        "the ledger does not expose the fingerprint it recorded at run/start"

    swapped = {"project": "test", "units": [{"work_unit": "WU-01"}, {"work_unit": "WU-99"}]}
    rv = D.ResumeIndex.assess(L, swapped)
    assert rv.ok is False
    assert "manifest_mismatch" in rv.refusals, f"expected manifest_mismatch, got {rv.refusals}"


def d3_unbound_run_start_is_refused(D, A):
    rd = area("d3_unbound")
    L = D.RunLedger(rd, key=KEY)
    L.append("run/start", {"started_at": "2026-10-27T00:00:00+00:00"})     # no fingerprint
    rv = D.ResumeIndex.assess(L, MANIFEST)
    assert rv.ok is False
    assert "manifest_unbound" in rv.refusals, f"expected manifest_unbound, got {rv.refusals}"


# ---------------------------------------------------------------- D4 capture
def d4_breached_limit_is_named_in_the_receipt(D, A):
    b = area("d4_files/boundary")
    for i in range(6):
        (b / f"f{i}.txt").write_text("x" * 50, encoding="utf-8")
    att = D.BoundaryCapture.attempt(b, {"max_files": 3, "max_total_bytes": 10_000,
                                       "max_file_bytes": 10_000})
    assert att.capture is None, "capture succeeded over max_files"
    assert att.breached == "max_files", f"breach not named; got {att.breached!r}"
    rec = att.to_receipt()
    assert rec["limits"] == {"max_files": 3, "max_total_bytes": 10_000, "max_file_bytes": 10_000}, \
        f"the limits that applied were not declared: {rec.get('limits')}"
    assert rec["breached"] == "max_files"
    assert rec["captured"] is False


def d4_each_limit_reports_its_own_name(D, A):
    b = area("d4_bytes/boundary")
    (b / "big.bin").write_bytes(b"x" * 500)
    att = D.BoundaryCapture.attempt(b, {"max_files": 100, "max_total_bytes": 10_000,
                                       "max_file_bytes": 100})
    assert att.breached == "max_file_bytes", f"got {att.breached!r}"

    b2 = area("d4_total/boundary")
    for i in range(4):
        (b2 / f"f{i}.txt").write_bytes(b"y" * 60)
    att2 = D.BoundaryCapture.attempt(b2, {"max_files": 100, "max_total_bytes": 100,
                                         "max_file_bytes": 1000})
    assert att2.breached == "max_total_bytes", f"got {att2.breached!r}"


def d4_ledger_records_the_capture_receipt(D, A):
    """The Guardian's ruling is capture-always, so a refusal must be DECLARED, not silent."""
    b = area("d4_ledger/boundary")
    for i in range(5):
        (b / f"f{i}.txt").write_text("z", encoding="utf-8")
    rd = area("d4_ledger/run")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-CAP-01")
    att = d.capture_boundary("WU-01", b, {"max_files": 2, "max_total_bytes": 10_000,
                                         "max_file_bytes": 10_000})
    entries = D.RunLedger(rd, key=KEY).read_all()[0]
    cap = [e for e in entries if e.kind == "capture/limits"]
    assert len(cap) == 1, f"no capture receipt was recorded; kinds={[e.kind for e in entries]}"
    p = cap[0].payload
    assert p["breached"] == "max_files" and p["limits"]["max_files"] == 2
    assert att.breached == "max_files"


# ----------------------------------------------------------------- D5 intent
def d5_interrupted_unit_is_reported_not_rerun_silently(D, A):
    rd = area("d5_intent")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-INT-01")
    d.before_unit("WU-01")
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 2.0})
    d.intent("WU-02", {"boundary": "docs", "output_file": "docs/out.md"})   # dispatched, no outcome
    d.close()

    r = D.DurableRun(rd, MANIFEST, resume=True, run_id="RUN-INT-01", accept_unanchored=True)
    report = r.resume_report()
    assert "WU-02" in report["interrupted_before_outcome"], \
        f"an interrupted unit was not reported; report={report}"
    assert "WU-01" in report["completed"]
    assert r.should_skip("WU-02") is False, "an interrupted unit was counted as complete"

    ints = D.ResumeIndex.interrupted_units(D.RunLedger(rd, key=KEY))
    assert ints == ["WU-02"], f"interrupted_units said {ints}"
    ledger = D.RunLedger(rd, key=KEY)
    marked = [e for e in ledger.read_all()[0] if e.kind == "unit/interrupted"]
    assert marked and marked[-1].payload["status"] == "interrupted_before_outcome"


def d5_intent_is_written_before_dispatch(D, A):
    rd = area("d5_before")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-INT-02")
    seq_intent = d.intent("WU-01", {"boundary": "docs"}).seq
    seq_outcome = d.after_unit("WU-01", "completed_unaided").seq
    assert seq_intent < seq_outcome, "the intent record was not written before the outcome"


# =========================================================================
# R1..R9 — the nine defects of the second 2026-10-27 pass, red-first.
# Each test names the attack as measured, not the implementation.
# =========================================================================

import base64
import hashlib
import shutil
import warnings as _warnings


def rehash_entries(path: Path, mutate) -> None:
    """Rewrite rows and recompute EVERY hash with the ledger's OWN key.

    This is the insider/writer forgery: the attacker holds the key (or is the writer),
    so only the fields the chain itself does not cover can save the verifier — the
    anchor, the run id, the timestamp rules.
    """
    import hmac as _hmac

    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    prev, out = "0" * 64, []
    for row in rows:
        mutate(row)
        if row.get("scheme") == "hmac-sha256":
            body = json.dumps({"seq": row["seq"], "ts_utc": row["ts_utc"], "kind": row["kind"],
                               "payload": row["payload"], "scheme": row["scheme"],
                               "key_id": row["key_id"]},
                              sort_keys=True, separators=(",", ":"), ensure_ascii=True)
            digest = _hmac.new(KEY, (prev + body).encode("utf-8"), hashlib.sha256).hexdigest()
        else:
            body = json.dumps({"seq": row["seq"], "ts_utc": row["ts_utc"], "kind": row["kind"],
                               "payload": row["payload"]},
                              sort_keys=True, separators=(",", ":"), ensure_ascii=True)
            digest = hashlib.sha256((prev + body).encode("utf-8")).hexdigest()
        row["prev_hash"] = prev
        row["entry_hash"] = digest
        prev = digest
        out.append(json.dumps(row, sort_keys=True))
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


# ------------------------------------------------------------------- R1 anchor
def r1_unanchored_resume_is_refused_by_default(D, A):
    """The 2026-10-27 forgery still worked because a missing anchor was only a
    declaration. It must be a refusal, and never the default."""
    rd = area("r1_unanchored")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-R1A")
    d.before_unit("WU-01")
    d.after_unit("WU-01", "provider_failure", {"cost_usd": 1.0})
    d.close()

    rv = D.ResumeIndex.assess(D.RunLedger(rd, key=KEY), MANIFEST, run_id="RUN-R1A")
    assert rv.ok is False, f"an unanchored run was resumable by default: {rv.to_dict()}"
    assert "anchor_unchecked" in rv.refusals, f"expected anchor_unchecked, got {rv.refusals}"

    try:
        D.DurableRun(rd, MANIFEST, resume=True, run_id="RUN-R1A")
        raise AssertionError("DurableRun(resume=True) accepted a run with no anchor at all")
    except D.NotResumable as e:
        assert "anchor_unchecked" in str(e), f"the refusal is not named: {e}"


def r1_accept_unanchored_is_named_recorded_and_opt_in(D, A):
    """An explicit opt-in is allowed — but it is recorded as an accepted risk."""
    rd = area("r1_accepted")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-R1B")
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 1.0})
    d.close()

    rv = D.ResumeIndex.assess(D.RunLedger(rd, key=KEY), MANIFEST, run_id="RUN-R1B",
                              accept_unanchored=True)
    assert rv.ok is True, f"an explicit accept_unanchored still refused: {rv.refusals}"
    assert "anchor_unchecked_accepted_risk" in rv.declarations, \
        f"the accepted risk was not recorded by name: {rv.declarations}"
    assert rv.detail.get("anchor_unchecked_accepted") is True, rv.detail

    r = D.DurableRun(rd, MANIFEST, resume=True, run_id="RUN-R1B", accept_unanchored=True)
    report = r.resume_report()
    assert "anchor_unchecked_accepted_risk" in report["declarations"], report


def r1_measured_forgery_is_refused_end_to_end(D, A):
    """The reviewer's exact attack, replayed: write access to the run directory, NO key,
    GAOT_LEDGER_LEGACY_OK=1. outcome rewritten, keying stripped, rehashed from genesis,
    run/end deleted. It must not resume."""
    rd = area("r1_forgery/run")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-FORGE")
    d.after_unit("WU-01", "provider_failure", {"cost_usd": 3.0})
    d.after_unit("WU-02", "provider_failure", {"cost_usd": 3.0})
    d.finish()

    p = rd / D.LEDGER_FILENAME
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    rows = [r for r in rows if r["kind"] != "run/end"]           # delete the tail
    for r in rows:
        if r["kind"] == "unit/outcome":
            r["payload"]["outcome"] = "completed_unaided"
        r.pop("scheme", None)                                    # strip the keying
        r.pop("key_id", None)
    prev, out = "0" * 64, []
    for r in rows:
        body = json.dumps({"seq": r["seq"], "ts_utc": r["ts_utc"], "kind": r["kind"],
                           "payload": r["payload"]},
                          sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        r["prev_hash"] = prev
        r["entry_hash"] = hashlib.sha256((prev + body).encode("utf-8")).hexdigest()
        prev = r["entry_hash"]
        out.append(json.dumps(r, sort_keys=True))
    p.write_text("\n".join(out) + "\n", encoding="utf-8")

    saved_env = os.environ.get("GAOT_LEDGER_LEGACY_OK")
    os.environ["GAOT_LEDGER_LEGACY_OK"] = "1"
    try:
        L = D.RunLedger(rd, key=None)
        # The forgery is still self-consistent, which is exactly why the chain cannot be
        # the only witness. This is the honest part of the red state, not a pass.
        assert L.verify().ok is True, "the fixture is wrong: the forgery does not verify"
        assert D.ResumeIndex.completed_units(L) == ["WU-01", "WU-02"]

        rv = D.ResumeIndex.assess(L, MANIFEST, run_id="RUN-FORGE")
        assert rv.ok is False, "the 2026-10-27 forgery RESUMED again: the anchor is opt-in"
        assert "anchor_unchecked" in rv.refusals, f"refusals={rv.refusals}"
        assert "chain_unkeyed" in rv.declarations, f"declarations={rv.declarations}"

        try:
            D.DurableRun(rd, MANIFEST, resume=True, run_id="RUN-FORGE")
            raise AssertionError("DurableRun accepted the forged, unanchored, unkeyed run")
        except D.NotResumable:
            pass
    finally:
        if saved_env is None:
            os.environ.pop("GAOT_LEDGER_LEGACY_OK", None)
        else:
            os.environ["GAOT_LEDGER_LEGACY_OK"] = saved_env


def r1_verify_takes_the_anchor_so_length_is_part_of_the_verdict(D, A):
    """`verify()` must be able to answer "is this the anchored chain", not just
    "is this file internally consistent"."""
    anchor = A.LocalAnchor(ANCHOR_FILE)
    rd = area("r1_verify_anchor")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-R1T", anchor=anchor)
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 1.0})
    d.finish(anchor=anchor)

    whole = D.RunLedger(rd, key=KEY).verify(anchor=anchor, run_id="RUN-R1T")
    assert whole.ok is True, f"the intact anchored chain failed: {whole.to_dict()}"

    p = rd / D.LEDGER_FILENAME
    lines = p.read_text(encoding="utf-8").splitlines()
    p.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")      # delete run/end

    v = D.RunLedger(rd, key=KEY).verify(anchor=anchor, run_id="RUN-R1T")
    assert v.ok is False, "verify() with an anchor accepted a ledger that is not the anchored one"
    assert v.refusal == "anchor_mismatch", f"expected anchor_mismatch, got {v.refusal!r}"


# ----------------------------------------------------------------- R2 run id
def r2_a_ledger_copied_into_another_run_dir_is_refused(D, A):
    """Splice: copy run A's ledger into run B's directory. run/start says splice_A,
    the directory says splice_B, and nothing compared them."""
    a, b = area("r2_splice_A"), area("r2_splice_B")
    d = D.DurableRun(a, MANIFEST, run_id="splice_A")
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 1.0})
    d.close()
    shutil.copy(str(a / D.LEDGER_FILENAME), str(b / D.LEDGER_FILENAME))

    v = D.RunLedger(b, key=KEY).verify()
    assert v.ok is False, "a ledger living in the wrong run directory verified"
    assert v.refusal == "run_id_mismatch", f"expected run_id_mismatch, got {v.refusal!r}"

    rv = D.ResumeIndex.assess(D.RunLedger(b, key=KEY), MANIFEST, accept_unanchored=True)
    assert rv.ok is False and "run_id_mismatch" in rv.refusals, rv.to_dict()

    try:
        D.DurableRun(b, MANIFEST, resume=True, accept_unanchored=True)
        raise AssertionError("a spliced ledger was resumable")
    except D.NotResumable as e:
        assert "run_id_mismatch" in str(e), f"the refusal is not named: {e}"


def r2_the_callers_run_id_must_match_the_recorded_one(D, A):
    rd = area("r2_caller")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-R2")
    d.after_unit("WU-01", "completed_unaided")
    d.close()

    v = D.RunLedger(rd, key=KEY).verify(run_id="RUN-OTHER")
    assert v.ok is False and v.refusal == "run_id_mismatch", f"{v.refusal!r}"
    ok_v = D.RunLedger(rd, key=KEY).verify(run_id="RUN-R2")
    assert ok_v.ok is True, f"the honest run id was refused: {ok_v.to_dict()}"


def r2_an_older_snapshot_of_the_same_run_cannot_resume(D, A):
    """Replay: restore a snapshot taken mid-run. Same run id, same directory, fewer
    entries — the chain is self-consistent, so only the anchor can refuse it."""
    anchor = A.LocalAnchor(ANCHOR_FILE)
    rd = area("r2_replay")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-R2R", anchor=anchor)
    d.after_unit("WU-01", "provider_failure", {"cost_usd": 1.0})
    snapshot = (rd / D.LEDGER_FILENAME).read_text(encoding="utf-8")
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 2.0})
    d.finish(anchor=anchor)
    (rd / D.LEDGER_FILENAME).write_text(snapshot, encoding="utf-8")

    L = D.RunLedger(rd, key=KEY)
    assert L.verify().ok is True, "the fixture is wrong: the snapshot is not self-consistent"
    v = L.verify(anchor=anchor, run_id="RUN-R2R")
    assert v.ok is False and v.refusal == "anchor_mismatch", f"{v.refusal!r}"

    rv = D.ResumeIndex.assess(L, MANIFEST, anchor=anchor, run_id="RUN-R2R")
    assert rv.ok is False and "anchor_mismatch" in rv.refusals, rv.refusals
    try:
        D.DurableRun(rd, MANIFEST, resume=True, anchor=anchor, run_id="RUN-R2R")
        raise AssertionError("an older snapshot was resumable")
    except D.NotResumable:
        pass


# --------------------------------------------------------------- R3 torn line
def r3_one_garbage_line_midfile_is_a_refusal_not_a_tail(D, A):
    """A bad line with parseable content AFTER it is a redaction, not a crash."""
    rd = area("r3_midfile")
    L = D.RunLedger(rd, key=KEY)
    for i in range(4):
        L.append("unit/outcome", {"unit_id": f"WU-0{i}", "outcome": "completed_unaided"})
    L.append("run/end", {"ended_at": "2026-10-27T00:00:00+00:00"})
    p = rd / D.LEDGER_FILENAME
    lines = p.read_text(encoding="utf-8").splitlines()
    lines.insert(3, "}}} this is not json {{{")            # position 4 of 5 entries
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")

    L2 = D.RunLedger(rd, key=KEY)
    assert L2.has_run_end() is False, "fixture: the tail should be unreachable"
    v = L2.verify()
    assert v.ok is False, "a mid-file redaction verified over the surviving prefix"
    assert v.refusal == "chain_corrupt_midfile", f"expected chain_corrupt_midfile, got {v.refusal!r}"

    entries, tail = D.RunLedger(rd, key=KEY).read_all()
    assert tail is None, "a mid-file tear was reported as a tolerated tail tear"

    rv = D.ResumeIndex.assess(D.RunLedger(rd, key=KEY), MANIFEST, accept_unanchored=True)
    assert rv.ok is False and "chain_corrupt_midfile" in rv.refusals, rv.to_dict()


def r3_a_tear_at_eof_is_still_tolerated(D, A):
    """The crash case must keep working: a torn FINAL write is not a redaction."""
    rd = area("r3_eof")
    L = D.RunLedger(rd, key=KEY)
    for i in range(4):
        L.append("unit/outcome", {"unit_id": f"WU-0{i}"})
    p = rd / D.LEDGER_FILENAME
    lines = p.read_text(encoding="utf-8").rstrip("\n").split("\n")
    p.write_text("\n".join(lines[:-1]) + "\n" + lines[-1][:30], encoding="utf-8")

    entries, tail = D.RunLedger(rd, key=KEY).read_all()
    assert len(entries) == 3 and tail is not None, f"entries={len(entries)} tail={tail!r}"
    v = D.RunLedger(rd, key=KEY).verify()
    assert v.ok is True, f"a torn final write was refused: {v.to_dict()}"


# ------------------------------------------------------------- R4 repo-local key
def r4_a_key_inside_a_git_repo_is_refused_by_default(D, A):
    """resolve_key already classified this as `repo_file` and nothing ever refused it."""
    repo = area("r4_repo")
    (repo / ".git").mkdir(exist_ok=True)
    key_file = repo / "ledger.key"
    key_file.write_text(KEY.hex(), encoding="utf-8")
    rd = area("r4_repo/run")

    try:
        D.RunLedger(rd, key_path=key_file)
        raise AssertionError("a key inside a git repository was accepted for signing")
    except D.KeyPlacementError as e:
        assert "chain_key_scope_local" in str(e), f"the refusal is not named: {e}"

    try:
        D.DurableRun(rd, MANIFEST, key_path=key_file, run_id="RUN-R4")
        raise AssertionError("DurableRun accepted a repo-local key")
    except D.KeyPlacementError as e:
        assert "chain_key_scope_local" in str(e), f"DurableRun's refusal is not named: {e}"

    km = D.resolve_key(key_path=key_file, run_dir=rd, require_external_key=False)
    assert km.scope == "repo_file", f"scope={km.scope}"

    # Opted in explicitly: the chain is written, and verify() still says so by name.
    L = D.RunLedger(area("r4_repo/run2"), key_path=key_file, require_external_key=False)
    L.append("run/start", {"a": 1})
    v = L.verify()
    assert v.ok is False and v.refusal == "chain_key_scope_local", \
        f"verify() defaulted to accepting a repo-local key: {v.refusal!r}"
    v_ok = L.verify(require_external_key=False)
    assert v_ok.ok is True, f"the explicit opt-in was still refused: {v_ok.to_dict()}"


# ------------------------------------------------------------------ R5 key= path
def r5_a_path_passed_as_key_material_is_refused(D, A):
    """`key='C:/Users/x/ledger.key'` used to become the 42-character key."""
    rd = area("r5_pathkey")
    real_key = KEY_ROOT / "pathkey.key"
    real_key.write_text(KEY.hex(), encoding="utf-8")
    for bad in (str(real_key), real_key.as_posix(), "C:/Users/x/ledger.key",
                "..\\ledger.key", "sub/dir/ledger.key"):
        try:
            D.RunLedger(rd, key=bad)
            raise AssertionError(f"a key PATH was used as key material: {bad!r}")
        except ValueError as e:
            assert "key_ambiguous_path" in str(e), f"not named for {bad!r}: {e}"


def r5_free_text_key_material_is_refused(D, A):
    """Key material is hex or base64. A quoted passphrase is not key material."""
    rd = area("r5_text")
    for bad in ("correct horse battery staple correct horse",
                "hunter2-hunter2-hunter2-hunter2-hunter2"):
        try:
            D.RunLedger(rd, key=bad)
            raise AssertionError(f"free text was accepted as key material: {bad!r}")
        except ValueError as e:
            assert ("key_not_material" in str(e) or "key_low_entropy" in str(e)), \
                f"not named for {bad!r}: {e}"


def r5_hex_and_base64_are_accepted_and_are_the_same_key(D, A):
    hex_km = D.resolve_key(KEY.hex())
    b64_km = D.resolve_key(base64.b64encode(KEY).decode("ascii"))
    assert hex_km.key == KEY and b64_km.key == KEY, "hex/base64 material did not decode to the key"
    assert hex_km.key_id == b64_km.key_id, "the same key got two ids"


# ---------------------------------------------------------------------- R6 key_id
def r6_key_id_is_not_a_one_hash_guess_check_on_the_key(D, A):
    km = D.resolve_key(KEY)
    naive = hashlib.sha256(b"gaot-ledger-key-id:" + KEY).hexdigest()[:32]
    assert km.key_id != naive, "key_id is still one sha256 of the key — an offline oracle"
    desc = km.describe()
    assert desc["kdf"] == "pbkdf2-hmac-sha256", f"kdf not declared: {desc}"
    assert int(desc["kdf_iterations"]) >= 100_000, f"kdf is not slow: {desc}"
    expected = hashlib.pbkdf2_hmac("sha256", KEY, D.KDF_SALT,
                                   int(desc["kdf_iterations"]), dklen=16).hex()
    assert km.key_id == expected, "key_id is not derived by the declared KDF"


def r6_low_entropy_text_key_material_is_refused(D, A):
    try:
        D.resolve_key("aa" * 32)                     # hex of 32 identical bytes
        raise AssertionError("a 1-byte-entropy key was accepted")
    except ValueError as e:
        assert "key_low_entropy" in str(e), f"not named: {e}"


# ---------------------------------------------------------------------- R7 seal
def r7_append_after_finish_is_refused_by_the_ledger_itself(D, A):
    """`dur.ledger.append(...)` bypassed the façade's seal — and runner.py uses that path."""
    anchor = A.LocalAnchor(ANCHOR_FILE)
    rd = area("r7_seal")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-R7", anchor=anchor)
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 1.0})
    d.finish(anchor=anchor)
    head_before = D.RunLedger(rd, key=KEY).head()

    for label, fn in (
        ("RunLedger.append", lambda: d.ledger.append("unit/outcome", {"unit_id": "WU-09"})),
        ("DurableRun._append", lambda: d.after_unit("WU-09", "completed_unaided")),
        ("DurableRun.skip", lambda: d.skip("WU-01", "late")),
    ):
        try:
            fn()
            raise AssertionError(f"{label} appended after finish() was accepted")
        except D.SealedLedger:
            pass

    assert D.RunLedger(rd, key=KEY).head() == head_before, "the sealed head moved"
    v = D.RunLedger(rd, key=KEY).verify(anchor=anchor, run_id="RUN-R7")
    assert v.ok is True, f"the sealed ledger no longer matches its anchor: {v.to_dict()}"


# ------------------------------------------------------------------ R8 clock
def r8_an_impossible_or_offsetless_timestamp_is_refused(D, A):
    for label, bad_ts in (("impossible", "9999-13-45T99:99:99+99:99"),
                          ("no offset", "2026-10-27T10:00:00")):
        rd = area(f"r8_time_{label.replace(' ', '_')}")
        d = D.DurableRun(rd, MANIFEST, run_id=f"RUN-R8-{label}")
        d.after_unit("WU-01", "completed_unaided", {"cost_usd": 1.0})
        d.after_unit("WU-02", "completed_unaided", {"cost_usd": 2.0})

        def mutate(row, bad=bad_ts):
            if row["payload"].get("unit_id") == "WU-02":
                row["ts_utc"] = bad

        rehash_entries(rd / D.LEDGER_FILENAME, mutate)
        v = D.RunLedger(rd, key=KEY).verify()
        assert v.ok is False, f"a {label} timestamp verified"
        assert v.refusal == "chain_time_invalid", f"{label}: expected chain_time_invalid, got {v.refusal!r}"
        rv = D.ResumeIndex.assess(D.RunLedger(rd, key=KEY), MANIFEST,
                                 run_id=f"RUN-R8-{label}", accept_unanchored=True)
        assert rv.ok is False and "chain_time_invalid" in rv.refusals, rv.to_dict()


def r8_a_nonmonotonic_timestamp_is_refused(D, A):
    rd = area("r8_nonmono")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-R8N")
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 1.0})
    d.after_unit("WU-02", "completed_unaided", {"cost_usd": 2.0})

    def mutate(row):
        if row["payload"].get("unit_id") == "WU-02":
            row["ts_utc"] = "2000-01-01T00:00:00+00:00"      # before its own predecessor

    rehash_entries(rd / D.LEDGER_FILENAME, mutate)
    v = D.RunLedger(rd, key=KEY).verify()
    assert v.ok is False, "an out-of-order timestamp verified"
    assert v.refusal == "chain_time_nonmonotonic", f"expected chain_time_nonmonotonic, got {v.refusal!r}"


def r8_a_timestamp_beyond_the_clock_skew_is_refused(D, A):
    rd = area("r8_future")
    d = D.DurableRun(rd, MANIFEST, run_id="RUN-R8F")
    d.after_unit("WU-01", "completed_unaided", {"cost_usd": 1.0})

    def mutate(row):
        row["ts_utc"] = "2999-01-01T00:00:00+00:00"

    rehash_entries(rd / D.LEDGER_FILENAME, mutate)
    v = D.RunLedger(rd, key=KEY).verify()
    assert v.ok is False, "a timestamp a millennium in the future verified"
    assert v.refusal == "chain_time_invalid", f"expected chain_time_invalid, got {v.refusal!r}"


# --------------------------------------------------------------- R9a..R9f
def r9a_an_empty_chain_is_never_ok_even_when_told_to_allow_it(D, A):
    v = D.RunLedger(area("r9a_empty"), key=KEY).verify(allow_empty=True)
    assert v.ok is False, "an empty chain reported ok=True while its own detail says it proves nothing"
    assert v.refusal == "chain_empty", f"expected chain_empty, got {v.refusal!r}"


def r9b_an_unkeyed_durable_run_records_the_refusal_at_creation(D, A):
    rd = area("r9b_unkeyed")
    with _warnings.catch_warnings(record=True) as caught:
        _warnings.simplefilter("always")
        D.DurableRun(rd, MANIFEST, key=None, run_id="RUN-R9B")
    messages = [str(w.message) for w in caught]
    assert any("chain_unkeyed" in m for m in messages), \
        f"an unkeyed ledger was written with no warning at all: {messages}"
    payload = D.RunLedger(rd, key=None).get_run_start_payload()
    assert payload.get("unkeyed") is True, f"the unkeyed state was not recorded: {payload}"


def r9c_a_scheme_change_at_append_is_refused(D, A):
    keyed = area("r9c_keyed")
    D.RunLedger(keyed, key=KEY).append("run/start", {"a": 1})
    try:
        D.RunLedger(keyed, key=None).append("unit/outcome", {"unit_id": "WU-01"})
        raise AssertionError("an unkeyed append onto a keyed chain was accepted")
    except D.LedgerError as e:
        assert "chain_scheme_change_refused" in str(e), f"not named: {e}"

    plain = area("r9c_plain")
    D.RunLedger(plain, key=None).append("run/start", {"a": 1})
    try:
        D.RunLedger(plain, key=KEY).append("unit/outcome", {"unit_id": "WU-01"})
        raise AssertionError("a keyed append onto an unkeyed chain was accepted")
    except D.LedgerError as e:
        assert "chain_scheme_change_refused" in str(e), f"not named: {e}"


def r9d_a_key_path_that_is_a_directory_is_a_named_refusal(D, A):
    rd = area("r9d_dir")
    keydir = area("r9d_keys")                      # a directory, outside the run dir
    try:
        D.RunLedger(rd, key_path=keydir)
        raise AssertionError("a key_path pointing at a directory was accepted")
    except D.KeyPlacementError as e:
        assert "key_path_is_directory" in str(e), f"not named: {e}"
    except (PermissionError, IsADirectoryError) as e:
        raise AssertionError(f"an unnamed OS error escaped instead of a refusal: {e!r}")


def r9e_capture_checks_the_size_before_it_reads_the_file(D, A):
    b = area("r9e_cap/boundary")
    (b / "big.bin").write_bytes(b"x" * 4096)
    reads = []
    real_read_bytes = Path.read_bytes

    def counting_read_bytes(self, *a, **kw):
        reads.append(self.name)
        return real_read_bytes(self, *a, **kw)

    Path.read_bytes = counting_read_bytes
    try:
        att = D.BoundaryCapture.attempt(b, {"max_files": 100, "max_total_bytes": 10_000,
                                           "max_file_bytes": 100})
    finally:
        Path.read_bytes = real_read_bytes

    assert att.breached == "max_file_bytes", f"breach={att.breached!r}"
    assert "big.bin" not in reads, "the whole oversized file was read before the limit was checked"


def r9f_money_saved_is_counted_once_per_unit(D, A):
    """THE FLAKE, reproduced: a reused run directory double-counted the same outcome
    (expected 10.50 saved, got 21.0). The harness reused a same-second scratch dir."""
    rd = area("r9f_repeat")
    for _ in range(2):
        d = D.DurableRun(rd, MANIFEST, run_id="RUN-R9F")
        d.before_unit("WU-01")
        d.after_unit("WU-01", "completed_unaided", {"cost_usd": 4.0})
        d.before_unit("WU-02")
        d.after_unit("WU-02", "completed_unaided", {"cost_usd": 6.5})
        d.close()

    r = D.DurableRun(rd, MANIFEST, resume=True, run_id="RUN-R9F", accept_unanchored=True)
    saved = r.skipped_cost_avoided()
    assert abs(saved - 10.5) < 1e-9, f"expected 10.50 saved, got {saved}"


TESTS = [
    ("D1", "keyed chain rejects a recomputed forgery", d1_keyed_chain_rejects_recomputed_forgery),
    ("D1", "downgrade to unkeyed is reported", d1_downgrade_to_unkeyed_is_reported),
    ("D1", "legacy chain verifies only when told", d1_legacy_chain_verifies_only_when_told),
    ("D1", "wrong key is not a tamper verdict", d1_wrong_key_is_not_a_tamper_verdict),
    ("D1", "key inside the run dir is refused", d1_key_inside_run_dir_is_refused),
    ("D2", "deleted tail detected by the anchor", d2_deleted_tail_is_detected_by_the_anchor),
    ("D2", "missing anchor is a named refusal", d2_missing_anchor_is_a_named_refusal_never_a_pass),
    ("D2", "local anchor says it is local", d2_local_anchor_says_it_is_local),
    ("D2", "anchor inside the run dir is refused", d2_local_anchor_refuses_a_path_in_the_run_dir),
    ("D2", "canister anchor is an honest stub", d2_canister_anchor_is_an_honest_stub),
    ("D3", "manifest binding is required", d3_manifest_binding_is_required),
    ("D3", "unbound run/start is refused", d3_unbound_run_start_is_refused),
    ("D4", "breached limit is named in the receipt", d4_breached_limit_is_named_in_the_receipt),
    ("D4", "each limit reports its own name", d4_each_limit_reports_its_own_name),
    ("D4", "ledger records the capture receipt", d4_ledger_records_the_capture_receipt),
    ("D5", "interrupted unit is reported, not silently re-run",
     d5_interrupted_unit_is_reported_not_rerun_silently),
    ("D5", "intent is written before dispatch", d5_intent_is_written_before_dispatch),
    # --- R1..R9: the nine defects of the second 2026-10-27 pass
    ("R1", "unanchored resume is refused by default", r1_unanchored_resume_is_refused_by_default),
    ("R1", "accept_unanchored is named, recorded, opt-in",
     r1_accept_unanchored_is_named_recorded_and_opt_in),
    ("R1", "measured forgery refused end to end", r1_measured_forgery_is_refused_end_to_end),
    ("R1", "verify() takes the anchor: length is part of the verdict",
     r1_verify_takes_the_anchor_so_length_is_part_of_the_verdict),
    ("R2", "ledger copied into another run dir is refused",
     r2_a_ledger_copied_into_another_run_dir_is_refused),
    ("R2", "caller run_id must match the recorded one",
     r2_the_callers_run_id_must_match_the_recorded_one),
    ("R2", "older snapshot of the same run cannot resume",
     r2_an_older_snapshot_of_the_same_run_cannot_resume),
    ("R3", "one garbage line mid-file is a refusal",
     r3_one_garbage_line_midfile_is_a_refusal_not_a_tail),
    ("R3", "a tear at EOF is still tolerated", r3_a_tear_at_eof_is_still_tolerated),
    ("R4", "key inside a git repo is refused by default",
     r4_a_key_inside_a_git_repo_is_refused_by_default),
    ("R5", "path passed as key material is refused", r5_a_path_passed_as_key_material_is_refused),
    ("R5", "free-text key material is refused", r5_free_text_key_material_is_refused),
    ("R5", "hex and base64 are accepted and are the same key",
     r5_hex_and_base64_are_accepted_and_are_the_same_key),
    ("R6", "key_id is not a one-hash guess-check", r6_key_id_is_not_a_one_hash_guess_check_on_the_key),
    ("R6", "low-entropy text key is refused", r6_low_entropy_text_key_material_is_refused),
    ("R7", "append after finish is refused by the ledger", r7_append_after_finish_is_refused_by_the_ledger_itself),
    ("R8", "impossible / offsetless timestamp is refused",
     r8_an_impossible_or_offsetless_timestamp_is_refused),
    ("R8", "non-monotonic timestamp is refused", r8_a_nonmonotonic_timestamp_is_refused),
    ("R8", "future timestamp beyond skew is refused", r8_a_timestamp_beyond_the_clock_skew_is_refused),
    ("R9a", "empty chain is never ok", r9a_an_empty_chain_is_never_ok_even_when_told_to_allow_it),
    ("R9b", "unkeyed run records the refusal at creation",
     r9b_an_unkeyed_durable_run_records_the_refusal_at_creation),
    ("R9c", "scheme change at append is refused", r9c_a_scheme_change_at_append_is_refused),
    ("R9d", "key_path at a directory is a named refusal",
     r9d_a_key_path_that_is_a_directory_is_a_named_refusal),
    ("R9e", "capture checks size before reading", r9e_capture_checks_the_size_before_it_reads_the_file),
    ("R9f", "money saved is counted once per unit (the flake)", r9f_money_saved_is_counted_once_per_unit),
]


def main() -> int:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    KEY_ROOT.mkdir(parents=True, exist_ok=True)
    KEY_FILE.write_text(KEY.hex(), encoding="utf-8")
    os.environ["GAOT_LEDGER_HMAC_KEY"] = KEY.hex()

    D = load("durability_mod", "durability.py")
    try:
        A = load("anchor_mod", "anchor.py")
        anchor_err = ""
    except Exception as e:                                   # red state: module absent
        A = None
        anchor_err = f"{type(e).__name__}: {e}"

    for defect, name, fn in TESTS:
        if A is None and fn.__name__.startswith(("d2", "d5")):
            RESULTS.append((defect, name, False, f"anchor.py: {anchor_err}"))
            continue
        check(defect, name, fn, D, A)

    failed = 0
    width = max(len(n) for _, n, _, _ in RESULTS) + 2
    for defect, name, ok, err in RESULTS:
        print(f"  {defect}  {name:<{width}} {'PASS' if ok else 'FAIL'}")
        if not ok:
            failed += 1
            print(f"        {err}")
    print(f"\nDefect closure: {len(RESULTS) - failed}/{len(RESULTS)} passed, {failed} failed")
    print(f"scratch retained at: {SCRATCH}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
