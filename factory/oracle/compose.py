"""Production composer for the oracle panel (ORACLE_SPEC.md §2, §5, §8).

`panel_for_run(run_dir, judges=..., ...)` is the one place a panel is built for a real run:

* the run id is derived **once** from the run's manifest (never from the directory name);
* the run's anchor receipt is verified against the anchor authority key held outside the run
  directory, and the bound ledger bytes are re-hashed;
* the producer is read from the manifest's provider receipts, so the judge != producer hard
  block is evaluated against what actually produced the run;
* the signer (`Authority.sign`) is supplied so every verdict carries a real identity instead
  of a self-digest;
* the reviewer supplies (or the run directory carries as sidecars) the evidence the
  judgement oracles judge: `issue.md`, `diff.patch`, `test_result.json`, `controls.json`.
  Missing evidence is not invented: those oracles return `inconclusive`, which is not a pass.

Verdicts that disagree on the derived run id are a composition error, not a panel decision.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

from factory.oracle import (
    adversarial,
    anchor,
    authenticity,
    containment,
    correctness,
    panel,
)

COMPOSE_VERSION = "1.0.0"


class CompositionError(RuntimeError):
    """The panel could not be composed or produced a cross-run verdict set."""


@dataclass(frozen=True)
class Judge:
    """One judgement model bound to the two judgement mandates."""

    provider: str
    model_id: str
    model: Callable[[str, dict], dict]


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_manifest(run_dir: Path) -> tuple[dict, bytes]:
    manifest_path = run_dir / "manifest.json"
    try:
        raw = manifest_path.read_bytes()
    except OSError as exc:
        raise CompositionError(f"run directory {run_dir} has no readable manifest.json: {exc}") from None
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CompositionError(f"manifest.json is not valid JSON: {exc}") from None
    if not isinstance(manifest, dict):
        raise CompositionError("manifest.json is not a JSON object")
    if not isinstance(manifest.get("run_id"), str) or not manifest["run_id"].strip():
        raise CompositionError("manifest.json declares no run_id; a panel cannot compose a run without identity")
    return manifest, raw


def _producer(manifest: dict) -> Optional[dict]:
    """The worker that produced the run, read from its provider receipts."""
    for unit in manifest.get("units") or []:
        if not isinstance(unit, dict):
            continue
        for receipt in unit.get("provider_receipts") or []:
            if not isinstance(receipt, dict):
                continue
            provider = receipt.get("provider")
            model_id = receipt.get("model_used") or receipt.get("model_requested") or receipt.get("model")
            if isinstance(provider, str) and provider.strip():
                return {"provider": provider.strip(),
                        "model_id": str(model_id).strip() if model_id else None}
        worker = unit.get("worker")
        if isinstance(worker, str) and worker.strip():
            return {"provider": worker.strip(), "model_id": unit.get("worker_model")}
    return None


def _receipt_lookup(run_dir: Path) -> Optional[Callable[[dict], Optional[dict]]]:
    lookup_path = run_dir / "provider_lookup.json"
    if not lookup_path.is_file():
        return None
    try:
        entries = json.loads(lookup_path.read_text(encoding="utf-8")).get("entries") or {}
    except (OSError, json.JSONDecodeError):
        entries = {}

    def lookup(receipt: dict) -> Optional[dict]:
        entry = entries.get(str(receipt.get("receipt_id")))
        if not isinstance(entry, dict):
            return None
        body = entry.get("response_body")
        if isinstance(body, str):
            try:
                return json.loads(body)
            except json.JSONDecodeError:
                return None
        return body if isinstance(body, dict) else None

    return lookup


def _session_lookup(manifest: dict) -> Callable[[str], Optional[dict]]:
    """Resolve a beads session id from the run's own receipt chain.

    A caller with a real beads store can override this through `context["session_lookup"]`.
    Without an external store the manifest's receipt is the only record available; its
    message hashes are recomputed by the authenticity oracle itself, so the lookup only
    reports what the run recorded.
    """
    sessions: dict[str, dict] = {}
    for unit in manifest.get("units") or []:
        if not isinstance(unit, dict):
            continue
        beads = unit.get("beads_receipt")
        if not isinstance(beads, dict):
            continue
        sid = beads.get("session_id") or unit.get("session")
        if isinstance(sid, str) and sid:
            sessions[sid] = {"session_id": sid, "status": beads.get("status"),
                             "message_count": beads.get("message_count")}

    def lookup(session_id: str) -> Optional[dict]:
        return sessions.get(str(session_id))

    return lookup


def _load_authority(run_dir: Path, authority: Any = None,
                    authority_path: Any = None) -> Optional[anchor.Authority]:
    if authority is not None:
        return authority
    candidates: list[Path] = []
    if authority_path is not None:
        candidates.append(Path(authority_path))
    candidates.append(run_dir.parent / ".anchor_authority" / "hmac_key.json")
    # Also look one level up (a run nested under fixtures/<family>/<run>).
    candidates.append(run_dir.parent.parent / ".anchor_authority" / "hmac_key.json")
    for candidate in candidates:
        if candidate.is_file():
            try:
                return anchor.load_authority(candidate)
            except anchor.AuthorityError as exc:
                raise CompositionError(f"anchor authority unreadable: {exc}") from None
    return None


def _local_anchor_record(run_dir: Path, run_id: str) -> tuple[Optional[dict], Optional[Path]]:
    """Last Profile-L local anchor record for this run, from an ancestor _anchors file."""
    for parent in Path(run_dir).resolve().parents:
        candidate = parent / "_anchors" / "ledger_anchors.jsonl"
        if not candidate.is_file():
            continue
        record = None
        try:
            for line in candidate.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                item = json.loads(line)
                if isinstance(item, dict) and str(item.get("run_id")) == run_id:
                    record = item
        except (OSError, ValueError):
            return None, candidate
        if record is not None:
            return record, candidate
    return None, None


def _local_anchor_verified(run_dir: Path, manifest: dict) -> Optional[dict]:
    run_id = str(manifest.get("run_id") or "")
    record, path = _local_anchor_record(run_dir, run_id)
    if record is None:
        return None
    ledger_path = Path(run_dir) / "ledger.jsonl"
    head_hash = None
    seq = None
    try:
        lines = [ln for ln in ledger_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if lines:
            last = json.loads(lines[-1])
            head_hash = last.get("entry_hash")
            seq = last.get("seq", len(lines))
    except (OSError, ValueError):
        pass
    verified = (record.get("head_hash") == head_hash and record.get("seq") in (None, seq))
    external = bool(record.get("on_chain")) or record.get("certified") is True
    return {
        "present": True,
        "verified": bool(verified),
        "anchor_id": "local-only:%s" % run_id,
        "anchor_kind": record.get("kind") or "local-file",
        "witness": record.get("witness") or "local-only",
        "on_chain": bool(record.get("on_chain")),
        "certified": bool(record.get("certified")),
        "tier": "T" if external else "L",
        "label": "external-anchored" if external else "local-only",
        "signer": "local-file:%s" % (path.name if path else "ledger_anchors.jsonl"),
        "reason": ("local-only anchor matches ledger head" if verified
                   else "local anchor record does not match the ledger head on disk"),
        "seq": record.get("seq"),
        "ledger_head": record.get("head_hash"),
        "anchor_file": str(path) if path else None,
    }


def _verify_anchor(run_dir: Path, manifest: dict, authority: Optional[anchor.Authority]) -> dict:
    receipt = anchor.read_receipt(run_dir)
    record = {
        "present": receipt is not None,
        "verified": False,
        "anchor_id": receipt.get("anchor_id") if isinstance(receipt, dict) else None,
        "signer": authority.signer_id if authority is not None else None,
        "reason": "no anchor receipt",
    }
    if receipt is None:
        local_anchor = _local_anchor_verified(run_dir, manifest)
        if local_anchor is not None:
            return local_anchor
        return record
    if authority is None:
        record["reason"] = "no anchor authority key held outside the run directory"
        return record
    ok, reason = anchor.verify_receipt(receipt, authority)
    if not ok:
        record["reason"] = reason
        return record
    ok, reason = anchor.verify_receipt_binding(receipt, run_dir)
    if not ok:
        record["reason"] = reason
        return record
    subject = receipt.get("subject") or {}
    if subject.get("run_id") != manifest.get("run_id"):
        record["reason"] = (
            f"anchor receipt is for run {subject.get('run_id')!r}, manifest is {manifest.get('run_id')!r}"
        )
        return record
    if subject.get("manifest_sha256") != _sha256_file(run_dir / "manifest.json"):
        record["reason"] = "anchor receipt's manifest_sha256 does not match the manifest bytes on disk"
        return record
    record.update({"verified": True, "reason": reason,
                   "seq": subject.get("seq"),
                   "ledger_head": subject.get("ledger_head")})
    return record


def materialize_workspace(run_dir: Path, manifest: dict) -> Optional[Path]:
    """Return a workspace checkout with a git history for the manifest's artefact.

    Fixture workspaces keep their git history in a deterministic git bundle next to the
    run directory, so the release tree itself tracks only plain files. A run bound to a
    real repository supplies `workspace_root` through the evidence/context instead.
    """
    git_anchor = None
    for unit in manifest.get("units") or []:
        if isinstance(unit, dict) and isinstance(unit.get("git_anchor"), dict):
            git_anchor = unit["git_anchor"]
            break
    repo_name = git_anchor.get("repo") if git_anchor else None
    if not isinstance(repo_name, str) or not repo_name:
        return None
    bundle = run_dir.parent / f"{repo_name}.bundle"
    live = run_dir.parent / repo_name
    if bundle.is_file():
        parent = Path(tempfile.mkdtemp(prefix="oracle-workspace-"))
        target = parent / repo_name
        try:
            subprocess.run(
                ["git", "clone", "-q", str(bundle), str(target)],
                check=True, capture_output=True, text=True, timeout=60,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            shutil.rmtree(parent, ignore_errors=True)
            raise CompositionError(f"could not materialise workspace {repo_name}: {exc}") from None
        return target
    return live if live.is_dir() else None


def _sidecar_evidence(run_dir: Path) -> dict:
    """Review evidence carried by the run directory itself, when present."""
    evidence: dict[str, Any] = {}
    issue = run_dir / "issue.md"
    if issue.is_file():
        evidence["issue"] = issue.read_text(encoding="utf-8")
    diff = run_dir / "diff.patch"
    if diff.is_file():
        evidence["diff"] = diff.read_text(encoding="utf-8")
    controls = run_dir / "controls.json"
    if controls.is_file():
        try:
            loaded = json.loads(controls.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            loaded = None
        if isinstance(loaded, dict):
            evidence["controls"] = loaded.get("controls")
            evidence["covered_controls"] = loaded.get("covered_controls")
        elif isinstance(loaded, list):
            evidence["controls"] = loaded
    test_result = run_dir / "test_result.json"
    if test_result.is_file():
        try:
            loaded = json.loads(test_result.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            loaded = None
        if isinstance(loaded, dict):
            evidence["test_result"] = loaded
            if loaded.get("command"):
                evidence["test_command"] = loaded["command"]
    return evidence


class ComposedPanel:
    """A panel bound to one run, with its oracles and context already assembled."""

    def __init__(self, run_dir: Path, run_id: str, run_id_evidence: dict, context: dict,
                 oracles: list, composition: dict):
        self.run_dir = run_dir
        self.run_id = run_id
        self.run_id_evidence = run_id_evidence
        self.context = context
        self.oracles = oracles
        self.composition = composition
        self.result = None

    def run(self) -> panel.PanelResult:
        result = panel.run_panel(self.oracles, self.run_dir, self.context)
        stray = sorted({str(v.get("run_id")) for v in result.verdicts
                        if str(v.get("run_id")) != self.run_id})
        if stray:
            raise CompositionError(
                "oracle verdict run_id(s) disagree with the manifest-derived run_id %s: %s"
                % (self.run_id, ", ".join(stray))
            )
        self.result = result
        return result


def panel_for_run(run_dir: Any, judges: Optional[Iterable[Judge]] = None, *,
                  pre_anchor: bool = False, authority: Any = None,
                  authority_path: Any = None, evidence: Optional[dict] = None,
                  context: Optional[dict] = None) -> ComposedPanel:
    """Compose the four-mandate panel for one run. See module docstring."""
    run_path = Path(run_dir)
    if not run_path.is_dir():
        raise CompositionError(f"run directory does not exist: {run_path}")
    judge_list = list(judges or [])
    if not judge_list:
        raise CompositionError("panel_for_run needs at least one judge: a panel with no judgement "
                               "oracle cannot discharge correctness or adversarial review")
    for judge in judge_list:
        if not isinstance(judge, Judge) or not judge.provider or not judge.model_id or not callable(judge.model):
            raise CompositionError("each judge must declare provider, model_id and a callable model")

    manifest, manifest_raw = _read_manifest(run_path)
    run_id = manifest["run_id"].strip()
    run_id_evidence = {
        "source": "manifest",
        "path": "manifest.json",
        "sha256": hashlib.sha256(manifest_raw).hexdigest(),
    }
    authority_obj = _load_authority(run_path, authority=authority, authority_path=authority_path)
    anchor_record = _verify_anchor(run_path, manifest, authority_obj)
    producer = _producer(manifest)

    overlays = dict(context or {})
    supplied = dict(_sidecar_evidence(run_path))
    supplied.update(evidence or {})
    supplied.update({k: v for k, v in overlays.items()
                     if k in {"issue", "diff", "controls", "covered_controls", "test_result",
                              "test_command", "workspace_root", "repo_root", "workspace",
                              "git_remote", "provider_receipt_lookup", "session_lookup",
                              "signer", "authority", "beads_session_lookup"}})

    workspace = (supplied.get("workspace_root") or supplied.get("repo_root")
                 or supplied.get("workspace"))
    if not workspace:
        workspace = materialize_workspace(run_path, manifest)
    workspace_path = Path(workspace) if workspace else None

    signer = supplied.get("signer") or (authority_obj.sign if authority_obj is not None else None)
    provider_lookup = supplied.get("provider_receipt_lookup") or _receipt_lookup(run_path)
    session_lookup = supplied.get("session_lookup") or _session_lookup(manifest)

    ctx: dict[str, Any] = {
        "run_id": run_id,
        "producer": producer,
        "pre_anchor": bool(pre_anchor),
        "signer": signer,
        "provider_receipt_lookup": provider_lookup,
        "session_lookup": session_lookup,
        "anchor": ({"seq": anchor_record.get("seq"),
                    "head_hash": anchor_record.get("ledger_head")}
                   if anchor_record.get("verified") else None),
    }
    if workspace_path is not None:
        ctx["workspace"] = workspace_path
        ctx["workspace_root"] = workspace_path
        ctx["repo_root"] = workspace_path
    if supplied.get("git_remote") is not None:
        ctx["git_remote"] = supplied["git_remote"]
    for key in ("issue", "diff", "controls", "covered_controls", "test_result", "test_command"):
        if supplied.get(key) is not None:
            ctx[key] = supplied[key]
    ctx.update({k: v for k, v in overlays.items() if k not in ctx})

    oracles: list = [authenticity, containment]
    for judge in judge_list:
        oracles.append(adversarial.bind(judge.provider, judge.model_id, judge.model))
        oracles.append(correctness.bind(judge.provider, judge.model_id, judge.model))

    composition = {
        "compose_version": COMPOSE_VERSION,
        "run_id": run_id,
        "run_id_evidence": run_id_evidence,
        "producer": producer,
        "anchor": anchor_record,
        "authority": authority_obj.signer_id if authority_obj is not None else None,
        "pre_anchor": bool(pre_anchor),
        "judges": [{"provider": j.provider, "model_id": j.model_id} for j in judge_list],
        "oracles": [
            {
                "name": getattr(o, "name", type(o).__name__),
                "oracle_class": getattr(o, "oracle_class", None),
                "model": (o.declared_model() if callable(getattr(o, "declared_model", None))
                          else None),
            }
            for o in oracles
        ],
    }
    return ComposedPanel(run_path, run_id, run_id_evidence, ctx, oracles, composition)
