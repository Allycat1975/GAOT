"""Admission control: what the harness is allowed to dispatch.

Invariant 9 of the PRD: **the harness may not mint work.** A WorkUnit exists because
Mycelium confirmed it (or a Guardian authorised it before dispatch). The service
therefore has no way to accept an inline manifest on a non-dry run unless every unit
in it carries a confirmed reference.

The registry file is the W2 seam. It is read-only input:

    {
      "workUnits": [
        {"id": "MYC-0001",
         "confirmed": true,
         "manifest_unit": { ...exactly the PRD §2.2 manifest entry... }}
      ]
    }

No file ⇒ empty registry ⇒ every non-dry run is refused with
``work_unit_not_confirmed``. That is the fail-closed default, not a bug.
"""

from __future__ import annotations

import json
import re
from pathlib import Path, PurePosixPath, PureWindowsPath

from .config import Settings

CONFIRMED_KEYS = ("confirmed_workunit_id", "mycelium_workunit_id", "myceliumWorkUnitId")
REQUIRED_UNIT_FIELDS = ("work_unit", "role", "boundary", "task", "output_file")

MAX_PATH_LEN = 400
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_PATH_SEPARATORS_RE = re.compile(r"[\\/]+")


class AdmissionError(Exception):
    """Raised with a machine code the API maps to a 4xx body."""

    def __init__(self, code: str, detail: str, status: int = 400, extra: dict | None = None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status = status
        self.extra = extra or {}


def load_registry(settings: Settings) -> dict:
    """Read the confirmed-WorkUnit registry. Absent or unreadable ⇒ empty + reason."""
    path = settings.confirmed_workunits_path
    if not path:
        return {"units": {}, "ok": True, "source": None,
                "note": "no registry configured; non-dry runs are refused"}
    path = Path(path)
    if not path.is_file():
        return {"units": {}, "ok": False, "source": str(path), "error": "registry file not found"}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"units": {}, "ok": False, "source": str(path), "error": f"unreadable: {exc}"}

    entries = data.get("workUnits") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        return {"units": {}, "ok": False, "source": str(path),
                "error": "registry must be a list or an object with workUnits[]"}

    units: dict[str, dict] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        unit_id = entry.get("id") or entry.get("workUnitId") or entry.get("work_unit_id")
        if not unit_id:
            continue
        units[str(unit_id)] = entry
    return {"units": units, "ok": True, "source": str(path)}


def _registry_unit_payload(entry: dict) -> dict | None:
    for key in ("manifest_unit", "unit", "manifest"):
        payload = entry.get(key)
        if isinstance(payload, dict):
            return payload
    return None


def _path_problems(raw: str, label: str, root: Path) -> list[str]:
    """Refuse a unit path the kernel would resolve outside the repo.

    ``runner.py`` does ``(GENESIS_ROOT / boundary).resolve()`` and then
    ``boundary.mkdir(parents=True, exist_ok=True)`` **before** its dry-run branch, so
    an absolute ``boundary`` (``C:/Windows/System32``) is created by a run that was
    only meant to wire itself up. Path composition alone cannot stop that: the string
    has to be constrained here, before any dispatch, to a relative path that resolves
    inside the repo root.
    """
    if not raw or not raw.strip():
        return [f"{label} must be a non-empty string"]
    problems: list[str] = []
    if "\x00" in raw:
        return [f"{label} must not contain NUL bytes"]
    if len(raw) > MAX_PATH_LEN:
        problems.append(f"{label} is longer than {MAX_PATH_LEN} characters")
        return problems
    if (raw.startswith(("/", "\\")) or _WINDOWS_DRIVE_RE.match(raw)
            or Path(raw).is_absolute() or PureWindowsPath(raw).is_absolute()):
        return [f"{label} must be a relative path inside the repo root, not an absolute "
                f"path or a drive letter: {raw!r}"]
    segments = [part for part in _PATH_SEPARATORS_RE.split(raw) if part not in ("", ".")]
    if any(part == ".." for part in segments) or ".." in PurePosixPath(raw.replace("\\", "/")).parts:
        return [f"{label} must not contain '..' segments: {raw!r}"]
    if any(":" in part for part in segments):
        # "docs/x.md::$DATA" is an NTFS alternate data stream, not a file in the boundary.
        return [f"{label} must not contain ':' inside a path segment: {raw!r}"]
    if not segments:
        # "." — the repo root. Allowed for a boundary (a repo-wide unit), never for a file.
        return problems
    resolved_root = root.resolve()
    try:
        candidate = (resolved_root / Path(*segments)).resolve()
    except OSError as exc:  # unstatable path: refuse rather than guess
        return [f"{label} could not be resolved: {exc}"]
    if resolved_root != candidate and resolved_root not in candidate.parents:
        problems.append(f"{label} must resolve inside {resolved_root}: {raw!r}")
    return problems


