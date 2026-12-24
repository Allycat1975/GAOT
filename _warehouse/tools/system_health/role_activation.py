"""Runtime role/avatar activation contract.

An avatar is the runtime identity surface; a role is the bounded authority package it may use.
"BE the role" means the runtime may claim that identity only after an ACTIVE marker binds the
session to the avatar, role package, owner, scope, authority, and package hash. Every governed
message and packet carries the same marker. NEUTRAL sessions may observe or coordinate, but cannot
exercise avatar authority; a marker cannot be switched or silently inferred mid-session.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _marker_hash(marker: dict[str, Any]) -> str:
    payload = {key: value for key, value in marker.items() if key != "marker_hash"}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def neutral_marker(session_id: str) -> dict[str, Any]:
    if not session_id.strip():
        raise ValueError("session_id is required")
    marker = {"marker_version": 1, "state": "NEUTRAL", "session_id": session_id,
              "avatar_id": None, "role_id": None, "owner": None, "scope": None,
              "authority": None, "package_hash": None, "activated_at": None}
    return {**marker, "marker_hash": _marker_hash(marker)}


def activate_role(*, session_id: str, avatar_id: str, role_id: str, owner: str, scope: str,
                  authority: str, package_hash: str) -> dict[str, Any]:
    fields = {"session_id": session_id, "avatar_id": avatar_id, "role_id": role_id,
              "owner": owner, "scope": scope, "authority": authority, "package_hash": package_hash}
    missing = [name for name, value in fields.items() if not str(value).strip()]
    if missing:
        raise ValueError("missing role activation field(s): " + ", ".join(missing))
    marker = {"marker_version": 1, "state": "ACTIVE", **fields, "activated_at": _now()}
    return {**marker, "marker_hash": _marker_hash(marker)}


def assert_role_continuity(marker: dict[str, Any], avatar_id: str, role_id: str) -> dict[str, Any]:
    if marker.get("state") != "ACTIVE":
        raise PermissionError("explicit role activation is required before avatar authority is used")
    if marker.get("avatar_id") != avatar_id or marker.get("role_id") != role_id:
        raise PermissionError("active session cannot switch roles")
    if marker.get("marker_hash") != _marker_hash(marker):
        raise PermissionError("role activation marker integrity check failed")
    return marker
