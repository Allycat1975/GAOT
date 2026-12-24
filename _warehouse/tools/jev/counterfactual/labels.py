"""Derive per-file necessity labels from the counterfactual matrix.

TWO FACTS, TWO LABELS
---------------------
The first version of this module had one ``NECESSARY``: "FULL is valid and FULL-minus-this-file is
not valid". The FOREST U1 experiment showed that conflates two different things, because a removal
can fail in two ways that mean entirely different things under GAOT's pass rule:

    removal -> a COMPLETED artefact that fails the contract   the file is load-bearing for the
                                                              artefact's SHAPE -> __FOR_VALIDITY
    removal -> NO completed artefact (escalation, halt)       stopping in the right place is
                                                              CORRECT behaviour -> __FOR_COMPLETION

An escalation is the worker refusing to answer on thin evidence, which GAOT counts as the unit
stopping in the right place - not as an invalid artefact. So a file whose removal only causes an
escalation may be dropped without making any DELIVERED artefact worse; a file whose removal makes
the worker answer badly may not. Sharing one label hid that difference, and the first report then
argued for a smaller packet on evidence that did not support it.

THE DEFINITIONS, AND WHY THEY ARE NOT OPINIONS
----------------------------------------------
A file's label is read off RUNS THAT HAPPENED, never off the text of a file:

    NECESSARY_FOR_VALIDITY    FULL produced a valid artefact, and FULL-minus-this-file COMPLETED
                              but its artefact was INVALID (contract/shape failure)
    NECESSARY_FOR_COMPLETION  FULL produced a valid artefact, and FULL-minus-this-file produced NO
                              completed artefact at all (escalation, halt, stuck breaker)
    SUFFICIENT (flag)         a strict subset of FULL that still contains this file IS valid
    IRRELEVANT                FULL is valid and FULL-minus-this-file is ALSO valid
    HARMFUL                   this file is not in FULL, and FULL-plus-this-file is NOT valid
    UNKNOWN                   no data, a run ERRORED, or FULL itself was not valid - a failure to
                              run is not evidence of unimportance
    UNSTABLE                  the repeats DISAGREED. Reported instead of majority-voted away: the
                              flip is the finding, and a label that changes between runs cannot
                              justify cutting a packet.

``UNKNOWN`` is the whole point of the label set. A variant that timed out, crashed, hit a provider
failure or never wrote a manifest tells you nothing about whether its file mattered, and folding it
into IRRELEVANT would silently convert "we could not measure" into "it does not matter".

``NECESSARY`` survives only as an explicitly derived UNION view (``NECESSARY_FOR_VALIDITY`` +
``NECESSARY_FOR_COMPLETION``) under ``counts["NECESSARY (union)"]`` and ``derived_views``, so old
reports stay readable without either number being mistaken for the other.

REPEATS
-------
The worker is a nondeterministic LLM, so ONE observation cannot carry a label. ``driver.py`` runs
each variant ``--repeats N`` times and this module aggregates by MAJORITY, always keeping the
spread. Stability is reported per contrast:

    STABLE      every repeat that produced a verdict produced the same one
    UNSTABLE    the repeats disagreed -> the file's label is UNSTABLE, not the majority
    INCOMPLETE  some repeats gave no verdict while the rest agreed (the majority label is used,
                and the gap is reported, never hidden)
    NO_VERDICT  every repeat errored - there is nothing to aggregate
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

GENESIS_ROOT = Path(__file__).resolve().parents[4]

from _warehouse.tools.jev.counterfactual import variants as variants_mod  # noqa: E402

#: A run that never produced a usable answer. ``driver_*``/``no_manifest`` are the driver's own
#: failure vocabulary; the rest are the kernel's non-answers.
DRIVER_ERROR_OUTCOMES = {"driver_error", "driver_timeout", "no_manifest"}
ERROR_OUTCOMES = {"provider_failure", "planner_contract_violation", "timeout",
                  "boundary_self_contaminated", "halted_error"}

#: The run's stop kind. These are the values a file record carries as ``outcome_class``, so a
#: reader can see WHICH FACT produced the label instead of inferring it from the label's name.
CLASS_VALID = "valid_completion"      # answered, and the contract passed
CLASS_INVALID = "invalid_artefact"    # answered, and the contract failed  (a validity fact)
CLASS_ESCALATED = "escalated"         # worker chose to stop                (a completion fact)
CLASS_HALTED = "halted"               # stuck breaker / empty reply         (a completion fact)
CLASS_ERRORED = "errored"             # harness or provider failure         (no fact at all)
CLASS_NOT_RUN = "not_run"

#: outcome_class -> the family a LABEL is built from. Two classes can share a family: an escalation
#: and a stuck halt both mean "no completed artefact", so both make a file NECESSARY_FOR_COMPLETION
#: and neither makes it NECESSARY_FOR_VALIDITY.
FAMILY = {
    CLASS_VALID: "valid",
    CLASS_INVALID: "invalid_artefact",
    CLASS_ESCALATED: "no_completion",
    CLASS_HALTED: "no_completion",
    CLASS_ERRORED: "no_verdict",
    CLASS_NOT_RUN: "no_verdict",
}

#: The label set, in the order a report counts them.
LABELS = ("NECESSARY_FOR_VALIDITY", "NECESSARY_FOR_COMPLETION", "IRRELEVANT", "HARMFUL",
          "UNKNOWN", "UNSTABLE")

#: A file can wear more than one flag. ``primary`` is the single label a report can count, by this
#: precedence: an unstable measurement outranks everything (it invalidates the contrast), then "no
#: evidence", then proven harm, then the two necessity facts (validity first - it is the stronger
#: claim about a delivered artefact), then "removal changed nothing".
PRECEDENCE = ("UNSTABLE", "UNKNOWN", "HARMFUL", "NECESSARY_FOR_VALIDITY",
              "NECESSARY_FOR_COMPLETION", "IRRELEVANT")

#: The union view, defined once so nothing has to re-derive it.
UNION_LABEL = "NECESSARY (union)"
UNION_OF = ("NECESSARY_FOR_VALIDITY", "NECESSARY_FOR_COMPLETION")

LABEL_DEFINITIONS = {
    "NECESSARY_FOR_VALIDITY": "removal produced a completed-but-INVALID artefact",
    "NECESSARY_FOR_COMPLETION": "removal produced NO completed artefact (escalation/halt)",
    "IRRELEVANT": "removal still produced a valid artefact",
    "HARMFUL": "adding it to a valid FULL produced no valid artefact",
    "UNKNOWN": "no verdict: errored, never run, or the baseline itself was not valid",
    "UNSTABLE": "the repeats disagreed, so no single label describes this file",
}

_STATUS_TEXT = {"valid": "valid", "invalid_artefact": "invalid",
                "no_completion": "no-completion", "no_verdict": "no-verdict"}


def row_status(row: Mapping[str, Any] | None) -> bool | None:
    """True = valid artefact, False = ran and did not produce one, None = no evidence either way."""
    if not row:
        return None
    if row.get("outcome") in DRIVER_ERROR_OUTCOMES:
        return None
    value = row.get("artefact_valid")
    if value is True:
        return True
    if value is False:
        return False
    return None


def outcome_class(row: Mapping[str, Any] | None) -> str:
    """What KIND of run this was - because "invalid" covers four different things.

    Order matters and encodes the taxonomy: a harness failure is never a fact about the file set, a
    valid artefact is a validity fact whatever else the outcome says, a worker STOP is a completion
    fact, and only ``CLASS_INVALID`` is a statement about the artefact's shape.
    """
    if not row:
        return CLASS_NOT_RUN
    outcome = str(row.get("outcome") or "")
    valid = row.get("artefact_valid")
    if outcome in DRIVER_ERROR_OUTCOMES or outcome in ERROR_OUTCOMES:
        return CLASS_ERRORED
    if valid is True:
        return CLASS_VALID
    if outcome in {"completed_unaided", "waived", "invalid_output_contract", "invalid_escalation"}:
        # It answered; what failed was the CONTRACT. That is a validity fact.
        return CLASS_INVALID
    if outcome.startswith("escalated"):
        return CLASS_ESCALATED
    if outcome in {"halted_stuck", "halted", "no_output"}:
        return CLASS_HALTED
    if valid is False:
        return CLASS_HALTED
    return CLASS_NOT_RUN


def family(row: Mapping[str, Any] | None) -> str:
    return FAMILY[outcome_class(row)]


def _key(files: Iterable[str]) -> frozenset[str]:
    return frozenset(variants_mod.posix(f) for f in files)


def index_rows(rows: Sequence[Mapping[str, Any]]) -> dict[frozenset[str], list[dict[str, Any]]]:
    """Every row that ran a given exact file set, in run order - repeats included.

    One file set can now have several rows. They are kept together because the AGGREGATE, not any
    single run, is the observation.
    """
    index: dict[frozenset[str], list[dict[str, Any]]] = {}
    for row in rows:
        index.setdefault(_key(row.get("files_included") or []), []).append(dict(row))
    return index


def aggregate(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """MAJORITY over repeats, with the spread kept. Never silently smooths a disagreement."""
    rows = [dict(r) for r in rows]
    classes = [outcome_class(r) for r in rows]
    class_counts = Counter(classes)
    fam_counts = Counter(FAMILY[c] for c in classes)
    decided = {fam: count for fam, count in fam_counts.items() if fam != "no_verdict"}
    n = len(rows)
    measured = sum(decided.values())

    if n == 0:
        stability, majority_family = "NO_DATA", None
    elif len(decided) > 1:
        stability, majority_family = "UNSTABLE", None
    elif measured == n:
        stability, majority_family = "STABLE", next(iter(decided), None)
    elif measured:
        stability, majority_family = "INCOMPLETE", next(iter(decided))
    else:
        stability, majority_family = "NO_VERDICT", None

    majority_class = None
    if class_counts:
        top = max(class_counts.values())
        winners = [cls for cls, count in class_counts.items() if count == top]
        # A tie is not a majority: report it as such rather than taking the first alphabetically.
        majority_class = winners[0] if len(winners) == 1 else None
    return {
        "n": n, "measured": measured,
        "classes": dict(class_counts), "families": dict(fam_counts),
        "family": majority_family, "majority_class": majority_class,
        "stability": stability, "spread": _spread(classes), "rows": rows,
    }


def _spread(classes: Sequence[str]) -> str:
    if not classes:
        return "no runs"
    counts = Counter(classes)
    return " / ".join(f"{cls} {count}" for cls, count in sorted(counts.items()))


def _compact(agg: Mapping[str, Any]) -> dict[str, Any]:
    """The aggregate without the rows: what a report needs to show the spread."""
    return {
        "runs": agg["n"], "measured": agg["measured"], "spread": agg["spread"],
        "outcome_classes": dict(agg["classes"]), "families": dict(agg["families"]),
        "status": _STATUS_TEXT.get(agg["family"] or "", "mixed"),
        "stability": agg["stability"], "outcome_class": agg["majority_class"],
        "variant_ids": sorted({str(r.get("variant_id")) for r in agg["rows"] if r.get("variant_id")}),
        "run_ids": [r.get("run_id") for r in agg["rows"]],
    }


def _label_for_removal(agg: Mapping[str, Any], *, baseline_ok: bool, baseline_unstable: bool
                       ) -> tuple[str, str, str]:
    """(label, outcome_class, reason) for a removal contrast whose aggregate is ``agg``."""
    if agg["n"] == 0:
        # Before anything else: a contrast that never ran has no instability to report. UNSTABLE
        # needs a DISAGREEMENT, and there is none here - only no data.
        return ("UNKNOWN", CLASS_NOT_RUN, "the leave-one-out variant never ran")
    if baseline_unstable:
        return ("UNSTABLE", "mixed",
                f"the FULL baseline itself flipped across repeats, so no removal can be "
                f"contrasted (this removal ran {agg['spread']})")
    if not baseline_ok:
        return ("UNKNOWN", CLASS_NOT_RUN,
                "FULL did not produce a contract-valid artefact, so removing a file cannot be "
                "shown to break validity")
    if agg["stability"] == "UNSTABLE":
        return ("UNSTABLE", "mixed",
                f"leave-one-out repeats disagreed ({agg['spread']}) - the label is not stable "
                f"across runs, so no single verdict describes this file")
    if agg["stability"] == "NO_VERDICT":
        return ("UNKNOWN", agg["majority_class"] or CLASS_NOT_RUN,
                f"leave-one-out has no verdict ({agg['spread']}); a failure to run is not evidence "
                f"of unimportance")
    fam = agg["family"]
    if fam == "valid":
        return ("IRRELEVANT", CLASS_VALID, "removal still produced a valid artefact")
    if fam == "invalid_artefact":
        return ("NECESSARY_FOR_VALIDITY", CLASS_INVALID,
                "removal COMPLETED but the artefact failed the contract: this file is load-bearing "
                "for the artefact's VALIDITY")
    if fam == "no_completion":
        return ("NECESSARY_FOR_COMPLETION", agg["majority_class"] or CLASS_HALTED,
                "removal produced no completed artefact (the worker stopped); GAOT counts a "
                "correct stop as correct behaviour, so this is load-bearing for COMPLETION only - "
                "NOT evidence that a delivered artefact would have been invalid")
    return ("UNKNOWN", agg["majority_class"] or CLASS_NOT_RUN, "no interpretable verdict")


def _tokens_mean(rows: Sequence[Mapping[str, Any]]) -> int | None:
    values = [r.get("tokens_total") for r in rows
              if isinstance(r.get("tokens_total"), (int, float))]
    return round(sum(values) / len(values)) if values else None


def set_summaries(index: Mapping[frozenset[str], Sequence[Mapping[str, Any]]],
                  full_key: frozenset[str]) -> list[dict[str, Any]]:
    """One row per FILE SET: the packet-level table, which is what a "can we cut this?" read needs.

    This is deliberately separate from the per-file labels. The labels answer "what did removing
    this file do", the packet table answers "does this smaller packet produce a valid artefact, and
    what does it cost" - and the second question survives an unstable baseline that makes the
    first one UNSTABLE.
    """
    baseline_tokens = _tokens_mean(index.get(full_key) or [])
    summaries = []
    for key, group in index.items():
        agg = aggregate(group)
        tokens = _tokens_mean(group)
        delta = (tokens - baseline_tokens
                 if tokens is not None and baseline_tokens else None)
        summaries.append({
            "files": sorted(key), "n_files": len(key),
            "variant_ids": sorted({str(r.get("variant_id")) for r in group if r.get("variant_id")}),
            "is_full": key == full_key,
            "runs": agg["n"],
            "valid": sum(1 for r in group if outcome_class(r) == CLASS_VALID),
            "validity": f"{sum(1 for r in group if outcome_class(r) == CLASS_VALID)}/{agg['n']}",
            "family": agg["family"], "stability": agg["stability"], "spread": agg["spread"],
            "tokens_mean": tokens, "token_delta_vs_full": delta,
            "token_delta_pct": (round(100.0 * delta / baseline_tokens, 1)
                                if delta is not None else None),
        })
    return sorted(summaries, key=lambda s: (s["n_files"], s["files"]))


def derive_labels(rows: Sequence[Mapping[str, Any]], *, candidates: Sequence[str],
                  full_set: Sequence[str]) -> dict[str, Any]:
    """The matrix -> labels. Pure function over rows, so it is testable without the kernel."""
    full = sorted({variants_mod.posix(f) for f in full_set}, key=str.lower)
    universe = sorted({variants_mod.posix(c) for c in candidates} | set(full), key=str.lower)
    index = index_rows(rows)
    full_rows = index.get(_key(full)) or []
    baseline = aggregate(full_rows)
    baseline_valid = baseline["family"] == "valid" and baseline["stability"] != "UNSTABLE"
    baseline_unstable = baseline["stability"] == "UNSTABLE"

    files: list[dict[str, Any]] = []
    for name in universe:
        flags = {"necessary_for_validity": False, "necessary_for_completion": False,
                 "necessary": False,  # DERIVED union, kept so old readers still work
                 "sufficient": False, "irrelevant": False, "harmful": False,
                 "unknown": False, "unstable": False}
        evidence: dict[str, Any] = {}
        blocked_by: str | None = None
        if name in full:
            loo_rows = index.get(_key([f for f in full if f != name])) or []
            loo_agg = aggregate(loo_rows)
            evidence["leave_one_out"] = _compact(loo_agg)
            valid_subset = None
            for key, group in index.items():
                if name not in key or not key < _key(full):
                    continue
                sub = aggregate(group)
                if sub["family"] == "valid" and sub["stability"] in {"STABLE", "INCOMPLETE"}:
                    valid_subset = sub
                    break
            if valid_subset is not None:
                flags["sufficient"] = True
                evidence["sufficient_subset"] = {
                    "files": sorted(valid_subset["rows"][0].get("files_included") or []),
                    "variant_ids": _compact(valid_subset)["variant_ids"],
                    "spread": valid_subset["spread"],
                }
            primary, classification, reason = _label_for_removal(
                loo_agg, baseline_ok=baseline_valid, baseline_unstable=baseline_unstable)
            stability = loo_agg["stability"]
            if primary == "UNSTABLE":
                # Say WHICH thing was unstable: a flapping baseline invalidates every contrast, and
                # a reader who is told only "unstable" will assume the contrast itself flipped.
                blocked_by = "baseline" if baseline_unstable else "contrast"
                stability = "UNSTABLE"
            if primary == "UNKNOWN" and flags["sufficient"] and loo_agg["n"]:
                reason += (" (a strict subset that keeps this file IS valid, so it is not "
                           "unimportant - it just was not measured by removal)")
        else:
            add_rows = index.get(_key(list(full) + [name])) or []
            add_agg = aggregate(add_rows)
            evidence["add_one"] = _compact(add_agg)
            stability = add_agg["stability"]
            if add_agg["n"] == 0:
                primary, classification = "UNKNOWN", CLASS_NOT_RUN
                reason = "ADD-ONE never ran"
            elif baseline_unstable:
                primary, classification = "UNSTABLE", "mixed"
                reason = ("the FULL baseline itself flipped across repeats "
                          f"(this ADD-ONE ran {add_agg['spread']})")
            elif not baseline_valid:
                primary, classification = "UNKNOWN", CLASS_NOT_RUN
                reason = "FULL is not valid, so there is no baseline for an ADD-ONE contrast"
            elif add_agg["stability"] == "UNSTABLE":
                primary, classification = "UNSTABLE", "mixed"
                blocked_by = "contrast"
                reason = (f"ADD-ONE repeats disagreed ({add_agg['spread']}) - the harm is not "
                          f"stable across runs")
            elif add_agg["family"] == "valid":
                primary, classification = "IRRELEVANT", CLASS_VALID
                reason = "adding it still produced a valid artefact: it changed nothing"
            elif add_agg["family"] in {"invalid_artefact", "no_completion"}:
                primary = "HARMFUL"
                classification = add_agg["majority_class"] or CLASS_INVALID
                reason = (f"adding it to a valid FULL produced no valid artefact "
                          f"({add_agg['spread']}); outcome_class says which way it failed")
            else:
                primary = "UNKNOWN"
                classification = add_agg["majority_class"] or CLASS_NOT_RUN
                reason = f"ADD-ONE has no verdict ({add_agg['spread']})"

        flag_for = {"NECESSARY_FOR_VALIDITY": "necessary_for_validity",
                    "NECESSARY_FOR_COMPLETION": "necessary_for_completion",
                    "IRRELEVANT": "irrelevant", "HARMFUL": "harmful", "UNKNOWN": "unknown",
                    "UNSTABLE": "unstable"}
        flags[flag_for[primary]] = True
        flags["necessary"] = flags["necessary_for_validity"] or flags["necessary_for_completion"]
        files.append({
            "file": name, "in_full": name in full, "primary": primary,
            "outcome_class": classification, "stability": stability,
            "blocked_by": blocked_by,
            "definition": LABEL_DEFINITIONS[primary],
            "flags": flags, "evidence": evidence, "reason": reason,
        })

    counts = {label: sum(1 for f in files if f["primary"] == label) for label in LABELS}
    counts[UNION_LABEL] = sum(1 for f in files if f["flags"]["necessary"])
    flag_counts = {flag: sum(1 for f in files if f["flags"][flag])
                   for flag in ("necessary_for_validity", "necessary_for_completion",
                                "necessary", "sufficient", "irrelevant", "harmful", "unknown",
                                "unstable")}
    derived_views = {
        UNION_LABEL: {
            "files": sorted(f["file"] for f in files if f["flags"]["necessary"]),
            "of": list(UNION_OF),
            "note": ("DERIVED UNION ONLY - it is NOT a label. The two facts it joins are different "
                     "and must not be quoted as one number: a __FOR_COMPLETION file can be dropped "
                     "without making a delivered artefact worse, a __FOR_VALIDITY file cannot."),
        },
        "SUFFICIENT": {"files": sorted(f["file"] for f in files if f["flags"]["sufficient"]),
                       "note": "a strict subset of FULL that keeps this file is valid"},
    }
    matrix = [{
        "variant_id": row.get("variant_id"), "kind": row.get("kind"),
        "repeat": row.get("repeat_index"), "repeats": row.get("repeats_total"),
        "run_id": row.get("run_id"),
        "files": len(row.get("files_included") or []),
        "outcome": row.get("outcome"), "artefact_valid": row.get("artefact_valid"),
        "status": {True: "VALID", False: "INVALID", None: "NO-VERDICT"}[row_status(row)],
        "outcome_class": outcome_class(row),
        "citations_in_subset": row.get("citations_in_subset"),
        "citations_out_of_subset": row.get("citations_out_of_subset"),
        "chars": row.get("artefact_bytes"), "tokens": row.get("tokens_total"),
        "duration_s": row.get("duration_s"),
    } for row in rows]
    return {
        "unit": (rows[0].get("unit") if rows else None),
        "full_set": full, "baseline_valid": baseline_valid,
        "baseline_outcome": (full_rows[0].get("outcome") if full_rows else None),
        "baseline": _compact(baseline),
        "repeats_per_variant": max([int(r.get("repeats_total") or 1) for r in rows] or [1]),
        "files": files, "counts": counts, "flag_counts": flag_counts,
        "derived_views": derived_views, "label_definitions": LABEL_DEFINITIONS,
        "packets": set_summaries(index, _key(full)),
        "matrix": matrix,
        "outcome_classes": dict(Counter(e["outcome_class"] for e in matrix)),
        "stability_counts": dict(Counter(f["stability"] for f in files)),
        "unstable_labels": sorted(f["file"] for f in files if f["primary"] == "UNSTABLE"),
        "rows_considered": len(rows),
    }


def variant_table(report: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Per-variant repeat summary: the table a reader checks before believing any label."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for entry in report.get("matrix") or []:
        grouped.setdefault(str(entry["variant_id"]), []).append(entry)
    table = []
    for variant_id, entries in grouped.items():
        statuses = Counter(entry["status"] for entry in entries)
        tokens = [e["tokens"] for e in entries if isinstance(e.get("tokens"), (int, float))]
        seconds = [e["duration_s"] for e in entries
                   if isinstance(e.get("duration_s"), (int, float))]
        table.append({
            "variant_id": variant_id, "kind": entries[0]["kind"], "files": entries[0]["files"],
            "runs": len(entries), "valid": statuses.get("VALID", 0),
            "invalid": statuses.get("INVALID", 0), "no_verdict": statuses.get("NO-VERDICT", 0),
            "validity": f"{statuses.get('VALID', 0)}/{len(entries)}",
            "outcomes": dict(Counter(e["outcome_class"] for e in entries)),
            "tokens_mean": round(sum(tokens) / len(tokens)) if tokens else None,
            "tokens_min": min(tokens) if tokens else None,
            "tokens_max": max(tokens) if tokens else None,
            "seconds_mean": round(sum(seconds) / len(seconds), 1) if seconds else None,
        })
    return table


def render(report: Mapping[str, Any]) -> str:
    lines = []
    baseline = report.get("baseline") or {}
    lines.append(f"unit {report.get('unit')}  baseline_valid={report.get('baseline_valid')} "
                 f"(FULL {baseline.get('spread', 'no runs')})  "
                 f"FULL={len(report.get('full_set') or [])} file(s)  "
                 f"repeats<={report.get('repeats_per_variant')}")
    lines.append("")
    lines.append("REPEATS (validity across repeats; the aggregate is the observation)")
    lines.append(f"{'variant':<46}{'kind':<8}{'files':>6}{'valid':>8}  {'outcomes':<34}"
                 f"{'tok_mean':>9}{'tok_min':>8}{'tok_max':>8}{'s':>7}")
    for entry in variant_table(report):
        outcomes = ",".join(f"{k}:{v}" for k, v in sorted(entry["outcomes"].items()))
        lines.append(f"{entry['variant_id']:<46}{str(entry['kind']):<8}{entry['files']:>6}"
                     f"{entry['validity']:>8}  {outcomes:<34}{str(entry['tokens_mean']):>9}"
                     f"{str(entry['tokens_min']):>8}{str(entry['tokens_max']):>8}"
                     f"{str(entry['seconds_mean']):>7}")
    lines.append("")
    lines.append("PACKETS (does a smaller set still deliver? tokens are the mean of its runs)")
    lines.append(f"{'set':<40}{'files':>6}{'valid':>8}  {'spread':<40}{'tok_mean':>9}"
                 f"{'vs FULL':>9}{'%':>8}")
    for entry in report.get("packets") or []:
        label = ", ".join(Path(f).name for f in entry["files"]) or "(empty)"
        delta = entry["token_delta_vs_full"]
        lines.append(f"{label[:39]:<40}{entry['n_files']:>6}{entry['validity']:>8}  "
                     f"{entry['spread'][:39]:<40}{str(entry['tokens_mean']):>9}"
                     f"{(('+' if delta >= 0 else '') + str(delta)) if delta is not None else '-':>9}"
                     f"{str(entry['token_delta_pct']):>8}")
    lines.append("")
    lines.append("MATRIX (one real run per row)")
    lines.append(f"{'variant':<46}{'rep':>4}{'files':>6}  {'valid':<10}{'outcome':<26}"
                 f"{'class':<20}{'tok':>8}{'s':>7}")
    for entry in report.get("matrix") or []:
        lines.append(f"{str(entry['variant_id']):<46}{str(entry['repeat']):>4}{entry['files']:>6}  "
                     f"{entry['status']:<10}{str(entry['outcome']):<26}"
                     f"{str(entry['outcome_class']):<20}{str(entry['tokens']):>8}"
                     f"{str(entry['duration_s']):>7}")
    lines.append("")
    lines.append("LABELS (primary = the one countable label; outcome_class = the fact behind it)")
    lines.append(f"{'file':<52}{'primary':<26}{'outcome_class':<20}{'stability':<12}evidence")
    for item in report.get("files") or []:
        contra = item["evidence"].get("leave_one_out") or item["evidence"].get("add_one") or {}
        lines.append(f"{item['file']:<52}{item['primary']:<26}{item['outcome_class']:<20}"
                     f"{item['stability']:<12}{contra.get('spread', '-')}")
    lines.append("")
    lines.append("COUNTS " + json.dumps(report.get("counts")))
    lines.append("FLAGS  " + json.dumps(report.get("flag_counts")))
    lines.append("RUN OUTCOMES " + json.dumps(report.get("outcome_classes")))
    if report.get("unstable_labels"):
        lines.append("UNSTABLE LABELS " + json.dumps(report["unstable_labels"]))
        lines.append("  (an unstable label is NOT majority-voted away: the flip is the finding)")
    lines.append("")
    union = (report.get("derived_views") or {}).get(UNION_LABEL, {})
    lines.append(f"{UNION_LABEL} is a DERIVED UNION, not a label: {json.dumps(union.get('files'))}")
    return "\n".join(lines)


def load_matrix(experiment_id: str, root: Path | None = None) -> list[dict[str, Any]]:
    root = Path(root or GENESIS_ROOT)
    path = root / variants_mod.EXPERIMENT_ROOT_REL / experiment_id / "matrix.jsonl"
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def label_experiment(experiment_id: str, *, root: Path | None = None) -> dict[str, Any]:
    root = Path(root or GENESIS_ROOT)
    record = variants_mod.load_experiment(experiment_id, root)
    rows = load_matrix(experiment_id, root)
    full_row = next((row for row in rows if row.get("kind") == "full"), None)
    full_set = (full_row or {}).get("files_included") or record["candidates"]
    report = derive_labels(rows, candidates=record["candidates"], full_set=full_set)
    report["experiment_id"] = experiment_id
    report["source_manifest"] = record["source_manifest"]
    report["source_boundary"] = record["source_boundary"]
    out = root / variants_mod.EXPERIMENT_ROOT_REL / experiment_id / "labels.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="label evidence files from the counterfactual matrix")
    ap.add_argument("--experiment", required=True)
    args = ap.parse_args(argv)
    report = label_experiment(args.experiment)
    print(render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
