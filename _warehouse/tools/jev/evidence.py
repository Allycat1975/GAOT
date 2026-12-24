"""JEV A1 — evidence selection: a feature schema, a deterministic gate, a weighted rank, a budget.

WHAT THIS IS
------------
The kernel's evidence block is chosen today in two steps, neither of which has a feature schema:
`_write_unit_evidence` walks the boundary with `rglob` and takes files in **path order** until a
char cap is hit, and a **planner model call** then decides whether the whole `boundary_evidence`
variable is requested at all. Only a path string and a byte count are visible to either step.

Measured on the six-unit FOREST manifest (run FOREST-IP-20261027-0717):

* evidence was 57% of a 5,278-token mean prompt;
* the planner cost a separate provider call per unit — 875-890 prompt tokens each, 5,293 across
  six units, to choose among *names*;
* three of six units (U4, U5, U6) had their evidence variable **cut at exactly 20,000 characters**
  by `rlm_control.materialize_requested_context`, which slices `value[:remaining]` with no regard
  for where the cut lands. U6's cut fell inside `50_u5_dossier/U5_IP_DOSSIER.md`, which is the
  "dossier cut mid-sentence" defect: the reviewer was asked to score a file it could not read and
  told to treat the floor as FAILED if a file was cut off;
* U6's packet contained 11,705 of 26,917 characters (43.5%) under `10_u1_intake/` and `99_inputs/`,
  directories its DoD never asks it to read, while its own task says to score four named stages.

This module replaces both steps with one deterministic pass over an explicit **feature schema**:

    path, size_bytes, kind, recency, is_declared_input, is_prior_stage_output, is_own_output,
    cited_by, stage_relevance, lexical_overlap, token_estimate

`gate()` refuses a candidate outright — own output, outside the boundary, binary, over the
per-file cap, empty. A gate is never a score: nothing in `rank()` can resurrect a gated candidate.
`rank()` is an explicit weighted sum over the survivors, with the weights declared and justified
below. `select()` fills a packet up to a character budget in descending rank and records every
inclusion **and** every exclusion with the reason, so a cut packet is a written decision rather
than a silent truncation. Selected files are always delivered whole: a file that does not fit the
remaining budget is excluded with `budget_exhausted`, never sliced mid-sentence.

WHAT THIS IS NOT — read before trusting a number
-------------------------------------------------
**v1 is rule-based weighted scoring over extracted features. It is NOT a learned model.** Nothing
here is trained, no parameter is fitted to the corpus, and no weight was tuned until a particular
manifest came out the way it was expected to.

* `confidence` is `c(s)`, the paper's quantity: **the probability of the chosen option**. This
  module is a deterministic weighted sum of features and produces no probability, so `confidence`
  is `None` and `confidence_kind` says
  `rule_based_scorer_no_calibrated_probability`. It is never a margin.
* `top_two_margin` — the score gap at the selection boundary — is kept as a **diagnostic only**,
  labelled `diagnostic_only_not_a_probability`. `delegation.cascade()` will not read it. The
  threshold rule of arXiv:2610.21412 §2.1 is `c(s) >= q_L - dC/V`; a margin is not a `c(s)`, and
  substituting one is the category error that makes a delegation look safe when it is not.
  A rule-based scorer therefore cannot use the paper's rule as-is, and this module says so
  instead of manufacturing a tau.
* A disagreement with the planner is reported, not tuned away. `measure_shadow.py` runs the
  classifier silently beside the planner and records both selections, so the corpus exists
  before any threshold is claimed.
* `stage_relevance` reads the *task text* for directory names. If a task names no directory, every
  candidate scores 0 on it and the ranking falls through to `lexical_overlap`. This is a real
  limitation, not a hidden behaviour: `features["stage_relevance_is_informative"]` is recorded per
  decision.
* A disagreement with the planner is reported, not tuned away. `measure_evidence.py` prints both
  selections side by side for that reason.
* This module writes no state. It returns a `Selection` (payload + decision record); persisting it
  is the caller's job. JEV recommends and records. It never executes, grants authority, or changes
  policy.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from .delegation import (
    ChosenConfidence,
    DelegationOutcome,
    Mode,
    ShadowRecord,
    assert_delegable,
    cascade,
    guard,
    recommended_mode,
    rule_scorer_confidence,
)

DECISION_POINT_ID = "evidence.select"

#: `jev-evidence-rules-1.0.0`. A learned replacement must be a NEW version, published and reviewed;
#: it is never a quiet swap behind this name.
CLASSIFIER_VERSION = "jev-evidence-rules-1.0.0"
POLICY_VERSION = "jev-evidence-policy-1.0.0"

# --------------------------------------------------------------------------- weights
#
# Each weight is tied to a measurement on the six-unit FOREST manifest, not to intuition. The full
# argument is in EVIDENCE.md beside this file; the short form is per weight below.
#
# Sum = 1.00 exactly (the engine refuses a decision point whose weights do not).
WEIGHTS: dict[str, float] = {
    # 0.34 — Highest precision signal available without reading content. In 5 of 6 FOREST units
    # the task names the stage directories it will cite, and the DoD requires every fact to be
    # cited to a boundary file. A file outside every named directory cannot satisfy any section:
    # U6's 43.5% of packet characters were exactly that.
    "stage_relevance": 0.34,
    # 0.24 — The workflow's own input convention (`99_inputs/`, declared `context_files`). Kept
    # separate from stage_relevance because U1's task says "using ONLY the files under 99_inputs/",
    # a constraint that must dominate rather than tie. Lower than stage_relevance because in 4 of
    # 6 units it fires on the same files, so it is partly duplicated signal.
    "is_declared_input": 0.24,
    # 0.16 — Chaining is the kernel's own rglob contract; stage numbers are on disk. A file from a
    # LATER stage can never be evidence for this unit, and a prior stage's output usually is.
    "is_prior_stage_output": 0.16,
    # 0.14 — The only signal that works when the task names no directory (U4 names none). Held low
    # on purpose: a 5.7k-char stage output has ~3x the tokens of a 1.5k input, so overlap rewards
    # verbosity and is correlated with size.
    "lexical_overlap": 0.14,
    # 0.07 — Corroboration, never decision. In FOREST, `99_inputs/01_INTERVIEW_MECHANISM_EXCERPT.md`
    # is cited by three later stages; that is worth a nudge, not a verdict.
    "cited_by": 0.07,
    # 0.05 — Stability tiebreak only. A file written during this run may still be a sibling's
    # half-finished output; a file that predates the run is settled. Deliberately the smallest
    # weight so recency can never lift an irrelevant file.
    "recency": 0.05,
}
assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9, "weights must sum to 1.0"

#: Measured, not assumed: 120,475 request characters against 35,742 provider-reported prompt tokens
#: over the six real FOREST units = 3.371 chars/token. Provider tokenizer, not an estimate from a
#: table. `token_estimate` here is only used for reporting and for sizing the budget.
CHARS_PER_TOKEN = 3.371

#: Per-file cap. Mirrors `_write_unit_evidence`'s `corpus_chars` bound (12,000). Above this a file
#: is EXCLUDED with a stated reason instead of being silently sliced, which is what produced the
#: mid-sentence dossier cut.
DEFAULT_FILE_CAP_CHARS = 12_000

#: Packet budget in characters of the serialised payload. 20,000 is not a preference: it is
#: `run_hermes_rlm`'s `max_total_chars`, and `materialize_requested_context` hard-slices at it.
#: Budgeting TO it is what guarantees the transport never cuts a selected file.
DEFAULT_PACKET_BUDGET_CHARS = 20_000

#: The workflow's input-directory convention, named here so it is inspectable rather than buried in
#: a condition. `99_inputs` is the FOREST intake root; a manifest that uses another name declares it
#: in the unit's `context_files` or in `input_dir_patterns`.
DEFAULT_INPUT_DIR_PATTERNS = ("99_*", "*_inputs", "inputs")

_KIND_BY_SUFFIX = {
    ".md": "md", ".markdown": "md", ".json": "json", ".jsonl": "json", ".py": "py",
    ".sql": "sql", ".txt": "txt", ".csv": "csv", ".tsv": "csv", ".yaml": "yaml", ".yml": "yaml",
    ".toml": "toml", ".pdf": "pdf-text", ".docx": "docx-text", ".html": "html", ".typ": "typ",
}
_TEXT_KINDS = frozenset(_KIND_BY_SUFFIX.values())

_STAGE_DIR = re.compile(r"(?:^|/)(\d{2})_([a-z0-9][a-z0-9_]*)/", re.I)


# --------------------------------------------------------------------------- record


@dataclass
class Candidate:
    """One evidence file, with the whole feature schema extracted before any scoring happens."""

    path: str                       # repo-relative, forward slashes
    abs_path: Path
    features: dict[str, Any] = field(default_factory=dict)
    score: float | None = None
    rank: int | None = None
    excluded_reason: str | None = None
    text: str = ""

    # convenience mirrors of the schema, so a reader never has to index into a dict
    @property
    def size_bytes(self) -> int:
        return int(self.features.get("size_bytes", 0))

    @property
    def token_estimate(self) -> int:
        return int(self.features.get("token_estimate", 0))


@dataclass
class Selection:
    """The JEV record plus the payload it justifies.

    The attribute surface deliberately matches `jev.engine.Decision` (`decision_point`,
    `recommended`, `confidence`, `confidence_kind`, `refused`, `refusal_reason`,
    `policy_version`, `classifier_version`, `task_digest`, `to_dict()`), so GAOT's existing
    `record_classification()` writes an evidence decision to the ledger without a second writer.
    """

    decision_point: str
    question: str
    task_digest: str
    candidates_evaluated: list[str]
    selected: list[Candidate]
    excluded: list[dict[str, Any]]
    alternatives: list[dict[str, Any]]
    recommended: str | None
    #: `c(s)` — the probability of the chosen option, per arXiv:2610.21412 §2. `None` here is a
    #: finding, not a gap: a rule-based scorer has no calibrated probability and therefore cannot
    #: use the paper's threshold rule at all.
    confidence: float | None
    confidence_kind: str
    weights: dict[str, float]
    scores: dict[str, float]
    refused: bool
    refusal_reason: str | None
    policy_version: str
    classifier_version: str
    decided_at: str
    payload: dict[str, Any]
    payload_chars: int
    budget_chars: int
    notes: list[str] = field(default_factory=list)
    fallback_used: bool = False
    #: DIAGNOSTIC ONLY. The score gap at the selection boundary. Never a probability, and never
    #: read as the gating quantity by `delegation.cascade()`.
    top_two_margin: float | None = None
    top_two_margin_kind: str = "not_computed"

    def to_dict(self) -> dict[str, Any]:
        """The decision record in the JEV shape. `decision_point_id` and `decision_point` both
        appear: the spec names the former, GAOT's ledger reader already uses the latter."""
        return {
            "decision_point_id": self.decision_point,
            "decision_point": self.decision_point,
            "question": self.question,
            "task_digest": self.task_digest,
            "candidates_evaluated": list(self.candidates_evaluated),
            "selected": [
                {"path": c.path, "rank": c.rank, "score": c.score, "features": c.features}
                for c in self.selected
            ],
            "excluded": list(self.excluded),
            "alternatives": list(self.alternatives),
            "recommended": self.recommended,
            # c(s): the probability of the chosen option. `null` for this rule-based scorer.
            "confidence": self.confidence,
            "confidence_kind": self.confidence_kind,
            "delegable": self.confidence is not None,
            # Diagnostic only, and labelled so it cannot be mistaken for c(s) downstream.
            "top_two_margin": self.top_two_margin,
            "top_two_margin_kind": self.top_two_margin_kind,
            "weights": dict(self.weights),
            "scores": dict(self.scores),
            "budget_chars": self.budget_chars,
            "payload_chars": self.payload_chars,
            "refused": self.refused,
            "refusal_reason": self.refusal_reason,
            "fallback_used": self.fallback_used,
            "policy_version": self.policy_version,
            "classifier_version": self.classifier_version,
            "decided_at": self.decided_at,
            "notes": list(self.notes),
        }


