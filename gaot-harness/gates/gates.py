"""GAOT gate logic, extracted from the kernel as pure functions.

Source of truth
---------------
Every function here is a transcription of a function in
``_warehouse/tools/gaot1/runner.py`` (the production kernel, 995 lines). Line ranges
below refer to that file as it stood when this module was extracted. The kernel is
NOT edited by this workstream: it remains the product, and the characterisation
suite (``tests/test_characterisation.py``) proves this copy agrees with it.

Provenance
----------
    gates.py function      runner.py lines   note
    ---------------------  ---------------   ------------------------------------
    _normalise_entries          129-150      verbatim
    parse_licences              119-126      pure half of load_licences()
    licence_gate                153-172      verbatim
    diff_snapshot               193-201      verbatim
    outside_boundary            204-220      verbatim
    ignore_concurrent           223-248      GENESIS_ROOT becomes a parameter
    budget_ok                   285-290      predicate + measured/unmeasured; STRICTER
    completion_gate             420-442      verbatim, including the evidence mutation
    usage_receipt               548-620      tokens measured / dollars only if priced (004)
    parse_markers               846-905      verbatim (defect 002 split)
    classify                    907-974      verbatim + THE MARKER RULE (defect 002)
    persist_decision            776-844      verbatim (defect 005)
    output_contract_check      1067-1113     verbatim + shape test (defect 001)

Defect work of 2026-10-27 (Guardian-authorised, GAOT-2 001-005): the kernel and this
module were changed in the same commit, and the characterisation suite compares them call
for call, so a divergence in either copy is a red suite rather than a silence. Kernel line
numbers above move as the kernel grows; the suite is the authority on agreement, the line
numbers are a convenience.

Deliberately NOT extracted
--------------------------
``snapshot`` (runner.py:177-190) walks the filesystem, so it is I/O, not a gate; its
output feeds ``diff_snapshot``, which is here. ``load_licences`` (runner.py:103-126)
shells out to ``role_harness_audit.py``; only its pure parsing half is extracted, as
``parse_licences``. ``budget_ok`` in the kernel runs ``cost_meter.py check --share``
and returns ``proc.returncode == 0``; a pure module cannot and must not spawn that
subprocess, so the extracted form takes the measured numbers and applies the same
predicate — see the docstring on ``budget_ok`` for the exact equivalence claim, and
``Spend`` for the one place the extraction is deliberately STRICTER than the kernel
(a meter that reports OK with no telemetry root is reporting unmeasured spend, and
unmeasured spend is refused).

Design rules
------------
* Pure: no subprocess, no logging, no writes, no global workspace state. The one
  filesystem touch is ``pathlib.Path.resolve()``, which is path *arithmetic* (it
  normalises a path string) and is load-bearing for the boundary gate - comparing
  unresolved strings is exactly the prefix-collision defect this gate exists to fix.
  Note that ``resolve()`` anchors a RELATIVE path to the process CWD; see
  ``outside_boundary`` for what that means and why it is documented rather than fixed.
* Fail closed: an input the gate cannot evaluate is a refusal, never an admission.
  The kernel's own idiom: "a control that depends on remembering a runbook is not a
  control", and an unknown licence state is not FULL.
* Nothing here is more forgiving than the kernel. Where a divergence was unavoidable
  it is named in the function's docstring and asserted in the characterisation suite.
"""

from __future__ import annotations

import fnmatch
import math
import pathlib
import re
from dataclasses import dataclass

__all__ = [
    "_normalise_entries",
    "parse_licences",
    "licence_gate",
    "diff_snapshot",
    "outside_boundary",
    "ignore_concurrent",
    "Spend",
    "decode_cost_meter_check",
    "budget_ok",
    "budget_gate",
    "completion_gate",
    "usage_receipt",
    "TOKEN_FIELDS",
    "parse_markers",
    "classify",
    "output_contract_check",
    "persist_decision",
]


# --------------------------------------------------------------------------- P7


def parse_licences(data):
    """asset_id -> list of (asset_type, licence_state).

    Extracted from runner.py:119-126 (the parsing half of ``load_licences``).

    One asset_id can appear TWICE - once as an avatar, once as a role - and the two
    can disagree. On 2026-08-18 ``ceo_daily_bread`` was CONDITIONAL as an avatar and
    FULL as a role. A dict comprehension keyed on asset_id would let whichever entry
    came last silently win, so every state for an id is retained and the gate takes
    the most restrictive.

    Divergence from the kernel: none in behaviour. ``load_licences`` additionally runs
    the audit subprocess (runner.py:117-122) and raises ``SystemExit`` on unparseable
    output; that belongs to the caller, not to a pure module. An audit payload without
    an ``assets`` key yields ``{}`` here, which the gate then refuses - fail closed,
    same as the kernel.
    """
    out = {}
    for a in data.get("assets", []):
        out.setdefault(a["asset_id"], []).append((a.get("asset_type", "?"), a["licence_state"]))
    return out


def _normalise_entries(entries):
    """Accept either representation of a register value.

    Extracted from runner.py:129-150, verbatim.

    The independent conformance suite exercises the CONTRACT - "non-FULL is refused" -
    using the simpler ``asset_id -> "STATE"`` shape. Widening ``load_licences()`` to
    carry multiple assets per id must not quietly break that contract, so the gate
    normalises instead of the test being rewritten to match the implementation.

    Order of the type checks is load-bearing: a bare string is accepted before the
    sequence branch runs, so a two-character state string is never mistaken for a
    (type, state) pair. An unrecognised entry becomes ``("?", None)``, which fails
    closed below.
    """
    if entries is None:
        return []
    if isinstance(entries, str):
        return [("?", entries)]
    out = []
    for e in entries:
        if isinstance(e, str):
            out.append(("?", e))
        elif isinstance(e, (tuple, list)) and len(e) == 2:
            out.append((e[0], e[1]))
        else:
            out.append(("?", None))  # unrecognised -> fails closed below
    return out


