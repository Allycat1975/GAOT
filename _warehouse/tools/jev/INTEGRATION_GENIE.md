# Wiring GENIE to JEV — integration note

**Status:** specification only. GENIE's code was not modified in this task (`genie/services/*`
untouched). This file states exactly what GENIE must call, what it gets back, and how that maps
onto GENIE's existing `jev_policy.evaluate()` and `jev_recommendation.select()`.

JEV lives at `_warehouse/tools/jev/` — the Warehouse, per CLAUDE.md Section 2 Rule 2: a classifier
used by two systems is a shared component and does not officially exist anywhere else. GENIE gets
the same engine and the same record shape GAOT uses. There is no second recommendation path.

---

## 1. What GENIE calls

```python
from _warehouse.tools.jev import classify   # Warehouse package, not a genie service

decision = classify(
    "role.select",                         # or "engine.select", or a decision point GENIE declares
    work_unit.task_text,                   # the question, in plain language
    {
        "engine": "genie",
        "authorised": action_authorised,   # bool — derived from an active ActionAuthority scope
        "scope": work_unit.company_id,     # matched against candidate metadata.scopes, when declared
    },
)
```

* `classify()` is **pure and in-process**. No network, no adapter, no queue, no database. It reads
  two JSON files from `_warehouse/config/` and returns a dataclass.
* It never dispatches, never writes, never grants authority, never mutates policy. It returns a
  record; persistence is GENIE's job.
* `decision.to_dict()` is JSON-serialisable as-is (no datetimes outside ISO strings).

If GENIE prefers to declare its *own* decision points (e.g. `genie.capability_route`, which
selects between GAOT / BOPS / none), that is a JSON entry in
`_warehouse/config/jev_decision_points.json` plus a candidate pool — declared, not coded. Do not
fork the engine to add a level.

---

## 2. What GENIE gets back

One shape, always the same fields:

```
decision_point         str        "role.select"
question               str        the declared question
task_digest            str        sha256(task)[:16] — correlate without storing the task text
candidates_evaluated   list[str]  every candidate considered, before gates
recommended            str|None   None only when refused
alternatives           list[dict] ranked [{candidate, rank, score, reason}], excludes the winner
confidence             float|None top-two score margin; None when <2 eligible
confidence_kind        str        "top_two_score_margin" | "single_eligible_candidate" |
                                   "fallback_declared" | "not_computed"
refused                bool
refusal_reason         str|None   unknown_decision_point | invalid_decision_point |
                                   candidate_source_unavailable | no_eligible_candidate |
                                   ambiguous_below_min_margin
rejected               list[dict] [{candidate, gate, reason}] — every gated-out candidate
weights                dict       the declared weights that scored this decision
scores                 dict       candidate -> score, for recomputation
policy_version         str        "jev-policy-1.0.0"
classifier_version     str        "jev-rules-1.0.0"
decided_at             str        ISO-8601 UTC
fallback_used          bool
context_digest         str        sha256(sort_keys(context))[:16]
notes                  list[str]
```

**`confidence` is the top-two margin. Do not store it, display it, or compare it as a
probability.** GENIE's `route_recommendations.confidence` column currently receives
`Selection.confidence`, which `jev_recommendation.select()` computes as the *winner's score*
(`_score(winner)`). That is a different quantity with the same name. Pick one before wiring:

* **Option A (recommended):** store JEV's margin and add a column/JSON field for
  `confidence_kind`, so a reader can tell margin from score. GENIE's existing
  `confidence >= threshold` gate then needs a margin threshold, not a score threshold, and its
  default must be re-chosen — margins are much smaller than scores (observed 0.0–0.39 on a real
  43-candidate role pool).
* **Option B:** keep GENIE's score-threshold behaviour and store JEV's record alongside it under
  separate keys (`jev_confidence`, `jev_confidence_kind`). Do not relabel one as the other.

This is a Guardian decision because it changes what the stored `confidence` means. It is flagged,
not resolved, here.

---

## 3. How it maps onto `jev_policy.evaluate()`

`genie/services/jev_policy.py` is a per-candidate deterministic gate:

```python
PolicyDecision(permitted, reason)   # unavailable | unhealthy | outside_scope |
                                     # authority_required | permitted
```

JEV's gate layer implements the same four rejections, with the same names, in the same order, plus
`licence_not_full` (which GAOT's register carries and GENIE's policy does not):