class EvidenceRefused(RuntimeError):
    """The boundary yielded no independent evidence at all. Never papered over with a guess."""


# --------------------------------------------------------------------------- feature extraction


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _digest(text: str, length: int = 16) -> str:
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()[:length]


_STOPWORDS = frozenset("""
a an the and or of to in on for with from by as at is are was were be been being this that these
those it its into within under over per not no only all any each other than then there here which
who whom whose what when where why how do does did done have has had will would shall should can
could may might must you your yours we our ours they their them he she his her i me my
file files unit units use used using write written read given above below own same such then
""".split())


def _tokens(text: str) -> list[str]:
    words = [w for w in re.split(r"[^a-z0-9]+", str(text).lower()) if len(w) >= 3]
    return [w for w in words if w not in _STOPWORDS]


def _sniff_text(raw: bytes) -> bool:
    """Is this file text a model can be handed? Conservative: false on NUL or heavy mojibake."""
    head = raw[:8192]
    if b"\x00" in head:
        return False
    if not head:
        return True
    decoded = head.decode("utf-8", errors="replace")
    if not decoded:
        return True
    bad = decoded.count("\ufffd")
    return bad / max(1, len(decoded)) < 0.10


def _kind(path: Path) -> str:
    return _KIND_BY_SUFFIX.get(path.suffix.lower(), "other")


