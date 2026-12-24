# gaot-harness service (W1)

The GAOT-1 kernel, given a service surface. `_warehouse/tools/gaot1/runner.py` is the
product; this package **executes** it and reads what it writes. It does not import it,
does not edit it, and does not change its timing.

```
python -m service        # binds 127.0.0.1:8787 by default
```

---

## Run it

```bash
cd gaot-harness
export GAOT_HARNESS_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
python -m service                      # http://127.0.0.1:8787
# or, from the harness root, with the W8 shim:
python make.py run                     # 127.0.0.1:3210
```

No token, no server. `GAOT_HARNESS_TOKEN` unset is a **503 on every route** — the
surface fails closed rather than serving an unauthenticated shell onto the kernel.

```bash
curl -s -H "Authorization: Bearer $GAOT_HARNESS_TOKEN" http://127.0.0.1:8787/v1/health
```

## Test it

```bash
cd gaot-harness
python -m unittest discover -s service/tests -t . -v    # this workstream, 45 tests
python -m unittest discover -v                          # everything under gaot-harness/
python tests/run_all.py --only service                  # the W8 gate for this component
```

`service/tests/` uses `unittest` only (pytest is not installed in this environment).
`RunLifecycleTests` really starts the kernel (five spawns, ~25 s of the ~30 s total): a
dry run over HTTP, the same manifest again through the CLI for the shape comparison, and
three resumes. All of them are `--dry-run`, so cost is $0.00.

**These tests create run directories under `_warehouse/tools/gaot1/runs/`** (`HTTP-*`,
`W1-CLI-*`, `W1-RESUME-*`). That is unavoidable and correct: `runner.py` computes
`RUNS_DIR` from its own location, and a run's evidence belongs where the kernel puts it.
Nothing is deleted, per the no-deletion principle.

---

## Endpoints (PRD §5)

| Method | Path | Returns |
|---|---|---|
| `GET` | `/v1/health` | `{status, licenceRegister:{full,total}, budget:{used,window}, lastRunAt, kernel, confirmedWorkUnits, paths}` |
| `POST` | `/v1/runs` | `{runId, state, status, dryRun, idempotent_replay, admitted, escalationWait, job, runDir}` — starts `runner.py`; **requires `Idempotency-Key`** (rule 3); `202 awaiting_escalation` with `escalationId` when a unit parks |
| `GET` | `/v1/runs/{runId}` | `{runId, status, state, runEndPresent, escalations, resume, nextAction, manifest, ledger, artefacts, job}` — redacted, no prompt files |
| `GET` | `/v1/runs/{runId}/ledger` | `{entries[], chainValid, firstBreakSeq, seqContiguous, kinds, runEndPresent, …}` |
| `GET` | `/v1/runs/{runId}/units/{wu}` | `{outcome, artifact, licence, budget, session, …}` |
| `POST` | `/v1/runs/{runId}/resume` | `{runId, state, resumed, eligibility, job}`; `409 escalation_unanswered` while a question is open, `409 run_not_resumable` otherwise |
| `GET` | `/v1/inbox` | `{pending, items[], pendingEscalationIds[], answeredPendingRead, closed, idForm}` |
| `POST` | `/v1/inbox/{id}/answer` | `{runId, escalationId, state, runState, resume, nextAction, receipt}` — records the answer; never resumes |

Every JSON body carries `runId` (null where the response is not about one run — health,
the inbox list, and unknown routes). Error bodies are
`{runId, error, detail, ...extras}` with a stable machine code
(`unauthorized`, `run_not_found`, `unit_not_found`, `run_not_resumable`,
`work_unit_not_confirmed`, `manifest_path_refused`, `invalid_manifest`, …).

`POST /v1/runs` body: `{manifest | workUnitIds[], dryRun, runId?, unitTimeout?,
runTimeout?, escalationWait?, awaitState?}`. `manifest` is either an object or a path that
resolves inside `GAOT_HARNESS_MANIFEST_ROOT`. `awaitState` (seconds) is how long the
request may watch for an immediate escalation before answering with a state; it is capped
at `max_await_state_s` (60). `?wait=true&waitTimeout=180` keeps its meaning — answer when
the run reaches a decision point — and a decision now includes an escalation, so it
returns instead of sitting out the kernel's block.

### One key, one run — and one dispatch per directory (PRD §5 rules 3 and 4)

`POST /v1/runs` **requires** an `Idempotency-Key` header — `400
idempotency_key_required` without one, `400 invalid_idempotency_key` if it is
malformed. The `key → runId` mapping is persisted to
`$GAOT_HARNESS_STATE_DIR/idempotency_keys.json`, so a retry (after a timeout, a
client crash, or a service restart) answers `200` with the original `runId` and
`idempotent_replay: true` instead of starting the work a second time. The same key
with a different body is `409 idempotency_key_reuse` — never a silent substitution
of the old run. A submission refused before dispatch gives its key back, so a
corrected retry is not poisoned by the failed attempt.

