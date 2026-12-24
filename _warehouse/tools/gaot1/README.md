# GAOT harness kernel

This directory is the **GAOT harness kernel** — the runner, inbox, benchmark and
verifier that actually execute work units, drive roles, escalate questions and
record outcomes. It is the product, not scaffolding around it.

It is **not** the Paperclip console. That lives at `../..` (the
`_warehouse/` tree two levels up) and is a separate surface. Nothing here
imports it, and nothing here should be read as part of it.

## What is in here

| File | Role |
|---|---|
| `runner.py` | The kernel proper: CLI verbs, manifest loading, unit dispatch, escalation, resume, cost accounting. |
| `inbox.py` | Question/answer transport between the kernel and the planner. |
| `benchmark.py` | Per-role scoring over recorded runs (v1 scorer). |
| `verify_run.py` | Run verifier: checks a completed run directory for contract compliance. |
| `workunits*.json` | Manifests — the declared work units each suite drives. Source, not state. |
| `KERNEL_PINS.json` | sha256 of every kernel source file. The integrity pin. |
| `runs/` | **Runtime evidence. Not in git.** See below. |
| `inbox/open/`, `inbox/answered/` | **Runtime evidence. Not in git.** |

## Version control

This is its own git repository, initialised 2026-10-27, branch `main`. It is
deliberately not nested inside `gaot-harness` and not inside any other repo.

The baseline commit captures the kernel **as patched today**. It carries eight
authorised defect fixes — 001–003 on 2026-10-26, 004–008 on 2026-10-27 — covering
marker classification, artefact persistence on escalation, output-shape checks,
cost measurement and the planner retry. Before this, the only record of that state
was a rescue copy (`runner.py.pre-gaot2-005-20261027`) and sha256s quoted in
commit messages; restoring from the copy would have silently reverted the proven
kernel and nothing would have caught it.

`runs/` (377 run directories, ~9.2 MB) and `inbox/open|answered/` are excluded on
purpose. They are runtime output, cited by path from run logs, `verify_run.py`
and the incident record. Committing them would bury ~80 KB of source in megabytes
of transcripts and would imply the evidence is reconstructible from source, which
it is not. They stay on disk, untouched.

Note: `runner.py.pre-gaot2-005-20261027` is byte-identical to `runner.py`
(sha256 `80cb2072…`). It is a copy taken *after* the last patch, not a pre-patch
state — it would rescue nothing. Git history is now the store of record for prior
states.

## Artefact bytes: one file, one hash, no second copy of the same thing

A delivered artefact has exactly ONE authoritative byte sequence. `write_artifact()` writes
`output_file` and the run-dir capture `<unit>_result.md` in the same call, from the same
`payload` object, and computes `artifact_hash` by reading `output_file` back off disk. So
`artifact_hash` always describes the bytes a verifier can open, and A11's comparison of the
capture against it cannot fail for a unit that was actually written.

That is a repair, not an accident of style. Before F3 the capture was written at the end of
the unit loop with `Path.write_text`, which on Windows turns LF into CRLF, and it was taken
from the PRE-edit reply. Every unit in run `F2-VERIFY-20261027-0835` therefore had a capture
whose bytes disagreed with its own hash (SB-08: capture 938 B, artefact 932 B, characters
identical), and A11 failed all four with `artifact_hash_mismatch` / `artifact_bytes_mismatch`
while the live file matched its hash exactly.

What the model actually said is still kept, under a name that cannot be mistaken for the
delivered bytes: `<unit>_raw_reply.md`, hashed as `raw_reply_sha256` and echoed in the
manifest beside `artifact_hash`. The kernel edits the artefact (one outer code fence, trailing
whitespace); a Guardian judging that edit needs the pre-edit text.

### Numeric caps in a definition of done (the SB-08 case)

`build_prompt()` states a numeric DoD cap verbatim as a HARD LIMIT, and the kernel does not
enforce it by rejecting or rewriting the reply. That is a decision, not an omission:

- rewriting a bullet to fit a word count would make the artefact the kernel's prose, not the
  worker's, which is the same category of dishonesty as publishing a hash for bytes that were
  never delivered;
- rejecting the reply destroys work over a stylistic miss and leaves the run with no artefact
  at all, which the run contract scores as worse than an over-long bullet;
- the cap IS enforced, as a graded acceptance check (`grade.py`, "all <=20 words"), where a
  miss costs the unit its FULL grade instead of costing it its evidence.

So SB-08 writing two bullets at 21-25 words is recorded as a worker-quality failure and shows
up as a partial grade. It is not loosened: the check that scores it was left exactly as strict
as it was, and the prompt now tells the worker the number it will be scored against.

## How `gaot-harness` depends on it

`gaot-harness` (a sibling repository at `../../gaot-harness`) is the surrounding
service, adapter, contract and gate layer. It does not vendor this kernel; it
reaches into it by path:

- `tests/test_kernel_interface.py` — asserts the immutable interface (CLI verbs,
  manifest fields, outcome vocabulary, gate function names, verifier entry point)
  has not drifted from PRD §2.2.
- `tests/test_gaot_adversarial.py`, `tests/test_operational_closure_surfaces.py` —
  behavioural proof, importing the kernel directly.
- `contract/repro_scale12_defects.py`, `contract/corpus_audit.py`,
  `benchmark/benchmark_v2.py` — read `runner.py` and `runs/` by path.
- `tests/test_kernel_pins.py` — reads `KERNEL_PINS.json` from this directory and
  fails if any pinned file's current sha256 differs. This is what makes the pin
  enforceable: a silent revert to an older `runner.py` turns `verify` red instead
  of passing quietly.

Because the harness depends on a file outside its own repository, a gate receipt
that cites only the harness SHA is incomplete. `KERNEL_PINS.json` plus
`git rev-parse HEAD` in this repo together identify the exact kernel a run was
tested against.