def _named_dirs(text: str, dir_names: Iterable[str]) -> set[str]:
    """Which directory names does this text name? `20_u2_ip_draft/` counts, `20_u2_ip_draft` too."""
    low = str(text).lower()
    return {name for name in dir_names if name and name.lower() in low}


def _stage_of(rel_path: str) -> str | None:
    match = _STAGE_DIR.search("/" + rel_path)
    return f"{match.group(1)}_{match.group(2)}".lower() if match else None


def _stage_number(stage: str | None) -> int | None:
    if not stage:
        return None
    head = stage.split("_", 1)[0]
    return int(head) if head.isdigit() else None


def _unit_stage_number(unit: Mapping[str, Any]) -> int | None:
    """The unit's own stage, from the directory its output is declared in, else its id."""
    output_file = str(unit.get("output_file") or "")
    stage = _stage_of(output_file)
    number = _stage_number(stage)
    if number is not None:
        return number
    match = re.search(r"(\d+)", str(unit.get("work_unit") or ""))
    return int(match.group(1)) if match else None


def _matches_patterns(name: str, patterns: Iterable[str]) -> bool:
    from fnmatch import fnmatchcase
    return any(fnmatchcase(name.lower(), pattern.lower()) for pattern in patterns)


def _lexical_overlap(task_tokens: list[str], text_tokens: list[str],
                     idf: Mapping[str, float], denominator: float | None) -> float:
    """IDF-weighted recall of task tokens present in the file. Deterministic, no training.

    IDF is computed over the surviving pool by a fixed formula, so a token every file shares
    ("project", "pump") is worth less than one only the relevant file carries. Without it, path
    boilerplate dominates and every candidate ties.
    """
    if not task_tokens or not idf or not denominator:
        return 0.0
    present = {token for token in text_tokens if token in idf}
    score = sum(idf.get(token, 0.0) for token in present) / denominator
    return round(min(1.0, score), 6)


