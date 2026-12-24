# JEV — shared decision-point classifier

`_warehouse/tools/jev/` · policy `jev-policy-1.0.0` · classifier `jev-rules-1.0.0`

JEV answers one kind of question, everywhere the question is worth asking:

> Given a bounded set of options and a task, which option should be used — **and why**, recorded
> in a form that can be audited later?

It is a **pattern**, not a ladder. A decision point is *declared* in
`_warehouse/config/jev_decision_points.json`; the engine in `engine.py` has no knowledge of
"levels", "engines", "roles" or "skills". The three levels the build started from are three
instances, listed beside two GAOT-specific mirrors, on equal footing:

| decision point | question | candidate pool |
|---|---|---|
| `engine.select` | which engine/harness executes | `engines` |
| `role.select` | which role/avatar takes the task | `roles` |
| `skill.select` | which skill set that role loads | `skills` |
| `gaot.licence_admission` | which registered asset admits this unit (mirror of P7) | `licence_assets` |
| `gaot.owner_route` | which owner route a boundary path belongs to (mirror of `owner_routing.json`) | `owners` |

Adding a sixth — which evidence files to include, which model, whether to escalate, which of N
projects — is **a JSON entry plus a candidate list**. No engine change. If a future decision
point needs a feature the engine does not compute, that is a deliberate code change reviewed on
its merits, not a configuration trick.

---

## What v1 is, stated plainly

**v1 is rule-based weighted scoring over a declared candidate set. It is not a learned model.**

* Nothing is trained. No weights are fitted from outcomes. No LLM is called.
* `confidence` is **`c(s)`, the probability of the chosen option** — the quantity
  arXiv:2610.21412 §2.1 defines delegation over (`delegate iff c(s) >= tau_d`,
  `tau_d = max(0, q_L - dC/V)`). A weighted sum produces **no probability**, so `confidence` is
  `null` with `confidence_kind = rule_based_scorer_no_calibrated_probability`. It is never a margin.
* `top_two_margin` (the score gap at the selection boundary) is a **diagnostic only**, labelled
  `diagnostic_only_not_a_probability`. `delegation.cascade()` does not read it. Substituting a
  margin for `c(s)` is the category error that makes a delegation look safe when it is not.
* Capability matching is token overlap with smoothed inverse-document-frequency weighting
  computed over the surviving pool. Deterministic; the same pool and task always give the same
  number.
* `classifier_version` is in every record so a replacement classifier is visible. A learned model
  does not get to appear behind the same name: it ships as a new version, published and reviewed.

### Delegation (`delegation.py`)

| concern | state |
|---|---|
| `c(s)` | not producible by this scorer; reported as `null` with a reason, never faked |
| `tau_d` | not fittable today (needs a probability per decision, per-decision correctness, `dC`, `V`) |
| CASCADE | implemented; **defers on every decision** because there is no `c(s)` — which is the paper's own rule when no delegation qualifies |
| GUARD | implemented; VETO on a deterministic violation, ABSTAIN otherwise, **never APPROVE** without a probability |
| SHADOW | implemented (`measure_shadow.py`); the §2.1 calibration pass |
| nine gates | hard deny-list; `assert_delegable()` **raises** — see below |

GUARD is the only safe mode for an irreversible decision (paper §7.5: all 34 of JEV's failed tasks
began with one wrong irreversible choice; App. G. Fig. 12 is JEV refunding at confidence 0.98 where
asking was the only acceptable choice). `assert_mode_permitted()` refuses REPLACE/CASCADE/ASSIST on
an irreversible decision.

**Never delegate the gates.** Licence, write boundary, owner/authority routing, completion/
acceptance, escalate-vs-answer, budget/clock, resume eligibility, JEV's own eligibility, and
classifier self-promotion are gates, not choices. `delegation.assert_delegable()` raises
`GateDecisionRefused` for all nine — a caller cannot get a decision back for one, and therefore
cannot act on one.

### Measuring it

```
python _warehouse/tools/jev/measure_shadow.py          # both passes + report
python _warehouse/tools/jev/measure_shadow.py --json   # machine-readable summary
```

Writes one JSONL line per decision point to `_warehouse/tools/jev/shadow/shadow_evidence.jsonl`:
state digest, question, candidate options, JEV's choice and score, the planner's actual choice,
agreement, and the unit's outcome. Nothing is applied, so behaviour is unchanged. Report at task
level (valid artefact, not step agreement): see `shadow/summary.json`.

Known limitations, not defects to be discovered later:

1. **Token overlap is not understanding.** A task that says "review the docs for security issues"
   gives the word *review* the same standing as *security*. Instruction verbs can outvote domain
   nouns. Recommendations disagreeing with a human-authored manifest are expected, and are
   recorded as disagreement rather than silently applied.
2. **Capability metadata in the Warehouse is thin.** Roles declare four skills each and a title;
   there is no `capabilities:` field to match against. The registry derives capabilities from
   titles, ids and declared skills — the best available evidence, not a designed taxonomy.
3. **`cost_hint` is a declared posture**, not measured spend. Only `success_rate` is measured, and
   only where a completed GAOT run actually contains outcomes for that role.
