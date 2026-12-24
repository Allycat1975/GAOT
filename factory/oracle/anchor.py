"""The anchor authority: the one key that is not inside the run directory.

`tests/fixtures/.anchor_authority/hmac_key.json` existed and no module read it, so the
anchor receipt in each fixture run was decoration and `identity.anchored` was a boolean
the verdict wrote about itself. This module is the reader.

Two rules, both learned the hard way on 2026-10-27:

1. **A signature is not a digest.** A digest of the verdict body can be computed by anyone
   holding the verdict, so `"sig:" + body_digest`, `"sha256:" + body_digest`, `"signed-ok"`
   and `"verified"` all look like identities and prove nothing. Only an HMAC that this
   authority can recompute with key material the producer does not hold is a signature.

2. **A field spelled twice must be compared.** `anchor_receipt.json` carries `ledger_head`
   and `seq` both at the top level and inside `subject`, and the signature covers only
   `subject`. A receipt whose top-level `ledger_head` was rewritten therefore still verifies
   unless the two are cross-checked. They are cross-checked here.

Honest limit, stated in the code rather than implied: this is a shared symmetric key on the
same host as the producer. It proves a verdict was signed with a key the producer's process
did not hold; it does not prove the host was not compromised. The asymmetric witness is the
ICP canister, which is approved and NOT deployed.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

SIGNATURE_PREFIX = "hmac-sha256:"
RECEIPT_RELPATH = Path("anchors") / "anchor_receipt.json"
MIN_KEY_BYTES = 32


class AuthorityError(Exception):
    """The authority key file exists but cannot be used. Never a silent downgrade."""


def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def canonical_digest(obj: Any) -> str:
    """Hex sha256 of a signed document's canonical body.

    A signed document cannot contain its own digest: ``identity`` (the signature block) and
    ``bundle_digest`` (this value) are excluded before hashing, so the digest is the same
    whether computed before or after those fields are attached.
    """
    if isinstance(obj, dict):
        body = {key: value for key, value in obj.items()
                if key not in ("identity", "bundle_digest")}
    else:
        body = obj
    return hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()


class Authority:
    """Key material plus the identity it signs as."""

    def __init__(self, key: bytes, signer_id: str):
        if not isinstance(key, (bytes, bytearray)):
            raise AuthorityError("authority key must be bytes")
        key = bytes(key)
        if len(key) < MIN_KEY_BYTES:
            raise AuthorityError(
                f"authority key is {len(key)} bytes; HMAC-SHA256 needs at least {MIN_KEY_BYTES}"
            )
        if not isinstance(signer_id, str) or not signer_id.strip():
            raise AuthorityError("authority needs a signer_id: an unsigned identity is not one")
        self.key = key
        self.signer_id = signer_id

    def __repr__(self) -> str:                                  # never print the key
        return f"Authority(signer_id={self.signer_id!r}, key=<{len(self.key)} bytes>)"

    def sign(self, body: Any) -> str:
        digest = hmac.new(self.key, _canonical(body).encode("utf-8"), hashlib.sha256)
        return SIGNATURE_PREFIX + digest.hexdigest()

    def verify(self, body: Any, signature: Any) -> bool:
        """True only for an HMAC this authority produced over this exact body."""
        if not isinstance(signature, str) or not signature.startswith(SIGNATURE_PREFIX):
            return False
        try:
            return hmac.compare_digest(self.sign(body), signature)
        except (TypeError, ValueError):
            return False

    def verify_bare(self, body: Any, signature: Any) -> bool:
        """Verify a bare hex HMAC (the anchor receipt predates the `hmac-sha256:` prefix)."""
        if not isinstance(signature, str) or not signature:
            return False
        digest = hmac.new(self.key, _canonical(body).encode("utf-8"), hashlib.sha256)
        return hmac.compare_digest(digest.hexdigest(), signature)


def load_authority(path: Any) -> Optional[Authority]:
    """Load the authority key. Absent file -> None (no authority, so no verification).

    A file that EXISTS but is malformed raises: "the key is missing" and "the key is
    unreadable" are different facts, and only the first is a legitimate absence.
    """
    if path is None:
        return None
    p = Path(path)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AuthorityError(f"authority key file {p} is unreadable: {exc}") from None
    if not isinstance(data, dict):
        raise AuthorityError(f"authority key file {p} is not a JSON object")
    hexed = data.get("key_hex") or data.get("key")
    if not isinstance(hexed, str) or not hexed.strip():
        raise AuthorityError(f"authority key file {p} carries no key_hex")
    try:
        key = bytes.fromhex(hexed.strip())
    except ValueError:
        raise AuthorityError(f"authority key file {p}: key_hex is not hex") from None
    signer = data.get("signer_id")
    if not isinstance(signer, str) or not signer.strip():
        # Derive a stable name from the key's directory (`.anchor_authority` ->
        # `anchor-authority`) so a fixture key still names who signed.
        signer = "hmac:" + p.parent.name.strip(".").replace("_", "-")
    return Authority(key=key, signer_id=signer)


def verify_verdict(verdict: Any, authority: Optional[Authority]) -> Tuple[bool, str]:
    """Is this verdict's identity a signature by `authority` over this exact body?"""
    if authority is None:
        return False, (
            "no anchor authority: an anchored claim cannot be verified without key material "
            "outside the run directory"
        )
    if not isinstance(verdict, dict):
        return False, "verdict is not an object"
    identity = verdict.get("identity")
    if not isinstance(identity, dict):
        return False, "verdict carries no identity block"
    if identity.get("anchored") is not True:
        return False, (
            "identity.anchored is not true: the verdict does not claim an external signer, so "
            "it cannot be admitted as anchored"
        )
    body = {key: value for key, value in verdict.items() if key != "identity"}
    signature = identity.get("signature")
    if not authority.verify(body, signature):
        return False, (
            "identity.signature does not match: not an HMAC over this verdict body by "
            f"{authority.signer_id}. A digest of the body is not a signature, and a word "
            "that merely means 'signed' is not a signature at all"
        )
    signed_by = identity.get("signed_by")
    if isinstance(signed_by, str) and signed_by and signed_by != authority.signer_id:
        return False, (
            f"identity.signed_by is {signed_by!r} but the authority that signed is "
            f"{authority.signer_id!r}: a verdict may not name a different signer"
        )
    return True, f"signature verified against {authority.signer_id}"