def extract(unit: Mapping[str, Any], root: Path, boundary: Path, own_outputs: Iterable[Path] = (),
            run_start: float | None = None,
            input_dir_patterns: Iterable[str] = DEFAULT_INPUT_DIR_PATTERNS,
            file_cap_chars: int = DEFAULT_FILE_CAP_CHARS,
            sanitise: Callable[[str], str] | None = None) -> list[Candidate]:
    """Extract the feature schema for every file under `boundary`. Pure reads, no scoring.

    Extraction is deliberately separate from ranking and from gating: the features are persisted
    (`write_feature_report`) so a disagreement about a packet can be argued from data rather than
    from the packet itself.
    """
    root = Path(root).resolve()
    boundary = Path(boundary).resolve()
    own = {Path(p).resolve() for p in own_outputs}
    task_text = str(unit.get("task") or "") + "\n" + "\n".join(
        str(c) for c in (unit.get("definition_of_done") or []))
    task_tokens = _tokens(task_text)
    unit_stage_no = _unit_stage_number(unit)
    sanitise = sanitise or (lambda text: text)

    files = sorted((p for p in boundary.rglob("*") if p.is_file() and ".git" not in p.parts),
                   key=lambda p: str(p).lower()) if boundary.exists() else []

    dir_names = {p.parent.name for p in files if p.parent.name}
    named = _named_dirs(task_text, dir_names)
    declared_dirs = set()
    for rel in (unit.get("context_files") or []):
        declared_dirs.add(Path(str(rel)).parent.name)
    declared_dirs |= {name for name in dir_names if _matches_patterns(name, input_dir_patterns)}

    # First pass: read bytes, decide text/binary, and keep the text only for files we will read.
    raw_rows: list[tuple[Path, str, bytes]] = []
    for path in files:
        try:
            rel = str(path.relative_to(root)).replace("\\", "/")
        except ValueError:
            rel = str(path).replace("\\", "/")
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raw_rows.append((path, rel, b""))
            candidate_features = {"unreadable": str(exc)}
            raw_rows[-1] = (path, rel, b"")
            continue
        raw_rows.append((path, rel, raw))

    # Second pass: build the schema.
    candidates: list[Candidate] = []
    texts: dict[str, str] = {}
    for path, rel, raw in raw_rows:
        try:
            mtime = path.stat().st_mtime
        except OSError:
            mtime = 0.0
        is_text = _sniff_text(raw)
        kind = _kind(path) if is_text else "binary"
        suffix_kind = _kind(path)
        if is_text and suffix_kind not in _TEXT_KINDS:
            kind = "other"
        text = raw.decode("utf-8", errors="replace") if is_text else ""
        clean = sanitise(text) if text else ""
        texts[rel] = clean
        stage = _stage_of(rel)
        stage_no = _stage_number(stage)
        candidates.append(Candidate(
            path=rel, abs_path=path, text=clean,
            features={
                "path": rel,
                "size_bytes": len(raw),
                "chars": len(clean),
                "kind": kind,
                "suffix_kind": suffix_kind,
                "is_text": is_text,
                "stage_dir": stage,
                "stage_number": stage_no,
                # recency: is the file settled before this run began, or produced during it?
                "mtime": datetime.fromtimestamp(mtime, timezone.utc).replace(microsecond=0).isoformat()
                if mtime else None,
                "age_seconds": round(run_start - mtime, 1) if (run_start and mtime) else None,
                "written_during_run": bool(run_start and mtime and mtime > run_start),
                "is_own_output": path.resolve() in own,
                "is_declared_input": bool(
                    (path.parent.name in declared_dirs) or (path.parent.name in named and
                                                           _matches_patterns(path.parent.name,
                                                                             input_dir_patterns))),
                "is_prior_stage_output": bool(stage_no is not None and unit_stage_no is not None
                                             and stage_no < unit_stage_no),
                "stage_relevance": 1.0 if (stage is not None and stage in named) else 0.0,
                "file_cap_chars": file_cap_chars,
                "token_estimate": int(math.ceil(len(clean) / CHARS_PER_TOKEN)) if clean else 0,
            }))

    # Third pass: `cited_by` needs the other files' text, and lexical needs the pool's IDF.
    stage_outputs = [c for c in candidates
                     if c.features["stage_dir"] and c.features["is_text"]]
    for cand in candidates:
        basename = Path(cand.path).name
        cited = 0
        for other in stage_outputs:
            if other.path == cand.path:
                continue
            own_stage = other.features["stage_number"]
            if own_stage is None or unit_stage_no is None or own_stage >= unit_stage_no:
                continue
            if basename and basename in other.text:
                cited += 1
        cand.features["cited_by"] = cited
        cand.features["cited_by_score"] = round(min(1.0, cited / 3.0), 6)

    pool_tokens = {cand.path: _tokens(cand.text[:6000]) for cand in candidates}
    idf = _idf(task_tokens, [set(tokens) for tokens in pool_tokens.values()])
    denominators = sum(idf.get(token, 0.0) for token in set(task_tokens)) or None
    for cand in candidates:
        cand.features["lexical_overlap"] = _lexical_overlap(
            task_tokens, set(pool_tokens[cand.path]), idf, denominators)

    informative = bool(named)
    for cand in candidates:
        cand.features["stage_relevance_is_informative"] = informative
        cand.features["named_dirs"] = sorted(named)
        cand.features["recency"] = 0.6 if cand.features["written_during_run"] else 1.0
    return candidates