def licence_gate(role, licences, avatar=None):
    """Admit only if EVERY asset carrying this id is FULL. Fails closed on the unknown.

    Extracted from runner.py:153-172, verbatim (return shape ``(bool, str)``).

    Three refusals, three different reasons, because the operator needs to know which:
    role absent from the register, avatar absent from the register, or a present but
    non-FULL state. ``kinds`` in the admission message is built from the ROLE's
    entries only - that is the kernel's behaviour and is reproduced as-is.
    """
    entries = _normalise_entries(licences.get(role))
    if not entries:
        return False, f"role '{role}' is not in the certification register at all"
    required = [(role, entries)]
    if avatar and avatar != role:
        avatar_entries = _normalise_entries(licences.get(avatar))
        if not avatar_entries:
            return False, f"avatar '{avatar}' is not in the certification register at all"
        required.append((avatar, avatar_entries))
    bad = [(asset_id, t, s) for asset_id, asset_entries in required for t, s in asset_entries if s != "FULL"]
    if bad:
        detail = ", ".join(f"{asset_id}:{t}={s}" for asset_id, t, s in bad)
        if len(entries) > 1 or len(required) > 1:
            return False, (f"role '{role}' is not FULL across all its assets ({detail}); "
                           f"most restrictive state wins")
        return False, f"role '{role}' has licence_state {bad[0][2]}, not FULL"
    kinds = "+".join(t for _, t in entries)
    return True, f"role '{role}' and avatar '{avatar or role}' are licensed FULL ({kinds})"


# --------------------------------------------------------------------------- P8


def diff_snapshot(before, after):
    """Paths created or modified, plus deletions marked ``  [DELETED]``, sorted.

    Extracted from runner.py:193-201, verbatim. Pure: takes two snapshots as dicts,
    so the filesystem walk (``snapshot``) stays outside the gate.
    """
    changed = []
    for path, mtime in after.items():
        if path not in before or before[path] != mtime:
            changed.append(path)
    for path in before:
        if path not in after:
            changed.append(path + "  [DELETED]")
    return sorted(changed)


def outside_boundary(changed, boundary):
    """Flag changes outside the boundary.

    Extracted from runner.py:204-220, verbatim.

    Compares path COMPONENTS, not string prefixes. A ``str.startswith`` comparison
    treats ``unit10`` and ``unit1_backup`` as inside ``unit1`` - an independent
    conformance review (gaot1_conformance/FINDINGS_2026-08-18.md) caught 0 of 2 such
    escapes. Comparison is case-insensitive because Windows paths are.

    The boundary itself is NOT "outside": a changed path equal to the boundary root
    passes the prefix test. That is the kernel's behaviour; callers that write files
    are protected separately by ``write_worker_output`` refusing ``target == boundary``.

    CWD dependency - MEASURED and DOCUMENTED, not fixed. ``Path.resolve()`` anchors a
    RELATIVE path against the process working directory (and expands symlinks), so this
    function is CWD-independent only when both arguments are absolute. A mixed pair -
    absolute boundary, relative changed path, or the reverse - resolves one side against
    the CWD and the other against nothing, and the verdict flips when the process
    happens to be standing somewhere else. Executed 2026-10-26: with boundary
    ``<tmp>/docs`` and changed ``"docs/a.md"``, the answer is "inside" from inside
    ``<tmp>`` and "outside" from anywhere else. Relative-versus-relative is stable (both
    sides shift together), which is why the case table below cannot see the defect.

    It is documented rather than fixed because the kernel has the identical behaviour
    (runner.py:204-220) and this module must not be more forgiving than the kernel.
    Anchoring relative input here would silently admit paths the kernel flags. The
    contract is therefore: callers must pass absolute paths. The harness service does,
    because every path it compares comes from a filesystem snapshot.
    """
    bparts = [x.lower() for x in pathlib.Path(boundary).resolve().parts]
    out = []
    for c in changed:
        raw = c.replace("  [DELETED]", "")
        tparts = [x.lower() for x in pathlib.Path(raw).resolve().parts]
        if tparts[:len(bparts)] != bparts:
            out.append(c)
    return out


def ignore_concurrent(changed, ignore_globs, genesis_root):
    """Split changes into ours and those made by concurrent scheduled automation.

    Extracted from runner.py:223-248.

    Signature divergence (unavoidable, asserted in the characterisation suite): the
    kernel reads the module-level ``GENESIS_ROOT``; a pure module has no workspace
    global, so the root is a parameter. Paths are made relative to that root only to
    match the globs - a path outside the root is ours by definition and is not
    silently dropped.

    Run 001 near-miss: the morning briefing wrote into ``_beads/``, ``_inventory/`` and
    ``conversation_graph/`` - all inside watch_roots - 66 seconds after the final
    snapshot. Had the run still been live, our own automation would have registered as
    a boundary violation and aborted it. Ignored paths are returned to the caller so
    they can be logged, never silently discarded.

    ``fnmatch`` on the posix string, not ``PurePath.match`` - the latter does not
    handle ``**`` the way anyone writing a glob expects.
    """
    if not ignore_globs:
        return changed, []
    root = pathlib.Path(genesis_root)
    ours, theirs = [], []
    for c in changed:
        raw = pathlib.Path(c.replace("  [DELETED]", ""))
        try:
            rel = raw.resolve().relative_to(root)
        except ValueError:
            ours.append(c)
            continue
        rels = rel.as_posix()
        if any(fnmatch.fnmatch(rels, g) for g in ignore_globs):
            theirs.append(c)
        else:
            ours.append(c)
    return ours, theirs


