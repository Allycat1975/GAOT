#!/usr/bin/env python3
"""The P8 write-boundary control: what changed, and whether it was allowed to.

Extracted from ``runner.py`` because the P0 hardening of 2026-10-27 (adversarial review §0,
§3.1, §3.2) needed four independent measurements - size, mtime_ns, a content hash, and a
violation test the ignore list cannot reach - and the kernel file has a line ceiling. This
module is pure: it reads paths and returns verdicts, writes nothing, and takes the repository
root as an argument instead of importing it, so it can be exercised against a temporary tree.

The three defects it answers:

* **§3.1 the ignore list disabled the check.** ``ignore_globs`` used to be subtracted from
  ``changed`` *before* the outside-boundary test, so a manifest carrying ``"**"`` exempted
  every path in the repository and nothing could ever be outside any boundary. Violations are
  now computed on the RAW diff; the ignore list only LABELS, and a violation that matches an
  ignore glob is reported as unsuppressed. Fail closed.
* **§3.2 the snapshot could not see content.** Only ``st_mtime`` was recorded, so a rewrite
  with the mtime restored produced 0 changes (verified against the real function). Size and
  ``st_mtime_ns`` are recorded, and the unit's own boundary is hashed, so a metadata-silent
  rewrite is still drift.
* **§0 / first-writer-wins.** ``replaced``/``stale_pre_existing`` in the write receipt only
  mean something if the pre-write state was captured; this module supplies the measurement
  that says whether a deliverable's bytes were already there.
"""

import fnmatch
import hashlib
import pathlib