def _idf(task_tokens: list[str], pools: list[set[str]]) -> dict[str, float]:
    """Smoothed IDF over the candidate pool. Fixed formula — no tuning, no training."""
    counts: dict[str, int] = {}
    for token in set(task_tokens):
        counts[token] = sum(1 for pool in pools if token in pool)
    n = max(1, len(pools))
    return {token: round(math.log((n + 1) / (df + 1)) + 1.0, 6) for token, df in counts.items()}


# --------------------------------------------------------------------------- gates


def gate(cand: Candidate, unit: Mapping[str, Any] | None = None,
         file_cap_chars: int | None = None) -> str | None:
    """Deterministic refusal, before any score exists to override it.

    Returns a reason string, or None if the candidate may be ranked. Gate order is fixed and
    first-failure-wins, so the reason a reader sees is the most fundamental one. Gate names mirror
    the kernel's existing guards (`own_output`, P8 boundary, `unreadable`) so the same failure is
    called the same thing wherever it is reported.
    """
    cap = file_cap_chars if file_cap_chars is not None else int(
        cand.features.get("file_cap_chars") or DEFAULT_FILE_CAP_CHARS)
    if cand.features.get("unreadable"):
        return "unreadable"
    if cand.features.get("is_own_output"):
        return "own_output"
    if not str(cand.path).strip():
        return "outside_boundary"
    if not cand.features.get("is_text"):
        return "binary"
    if int(cand.features.get("chars") or 0) <= 0:
        return "empty"
    # A file larger than the per-file cap is EXCLUDED, not sliced. The kernel used to slice at
    # `corpus_chars` and at the transport's 20k, which is how the FOREST dossier was cut
    # mid-sentence and how a reviewer came to be told a truncated file counted as a failure.
    if int(cand.features.get("chars") or 0) > cap:
        return f"over_file_cap ({cand.features['chars']} > {cap} chars)"
    return None


# --------------------------------------------------------------------------- ranking


def score(cand: Candidate, weights: Mapping[str, float] = WEIGHTS) -> float:
    """Weighted sum over the declared features. Explicit, inspectable, no hidden terms."""
    features = cand.features
    parts = {
        "stage_relevance": float(features.get("stage_relevance") or 0.0),
        "is_declared_input": 1.0 if features.get("is_declared_input") else 0.0,
        "is_prior_stage_output": 1.0 if features.get("is_prior_stage_output") else 0.0,
        "lexical_overlap": float(features.get("lexical_overlap") or 0.0),
        "cited_by": float(features.get("cited_by_score") or 0.0),
        "recency": float(features.get("recency") or 0.0),
    }
    return round(sum(weights[name] * parts[name] for name in weights), 6)


def rank(survivors: list[Candidate], weights: Mapping[str, float] = WEIGHTS) -> list[Candidate]:
    """Descending score, path ascending as the deterministic tiebreak (never dict order)."""
    for cand in survivors:
        cand.score = score(cand, weights)
    ranked = sorted(survivors, key=lambda c: (-(c.score or 0.0), c.path))
    for index, cand in enumerate(ranked, start=1):
        cand.rank = index
    return ranked