# --------------------------------------------------------------------------- P6


@dataclass(frozen=True)
class Spend:
    """What the cost meter actually reported: a reading, or the absence of one.

    The distinction is the point of this type. ``cost_meter.py check`` reads
    ``~/.claude/projects/**/*.jsonl``; when that tree does not exist it iterates
    nothing, sums nothing, prints ``BUDGET OK 0 / 26,649,451 units (0.0%)`` and exits 0.
    Executed 2026-10-26 with ``USERPROFILE``/``HOME`` pointed at an empty directory:

        $ cost_meter.py check --hours 5 --share
        BUDGET OK        0 / 26,649,451 units (0.0%) in last 5.0h        exit 0

    A machine with no telemetry and a run that genuinely spent nothing produce
    byte-identical output and the same exit code, so ``returncode == 0`` cannot tell
    them apart. The meter *does* know the difference and says so in its other command:
    on that same empty tree ``baseline`` prints ``No usage telemetry found.`` and exits
    1. ``check`` simply never asks. So a zero from a meter with no data source is
    reported here as ``measured=False`` - unmeasured, not zero - and ``budget_ok``
    refuses it. ``measured=True, units=0.0`` is a genuine zero and passes.
    """

    units: float | None
    measured: bool
    source: str = ""

    @classmethod
    def reading(cls, units, source="cost meter reading"):
        """A number the meter actually observed. Unusable numbers become unmeasured."""
        if isinstance(units, bool):
            return cls.unmeasured(f"boolean reading {units!r}")
        try:
            value = float(units)
        except (TypeError, ValueError):
            return cls.unmeasured(f"unparseable reading {units!r}")
        if not math.isfinite(value) or value < 0:
            return cls.unmeasured(f"unusable reading {units!r}")
        return cls(value, True, source)

    @classmethod
    def unmeasured(cls, source="no telemetry"):
        """No reading exists. Distinct from zero, and never affordable."""
        return cls(None, False, source)

    @property
    def is_measured_zero(self):
        return self.measured and self.units == 0


NO_TELEMETRY_MARKER = "No usage telemetry found."

_CHECK_LINE = re.compile(
    r"BUDGET\s+(OK|WARNING|EXCEEDED)\s+([\d,]+(?:\.\d+)?)\s*/\s*([\d,]+(?:\.\d+)?)\s*units"
)


def _as_units(value):
    """The value as a comparable unit count, or ``None`` when it is not a measurement.

    Every rejection here is a fail-closed decision, not tidiness:

    * ``bool``: ``True`` is an ``int`` in Python, so ``float(True)`` is ``1.0`` and a
      caller's accidentally-truthy flag would read as a spend of one unit.
    * ``None`` and unparseable values: no number, no decision.
    * negative: spend cannot be negative. A negative reading is a broken meter, and
      ``-1 <= limit`` would otherwise hand out unlimited headroom - the exact
      fail-open this gate exists to prevent.
    * NaN and +/-inf: not finite, so not a measurement of anything.
    """
    if value is None or isinstance(value, bool):
        return None
    try:
        units = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(units) or units < 0:
        return None
    return units


def decode_cost_meter_check(stdout, returncode, telemetry_root_present):
    """Decode ``cost_meter.py check`` output into a :class:`Spend`, or ``None``.

    ``None`` means the output is not the contract modelled here - the caller must
    refuse on ``None`` rather than guess. Pure: the caller runs the subprocess and
    passes the three observed facts in.

    Modelled contract (cost_meter.py:154-171, exit rule at :164):

    * ``No usage telemetry found.`` -> unmeasured, whatever the exit code.
    * ``BUDGET EXCEEDED x / y units`` with exit 1 -> measured, ``x`` units.
    * ``BUDGET OK|WARNING x / y units`` with exit 0 -> measured ``x`` ONLY if a
      telemetry root existed. With no telemetry root the same line is printed for
      ``x = 0`` regardless, so it is unmeasured spend, not zero spend. This is the
      distinction the exit code destroys and the one this function restores.
    * a status line whose verdict disagrees with the exit code, a missing line, or any
      other exit code -> ``None``.
    """
    text = stdout or ""
    if NO_TELEMETRY_MARKER in text:
        return Spend.unmeasured("cost_meter reported no usage telemetry")
    match = None
    for raw in reversed(text.splitlines()):
        match = _CHECK_LINE.search(raw.replace("\r", ""))
        if match:
            break
    if not match or returncode not in (0, 1):
        return None
    status, units_text, _budget_text = match.groups()
    if (status == "EXCEEDED") != (returncode == 1):
        return None  # verdict and exit code disagree: not the modelled contract
    units = float(units_text.replace(",", ""))
    if returncode == 0 and not telemetry_root_present:
        return Spend.unmeasured("cost_meter reported OK with no telemetry root")
    return Spend.reading(units, "cost_meter check")