def read_receipt(run_dir: Any) -> Optional[Dict[str, Any]]:
    """The run's anchor receipt, or None when the run was never anchored."""
    if run_dir is None:
        return None
    p = Path(run_dir) / RECEIPT_RELPATH
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def verify_receipt(receipt: Any, authority: Optional[Authority]) -> Tuple[bool, str]:
    """Verify the anchor receipt's signature AND that its duplicated fields agree."""
    if authority is None:
        return False, "no anchor authority: a receipt cannot be verified without key material"
    if not isinstance(receipt, dict):
        return False, "anchor receipt is not an object"
    subject = receipt.get("subject")
    if not isinstance(subject, dict):
        return False, "anchor receipt has no subject, so there is nothing to verify"
    if not authority.verify_bare(subject, receipt.get("signature")):
        return False, (
            "anchor signature does not cover this subject: the receipt's ledger_sha256, "
            "manifest_sha256, ledger_head, run_id or seq was altered after it was signed"
        )
    # The signature covers `subject`; the top level repeats two of its fields. An attacker
    # who rewrites the top-level copy leaves a receipt that verifies while claiming a
    # different head -- the "field spelled twice, compared never" hole.
    if receipt.get("ledger_head") != subject.get("ledger_head"):
        return False, (
            "anchor receipt's own ledger_head disagrees with the head its signature covers: "
            "the visible head was rewritten and the signature says otherwise"
        )
    if "seq" in receipt and receipt.get("seq") != subject.get("seq"):
        return False, "anchor receipt's own seq disagrees with the sequence its signature covers"
    return True, f"receipt verifies against {authority.signer_id} (seq {subject.get('seq')})"


def verify_receipt_binding(receipt: Any, run_dir: Any) -> Tuple[bool, str]:
    """Does the anchored subject describe the ledger bytes that are on disk now?"""
    if not isinstance(receipt, dict):
        return False, "no anchor receipt: there is nothing to bind the ledger to"
    subject = receipt.get("subject")
    if not isinstance(subject, dict):
        return False, "anchor receipt has no subject"
    ledger = Path(run_dir) / "ledger.jsonl"
    if not ledger.is_file():
        return False, f"the run has no ledger.jsonl at {ledger}"
    actual = hashlib.sha256(ledger.read_bytes()).hexdigest()
    recorded = subject.get("ledger_sha256")
    if recorded != actual:
        return False, (
            f"ledger bytes do not match the anchored subject.ledger_sha256: anchored "
            f"{recorded}, on disk {actual}. The ledger was extended or rewritten after "
            "anchoring"
        )
    return True, "ledger bytes match the anchored subject"