def resolved_unit_path(root: Path, raw: str) -> Path:
    """The path the kernel itself would compute, for comparisons in this module."""
    segments = [part for part in _PATH_SEPARATORS_RE.split(raw) if part not in ("", ".")]
    return (root.resolve() / Path(*segments)).resolve()


def validate_manifest(manifest: object, settings: Settings | None = None) -> list[str]:
    """Structural problems, plus any unit path that could escape the repo root.

    ``boundary`` and ``output_file`` are validated here because admission is the last
    place that runs before the kernel touches the filesystem. A manifest whose paths
    are unsafe is refused whole — never trimmed to the units that look fine.
    """
    problems: list[str] = []
    if not isinstance(manifest, dict):
        return ["manifest must be a JSON object"]
    units = manifest.get("units")
    if not isinstance(units, list) or not units:
        problems.append("manifest.units must be a non-empty list")
        return problems
    root = settings.repo_root if settings is not None else _default_repo_root()
    seen: set[str] = set()
    for index, unit in enumerate(units):
        if not isinstance(unit, dict):
            problems.append(f"units[{index}] must be an object")
            continue
        for field in REQUIRED_UNIT_FIELDS:
            if not isinstance(unit.get(field), str) or not unit.get(field).strip():
                problems.append(f"units[{index}].{field} must be a non-empty string")
        unit_id = unit.get("work_unit")
        if isinstance(unit_id, str):
            if unit_id in seen:
                problems.append(f"duplicate work_unit {unit_id!r}")
            seen.add(unit_id)

        boundary = unit.get("boundary")
        output = unit.get("output_file")
        boundary_ok = isinstance(boundary, str) and bool(boundary.strip())
        output_ok = isinstance(output, str) and bool(output.strip())
        if boundary_ok:
            problems.extend(_path_problems(boundary, f"units[{index}].boundary", root))
        if output_ok:
            problems.extend(_path_problems(output, f"units[{index}].output_file", root))
        if boundary_ok and output_ok:
            # runner.py refuses to write outside the boundary and treats the artifact as
            # absent when it is not inside it; refuse now, while nothing is dispatched.
            boundary_path = resolved_unit_path(root, boundary)
            output_path = resolved_unit_path(root, output)
            if boundary_path != output_path and boundary_path not in output_path.parents:
                problems.append(
                    f"units[{index}].output_file must resolve inside units[{index}].boundary "
                    f"({boundary!r}): {output!r}"
                )
    return problems


def _default_repo_root() -> Path:
    from .config import REPO_ROOT

    return REPO_ROOT