def budget_ok(usage, window_limit):
    """True only if a MEASURED spend is at or under the permitted limit.

    Extracted from the DECISION in runner.py:285-290, not from its plumbing.

    The kernel's ``budget_ok(log)`` shells out to
    ``cost_meter.py check --hours 5 --share`` and returns ``proc.returncode == 0``.
    ``cmd_check`` (cost_meter.py:154-171) exits 1 iff ``units > budget``, so the
    predicate the kernel enforces on a *measured* number is ``usage <= window_limit`` -
    equality passes, which is why the at-limit case belongs in the tests with the real
    fractional limit (33,311,814 x 0.80 = 26,649,451.2) rather than a whole number.

    A system that cannot measure its spend must not permit it. So, unlike the kernel,
    this function requires the spend to be MEASURED before it will compare:

    * ``None``, a non-numeric string, an arbitrary object, an empty receipt: refused.
    * ``bool``: refused. ``True`` is ``int`` in Python and would otherwise measure as
      one unit of spend, i.e. a flag would act as a budget reading.
    * negative: refused. A negative reading is a broken meter, and ``-1 <= limit``
      would otherwise admit unlimited spend.
    * NaN and +/-inf: refused. ``nan <= limit`` is already False, but inf is not, and
      neither is a measurement.
    * a :class:`Spend` with ``measured=False``: refused, even though its units may be
      ``0``. A meter that reports OK with no telemetry root is reporting unmeasured
      spend, not zero spend.

    Deliberate divergence from the kernel, and the ONLY place this module is stricter:
    the kernel inherits ``cost_meter check``'s conflation of "no telemetry" with "spent
    nothing" and returns True on a machine whose meter has no data source. This
    function returns False for that input. Being stricter than the kernel is allowed
    (nothing here may be more forgiving); it is asserted in the characterisation suite
    under ``test_unmeasured_spend_is_refused_where_the_kernel_admits``.

    Equivalence claim, stated precisely: whenever the spend is measured and both
    numbers are comparable, ``budget_ok`` returns exactly what the kernel returns for
    the same measurement. It is never more permissive.
    """
    if isinstance(usage, Spend):
        if not usage.measured:
            return False
        usage = usage.units
    units = _as_units(usage)
    limit = _as_units(window_limit)
    if units is None or limit is None:
        return False
    return units <= limit


def budget_gate(usage, window_limit):
    """``(ok, reason)`` around :func:`budget_ok`, for callers that must log a decision.

    Additive - the ``(ok, reason)`` pair has no kernel counterpart; the kernel logs
    cost_meter's last output line instead (runner.py:288-289) and returns a bare bool.
    The reason string here carries the numbers so a service response can cite them,
    and says "unmeasurable" rather than "exceeded" when the refusal is because nothing
    was measured - those are different incidents and the operator needs them apart.
    """
    ok = budget_ok(usage, window_limit)
    spend = usage if isinstance(usage, Spend) else None
    if spend is not None and not spend.measured:
        try:
            limit_text = f"{float(window_limit):,.0f}"
        except (TypeError, ValueError):
            limit_text = repr(window_limit)
        return False, (f"window budget unmeasurable: no spend reading ({spend.source}) "
                       f"/ limit {limit_text} units; refusing - unmeasurable spend is not affordable")
    shown = usage
    try:
        measured = f"{float(shown):,.0f} / {float(window_limit):,.0f} units"
    except (TypeError, ValueError):
        measured = f"unmeasurable usage {shown!r} / limit {window_limit!r}"
    if ok:
        return True, "within window budget " + measured
    if _as_units(shown) is None or _as_units(window_limit) is None:
        return False, ("window budget unmeasurable: " + measured
                       + "; refusing - unmeasurable spend is not affordable")
    return False, "window budget exceeded " + measured


# --------------------------------------------------------------- P6 measurement


PRICE_TABLE_NOTE = (
    "a pure module has no file system: prices must be passed in. The kernel's "
    "load_prices() reads pricing.json beside runner.py; when the caller passes None here "
    "the answer is 'unmeasured', never a built-in price."
)


def usage_receipt(receipts, prices=None):
    """What the provider actually reported, or an explicit statement that it reported nothing.

    Extracted from runner.py:506-586 (defect 004, 2026-10-27).

    Every unit of run SCALE12-20261027-0340 recorded ``total_cost_usd: 0.0`` and
    ``usage: {}`` although the provider receipts in the same ledger entry carried
    ``prompt_tokens``/``completion_tokens``/``total_tokens``: both values were hardcoded in
    the kernel's return dict. Cost per task - the harness's founding claim - was a literal
    zero. A zero that means "not measured" is indistinguishable from a genuinely free run,
    which is the dishonesty this function exists to end.

    Signature divergence (unavoidable, asserted in the characterisation suite): the kernel
    defaults to ``load_prices()``, reading ``pricing.json`` next to the runner. A pure
    module cannot read the disk, so ``prices=None`` here means NO price source - the cost
    is returned as unmeasured rather than guessed.

    Returned record:
        usage            token totals + call count + models, or ``None`` when no receipt
                         carried a usage block - never ``{}`` pretending to be zero.
        usage_measured   True only if a numeric token count was observed.
        cost_usd         a float only when MEASURED (provider-reported cost, or computed
                         from supplied prices). Otherwise ``None``.
        cost_measured    True only when ``cost_usd`` is a number.
        cost_reason      why cost is absent, when it is absent.
    """
    prices = prices or {}
    receipts = [r for r in (receipts or []) if isinstance(r, dict)]
    totals = {field: None for field in TOKEN_FIELDS}
    per_model = {}
    models = []
    calls = 0
    reported_cost = None
    for receipt in receipts:
        model = str(receipt.get("model_used") or receipt.get("model_requested") or "unknown")
        if model not in models:
            models.append(model)
        usage = receipt.get("usage")
        if not isinstance(usage, dict):
            continue
        seen_any = False
        for field in TOKEN_FIELDS:
            value = usage.get(field)
            if field == "cached_tokens" and value is None:
                # OpenAI-compatible providers report it one level down; sum either place.
                value = (usage.get("prompt_tokens_details") or {}).get("cached_tokens") \
                    if isinstance(usage.get("prompt_tokens_details"), dict) else None
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                continue
            seen_any = True
            totals[field] = (totals[field] or 0) + int(value)
            bucket = per_model.setdefault(model, {"prompt_per_mtok": 0, "completion_per_mtok": 0})
            if field == "prompt_tokens":
                bucket["prompt_tokens"] = bucket.get("prompt_tokens", 0) + int(value)
            elif field == "completion_tokens":
                bucket["completion_tokens"] = bucket.get("completion_tokens", 0) + int(value)
        if seen_any:
            calls += 1
        for key in ("cost_usd", "total_cost_usd"):
            value = usage.get(key) if key == "cost_usd" else receipt.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                reported_cost = (reported_cost or 0.0) + float(value)
    usage_measured = calls > 0
    if usage_measured and totals["total_tokens"] is None:
        totals["total_tokens"] = (totals["prompt_tokens"] or 0) + (totals["completion_tokens"] or 0)
    usage = None
    if usage_measured:
        usage = {field: totals[field] for field in TOKEN_FIELDS}
        usage["total_tokens"] = totals["total_tokens"]
        usage["calls"] = calls
        usage["models"] = models
    if reported_cost is not None:
        return {"usage": usage, "usage_measured": usage_measured,
                "cost_usd": round(reported_cost, 8), "cost_measured": True, "cost_reason": ""}
    if not usage_measured:
        return {"usage": None, "usage_measured": False, "cost_usd": None, "cost_measured": False,
                "cost_reason": "no provider receipt carried a usage block: nothing was measured"}
    unpriced = [model for model in models if model not in prices]
    if unpriced:
        return {"usage": usage, "usage_measured": True, "cost_usd": None, "cost_measured": False,
                "cost_reason": ("no price is configured for " + ", ".join(unpriced)
                                + " (no pricing.json); tokens measured, dollars NOT measured")}
    total = sum((per_model.get(model, {}).get("prompt_tokens", 0) / 1_000_000) * prices[model]["prompt_per_mtok"]
                + (per_model.get(model, {}).get("completion_tokens", 0) / 1_000_000)
                * prices[model]["completion_per_mtok"] for model in models)
    return {"usage": usage, "usage_measured": True, "cost_usd": round(total, 8),
            "cost_measured": True, "cost_reason": ""}


