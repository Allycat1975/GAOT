"""Oracle verdict bundle CLI (ORACLE_SPEC.md §4, §5).

    python -m factory.oracle.cli <run_dir> --out <dir> \\
        --judge anthropic:claude-sonnet-4-5 \\
        --judge-callable package.module:callable

Composes the panel through `factory.oracle.compose.panel_for_run`, runs it, and writes:

* ``verdict_bundle.json`` — every verdict, the panel decision, the composition, the
  hashes of the reviewed manifest/ledger/anchor, and a signed identity; and
* ``verdict_bundle.anchor.json`` — a receipt signed with the anchor authority key over the
  bundle's file digest and reviewed hashes.

The bundle is tamper-evident at rest: ``verify_bundle(dir)`` re-verifies the anchor
receipt, the bundle signature, every verdict signature, the body digest, and re-hashes the
reviewed run bytes on disk.

Exit codes: 0 admitted, 1 error, 2 usage, 3 blocked (a record is still written).
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import importlib
import json
import sys
import time
from pathlib import Path
from typing import Any, Optional, Sequence

from factory.oracle import anchor, compose

BUNDLE_NAME = "verdict_bundle.json"
ANCHOR_NAME = "verdict_bundle.anchor.json"
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_BLOCKED = 3


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def _load_callable(spec: str):
    module_name, sep, attr = spec.partition(":")
    if not sep or not module_name or not attr:
        raise ValueError(f"--judge-callable must be module:callable, got {spec!r}")
    module = importlib.import_module(module_name)
    value = getattr(module, attr)
    if not callable(value):
        raise ValueError(f"{spec!r} is not callable")
    return value


def _parse_judge(spec: str):
    provider, sep, model_id = spec.partition(":")
    if not sep or not provider.strip() or not model_id.strip():
        raise ValueError(f"--judge must be provider:model_id, got {spec!r}")
    return provider.strip(), model_id.strip()


def _authority_path_for(run_dir: Path) -> Path:
    return run_dir.parent / ".anchor_authority" / "hmac_key.json"


def build_bundle(run_dir: Path, judges: list, *, pre_anchor: bool = False,
                 authority: Optional[anchor.Authority] = None,
                 authority_path: Optional[Path] = None,
                 evidence: Optional[dict] = None) -> tuple[dict, dict, compose.ComposedPanel]:
    authority_path = Path(authority_path) if authority_path is not None else _authority_path_for(run_dir)
    if authority is None:
        authority = anchor.load_authority(authority_path)
    if authority is None:
        raise compose.CompositionError(
            f"no anchor authority key at {authority_path}: cannot sign or verify a verdict bundle"
        )
    composed = compose.panel_for_run(run_dir, judges=judges, pre_anchor=pre_anchor,
                                     authority=authority, evidence=evidence)
    result = composed.run()

    verdicts = list(result.verdicts)
    reviewed = {
        "run_dir": str(Path(run_dir).resolve()),
        "manifest_sha256": _sha256_file(Path(run_dir) / "manifest.json"),
        "ledger_sha256": _sha256_file(Path(run_dir) / "ledger.jsonl"),
        "anchor": {
            "anchor_id": composed.composition["anchor"].get("anchor_id"),
            "verified": composed.composition["anchor"].get("verified"),
            "signer": composed.composition["anchor"].get("signer"),
        },
        "composition": composed.composition,
    }
    identities = {}
    for verdict in verdicts:
        name = str(verdict.get("oracle"))
        ident = verdict.get("identity") if isinstance(verdict.get("identity"), dict) else {}
        identities[name] = {
            "oracle_class": verdict.get("oracle_class"),
            "mandate_version": verdict.get("mandate_version"),
            "mode": ident.get("mode"),
            "signed_by": ident.get("signed_by"),
            "anchored": ident.get("anchored"),
        }

    bundle: dict[str, Any] = {
        "schema": "gaot-oracle-verdict-bundle/v1",
        "run_id": result.run_id or composed.run_id,
        "decision": result.decision,
        "admitted": bool(result.admitted),
        "verdicts": verdicts,
        "invalid": result.invalid,
        "blocking": result.blocking,
        "reasons": result.reasons,
        "warnings": result.warnings,
        "exemptions": result.exemptions,
        "providers": result.providers,
        "producer": result.producer,
        "oracle_classes": result.oracle_classes,
        "reviewed_bundle": reviewed,
        "oracle_identities": identities,
        "composition": composed.composition,
        "authority": authority.signer_id,
        "authority_path": str(authority_path.resolve()),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    bundle["bundle_digest"] = "sha256:" + anchor.canonical_digest(bundle)
    bundle_body = {k: v for k, v in bundle.items() if k != "identity"}
    bundle["identity"] = {
        "signed_by": authority.signer_id,
        "signature": authority.sign(bundle_body),
        "anchored": True,
        "mode": "chain-signed",
    }
    return bundle, reviewed, composed


def write_bundle(out_dir: Path, bundle: dict, authority: anchor.Authority) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    bundle_path = out / BUNDLE_NAME
    _write_json(bundle_path, bundle)
    bundle_sha = _sha256_file(bundle_path)
    reviewed = bundle["reviewed_bundle"]
    subject = {
        "run_id": bundle["run_id"],
        "bundle_sha256": bundle_sha,
        "bundle_digest": bundle["bundle_digest"],
        "manifest_sha256": reviewed["manifest_sha256"],
        "ledger_sha256": reviewed["ledger_sha256"],
    }
    signature = hmac.new(authority.key, _canonical(subject).encode("utf-8"),
                         hashlib.sha256).hexdigest()
    anchor_doc = {
        "anchor_id": f"bundle-{bundle['run_id']}",
        "anchor_kind": "hmac_bundle_anchor",
        "signature_alg": "HMAC-SHA256",
        "signature": signature,
        "subject": subject,
        "verifiable_with": str(bundle.get("authority_path") or ""),
    }
    anchor_path = out / ANCHOR_NAME
    _write_json(anchor_path, anchor_doc)
    return bundle_path, anchor_path


def verify_bundle(bundle_dir: Any, authority_path: Any = None) -> list[str]:
    """Re-verify a written bundle at rest. Returns a list of violations ([] == valid)."""
    out = Path(bundle_dir)
    bundle_path = out / BUNDLE_NAME
    anchor_path = out / ANCHOR_NAME
    violations: list[str] = []
    if not bundle_path.is_file():
        return [f"bundle file missing: {bundle_path}"]
    if not anchor_path.is_file():
        return [f"anchor file missing: {anchor_path}"]
    try:
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        anchor_doc = json.loads(anchor_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"unreadable bundle or anchor: {exc}"]

    authority_key = Path(authority_path or anchor_doc.get("verifiable_with")
                         or bundle.get("authority_path") or "")
    authority = anchor.load_authority(authority_key) if str(authority_key) else None
    if authority is None:
        violations.append(f"anchor authority key unavailable at {authority_key}")

    if authority is not None:
        ok, reason = anchor.verify_receipt(anchor_doc, authority)
        if not ok:
            violations.append(f"anchor receipt does not verify: {reason}")

    subject = anchor_doc.get("subject") if isinstance(anchor_doc.get("subject"), dict) else {}
    actual_sha = _sha256_file(bundle_path)
    if subject.get("bundle_sha256") != actual_sha:
        violations.append("anchor subject.bundle_sha256 does not match the bundle bytes on disk: "
                          "the bundle was edited after it was anchored")
    if subject.get("run_id") != bundle.get("run_id"):
        violations.append("anchor subject.run_id disagrees with the bundle run_id")

    body = {k: v for k, v in bundle.items() if k != "identity"}
    identity = bundle.get("identity") if isinstance(bundle.get("identity"), dict) else {}
    if authority is not None and not authority.verify(body, identity.get("signature")):
        violations.append("bundle signature does not verify: the document was edited after signing")
    if identity.get("anchored") is not True or identity.get("mode") != "chain-signed":
        violations.append("bundle identity is not anchored/chain-signed")
    expected_digest = "sha256:" + anchor.canonical_digest(bundle)
    if bundle.get("bundle_digest") != expected_digest:
        violations.append("bundle_digest does not match the canonical digest of the bundle body")

    if authority is not None:
        for index, verdict in enumerate(bundle.get("verdicts") or []):
            if not isinstance(verdict, dict):
                violations.append(f"verdict[{index}] is not an object")
                continue
            vbody = {k: v for k, v in verdict.items() if k != "identity"}
            vid = verdict.get("identity") if isinstance(verdict.get("identity"), dict) else {}
            if not authority.verify(vbody, vid.get("signature")):
                violations.append(
                    f"verdict[{index}] ({verdict.get('oracle')}) signature does not verify: "
                    "a verdict was edited inside the bundle"
                )

    reviewed = bundle.get("reviewed_bundle") if isinstance(bundle.get("reviewed_bundle"), dict) else {}
    run_dir = Path(str(reviewed.get("run_dir") or ""))
    if run_dir.is_dir():
        for filename, key in (("manifest.json", "manifest_sha256"),
                              ("ledger.jsonl", "ledger_sha256")):
            disk = run_dir / filename
            if not disk.is_file():
                violations.append(f"reviewed {filename} no longer exists at {run_dir}")
                continue
            if _sha256_file(disk) != reviewed.get(key):
                violations.append(
                    f"reviewed {filename} on disk no longer matches the bundle's {key}: "
                    "the run bytes changed after review"
                )
    else:
        violations.append(f"reviewed run directory is no longer present: {run_dir}")
    return violations


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory.oracle.cli",
                                     description="Compose, run and record the oracle panel for one run.")
    parser.add_argument("run_dir", help="run directory (contains manifest.json and ledger.jsonl)")
    parser.add_argument("--out", required=True, help="directory to write the signed bundle and anchor")
    parser.add_argument("--judge", action="append", default=[], metavar="PROVIDER:MODEL_ID",
                        help="a judgement model (repeatable)")
    parser.add_argument("--judge-callable", action="append", default=[], metavar="MODULE:CALLABLE",
                        help="the callable implementing --judge, in the same order (repeatable)")
    parser.add_argument("--authority", default=None, help="anchor authority key file")
    parser.add_argument("--evidence", default=None, help="JSON file with issue/diff/controls/test_result")
    parser.add_argument("--pre-anchor", action="store_true",
                        help="record the pre-anchor exemption (never makes unanchored a pass)")
    parser.add_argument("--verify", metavar="BUNDLE_DIR", default=None,
                        help="verify a written bundle directory and exit")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    if args.verify:
        violations = verify_bundle(args.verify, authority_path=args.authority)
        if violations:
            for violation in violations:
                print(f"VIOLATION: {violation}", file=sys.stderr)
            return EXIT_ERROR
        print(f"VERIFIED: {args.verify}")
        return EXIT_OK
    try:
        judges_spec = list(args.judge)
        callables_spec = list(args.judge_callable)
        if not judges_spec:
            print("error: at least one --judge is required", file=sys.stderr)
            return EXIT_USAGE
        if len(callables_spec) != len(judges_spec):
            print("error: --judge and --judge-callable must be supplied in pairs", file=sys.stderr)
            return EXIT_USAGE
        judges = []
        for judge_spec, callable_spec in zip(judges_spec, callables_spec):
            provider, model_id = _parse_judge(judge_spec)
            judges.append(compose.Judge(provider=provider, model_id=model_id,
                                        model=_load_callable(callable_spec)))
        evidence = None
        if args.evidence:
            evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
        run_dir = Path(args.run_dir)
        authority_path = Path(args.authority) if args.authority else _authority_path_for(run_dir)
        bundle, _reviewed, composed = build_bundle(
            run_dir, judges, pre_anchor=args.pre_anchor, authority_path=authority_path,
            evidence=evidence,
        )
        authority = anchor.load_authority(authority_path)
        write_bundle(Path(args.out), bundle, authority)
    except (compose.CompositionError, anchor.AuthorityError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    print(f"run {bundle['run_id']}: decision={bundle['decision']} admitted={bundle['admitted']} "
          f"bundle={Path(args.out) / BUNDLE_NAME}")
    return EXIT_OK if bundle["admitted"] else EXIT_BLOCKED


if __name__ == "__main__":
    sys.exit(main())
