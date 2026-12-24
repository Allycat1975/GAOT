"""Reproduce GAOT-2 defects 001 and 002 on the artefacts run SCALE12-20261027-0340 lost.

Run:  python gaot-harness/contract/repro_scale12_defects.py

Each block prints the PRE-FIX rule (transcribed verbatim from the kernel as it stood at
run time, ``runner.py`` rev of 2026-10-27 03:38) beside the FIXED kernel's answer for the
same real text. Nothing here is synthetic: the texts are the files the runner wrote to
``runs/SCALE12-20261027-0340/<unit>_result.md``.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
KERNEL = REPO / "_warehouse" / "tools" / "gaot1" / "runner.py"
RUN = REPO / "_warehouse" / "tools" / "gaot1" / "runs" / "SCALE12-20261027-0340"

spec = importlib.util.spec_from_file_location("gaot1_kernel", KERNEL)
K = importlib.util.module_from_spec(spec)
spec.loader.exec_module(K)


# ----------------------------------------------------------------- pre-fix rules, verbatim
def old_output_contract_check(unit, text):
    """runner.py as it stood before defect 001 was fixed (line 617-633)."""
    if not text.strip() or "no content returned" in text.lower():
        return False, "worker returned no usable content"
    exact_output = unit.get("exact_output")
    if exact_output is not None and text.strip() != str(exact_output).strip():
        return False, "worker output does not satisfy the exact output contract"
    max_chars = int(unit.get("max_output_chars", 50_000))
    if len(text) > max_chars:
        return False, f"worker output exceeds {max_chars} characters"
    classification, _detail = old_classify(text)
    if classification == "invalid_escalation":
        return False, "duplicate or malformed escalation marker"
    missing = [marker for marker in unit.get("required_output_markers", []) if marker not in text]
    if missing:
        return False, "missing required output marker(s): " + ", ".join(missing)
    return True, "output contract satisfied"


def old_classify(result_text):
    """runner.py as it stood before defect 002 was fixed (line 566-614)."""
    if not result_text:
        return "no_output", None
    markers = []
    malformed = False
    for line in result_text.splitlines():
        s = re.sub(r"^[\s>#*\-_`]+", "", line).strip()
        for _ in range(3):
            stripped = re.sub(r"^\d{1,3}[.)]\s*", "", s)
            stripped = re.sub(r"^[\s>#*\-_`]+", "", stripped).strip()
            if stripped == s:
                break
            s = stripped
        s = re.sub(r"[*_`]+$", "", s).strip()
        if re.match(r"^(ESCALATE|WAIVE)\b", s, re.I):
            match = re.match(r"^(ESCALATE|WAIVE):\s*(.*)$", s, re.I)
            if not match or not match.group(2).strip():
                malformed = True
            else:
                markers.append((match.group(1).upper(), match.group(2).strip().rstrip("*_` ")))
    if malformed or len(markers) > 1:
        return "invalid_escalation", "duplicate or malformed escalation marker"
    if markers:
        return ("escalated" if markers[0][0] == "ESCALATE" else "waived"), markers[0][1]
    return "completed_unaided", None


def show(unit):
    path = RUN / f"{unit}_result.md"
    if not path.is_file():
        print(f"  {unit}: artefact missing ({path})")
        return None
    return path.read_text(encoding="utf-8")


print("=" * 78)
print("DEFECT 001 - output_contract_check rejected a correct answer")
print("=" * 78)
text = show("SB-03")
print(f"SB-03 artifact: {len(text):,} chars, {text.count(chr(10)) + 1} lines")
hit = text.lower().count("no content returned")
print(f"  occurrences of 'no content returned': {hit} (a QUOTATION of the other document)")
print(f"  OLD check: {old_output_contract_check({}, text)}")
print(f"  NEW check: {K.output_contract_check({}, text)}")
print()
for probe in ("(no content returned)", "Sorry, NO CONTENT RETURNED.", "no content returned"):
    print(f"  sentinel probe {probe!r}: OLD={old_output_contract_check({}, probe)[0]} "
          f"NEW={K.output_contract_check({}, probe)[0]}")

print()
print("=" * 78)
print("DEFECT 002 - WAIVE + ESCALATE classified as invalid")
print("=" * 78)
for unit in ("SB-02", "SB-12", "SB-09", "SB-11"):
    text = show(unit)
    if text is None:
        continue
    old = old_classify(text)
    new = K.classify(text)
    kinds = [kind for kind, _ in K.parse_markers(text)[0]]
    print(f"{unit}: markers={kinds}")
    print(f"  OLD: {old[0]:<20} {str(old[1])[:70]}")
    print(f"  NEW: {new[0]:<20} {str(new[1])[:70]}")
print()
print("marker-combination table (both copies must agree; the gates suite asserts it):")
TABLE = [
    ("none", "the report is complete."),
    ("WAIVE x1", "WAIVE: line coverage - no harness exists"),
    ("WAIVE x2", "WAIVE: line coverage\nWAIVE: the ratio - no denominator supplied"),
    ("ESCALATE x1", "ESCALATE: which key signs this?"),
    ("ESCALATE x1 + WAIVE x2", "**WAIVE:** ratio\nWAIVE: ratio again\nESCALATE: supply the log"),
    ("ESCALATE x2 identical", "ESCALATE: supply the log\nESCALATE: supply the log"),
    ("ESCALATE x2 different", "ESCALATE: supply the log\nESCALATE: who owns the key?"),
    ("bare ESCALATE", "ESCALATE:"),
]
for label, body in TABLE:
    print(f"  {label:<26} -> {K.classify(body)[0]:<20} {str(K.classify(body)[1])[:50]}")

print()
print("=" * 78)
print("DEFECT 003 - a correct answer is destroyed by an escalation")
print("=" * 78)
ledger = [json.loads(line) for line in (RUN / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
outcomes = {entry["payload"]["unit_id"]: entry["payload"]["details"]
            for entry in ledger if entry["kind"] == "unit/outcome"}
manifest = json.loads((RUN / "manifest.json").read_text(encoding="utf-8"))
units = {unit["work_unit"]: unit for unit in manifest["units"]}
for work_unit in ("SB-09", "SB-02"):
    unit = units[work_unit]
    target = pathlib.Path("C:/Users/Laurien/Downloads/genesis_holdings") / unit["output_file"]
    capture = RUN / f"{work_unit}_result.md"
    reply = capture.read_text(encoding="utf-8") if capture.is_file() else ""
    data = {"result": reply, "is_error": False}
    print(f"{work_unit}: outcome={unit['outcome']}  artifact_present={unit['artifact']['present']}")
    print(f"  declared output_file {unit['output_file']!r} on disk: {target.is_file()}")
    print(f"  reply preserved only in the run dir ({len(reply):,} chars): {capture.is_file()}")
    print(f"  OLD write gate (classify startswith escalated/waived) -> skipped: "
          f"{K.classify(reply)[0].startswith(('escalated', 'waived'))}")
    print(f"  NEW persist_decision -> {K.persist_decision(unit, data, True, False, 'hermes_rlm')}")

print()
print("=" * 78)
print("DEFECT 004 - cost was not measured")
print("=" * 78)
details = outcomes["SB-01"]
receipts = details["provider_receipts"]
print(f"SB-01 ledger: cost_usd={details['cost_usd']!r}  usage={details['usage']!r}")
print(f"  the SAME entry's provider receipts carry:")
for receipt in receipts:
    print(f"    {receipt.get('model_used')}: {receipt.get('usage')}")
record = K.usage_receipt(receipts, prices={})
print(f"  NEW usage_receipt -> usage={record['usage']}")
print(f"                       cost_usd={record['cost_usd']!r} measured={record['cost_measured']}")
print(f"                       reason: {record['cost_reason']}")
totals = [entry["payload"]["details"] for entry in ledger if entry["kind"] == "unit/outcome"]
print(f"  all 12 units recorded cost_usd values: {sorted({str(t['cost_usd']) for t in totals})}")
print(f"  all 12 units recorded usage values  : {sorted({str(t['usage']) for t in totals})}")