def resolve_request(settings: Settings, *, manifest: dict | str | None,
                    work_unit_ids: list[str] | None, dry_run: bool) -> dict:
    """Turn a POST /v1/runs body into a concrete manifest.

    Returns {"manifest": dict, "confirmedRefs": [...], "registry": {...}}.
    Raises AdmissionError for anything that would mint work or dispatch junk.
    """
    if manifest is not None and work_unit_ids:
        raise AdmissionError(
            "manifest_and_workunitids_both_supplied",
            "supply either `manifest` or `workUnitIds`, not both",
        )
    registry = load_registry(settings)

    if work_unit_ids:
        return _resolve_from_registry(settings, registry, work_unit_ids, dry_run)

    if manifest is None:
        raise AdmissionError("manifest_required", "body must contain `manifest` or `workUnitIds`",
                             status=422)

    if isinstance(manifest, str):
        resolved = resolve_manifest_path(settings, manifest)
        try:
            parsed = json.loads(resolved.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise AdmissionError("manifest_unreadable", f"{resolved}: {exc}") from exc
        origin = {"type": "path", "path": str(resolved)}
    else:
        parsed = manifest
        origin = {"type": "inline"}

    problems = validate_manifest(parsed, settings)
    if problems:
        raise AdmissionError("invalid_manifest", "; ".join(problems), status=422,
                             extra={"problems": problems})

    return admit_manifest(settings, parsed, dry_run=dry_run, origin=origin, registry=registry)


def admit_manifest(settings: Settings, manifest: dict, *, dry_run: bool,
                   origin: dict | None = None, registry: dict | None = None) -> dict:
    """The admission decision for one concrete manifest.

    One function for both entry points on purpose. A resume re-dispatches units
    exactly like a start does, so it must be admitted exactly like one: invariant 9
    ("the harness may not mint work") does not weaken because the run already has a
    directory. A recorded dry run resumed as a real one is refused by the caller —
    admission here is the second gate, not the first.

    Never mutates ``manifest``.
    """
    problems = validate_manifest(manifest, settings)
    if problems:
        raise AdmissionError("invalid_manifest", "; ".join(problems), status=422,
                             extra={"problems": problems})

    registry = registry if registry is not None else load_registry(settings)
    refs = [_confirmed_ref(unit) for unit in manifest["units"]]
    missing = [unit["work_unit"] for unit, ref in zip(manifest["units"], refs) if not ref]
    if not dry_run:
        _assert_confirmed(registry, refs, missing)

    return {
        "manifest": manifest,
        "origin": origin or {"type": "inline"},
        "confirmedRefs": refs,
        "registry": {k: v for k, v in registry.items() if k != "units"},
    }


def _confirmed_ref(unit: dict) -> str | None:
    for key in CONFIRMED_KEYS:
        value = unit.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _assert_confirmed(registry: dict, refs: list, missing: list) -> None:
    known = registry["units"]
    unconfirmed = [ref for ref in refs if ref and ref not in known]
    if missing or unconfirmed:
        detail = (
            "every dispatched unit must trace to a confirmed Mycelium WorkUnit; "
            "the harness may not mint work"
        )
        raise AdmissionError(
            "work_unit_not_confirmed",
            detail,
            status=409,
            extra={
                "unitsWithoutConfirmedReference": missing,
                "referencesNotInRegistry": unconfirmed,
                "registrySource": registry.get("source"),
                "registryConfigured": registry.get("source") is not None,
                "remedy": "run with dryRun:true, or supply confirmed WorkUnit ids from the registry",
            },
        )
    # A reference that exists but is not confirmed is still a refusal.
    rejected = [ref for ref in refs if ref and known[ref].get("confirmed") is not True]
    if rejected:
        raise AdmissionError(
            "work_unit_not_confirmed",
            "the referenced WorkUnit is present but not confirmed",
            status=409,
            extra={"unitsNotConfirmed": rejected, "registrySource": registry.get("source")},
        )


def _resolve_from_registry(settings: Settings, registry: dict, work_unit_ids: list[str],
                           dry_run: bool) -> dict:
    if not isinstance(work_unit_ids, list) or not all(isinstance(u, str) for u in work_unit_ids):
        raise AdmissionError("invalid_workunitids", "workUnitIds must be a list of strings",
                             status=422)
    known = registry["units"]
    unknown = [unit_id for unit_id in work_unit_ids if unit_id not in known]
    if unknown:
        # Refuse; never invent a unit to satisfy a request.
        raise AdmissionError(
            "work_unit_not_confirmed",
            "no confirmed WorkUnit for: " + ", ".join(unknown),
            status=409,
            extra={"unknownWorkUnitIds": unknown, "registrySource": registry.get("source")},
        )
    if not dry_run:
        not_confirmed = [u for u in work_unit_ids if known[u].get("confirmed") is not True]
        if not_confirmed:
            raise AdmissionError(
                "work_unit_not_confirmed",
                "the referenced WorkUnit is present but not confirmed",
                status=409,
                extra={"unitsNotConfirmed": not_confirmed, "registrySource": registry.get("source")},
            )

    units = []
    for unit_id in work_unit_ids:
        payload = _registry_unit_payload(known[unit_id])
        if payload is None:
            raise AdmissionError(
                "registry_entry_incomplete",
                f"registry entry {unit_id!r} carries no manifest_unit; the service will not invent one",
                status=409,
            )
        unit = dict(payload)
        unit.setdefault("confirmed_workunit_id", unit_id)
        units.append(unit)
    manifest = {"units": units}
    return admit_manifest(settings, manifest, dry_run=dry_run,
                          origin={"type": "registry", "workUnitIds": work_unit_ids},
                          registry=registry)


def resolve_manifest_path(settings: Settings, raw: str) -> Path:
    """Resolve a string manifest, refusing anything outside the manifest root."""
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        candidate = settings.manifest_root / candidate
    try:
        resolved = candidate.resolve()
    except OSError as exc:
        raise AdmissionError("manifest_unreadable", f"{raw}: {exc}") from exc
    root = settings.manifest_root.resolve()
    if root != resolved and root not in resolved.parents:
        raise AdmissionError(
            "manifest_path_refused",
            f"manifest path must resolve inside {root}",
            status=403,
        )
    if not resolved.is_file():
        raise AdmissionError("manifest_unreadable", f"{resolved} is not a file")
    if resolved.stat().st_size > settings.max_manifest_bytes:
        raise AdmissionError("manifest_too_large", f"manifest exceeds {settings.max_manifest_bytes} bytes")
    return resolved