The run directory is claimed with `mkdir(exist_ok=False)` **before** the kernel is
spawned, and an advisory lock (`$STATE_DIR/locks/<runId>.lock`, held from spawn
until the child exits) makes a second start against that directory `409
run_in_progress` for the life of the run — not merely for the request. A generated
id that collides is retried with a short random suffix rather than reusing the
directory; a caller-supplied id that is taken is `409 run_id_exists`.

Why this is a correctness rule, not tidiness: the kernel opens `rationale.log` with
mode `"w"` and rewrites `manifest.json`, while its ledger appends. Two runs in one
directory therefore erase the first run's rationale and manifest *and* leave one
chain-valid ledger — verified evidence of a run that never happened.
`service/tests/test_idempotency.py` exercises every refusal above.

### Escalations are a state, not a held request (PRD §5 rule 5)

The kernel blocks for `--escalation-wait` (default 1800 s) *in the process that would
have to serve the answer*. Under one worker that is a self-deadlock; under more it is a
half-hour hung request. The service therefore:

* **never grants that wait.** `escalationWait` defaults to `0` (park at once) and any
  request above `max_escalation_wait_s` (60 s) is refused with
  `400 escalation_wait_out_of_range`, before a run id is claimed;
* **returns `202 {state: "awaiting_escalation", escalationId, escalationIds, nextAction}`**
  as soon as the question appears — the connection is never held on the kernel's clock;
* **keys the escalation by a derived id.** The kernel keys a question by
  `(run_id, work_unit)` and names the file `QUESTION_<run>_<unit>.md`, which cannot be
  split back (both parts may contain `_`). The service derives
  `escalationId = <runId>~<workUnitId>`: `~` is outside both id alphabets, so the first
  `~` is the boundary, the id is reversible with one split, and two different pairs
  cannot collide. The file-name stem is still accepted as a deprecated alias;
* **answers out of process, and does not resume.** `POST /v1/inbox/{id}/answer` writes
  the reply through `inbox.py answer` and stops there. `POST /v1/runs/{runId}/resume` is
  the only call that continues a run, and it is refused (`409 escalation_unanswered`)
  while the question is open.

`service/lifecycle.py` holds the state machine — `unknown`, `starting`, `dispatching`,
`awaiting_escalation`, `answered_awaiting_resume`, `resuming`, `finished`, `incomplete`,
`failed` — derived from kernel artefacts on every read. `GET /v1/runs/{runId}` reports
`state`, the escalations, and a `resume` block whose `reason` says why a resume would be
refused. `POST /v1/inbox/{id}/answer` is a 404 for an id with no open question and a 409
`escalation_already_answered` for one already answered.

---

## Design decisions, and why

**Subprocess, never import.** `runner.py` writes `runs/<run_id>/` relative to its own
file and re-execs kernel modules from `sys.path`. Importing it in-process would bind the
service to one interpreter state and let a crash in a unit take the surface down. The
service shells out to `python runner.py …` with the documented flags only, and its own
log/state lives under `GAOT_HARNESS_STATE_DIR` (default `gaot-harness/var/`).

**Ledger verification recomputes exactly what `durability.RunLedger` computes:**

```
body       = json.dumps({"seq","ts_utc","kind","payload"},
                        sort_keys=True, separators=(",",":"), ensure_ascii=True)
entry_hash = sha256((prev_hash + body).hexdigest())      # genesis prev_hash = "0"*64
```

Note the asymmetry the kernel relies on: the *line on disk* is written with default
separators (spaces), the *hash* is taken over the compact form. Hashing the file text
fails on an honest ledger. `chainValid` is the kernel's own definition; `seqContiguous`
is an extra check this service adds, because a rewrite that recomputes every hash still
leaves a gap in `seq`. `firstBreakSeq` is the `seq` of the first entry that fails.

**The harness may not mint work (invariant 9).** A non-dry run is refused with
`409 work_unit_not_confirmed` unless every unit carries
`confirmed_workunit_id` / `mycelium_workunit_id` **and** that id is present and
`confirmed: true` in the registry named by `GAOT_HARNESS_CONFIRMED_WORKUNITS`:

```json
{"workUnits": [{"id": "MYC-0001", "confirmed": true, "manifest_unit": { …PRD §2.2 entry… }}]}
```

With no registry configured, every non-dry run is refused. That is the W2 seam, not a
stub: W1 has no Mycelium, so the only honest options are "read confirmed work from a
file" or "refuse", and inventing a canonical command is forbidden.