| `jev_policy.evaluate()` | JEV gate declaration | JEV `rejected[].gate` / reason |
|---|---|---|
| `not candidate.available` → `unavailable` | `{"gate": "availability"}` | `availability` / `unavailable` |
| `not candidate.healthy` → `unhealthy` | `{"gate": "health", "allowed": ["healthy"]}` | `health` / `unhealthy (...)` |
| `not candidate.in_scope` → `outside_scope` | `{"gate": "scope"}` | `scope` / `outside_scope (...)` |
| `requires_authority and not authorised` → `authority_required` | `{"gate": "authority"}` | `authority` / `authority_required` |
| *(not present)* | `{"gate": "licence", "required_state": "FULL"}` | `licence` / `licence_not_full (...)` |

**`jev_policy.evaluate()` stays authoritative for GENIE.** It is the policy module of record; JEV
is a recommender that happens to share the rejection vocabulary. Two rules keep that true:

1. JEV may only ever **narrow** the set `evaluate()` permits. If JEV recommends something
   `evaluate()` refused, the refusal wins — that is a bug in the candidate registry or weights,
   and it should be recorded as a disagreement, not silently followed.
2. GENIE must not remove `evaluate()` and rely on JEV gates instead. `evaluate()` is the
   deterministic contract; JEV's gate list is configuration and could be mis-declared.

### Where the two differ today, and what to do about it

* `evaluate()` is **per candidate**; JEV is **per candidate set** — it answers "which one", so it
  needs the whole eligible pool, not one candidate at a time. GENIE should call `evaluate()` for
  the policy verdict and `classify()` for the ranking. Both records go into
  `route_recommendations`: the `PolicyDecision` is the permission, the `Decision` is the
  recommendation.
* `evaluate()` takes `CapabilityCandidate` (5 fields). JEV takes a candidate dict with
  `capabilities`, `health`, `licence_state`, `success_rate`, etc. If GENIE wants to reuse
  `CapabilityCandidate`, populate JEV candidates from it as
  `{"id": c.capability, "availability": c.available, "health": "healthy" if c.healthy else
  "unhealthy", "metadata": {"scopes": [...]}}` — but note `evaluate()`'s `in_scope` and JEV's
  `scopes` must be derived from the same source or the two will disagree.
* `evaluate()` has no notion of cost or historical success. That is JEV's contribution, and it is
  why the two calls are not redundant.

---

## 4. What GENIE must persist

Into `route_recommendations` (append-only), per decision:

| column | value |
|---|---|
| `selected_capability` | `decision.recommended` (or NULL when `refused`) |
| `alternatives` | `decision.alternatives` (JSON) — include `reason` strings |
| `policy_version` | `decision.policy_version` |
| `classifier_version` | `decision.classifier_version` |
| `classifier_version_id` | existing FK to `ClassifierVersion`; JEV does **not** promote versions |
| `confidence` | see §2 — margin or score, decided once, labelled |

Also persist the raw record (`decision.to_dict()`) into an evidence JSON column or a
`route_recommendations.evidence` field if one exists. The margin alone is not auditable; the
`scores` and `rejected` lists are what make it recomputable.

**Never** store only the winner. An alternatives list is the difference between "the classifier
chose GAOT" and "the classifier chose GAOT over two gated-out candidates and one near-tie".

---

## 5. Refusals in GENIE

When `decision.refused` is true:

* Do not fall back to a default capability. GENIE's existing `select()` already returns
  `Selection(None, …, "awaiting_user_question", "No permitted configuration is currently
  available. Would you like to revise the scope or provide the required approval?")` — that shape
  is correct and JEV should feed it, not replace it.
* Set `lifecycle_state = "awaiting_user_question"` and surface `decision.refusal_reason` in the
  question text so the Guardian can see whether it was a licence, a health gate, or an ambiguity.
* `ambiguous_below_min_margin` is not an error: it means two options are indistinguishable to the
  declared scoring. The right response is a question, not a tiebreak.

---

## 6. Verification GENIE can run before wiring

```bash
python _warehouse/tools/jev/cli.py points
python _warehouse/tools/jev/cli.py ask role.select --task "<a real work-unit task>" \
    --context engine=genie --context authorised=true
python -m unittest discover -s _warehouse/tools/jev/tests -v
```

The last must be green in GENIE's environment too. If JEV's tests only pass in the GAOT checkout,
the package is not shared yet.

---

## 7. What is deliberately not in this integration

* No GENIE code change (this task's scope).
* No learned model, no training on GENIE's `jev_feedback` data. `jev_feedback.performance()`
  already aggregates acceptance/retry/rating signals and returns `promotion: "review_required"` —
  that is the correct posture, and it is the input a *future* classifier version would use. v1
  does not read it.
* No new decision points beyond the five registered. Evidence-file selection, model choice,
  escalation and project selection are being mapped elsewhere and will arrive as declarations.

---

*Written for the GENIE session. If something here is ambiguous, the ambiguity is a defect in this
document, not a licence to choose silently.*