4. **Health is derived evidence, not a live probe.** `health_basis` states the evidence
   (`licence FULL, readiness 100, no missing controls` / `entrypoint present and module compiles`).

---

## The decision-point declaration

```json
{
  "decision_point_id": "role.select",
  "question": "Which role/avatar should take this task inside the chosen engine?",
  "candidate_source": "jev_candidates.json#roles",
  "candidate_filter": {"engine": "gaot_harness"},
  "gates": [
    {"gate": "availability"},
    {"gate": "licence", "required_state": "FULL"},
    {"gate": "health", "allowed": ["healthy", "degraded"]},
    {"gate": "authority"},
    {"gate": "context_match", "context_field": "engine", "candidate_field": "engine"}
  ],
  "weights": {"capability": 0.40, "identity": 0.15, "health": 0.15, "success": 0.20, "cost": 0.10},
  "min_margin": 0.04,
  "refuse_on_low_margin": true,
  "fallback": {"policy": "refuse", "reason": "no_eligible_candidate"}
}
```

`candidate_source` is `"<file>#<selector>"`, resolved **beside the candidate file** (`#a.b`
walks nested keys). Weights must sum to 1.0 or the decision point is refused as
`invalid_decision_point` — a scoring function that silently normalises a typo is worse than one
that stops.

### Gates run first and cannot be overridden

Gates are evaluated in declaration order, before any score exists. The first failing gate names
the reason. **A gated-out candidate can never be recommended, however high it would score** —
this is the property that matters most, because it is what stops a confident-sounding number
from admitting an unlicensed or unhealthy role.

Gate names mirror `genie/services/jev_policy.py` deliberately, so both systems reject for the
same stated reasons:

| gate | rejection reason | mirrors |
|---|---|---|
| `availability` | `unavailable` | `jev_policy.evaluate()` |
| `health` | `unhealthy (...)` | `jev_policy.evaluate()` |
| `scope` | `outside_scope (...)` | `jev_policy.evaluate()` |
| `authority` | `authority_required` | `jev_policy.evaluate()` |
| `licence` | `licence_not_full (...)` | GAOT P7 `licence_gate()` |
| `context_match` | `context_mismatch (...)` | none (declaration-level constraint) |

### Refusals are answers

The engine refuses rather than guessing, with one of these named reasons:

`unknown_decision_point` · `invalid_decision_point` · `candidate_source_unavailable` ·
`no_eligible_candidate` · `ambiguous_below_min_margin`

`ambiguous_below_min_margin` fires only where the decision point declares
`refuse_on_low_margin: true`. `role.select` and `skill.select` do: a 0.000 margin means the
candidate set cannot distinguish two options, and picking the alphabetically first would be
invention dressed as a decision.

---

## The decision record

One shape for every decision point, so an evidence reader never needs to know which question
produced a record:

```json
{
  "decision_point": "role.select",
  "question": "Which role/avatar should take this task inside the chosen engine?",
  "task_digest": "ff040e4048f102e0",
  "candidates_evaluated": ["board_cto_platform", "...43 total"],
  "recommended": "security_auditor",
  "alternatives": [
    {"candidate": "senior_developer", "rank": 1, "score": 0.76556,
     "reason": "capability=1.000, identity=0.000, health=1.000, success=0.778, cost=0.600"}
  ],
  "confidence": 0.108093,
  "confidence_kind": "top_two_score_margin",
  "rejected": [{"candidate": "ceo_daily_bread", "gate": "licence",
                "reason": "licence_not_full (CONDITIONAL != FULL)"}],
  "weights": {"capability": 0.4, "identity": 0.15, "health": 0.15, "success": 0.2, "cost": 0.1},
  "scores": {"security_auditor": 0.873653, "senior_developer": 0.76556},
  "policy_version": "jev-policy-1.0.0",
  "classifier_version": "jev-rules-1.0.0",
  "decided_at": "2026-10-27T11:59:08+00:00",
  "refused": false,
  "refusal_reason": null,
  "fallback_used": false,
  "context_digest": "f0d6f5b2f0ddb02d",
  "notes": []
}
```

The `reason` string on each alternative is the feature breakdown that produced its score. An
auditor can recompute the ranking from the record alone.

---

## Weights and why they are these numbers

| decision point | weights | rationale |
|---|---|---|
| `engine.select` | capability .35, identity .10, health .25, cost .20, success .10 | Choosing an engine is mostly about whether it can do the work and whether it is working; cost matters because engine choice changes spend per unit, success least because there is almost no per-engine history yet. |
| `role.select` | capability .40, identity .15, health .15, success .20, cost .10 | Capability + identity (0.55) is what ties a task to a role. Historical success (0.20) is the only *measured* signal and is worth real weight; health (0.15) distinguishes a certified harness from a degraded one; cost (0.10) breaks ties cheaply because correctness dominates token spend. |
| `skill.select` | capability .45, identity .10, affinity .20, health .10, cost .10, success .05 | A skill the role actually declares (`affinity`) should beat an equally-matching skill it does not, which is why affinity carries 0.20. Load cost is real but small; per-skill success history barely exists, so 0.05. |
| `gaot.licence_admission` | capability .55, identity .30, health .15 | This is an identity question ("is this asset this unit's role?"), so identity carries more than usual. No cost term: admission costs nothing. |
| `gaot.owner_route` | capability .55, identity .15, specificity .30 | Path routing is about matching the *most specific* registered token, so `specificity` (longest matched token) is a first-class feature rather than a tiebreak. |