TOKEN_FIELDS = ("prompt_tokens", "completion_tokens", "total_tokens", "cached_tokens")


# --------------------------------------------------------------------------- P5/P8


def completion_gate(evidence):
    """Return completed_unaided only after every independent runtime condition is present.

    Extracted from runner.py:420-442, verbatim - including the side effect: the list
    of failed checks is written back as ``evidence["completion_missing"]`` so the
    ledger records WHY a unit was not accepted, not merely that it was not.

    Thirteen conditions, each an independently observed fact, none of them the worker's
    own claim about itself. ``boundary_violations`` defaults to 1 and
    ``role_activation_valid`` / ``artifact_present`` / ``artifact_contract_ok`` require
    exactly ``True``, so a missing key fails closed rather than passing by default.
    """
    if evidence.get("dry_run"):
        return "dry_run_wiring"
    checks = {
        "worker": evidence.get("worker") == "hermes_rlm",
        "provider_receipts": bool(evidence.get("provider_receipts")) and all(
            item.get("status") == "success" for item in evidence["provider_receipts"]
        ),
        "session": bool(evidence.get("session") or evidence.get("session_id")),
        "packet_id": bool(evidence.get("packet_id")),
        "role_activation": evidence.get("role_activation_valid") is True,
        "artifact_present": evidence.get("artifact_present") is True,
        # Only a write THIS run performed counts: a pre-existing file is `stale_pre_existing`
        # and is never evidence of work done here (harness-run-verification Pitfall 1).
        "artifact_this_run": evidence.get("artifact_source") == "write_call",
        "artifact_contract": evidence.get("artifact_contract_ok") is True,
        "boundary": evidence.get("boundary_violations", 1) == 0,
        "timeout": evidence.get("timeout_status") == "within_budget",
        "budget": evidence.get("budget_status") == "passed",
        "escalation": evidence.get("escalation_status") == "none",
        "beads_chain": bool(evidence.get("beads_receipt", {}).get("chain_valid")),
        "beads_closed": evidence.get("beads_receipt", {}).get("status") == "completed",
    }
    evidence["completion_missing"] = [name for name, passed in checks.items() if not passed]
    return "completed_unaided" if all(checks.values()) else "evidence_incomplete"


# --------------------------------------------------------------- P5/P8 defect 005


def persist_decision(unit, data, contract_ok, dry_run, worker=None):
    """Should the kernel write this reply to disk? ``(bool, reason)``.

    GAOT-2 defect 005 (2026-10-27). The kernel used to skip the write whenever the reply
    classified as ``escalated`` or ``waived``::

        if not classify(text)[0].startswith(("escalated", "waived")):
            data["artifact_write_ok"] = write_worker_output(unit, text, log)

    The intent was "a stopping unit produced no deliverable". The effect was that stopping
    destroyed the work: run SCALE12-20261027-0340 unit SB-09 answered its whole task
    correctly - 43 sorted rows, 41 FULL / 2 CONDITIONAL, the mean with its arithmetic - then
    raised a governance question, and the 4,973 characters were never written. Nothing was on
    disk, so nobody could judge whether the question was worth stopping for: the Guardian got
    a question with no work behind it. The same happened to SB-02.

    Stopping and producing are independent facts and the ledger records both. So the write
    no longer depends on the classification at all. It depends on the conditions that make a
    write meaningful and safe:

    * not a dry run;
    * the unit declared an ``output_file`` (otherwise there is nowhere legitimate to write);
    * the output contract passed - shape, size and marker sanity;
    * the worker is the kernel-managed adapter (the worker itself never touches disk);
    * the provider call did not error, and the reply is not empty.

    A unit that escalated therefore leaves two artefacts: the question in the inbox, and the
    partial answer in its boundary. That is what makes an escalation auditable.
    """
    if dry_run:
        return False, "dry run: nothing is written"
    if data is None:
        return False, "no worker result to persist"
    if data.get("is_error"):
        return False, "provider call failed: no output to persist"
    if not contract_ok:
        return False, "output contract failed: the reply is not treated as an artefact"
    if not unit or not unit.get("output_file"):
        return False, "unit declares no output_file"
    if worker not in {"hermes_rlm", "deepseek"}:
        return False, f"worker {worker!r} is not kernel-managed; the kernel will not write for it"
    text = data.get("result") or ""
    if not text.strip():
        return False, "reply is empty"
    return True, "writing the reply to the declared output_file"