**Resume mirrors `ResumeIndex.verify_resumable`** without importing it: chain valid,
`run/start` present, manifest fingerprint equal to the recorded one, no `run/end`, and
no live child. Refusals are 409 with the reason attached — `--resume` without a matching
manifest re-runs every unit while appearing to work, which is precisely the failure the
kernel refuses at its own CLI.

A resume also refuses (`409 resume_posture_unknown`) when the service holds no job record
for the run: without one it cannot prove the original dispatch was a dry run, and a blind
resume could spend real budget. Pass `{"dryRun": true}` to state the posture explicitly.

**Answering an escalation goes through `inbox.py answer`.** The service composes the
`--reply` string as `answer` + `Answered by:` + `Rationale:` so the answerer and the
rationale land in the question file's Guardian reply block, and appends its own receipt
to `var/inbox_answers.jsonl`. It never writes into `inbox/open/` itself. Answers for the
same escalation are serialised, so a double submit gets `409 escalation_already_answered`
rather than a kernel exit code 2 leaking out as a 502.

**No read endpoint writes.** `test_reads_do_not_touch_the_run_directory` asserts mtimes
are unchanged after a run/ledger/unit read.

---

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `GAOT_HARNESS_TOKEN` | *(unset)* | Bearer token. Unset ⇒ 503 everywhere. |
| `GAOT_HARNESS_HOST` / `GAOT_HOST` | `127.0.0.1` | Bind address. Non-loopback prints a warning. |
| `GAOT_HARNESS_PORT` / `GAOT_PORT` | `8787` / `3210` | Bind port (`make.py run` uses 3210). |
| `GAOT_KERNEL_DIR` | `_warehouse/tools/gaot1` | Where `runner.py` / `inbox.py` / `runs/` live. |
| `GAOT_HARNESS_STATE_DIR` | `gaot-harness/var` | Job records, manifest copies, logs, answer receipts. |
| `GAOT_HARNESS_MANIFEST_ROOT` | repo root | A string manifest must resolve inside this. |
| `GAOT_HARNESS_CONFIRMED_WORKUNITS` | *(unset)* | Confirmed-WorkUnit registry (W2 seam). |
| `GAOT_HARNESS_PYTHON` | current interpreter | Interpreter used for kernel subprocesses. |

---

## Not implemented here, and why

* **Mycelium adapter (W2).** No canonical command is invented. `admission.py` reads a
  registry file and refuses otherwise; W2 replaces the file with real claims.
* **13-artefact contract (W3).** `/v1/runs/{runId}` reports which artefacts are present;
  it does not claim a run is complete. A completion claim belongs to the verified
  contract, not to this service.
* **Gate extraction (W4).** Health re-runs the kernel's own probes
  (`role_harness_audit.py`, `cost_meter.py`) rather than reimplementing the gates.
* **Real (non-dry) runs.** Refused by design until a confirmed-WorkUnit source exists.

## Kernel behaviour the service has to live with

1. **A `--dry-run` always exits 1.** `verify_manifest` requires `dry_run=false`, so the
   independent verifier is `BLOCKED` and `main()` returns 1. A dry run's exit code is not
   a service failure; `GET /v1/runs/{runId}` reports `status: finished` from `run/end`,
   with `job.returnCode` alongside.
2. **`--resume` truncates `rationale.log`.** `main()` opens the log with mode `"w"` on
   every invocation, including a resume, so the earlier attempt's rationale lines are
   lost. Not fixed here (`runner.py` is read-only); it matters for FR-9 artefact 3
   across resumed runs.
3. **Run ids are the caller's responsibility.** The kernel will happily write
   `runs/DRY<timestamp>`; the service always passes `--run-id` so it can correlate its
   own job record with the directory.
4. **A parked escalation still ends the run.** `runner.py` writes `run/end` after
   `escalated_unanswered`, and `durability.ResumeIndex` then refuses to resume that run
   id. So for a run that parked, the answer is recorded but the run is closed; the state
   reports `awaiting_escalation` with `runEndPresent: true` and `resume.code`
   `escalation_unanswered` explaining exactly that. A resume after an answer is only
   accepted for a run killed while parked (no `run/end`). The service does not paper over
   this by editing the ledger or by re-dispatching behind the operator's back.
5. **`inbox.wait_for_answer` consumes an answer only when a unit re-escalates**, and it
   renames `answered/<q>.md` to `closed/<q>.md` on read. The reply never reaches the
   worker's prompt; it is recorded on the unit outcome as `guardian_reply`. A re-escalation
   after the answer also re-creates `open/<q>.md` even though `answered/<q>.md` already
   exists, which leaves a stale open question behind — the service reports what the inbox
   contains, because it may not write into the kernel tree.