`identity` exists because a developer that lists the security skill is not the security role. It
is computed over a candidate's `identity_capabilities` (id, title, rule tokens) instead of all its
capabilities, so borrowed skill names cannot decide an identity question. Without it,
`senior_developer` beat `security_auditor` for a security review, 0.915 vs 0.910 — by listing
`security-and-hardening` in its tier-2 skills.

**Calibration honesty:** `min_margin` values were set by looking at the margin distribution on the
real GAOT dry-run manifest and choosing a floor that refuses ties without refusing clear winners.
That is fitting to the available evidence, on four units. It is not validated, and it should be
revisited when more decisions exist.

---

## The candidate registry

Generated by `build_registry.py` from the Warehouse; never hand-edited (`--check` exits 1 on
drift).

| pool | count | source |
|---|---|---|
| `engines` | 2 | hand-declared (no engine registry exists yet — open item) |
| `roles` | 43 | `avatars/*.md` ∪ `roles/*_role.md`, licence state from `role_harness_audit.py --json` |
| `skills` | 34 | `skills/*/` packages |
| `licence_assets` | 86 | every asset record in the certification register |
| `owners` | 5 | `owner_routing.json` routes + `default_owner` |

Each candidate: `id`, `capabilities[]`, `identity_capabilities[]`, `health` + `health_basis`,
`cost_hint` + `cost_basis`, `authority_required`, `licence_state`, `availability`,
`success_rate` + `success_source`, `declared_by[]`, `kind`, `metadata`, `source_path`.

---

## Use it

```bash
python _warehouse/tools/jev/build_registry.py            # regenerate candidates
python _warehouse/tools/jev/build_registry.py --check    # drift check
python _warehouse/tools/jev/cli.py points                # what is declared
python _warehouse/tools/jev/cli.py ask role.select --task "review the docs for secrets" \
    --context engine=gaot_harness
python _warehouse/tools/jev/cli.py ask skill.select --task "..." --context role=security_auditor
python _warehouse/tools/jev/cli.py ask gaot.owner_route --task "groups/ip_access" --json
python -m unittest discover -s _warehouse/tools/jev/tests -v
```

Python:

```python
from _warehouse.tools.jev import classify
decision = classify("role.select", task_text, {"engine": "gaot_harness", "scope": boundary})
if decision.refused:
    ...  # decision.refusal_reason — do not guess a substitute
```

---

## How GAOT records it

`_warehouse/tools/gaot1/runner.py` calls four decision points per unit and writes one
`unit/classified` entry **per decision** into the run's hash-chained ledger
(`runs/<run>/ledger.jsonl`), plus the full record in `manifest.json` under `units[].jev`.
Verified on `runs/DRY20261027-115905`: 20 `unit/classified` entries, chain valid.

What GAOT records now that it did not before:

* **which registered asset admitted the unit** (`gaot.licence_admission`) and whether that
  verdict agrees with P7's `licence_gate()` — a silent drift between register and classifier
  becomes visible evidence;
* **which role the classifier would choose** (`role.select`), whether it agrees with the
  manifest, and the full ranked alternative list with feature breakdowns;
* **which skill set that role should load first** (`skill.select`), with the role's declared
  skills weighted above undeclared ones;
* **a refusal that stops dispatch** (`refused_jev_no_decision`) instead of a plausible guess.

What it does **not** do: replace P7 or owner routing. `licence_gate()` and `route_path()` still
decide. JEV consumes their inputs and can only *narrow* what dispatch may do — never widen it.
The manifest's declared role also still governs: when JEV disagrees, `agrees_with_manifest:
false` is recorded and the manifest's role is dispatched.

---

## Open items

1. **No engine registry.** `engine.select` candidates are hand-declared in `build_registry.py`.
   They should come from a registry once one exists.
2. **Role capability metadata is undeclared.** Recommendations are as good as the frontmatter
   allows. A `capabilities:` field per role/avatar — three to six terms, owned by the role's
   author — would improve this more than any weighting change.
3. **Historical success is sparse** (one completed run with `completed_unaided` outcomes). The
   unknown-prior of 0.5 is honest, not neutral truth.
4. **`skill.select` is recorded, not applied.** v1 does not change what `build_prompt` or
   `role_activation` loads; `applied: false` says so in every record. Applying it is a separate
   decision with its own evidence requirement.
5. **Other decision points** (evidence-file inclusion, model choice, escalation, project
   selection) are deliberately not implemented here — they are being mapped elsewhere and will be
   declared as instances, not coded.

---

*JEV v1 · rule-based weighted scoring, not a learned model · confidence is the top-two margin ·
`classifier_version` exists so a replacement can never be silent.*