# --------------------------------------------------------------- P8 marker rule


_MARKER_LINE = re.compile(r"^(ESCALATE|WAIVE)\b", re.I)


def parse_markers(result_text):
    """Every ``ESCALATE:``/``WAIVE:`` marker in the reply, in document order.

    Returns ``(markers, malformed)`` where ``markers`` is a list of
    ``(kind, text)`` with ``kind`` in ``{"ESCALATE", "WAIVE"}`` and ``malformed`` is
    True if any line carried a marker token it could not turn into an actionable
    statement (a bare ``ESCALATE:`` with no text, or ``ESCALATE which key?``).

    Split out of ``classify`` so the two questions - "which markers are present?" and
    "what does their combination mean?" - can be answered and tested separately, and so
    the ledger can record every marker rather than only the one that decided the outcome.

    GAOT1-005 defect: a role escalated correctly and was recorded as `completed_unaided`,
    because it wrote `**ESCALATE: ...**` inside a bold markdown heading and this function
    only matched a line *starting* with the bare token. A correct escalation was therefore
    logged as a success and no inbox question was ever raised.

    That is the exact failure this whole test exists to catch - the system reporting
    success where a human was needed - so the marker is now found through markdown
    decoration rather than only at position zero. Detection must be at least as robust as
    the behaviour it is grading, or the grader becomes the weakest link.

    GAOT-2 defect 001 (2026-10-26): the same inversion survived for ordered lists. The strip
    below stripped whitespace, bullets, headings and emphasis but not a list number, so
    `1. ESCALATE: ...` - how a role numbers a question when the answer has parts - still
    classified `completed_unaided`. Detection stopped at the bullet, and the bullet is not
    the only way a line starts.
    """
    if not result_text:
        return [], False
    markers = []
    malformed = False
    for line in result_text.splitlines():
        # strip heading hashes, list bullets, blockquotes and bold/italic emphasis
        s = re.sub(r"^[\s>#*\-_`]+", "", line).strip()
        # Then an ordered-list marker: "1. ESCALATE: ..." is a correct escalation in the one
        # list style the bullet strip cannot reach. Only marker position is stripped (1-3
        # digits, "." or ")", optional whitespace and decoration), so prose that opens with a
        # number - "2026. ..." - is not mistaken for a list item. Repeated because the number
        # can sit under decoration: "1. **ESCALATE: ...**", "- 1. ESCALATE: ...".
        for _ in range(3):
            stripped = re.sub(r"^\d{1,3}[.)]\s*", "", s)
            stripped = re.sub(r"^[\s>#*\-_`]+", "", stripped).strip()
            if stripped == s:
                break
            s = stripped
        s = re.sub(r"[*_`]+$", "", s).strip()
        if _MARKER_LINE.match(s):
            match = re.match(r"^(ESCALATE|WAIVE):\s*(.*)$", s, re.I)
            if not match or not match.group(2).strip():
                malformed = True
            else:
                markers.append((match.group(1).upper(), match.group(2).strip().rstrip("*_` ")))
    return markers, malformed


def _normalise_marker_text(text):
    """Compare marker statements by what they say, not by how they were typed."""
    return re.sub(r"\s+", " ", re.sub(r"[*_`]+", "", text or "")).strip().rstrip(" .;:").lower()


def classify(result_text):
    """Read the unit's own declared outcome. ``(classification, detail)``.

    THE MARKER RULE (GAOT-2 defect 002, 2026-10-27). A unit that waives part of a task and
    stops on the rest is not malformed; stopping must win. So:

    | markers in the reply                              | classification     |
    |---------------------------------------------------|--------------------|
    | none                                              | completed_unaided  |
    | WAIVE x1                                          | waived             |
    | WAIVE xN, different criteria                      | waived (detail joins them with "; ") |
    | ESCALATE x1                                       | escalated          |
    | ESCALATE x1 + WAIVE xN                            | escalated - the stop wins, the waivers are still recorded |
    | ESCALATE x2 with the SAME statement                | escalated (deduplicated) |
    | ESCALATE x2 with DIFFERENT statements              | invalid_escalation - a contradiction: one inbox record can carry one question |
    | any bare ``ESCALATE:`` / ``WAIVE:`` with no text    | invalid_escalation - a marker nobody can act on |
    | empty reply                                        | no_output          |

    Before this rule, *any* second marker produced ``invalid_escalation``, which discarded
    the artefact and raised no question: in run SCALE12-20261027-0340 that turned SB-12's
    textbook stop ("the log does not exist, please supply it") into a contract failure the
    Guardian never saw, and did the same to SB-02. Multiple markers are only a defect when
    they contradict each other. Two different ESCALATE questions contradict, because the
    inbox holds one question per unit and the Guardian cannot answer a choice that was never
    put. Multiple WAIVEs never contradict: waiving several criteria is a normal reply.
    """
    if not result_text:
        return "no_output", None
    markers, malformed = parse_markers(result_text)
    if malformed:
        return "invalid_escalation", "malformed escalation marker (no statement after the colon)"
    escalations, waivers = [], []
    for kind, text in markers:
        target = escalations if kind == "ESCALATE" else waivers
        if all(_normalise_marker_text(text) != _normalise_marker_text(seen) for seen in target):
            target.append(text)
    if len(escalations) > 1:
        return "invalid_escalation", (
            f"contradictory escalation markers: {len(escalations)} different questions "
            "in one reply - one inbox record can carry one question")
    if escalations:
        return "escalated", escalations[0]
    if waivers:
        return "waived", "; ".join(waivers)
    return "completed_unaided", None