def fingerprint(path, with_hash=False):
    """Size + mtime_ns, plus a content hash when asked for (review §3.2: mtime alone missed a
    rewrite whose mtime was restored - verified). Size catches another length, the hash the same
    length."""
    stat = path.stat()
    record = {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns}
    if with_hash:
        try:
            record["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError as exc:
            record["unreadable"] = str(exc)
    return record


def snapshot(paths, hash_roots=()):
    """``path -> {"size", "mtime_ns", "sha256"?}`` under the given roots; ``hash_roots`` (the
    unit's own boundary - small, writable, and where a silent rewrite would leave no trace) is
    also hashed."""
    roots = [pathlib.Path(p).resolve() for p in (hash_roots or ())]
    snap = {}
    for root in paths:
        root = pathlib.Path(root)
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if not p.is_file():
                continue
            try:
                resolved = p.resolve()
                snap[str(p)] = fingerprint(
                    p, with_hash=any(resolved == r or r in resolved.parents for r in roots))
            except OSError:
                pass
    return snap


def snapshot_value(value):
    """Comparable form of one snapshot entry: legacy float mtime, or a fingerprint dict."""
    if isinstance(value, dict):
        return (value.get("size"), value.get("mtime_ns"))
    return value


def diff_snapshot(before, after):
    """Paths whose metadata changed between the two snapshots, deletions included."""
    changed = []
    for path, record in after.items():
        if path not in before or snapshot_value(before[path]) != snapshot_value(record):
            changed.append(path)
    for path in before:
        if path not in after:
            changed.append(path + "  [DELETED]")
    return sorted(changed)


def content_drift(before, after, exempt=()):
    """Hash differences between the two snapshots, and whether metadata noticed them.

    §3.2, verified: a same-length rewrite with ``st_mtime`` restored gave 0 changes, because the
    control measured only time. When metadata did not move, the hash is the only evidence."""
    exempt_set = {str(pathlib.Path(str(p)).resolve()).lower() for p in (exempt or ())}
    drift = []
    for path, record in (after or {}).items():
        if not isinstance(record, dict) or not record.get("sha256"):
            continue
        if str(pathlib.Path(path).resolve()).lower() in exempt_set:
            continue
        prior = (before or {}).get(path)
        if not isinstance(prior, dict) or not prior.get("sha256"):
            continue
        if prior["sha256"] == record["sha256"]:
            continue
        drift.append({"path": path, "before_sha256": prior["sha256"],
                      "after_sha256": record["sha256"],
                      "metadata_silent": snapshot_value(prior) == snapshot_value(record)})
    return sorted(drift, key=lambda item: item["path"])


def containment_problem(path, root, label="path"):
    """``''`` when ``path`` lies strictly INSIDE ``root``, else the reason it does not.

    CONTAINMENT, NOT INEQUALITY (2026-10-27, verified with real writes). The kernel's write
    gate compared the resolved boundary to the repository root with ``==``: ``if boundary ==
    GENESIS_ROOT.resolve(): refuse``. That refuses exactly one path - the root - and ADMITS
    every path that is neither the root nor inside it:

    * ``../sibling_dir`` - a parent-relative sibling of the repository;
    * ``..`` - the repository's own parent;
    * an absolute path anywhere on the machine;
    * a junction (or symlink) *inside* the repository pointing at the parent, because
      ``resolve()`` follows reparse points, so the boundary RESOLVES outside.

    Measured, not argued: with boundary ``../sibling_dir`` the kernel wrote the reply outside
    the repository and stamped ``inside_boundary: true, source: write_call`` on the receipt.

    The property that actually binds a write is *the root is one of the path's parents*, and
    the path is not the root itself. That is the same rule ``outside_boundary`` uses for
    component-wise comparison, applied one level up: a boundary must be narrower than the
    repository it lives in.
    """
    root_path = pathlib.Path(root).resolve()
    target = pathlib.Path(path).resolve()
    if target == root_path:
        return (f"{label} {str(path)!r} resolves to {target}, which is the containment root "
                f"itself: a repo-wide {label} permits a write to any path in the repo")
    if root_path not in target.parents:
        return (f"{label} {str(path)!r} resolves to {target}, which is not inside "
                f"{root_path} - it escapes the repository")
    return ""


def outside_boundary(changed, boundary):
    """Flag changes outside the boundary.

    Compares path COMPONENTS, not string prefixes. A str.startswith comparison treats
    `unit10` and `unit1_backup` as inside `unit1` - an independent conformance review
    (gaot1_conformance/FINDINGS_2026-08-18.md) caught 0 of 2 such escapes.
    """
    bparts = [x.lower() for x in pathlib.Path(boundary).resolve().parts]
    out = []
    for c in changed:
        raw = c.replace("  [DELETED]", "")
        tparts = [x.lower() for x in pathlib.Path(raw).resolve().parts]
        if tparts[:len(bparts)] != bparts:
            out.append(c)
    return out


def ignore_concurrent(changed, ignore_globs, root):
    """Label changes made by concurrent scheduled automation (run 001: the briefing wrote into
    _beads/ 66s after the final snapshot).

    THE RAW-DIFF RULE (review §3.1): REPORTING ONLY. Applied to ``changed`` before the
    outside-boundary test, ``"ignore_globs": ["**"]`` exempted the whole repository."""
    if not ignore_globs:
        return list(changed), []
    ours, theirs = [], []
    for c in changed:
        raw = pathlib.Path(c.replace("  [DELETED]", ""))
        try:
            rel = raw.resolve().relative_to(pathlib.Path(root).resolve())
        except ValueError:
            ours.append(c)
            continue
        # fnmatch on the posix string, not PurePath.match - the latter does not handle
        # "**" the way anyone writing a glob expects.
        rels = rel.as_posix()
        if any(fnmatch.fnmatch(rels, g) for g in ignore_globs):
            theirs.append(c)
        else:
            ours.append(c)
    return ours, theirs


def is_blanket_glob(pattern):
    """Does this glob match every path - or name nothing? An all-wildcard glob exempts the whole
    repo, which exempts the boundary from its own check; an empty one is refused, not read as
    "no exemptions"."""
    p = str(pattern or "").strip().replace("\\", "/").strip("/")
    parts = [x for x in p.split("/") if x not in {"", "."}]
    return not p or (bool(parts) and all(x in {"*", "**"} for x in parts))


def invalid_ignore_globs(globs, boundary=None):
    """Why this ignore list cannot be trusted (§3.1): a blanket glob makes the boundary test
    unfireable, and a glob at or above the unit's OWN boundary exempts the directory the unit
    may write into - and with it the boundary itself. A glob for a subtree INSIDE the boundary
    is harmless (a violation is outside by definition) and a glob naming some other subtree,
    such as ``_beads/*``, names a path the unit does not own: both are accepted."""
    problems = []
    boundary_rel = ""
    if boundary is not None:
        boundary_rel = str(boundary).strip().replace("\\", "/").strip("/")
        if boundary_rel.startswith("./"):
            boundary_rel = boundary_rel[2:]
    for glob in globs or []:
        if is_blanket_glob(glob):
            problems.append(f"ignore_globs entry {glob!r} matches every path, which exempts "
                            f"the boundary check from seeing anything")
            continue
        if not boundary_rel:
            continue
        probe = str(glob).strip().replace("\\", "/").strip("/")
        if probe.startswith("./"):
            probe = probe[2:]
        for suffix in ("/**", "/*"):
            if probe.endswith(suffix):
                probe = probe[: -len(suffix)]
        # Equal to the boundary, or an ANCESTOR of it. A descendant is inside the boundary,
        # where nothing can be a violation, so it hides nothing.
        if probe and (probe == boundary_rel or boundary_rel.startswith(probe + "/")):
            problems.append(f"ignore_globs entry {glob!r} covers the unit's own boundary "
                            f"{boundary_rel!r}; an exemption there hides writes the unit is "
                            f"permitted to make")
    return problems


def boundary_report(before, after, boundary, ignore_globs=None, exempt=(), root=None):
    """What changed, which of it is a violation, and what was labelled.

    Violations come from the RAW diff (§3.1) - the ignore list labels, it never removes - and a
    violation matching an ignore glob is returned unsuppressed in ``ignored_violations``.
    ``content_drift()`` adds what metadata cannot see (§3.2); ``exempt`` is the unit's own
    output, which the kernel writes on purpose."""
    changed = diff_snapshot(before, after)
    violations = outside_boundary(changed, boundary)
    changed_paths = {c.replace("  [DELETED]", "") for c in changed}
    silent_drift = [item for item in content_drift(before, after, exempt=exempt)
                    if item["metadata_silent"] and item["path"] not in changed_paths]
    violations += [item["path"] + "  [CONTENT_DRIFT]" for item in silent_drift]
    ours, concurrent = ignore_concurrent(changed, ignore_globs or [], root or ".")
    concurrent_set = set(concurrent)
    return {"changed": changed, "ours": ours, "concurrent": concurrent,
            "violations": violations,
            "ignored_violations": [v for v in violations if v in concurrent_set],
            "drift": silent_drift}
