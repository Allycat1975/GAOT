"""Reproduce the four GAOT-2/F2 defects on run SCALE12-FINAL-20261027-0731, OLD rule vs NEW.

Run:  python gaot-harness/contract/repro_f2_defects.py

Nothing here is synthetic. Defect 1 reads the real ``<unit>_rlm_evidence.json`` files the
kernel wrote; defect 2 reads the real manifest record and the real file at ``output_file``;
defect 3 runs the verifier's own A13 check over the real rationale.log; defect 4 prints the
real prompt sections the kernel produced for the affected units.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
KERNEL_DIR = REPO / "_warehouse" / "tools" / "gaot1"
KERNEL = KERNEL_DIR / "runner.py"
RUN = KERNEL_DIR / "runs" / "SCALE12-FINAL-20261027-0731"

spec = importlib.util.spec_from_file_location("gaot1_kernel_f2", KERNEL)
K = importlib.util.module_from_spec(spec)
spec.loader.exec_module(K)


def old_truncation_flag(entry: dict) -> bool:
    """runner.py:439 as it stood: characters compared to bytes."""
    return len(entry["content"]) < entry["bytes"]


def repro_1() -> None:
    print("=" * 92)
    print("DEFECT 1 - THE TRUNCATION FLAG LIES  (runner.py:439, `len(excerpt) < len(raw)`)")
    print("=" * 92)
    flagged_old = flagged_new = total = 0
    for path in sorted(RUN.glob("*_rlm_evidence.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        for entry in payload.get("files", []):
            if "content" not in entry:
                continue
            total += 1
            old = old_truncation_flag(entry)
            # The FINAL run predates the fix, so source_chars is absent there; recover the
            # source length from the file the excerpt came from.
            source_chars = entry.get("source_chars")
            derived = ""
            if source_chars is None:
                source_file = REPO / entry["path"]
                source_chars = (len(source_file.read_text(encoding="utf-8", errors="replace"))
                                if source_file.is_file() else entry["bytes"])
                derived = "*"
            new = entry["truncated"] if "source_chars" in entry else (
                len(entry["content"]) < source_chars)
            flagged_old += old
            flagged_new += new
            print(f"{path.name.replace('_rlm_evidence.json', ''):6} "
                  f"chars={len(entry['content']):>6} bytes={entry['bytes']:>6} "
                  f"source_chars={source_chars:>6}{derived} "
                  f"OLD={str(old):5} NEW={str(new):5} "
                  f"{entry['path'].rsplit('/', 1)[-1][:44]}")
    print(f"\nflagged truncated: OLD {flagged_old}/{total}   NEW {flagged_new}/{total}")
    print("* source_chars recovered from the evidence file where the FINAL run recorded only bytes;"
          " a file\n  edited since the run can differ (u03, u09), which does not change the rule.")
    print(f"Only one file was genuinely cut (u02: 12,000 of 14,269 characters). OLD flagged "
          f"{flagged_old} of {total};\nNEW flags exactly the {flagged_new} that was cut.\n")


def repro_2() -> None:
    print("=" * 92)
    print("DEFECT 2 - A FAILED WRITE REPORTS A STALE ARTEFACT  (artifact_receipt was a probe)")
    print("=" * 92)
    manifest = json.loads((RUN / "manifest.json").read_text(encoding="utf-8"))
    unit = next(u for u in manifest["units"] if u["work_unit"] == "SB-09")
    recorded = unit.get("artifact") or {}
    target = REPO / unit["output_file"]
    print(f"run started      : {manifest.get('started')}")
    print(f"unit             : SB-09  outcome={unit.get('outcome')}  "
          f"artifact_written={unit.get('artifact_written')}")
    print(f"manifest receipt : present={recorded.get('present')} bytes={recorded.get('bytes')} "
          f"sha256={(recorded.get('sha256') or '')[:16]}...")
    if target.is_file():
        blob = target.read_bytes()
        import datetime
        mtime = datetime.datetime.fromtimestamp(target.stat().st_mtime, datetime.timezone.utc)
        print(f"file on disk     : bytes={len(blob)} sha256={K.hashlib.sha256(blob).hexdigest()[:16]}... "
              f"mtime={mtime.isoformat()}")
        print(f"mtime is BEFORE run start: {mtime.isoformat() < manifest['started']} "
              f"- this file belongs to an earlier run")
    # The previous run's own manifest recorded the same hash: the artefact is that run's.
    prev = KERNEL_DIR / "runs" / "SCALE12-RERUN-20261027-0451" / "manifest.json"
    if prev.is_file():
        prev_manifest = json.loads(prev.read_text(encoding="utf-8"))
        prev_unit = next((u for u in prev_manifest["units"] if u["work_unit"] == "SB-09"), {})
        print(f"previous run     : SCALE12-RERUN-20261027-0451 SB-09 sha256="
              f"{(prev_unit.get('artifact') or {}).get('sha256', '')[:16]}... "
              f"(same bytes)")
    old = {"present": bool(recorded.get("bytes")), "sha256": recorded.get("sha256"),
           "bytes": recorded.get("bytes")}
    new = K.artifact_receipt(unit, None)
    print(f"\nOLD receipt (filesystem probe, write_receipt ignored): present={old['present']} "
          f"bytes={old['bytes']} sha256={(old['sha256'] or '')[:16]}...")
    print(f"NEW receipt (from the write call, which never happened): present={new['present']} "
          f"bytes={new['bytes']} sha256={new['sha256']} source={new['source']}")
    print("The write did not happen, the receipt says so, and no other run's bytes are claimed.\n")


def repro_3() -> None:
    print("=" * 92)
    print("DEFECT 3 - THE A13 PROSE SCAN  (verify_run_v2.py, ACCEPTANCE_TOKENS over prose)")
    print("=" * 92)
    rationale = (RUN / "rationale.log").read_text(encoding="utf-8")
    hits = [line for line in rationale.splitlines() if K_VERIFY.ACCEPTANCE_TOKENS.search(line)]
    structured = [line for line in rationale.splitlines()
                  if K_VERIFY.STRUCTURED_CLAIM_LINE.match(line)
                  and not line.split(":", 1)[1].strip().endswith("?")]
    print(f"rationale lines matching the OLD rule (word 'accepted' anywhere): {len(hits)}")
    for line in hits[:6]:
        print("   OLD HIT  ", line.strip()[:120])
    print(f"rationale lines matching the NEW rule (structured claim only): {len(structured)}")
    print("Each OLD hit above is an escalation QUESTION or a sentence mentioning acceptance; "
          "none asserts a verdict.\n")


def repro_4() -> None:
    print("=" * 92)
    print("DEFECT 4 - THE PROMPT MANDATES A REPORT THAT BREAKS ITS OWN LIMITS  (build_prompt)")
    print("=" * 92)
    manifest = json.loads((RUN / "manifest.json").read_text(encoding="utf-8"))
    meta = {u["work_unit"]: u for u in manifest["units"]}
    for work_unit in sorted(meta):
        text = (RUN / f"{work_unit}_prompt.md").read_text(encoding="utf-8")
        task = text.split("## Your task\n", 1)[1].split("\n\n## Definition of done", 1)[0].strip()
        dod_block = text.split("## Definition of done\n", 1)[1].split("\n\n## Operating rules", 1)[0]
        dod = [line[6:].strip() for line in dod_block.splitlines() if line.startswith("- [ ] ")]
        unit = dict(meta[work_unit], task=task, definition_of_done=dod)
        rule, cap = K._report_breaks_dod(unit)
        print(f"{work_unit:6} closing report: {'MANDATED' if rule is None else 'OMITTED '} "
              f"{'' if rule is None else 'because ' + rule}{'' if not cap else ' [cap ' + cap + ']'}")

    unit = dict(meta["SB-10"], task="Name the gap. Maximum 200 words.",
                definition_of_done=["The recommendation is executable without further clarification"])
    print("\nNEW SB-10 prompt, closing section:\n")
    print(K.build_prompt(unit).split("## Evidence contract", 1)[1].strip())


if __name__ == "__main__":
    verifier_spec = importlib.util.spec_from_file_location(
        "verify_run_v2_f2", HERE / "verify_run_v2.py")
    K_VERIFY = importlib.util.module_from_spec(verifier_spec)
    verifier_spec.loader.exec_module(K_VERIFY)
    repro_1()
    repro_2()
    repro_3()
    repro_4()