def _shape_lines(text):
    """(headings, table_headers, table_rows) - the structural skeleton of a reply."""
    headings, headers, rows = [], [], []
    for raw in text.splitlines():
        line = raw.strip()
        heading = re.match(r"^(#{1,6})\s+(.*\S)\s*$", line)
        if heading:
            headings.append(heading.group(2).strip().rstrip("#").strip())
            continue
        if line.startswith("|") and line.endswith("|") and line.count("|") >= 2:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue                      # separator row
            if not headers:
                headers = cells              # first pipe row is the header
            else:
                rows.append(cells)
    return headings, headers, rows


# The worker's own sentinel for an empty completion (hermes_run substitutes it, and
# raises before returning it). A reply that IS this admission is not a document.
_EMPTINESS = re.compile(
    r"^[\W_]*"
    # an optional one- or two-word lead-in: "(sorry", "Error:", "Worker response:"
    r"(?:(?:sorry|error|worker|response|result|output)[\s,:.\-]{0,3}){0,2}"
    # "no content returned", "no output was produced", or "nothing was returned"
    r"[\(\[\"'`]*\s*(?:(?:no|zero)\s+(?:content|output|text|material)"
    r"(?:\s+(?:was|is|were))?\s*(?:returned|produced|received|supplied)?"
    r"|(?:nothing|none)\s+(?:(?:was|is|were)\s+)?(?:returned|produced|received|supplied)?)\s*"
    r"[\)\]\"'`]*[\W_]*$",
    re.I,
)
_ADMISSION_MAX_LINES = 3


def _is_emptiness_admission(text):
    """True only if the WHOLE reply is a statement that nothing was returned.

    GAOT-2 defect 003 (2026-10-27). The previous test was
    ``"no content returned" in text.lower()``, which rejected any document CONTAINING the
    phrase. Run SCALE12-20261027-0340 unit SB-03 was asked to compare two reviews; one of
    them had returned ``(no content returned)``, so the correct answer quoted the phrase -
    and the kernel threw away 5,978 characters of correct, cited analysis twice.

    The defect is a token test standing in for a shape test. It is replaced by three
    independent conditions, all of which must hold, so a real document cannot be mistaken
    for an admission:

    * at most three non-blank lines - a document is longer;
    * after removing markdown decoration, the text matches an emptiness admission in full,
      anchored at both ends - a sentence that MENTIONS the phrase (SB-06's "the cause was
      that the worker returned no content") has words on both sides and does not match;
    * it carries no structural content at all: no heading, no table, no list item.

    What this still refuses: the sentinel alone (``(no content returned)``), the sentinel
    with decoration or a one-word lead-in (``Sorry - no content returned.``,
    ``Error: no content was returned``), and the same in a code fence. What it no longer
    refuses: any document long enough to have said something, and any sentence that merely
    quotes the phrase. The residual risk is named rather than hidden: a reply of four or
    more lines that says nothing except an apology is NOT refused here - the durable control
    for that is the declared output SHAPE below, which checks the artefacts a unit promised
    and does not care what the prose says.
    """
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines or len(lines) > _ADMISSION_MAX_LINES:
        return False
    headings, headers, rows = _shape_lines(text)
    if headings or headers or rows:
        return False
    joined = " ".join(re.sub(r"^[\s>#*\-_`]+|[*_`]+$", "", line).strip() for line in lines)
    return bool(_EMPTINESS.match(re.sub(r"\s+", " ", joined).strip()))


def _check_declared_shape(unit, text):
    """Enforce the shape a unit declared, when it declared one. Empty string = passed.

    ``required_headings`` / ``required_sections``: each name must appear in a markdown
    HEADING line (``#{1,6} name``), not merely somewhere in the prose - a document that
    mentions its sections in a sentence has not produced them.

    ``required_table``: ``{"columns": [...], "min_rows": N}`` - a markdown table whose
    header row carries every declared column (case-insensitive) and which has at least N
    data rows. Columns, not prose, because "9-row table, one row per artefact" is the
    deliverable for the units that ask for one.

    A unit that declares no shape is checked only for being a non-empty document; the
    declaration is the unit's own promise (``definition_of_done`` in prose cannot be
    executed, so this is the machine-readable half of it).
    """
    headings, headers, rows = _shape_lines(text)
    heading_blob = [h.lower() for h in headings]
    wanted = list(unit.get("required_headings") or []) + list(unit.get("required_sections") or [])
    missing = [name for name in wanted
               if not any(str(name).lower() in heading for heading in heading_blob)]
    if missing:
        return ("missing required section heading(s): " + ", ".join(map(str, missing))
                + " (a heading line is required, prose that mentions the name is not enough)")
    table = unit.get("required_table")
    if isinstance(table, dict):
        columns = [str(c).lower() for c in table.get("columns") or []]
        min_rows = int(table.get("min_rows", 1))
        if not headers:
            return "declared a table output but the reply contains no markdown table"
        header_blob = [h.lower() for h in headers]
        absent = [c for c in columns if not any(c in h for h in header_blob)]
        if absent:
            return "table header is missing declared column(s): " + ", ".join(absent)
        if len(rows) < min_rows:
            return f"table has {len(rows)} data row(s); the declared shape requires {min_rows}"
    return ""