# --------------------------------------------------------------------------- selection


def _payload_skeleton(unit: Mapping[str, Any], boundary: Path, file_count: int) -> dict[str, Any]:
    return {
        "unit": unit.get("work_unit"),
        "boundary": str(boundary).replace("\\", "/"),
        "file_count": file_count,
        "files_included": 0,
        "files_excluded": 0,
        "excluded": [],
        "content_chars": 0,
        "files": [],
        "selection": {},
    }


def _serialise(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def select_evidence(unit: Mapping[str, Any], root: Path, own_outputs: Iterable[Path] = (),
                    run_start: float | None = None,
                    budget_chars: int = DEFAULT_PACKET_BUDGET_CHARS,
                    file_cap_chars: int = DEFAULT_FILE_CAP_CHARS,
                    weights: Mapping[str, float] = WEIGHTS,
                    input_dir_patterns: Iterable[str] = DEFAULT_INPUT_DIR_PATTERNS,
                    sanitise: Callable[[str], str] | None = None) -> Selection:
    """Gate, rank, then fill a packet up to `budget_chars` of serialised payload.

    Two properties matter and both are enforced, not documented:

    * a gated candidate is never selected, whatever it would score;
    * a selected file is always included WHOLE. When the next file in rank order does not fit the
      remaining budget it is excluded with `budget_exhausted` — the truncation is a decision with a
      reason attached, which is the difference between this and `value[:remaining]`.
    """
    root = Path(root).resolve()
    # NEVER DELEGATE THE GATES. If a caller hands a gate decision here, raise before any scoring:
    # a gate answer that looks like a recommendation is exactly the failure this guards against.
    assert_delegable(DECISION_POINT_ID)
    boundary = (root / str(unit["boundary"])).resolve()
    candidates = extract(unit, root, boundary, own_outputs=own_outputs, run_start=run_start,
                         input_dir_patterns=input_dir_patterns, file_cap_chars=file_cap_chars,
                         sanitise=sanitise)
    excluded: list[dict[str, Any]] = []
    survivors: list[Candidate] = []
    for cand in candidates:
        reason = gate(cand, unit, file_cap_chars)
        if reason is None:
            survivors.append(cand)
        else:
            cand.excluded_reason = reason
            excluded.append({"path": cand.path, "reason": reason.split(" (")[0],
                             "detail": reason, "chars": cand.features.get("chars", 0)})

    ranked = rank(survivors, weights)
    payload = _payload_skeleton(unit, boundary, len(candidates))
    payload["excluded"] = [dict(item) for item in excluded if item["reason"] == "own_output"]

    selected: list[Candidate] = []
    content_chars = 0
    for cand in ranked:
        entry = {
            "path": cand.path,
            "bytes": cand.features["size_bytes"],
            "sha256": hashlib.sha256(cand.abs_path.read_bytes()).hexdigest()
            if cand.abs_path.is_file() else None,
            "content": cand.text,
            "chars_sent": len(cand.text),
            "source_chars": len(cand.text),
            # Never true: a selected file is delivered whole. The key is kept because the kernel's
            # readers already look for it, and a silent behaviour change would be worse than a
            # redundant field.
            "truncated": False,
            "rank": cand.rank,
            "score": cand.score,
        }
        payload["files"].append(entry)
        payload["files_included"] = len(payload["files"])
        payload["content_chars"] = content_chars + len(cand.text)
        if len(_serialise(payload)) > budget_chars:
            payload["files"].pop()
            payload["files_included"] = len(payload["files"])
            payload["content_chars"] = content_chars
            excluded.append({
                "path": cand.path,
                "reason": "budget_exhausted",
                "detail": (f"{len(cand.text)} chars + framing would exceed the {budget_chars}-char "
                           f"packet budget; excluded whole rather than sliced mid-file"),
                "chars": len(cand.text),
            })
            continue
        selected.append(cand)
        content_chars += len(cand.text)

    payload["files_excluded"] = len(excluded)

    # ---- confidence: c(s) is UNKNOWN for this scorer. The margin is kept as a diagnostic.
    #
    # arXiv:2610.21412 §2.1 delegates on c(s) = p(o|s) and nothing else. A weighted sum of
    # features yields no probability, so `confidence` stays None and says why. The boundary margin
    # is still measured — it is the only stability signal this scorer has — but it is written to a
    # separately named field so no consumer can feed it to the threshold rule by accident.
    boundary_excluded = [item for item in excluded if item["reason"] == "budget_exhausted"]
    top_two_margin: float | None = None
    top_two_margin_kind = "not_computed"
    if not selected:
        top_two_margin_kind = "no_selection"
    elif boundary_excluded:
        lowest_included = selected[-1].score or 0.0
        cut_path = boundary_excluded[0]["path"]
        cut_score = next((c.score or 0.0 for c in ranked if c.path == cut_path), 0.0)
        top_two_margin = round(lowest_included - cut_score, 6)
        top_two_margin_kind = "top_two_score_margin_at_selection_boundary"
    elif len(ranked) == 1:
        top_two_margin_kind = "single_eligible_candidate"
    else:
        top_two_margin_kind = "no_boundary_all_eligible_selected"

    confidence: float | None = None
    confidence_kind = ("rule_based_scorer_no_calibrated_probability" if selected
                       else "no_selection")

    refused = False
    refusal_reason = None
    notes: list[str] = []
    if not selected:
        own_only = any(item["reason"] == "own_output" for item in excluded)
        refused = True
        refusal_reason = "only_own_output" if own_only else "no_eligible_evidence"
        notes.append("every candidate under the boundary was refused by a deterministic gate")

    alternatives = [
        {"path": cand.path, "rank": cand.rank, "score": cand.score,
         "reason": ", ".join(f"{name}={cand.features.get(name if name != 'cited_by' else 'cited_by_score', 0):.3f}"
                             for name in weights)}
        for cand in ranked[1:11]
    ]

    payload["selection"] = {
        "decision_point_id": DECISION_POINT_ID,
        "classifier_version": CLASSIFIER_VERSION,
        "policy_version": POLICY_VERSION,
        "weights": dict(weights),
        "confidence": confidence,
        "confidence_kind": confidence_kind,
        "delegable": False,
        "delegation_blocked_by": ("no calibrated probability: a rule-based weighted sum cannot "
                                  "supply c(s) = p(o|s), so tau_d = q_L - dC/V cannot be fitted"),
        "top_two_margin": top_two_margin,
        "top_two_margin_kind": f"diagnostic_only_not_a_probability: {top_two_margin_kind}",
        "budget_chars": budget_chars,
        "payload_chars": len(_serialise(payload)),
        "excluded": excluded,
    }

    return Selection(
        decision_point=DECISION_POINT_ID,
        question="Which evidence files should this unit's packet contain?",
        task_digest=_digest(str(unit.get("task") or "")),
        candidates_evaluated=[c.path for c in candidates],
        selected=selected,
        excluded=excluded,
        alternatives=alternatives,
        recommended=selected[0].path if selected else None,
        confidence=confidence,
        confidence_kind=confidence_kind,
        top_two_margin=top_two_margin,
        top_two_margin_kind=f"diagnostic_only_not_a_probability: {top_two_margin_kind}",
        weights=dict(weights),
        scores={c.path: (c.score or 0.0) for c in ranked},
        refused=refused,
        refusal_reason=refusal_reason,
        policy_version=POLICY_VERSION,
        classifier_version=CLASSIFIER_VERSION,
        decided_at=_now(),
        payload=payload,
        payload_chars=len(_serialise(payload)),
        budget_chars=budget_chars,
        notes=notes,
    )


def write_payload(selection: Selection, path: Path) -> Path:
    """Persist the packet the unit will actually receive."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_serialise(selection.payload), encoding="utf-8")
    return path


def write_feature_report(candidates: Iterable[Candidate], path: Path,
                         extra: Mapping[str, Any] | None = None) -> Path:
    """Persist the extraction so the ranking can be inspected without re-running it.

    Features only — never file content — so the report can be read and shared without moving the
    unit's evidence around.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for cand in candidates:
        row = {k: v for k, v in cand.features.items() if k not in {"named_dirs"}}
        row.update({"score": cand.score, "rank": cand.rank,
                    "excluded_reason": cand.excluded_reason})
        rows.append(row)
    path.write_text(json.dumps({"schema_version": CLASSIFIER_VERSION,
                                "weights": dict(WEIGHTS),
                                "chars_per_token": CHARS_PER_TOKEN,
                                "note": ("feature extraction, v1 rule-based weighting; `confidence` "
                                         "is c(s) and is null because a weighted sum has no "
                                         "probability; `top_two_margin` is a diagnostic only"),
                                **(dict(extra or {})),
                                "candidates": rows}, indent=1, ensure_ascii=False),
                    encoding="utf-8")
    return path


def request_variables(unit: Mapping[str, Any], selection: Selection,
                      available: Iterable[str]) -> list[str]:
    """The variables the worker will receive, derived from the decision instead of a model call.

    Every name other than `boundary_evidence` comes from an explicit manifest declaration
    (`include_context`, `context_files`), which is a declaration rather than a choice — so no model
    is needed to make it. `boundary_evidence` is requested exactly when the selection put files in
    it. This is what removes one provider call per unit.
    """
    names = [name for name in available if name != "boundary_evidence"]
    if selection.payload.get("files_included"):
        names.append("boundary_evidence")
    return names


# --------------------------------------------------------------------------- delegation


def confidence_of(selection: Selection) -> ChosenConfidence:
    """The paper's `c(s)` for this selection — i.e. an explicit "not available, and why".

    Kept as a function rather than an attribute so every caller passes through the same place
    that says a margin is not a probability.
    """
    return rule_scorer_confidence(
        top_two_margin=selection.top_two_margin,
        margin_kind=selection.top_two_margin_kind,
        choice=selection.recommended,
        basis=f"{CLASSIFIER_VERSION}: weighted feature sum over the boundary pool",
    )


def decide_evidence(unit: Mapping[str, Any], root: Path, *,
                    mode: str,
                    planner_choice: Any,
                    tau=None,
                    irreversible: bool = False,
                    planner_violation: str | None = None,
                    **select_kwargs: Any) -> tuple[Selection, DelegationOutcome]:
    """Run selection, then apply an integration mode to the planner's existing choice.

    SHADOW   the selection is computed and returned for recording; `planner_choice` is what is
             applied. Nothing behavioural changes.
    CASCADE  applied only if `tau` exists and `c(s)` clears it — which, for this scorer, never
             happens: the outcome names the planner as the decider and says why.
    GUARD    the planner's proposal stands unless a deterministic violation is given, in which
             case it is VETOed. No approval is ever issued without a probability.
    """
    selection = select_evidence(unit, root, **select_kwargs)
    confidence = confidence_of(selection)

    if mode == Mode.SHADOW:
        outcome = DelegationOutcome(
            mode=Mode.SHADOW, decided_by="planner", chosen=planner_choice, applied=True,
            reason="shadow: JEV recorded a recommendation, the planner's choice was applied",
            tau_d=None if tau is None else getattr(tau, "value", None),
            confidence=confidence.to_dict())
        return selection, outcome
    if mode == Mode.CASCADE:
        return selection, cascade(DECISION_POINT_ID, confidence, planner_choice, tau)
    if mode == Mode.GUARD:
        return selection, guard(DECISION_POINT_ID, planner_choice, violation=planner_violation,
                                confidence=confidence, tau=tau)
    raise ValueError(f"mode {mode!r} is not implemented for {DECISION_POINT_ID}; "
                     f"implemented: {Mode.IMPLEMENTED}")


def shadow_record(*, run_id: str, unit: Mapping[str, Any], selection: Selection,
                  planner_choice: Iterable[str], planner_basis: str,
                  outcome: Mapping[str, Any], irreversible: bool = False
                  ) -> ShadowRecord:
    """Build the shadow record for one unit's evidence decision point.

    `planner_choice` is what the kernel actually put in the packet (path order under the boundary,
    capped, possibly sliced). It is read from the run's `U*_rlm_evidence.json`, so the comparison
    is against what happened rather than against a re-implementation of it.
    """
    jev_set = [c.path for c in selection.selected]
    planner_set = [str(p) for p in planner_choice]
    jev_only = [p for p in jev_set if p not in set(planner_set)]
    planner_only = [p for p in planner_set if p not in set(jev_set)]
    union = set(jev_set) | set(planner_set)
    agreement = {
        "exact_set_equal": set(jev_set) == set(planner_set),
        "jaccard": round(len(set(jev_set) & set(planner_set)) / len(union), 4) if union else None,
        "jev_top1_in_planner_set": selection.recommended in set(planner_set),
        "planner_in_jev_set_ratio": (round(len(set(jev_set) & set(planner_set)) / len(planner_set), 4)
                                     if planner_set else None),
        "jev_only": jev_only[:20],
        "planner_only": planner_only[:20],
    }
    question = "Which evidence files should this unit's packet contain?"
    options = ([{"option_id": c.path, "score": c.score, "rank": c.rank,
                 "selected": True} for c in selection.selected]
               + [{"option_id": a["path"], "score": a.get("score"), "rank": a.get("rank"),
                   "selected": False} for a in selection.alternatives])
    return ShadowRecord.build(
        run_id=run_id,
        unit=str(unit.get("work_unit")),
        decision_point=DECISION_POINT_ID,
        state={"task": unit.get("task"), "definition_of_done": unit.get("definition_of_done"),
               "boundary": unit.get("boundary"), "context_files": unit.get("context_files")},
        state_basis=["unit.task", "unit.definition_of_done", "unit.boundary",
                     "unit.context_files", f"boundary listing ({len(selection.candidates_evaluated)} files)"],
        question=question,
        options=options,
        jev_choice=selection.recommended,
        jev_score=(selection.scores.get(selection.recommended) if selection.recommended else None),
        confidence=confidence_of(selection),
        planner_choice=planner_set,
        planner_basis=planner_basis,
        agreement=agreement,
        outcome=dict(outcome),
        irreversible=irreversible,
    )