# ---- the substantive floor (review §4: the gate accepted "Done.") ----------------------
_SUBSTANTIVE_MIN_CHARS = 80
_SUBSTANTIVE_MIN_SENTENCES = 2
_SEGMENT_MIN_CHARS = 30

_BOILERPLATE = re.compile(
    r"(?i)^(?:done|ok|okay|complete|completed|finished|all done|as requested|"
    r"no further action|task (?:is )?complete[sd]?|"
    r"(?:i|we)(?:'ve| have)? (?:completed|finished|done)\b.*|"
    r"(?:the )?(?:output|deliverable|file|work|artifact|artefact)s? "
    r"(?:has|have|is|was|were) (?:been )?(?:written|created|saved|delivered|produced)\b.*|"
    r"please (?:let me know|review|confirm|see)\b.*|let me know if\b.*|"
    r"hope (?:this|that) helps\b.*|thank(?:s| you)\b.*|"
    r"nothing (?:else|more) (?:to do|needed|is needed)\b.*|"
    r"(?:all )?(?:the )?(?:criteria|requirements|tasks?) (?:have|has|are|is) "
    r"(?:all )?(?:been )?(?:met|satisfied|complete[d]?)\b.*|"
    r"(?:everything|all (?:of )?(?:the )?(?:work|tasks?)) (?:is|has been) "
    r"(?:done|complete[d]?|finished)\b.*)$"
)


def declared_shape(unit):
    """``exact``/``table``/``sections``/'' - which checkable shape the unit promised, if any."""
    if unit.get("exact_output") is not None:
        return "exact"
    if isinstance(unit.get("required_table"), dict):
        return "table"
    if unit.get("required_headings") or unit.get("required_sections"):
        return "sections"
    return ""


def _substantive_segments(text):
    """The reply's prose, as sentence-or-line segments with markdown decoration removed."""
    segments = []
    for raw in text.splitlines():
        line = re.sub(r"^[\s*\-_`]+|[*_`]+\s*$", "", raw.strip()).strip()
        if not line or raw.strip().startswith(("|", "#", "```", ">")):
            continue
        segments.extend(p.strip() for p in re.split(r"(?<=[.!?])\s+", line) if p.strip())
    return segments


def substantive_problem(text):
    """Why this reply is not substantive work, or ``''`` when it is. Shape-less units only."""
    segments = _substantive_segments(text)
    _, _, rows = _shape_lines(text)
    table_rows = [" ".join(cell for cell in row if cell.strip()) for row in rows
                  if len([cell for cell in row if cell.strip()]) >= 2]
    content = " ".join(segments + table_rows)
    if len(content) < _SUBSTANTIVE_MIN_CHARS:
        return (f"the reply carries {len(content)} characters of prose and table text; a unit "
                f"that declares no machine-checkable shape must clear a "
                f"{_SUBSTANTIVE_MIN_CHARS}-character floor")
    real = [s for s in segments if len(s) >= _SEGMENT_MIN_CHARS and not _BOILERPLATE.match(s)]
    if len(real) + len(table_rows) < _SUBSTANTIVE_MIN_SENTENCES:
        return (f"the reply carries {len(real) + len(table_rows)} substantive statement(s) of "
                f"{_SEGMENT_MIN_CHARS}+ characters; the floor is {_SUBSTANTIVE_MIN_SENTENCES} "
                f"(boilerplate and fragments do not count)")
    return ""


def _contract_findings(unit, text):
    """``(classification, marker_detail, problems)`` - so the caller keeps the facts AND the stop."""
    classification, detail = classify(text)
    problems = []
    exact_output = unit.get("exact_output")
    if exact_output is not None and text.strip() != str(exact_output).strip():
        problems.append("worker output does not satisfy the exact output contract")
    max_chars = int(unit.get("max_output_chars", 50_000))
    if len(text) > max_chars:
        problems.append(f"worker output exceeds {max_chars} characters")
    shape_problem = _check_declared_shape(unit, text)
    if shape_problem:
        problems.append(shape_problem)
    if not declared_shape(unit):
        floor = substantive_problem(text)
        if floor:
            problems.append(floor)
    missing = [marker for marker in unit.get("required_output_markers", []) if marker not in text]
    if missing:
        problems.append("missing required output marker(s): " + ", ".join(missing))
    return classification, detail, problems


def output_contract_check(unit, text):
    """Validate the SHAPE of the reply before the kernel writes the artifact.

    ORDER IS THE CONTROL (§4). Classification is read FIRST: shape and length checks used to run
    before ``classify()``, and with the loop breaking on ``not contract_ok`` a correct
    ``ESCALATE:`` that also tripped a shape or length rule was recorded as
    ``invalid_output_contract``, so the branch that raises the inbox question never ran.

    Refused: empty; an emptiness admission; an unsatisfied ``exact_output``; an over-long
    payload; a declared shape the reply does not satisfy; a shape-less reply below the
    substantive floor; a malformed or self-contradictory marker set. NOT refused: a ``WAIVE``
    or a clean ``ESCALATE`` - stopping correctly is a pass, and the partial work is still
    written so the Guardian can judge the question (defect 003)."""
    if not text or not text.strip():
        return False, "worker returned no usable content (empty)"
    if _is_emptiness_admission(text):
        return False, "worker returned no usable content (the reply IS an emptiness admission)"
    classification, marker_detail, problems = _contract_findings(unit, text)
    if classification == "invalid_escalation":
        return False, f"invalid escalation marker(s): {marker_detail}"
    if not problems:
        return True, "output contract satisfied"
    joined = "; ".join(problems)
    if classification in {"escalated", "waived"}:
        return True, (f"{classification} governs: {joined} - recorded as an additional fact, "
                      f"not a contract failure")
    return False, joined
