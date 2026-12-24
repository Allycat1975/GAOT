"""Counterfactual ground truth for evidence selection.

WHY THIS EXISTS
---------------
83 shadow records carry no answer key, so no evidence classifier can be scored against them.
Correctness for evidence selection is therefore DEFINED BY EXPERIMENT, not by opinion:

    a file MATTERS if the stage produces a contract-valid artefact WITH it
    and FAILS to produce one WITHOUT it.

HOW IT IS MEASURED WITHOUT TOUCHING THE KERNEL
----------------------------------------------
``_warehouse/tools/gaot1/runner.py`` is read-only. Every variant here is a manifest whose unit
dict is byte-identical to the planner's unit except for two fields:

    boundary      -> a MATERIALISED COPY of the unit's input directory holding exactly the
                     chosen subset (kernel evidence collection is ``boundary.rglob``)
    output_file   -> the same relative path, inside that copy (the kernel refuses to write
                     outside the boundary, so the artefact has to land in the copy)

Everything else - task, role, avatar, worker, definition_of_done, max_tokens - is copied, and
``tests/test_counterfactual.py`` asserts that nothing else moved.

WHY THE COPY LIVES UNDER ``FOREST/ip_pipeline/runs/_cf/``
---------------------------------------------------------
``routing_registry.route_path`` derives the dispatching OWNER from the boundary path. A copy under
``_warehouse/...`` resolves to ``ceo_genesis_holdings`` instead of ``ceo_platform_web3``, which
would make every variant a ``control_mismatch`` against ``expected_owner`` and measure the router
rather than the evidence. The copy is therefore placed under the same ``FOREST/`` prefix as the
real unit, and :func:`assert_route_preserved` REFUSES to write a variant whose resolved owner
differs from the original's. That check is the guard; the path choice is not a guess.
"""
from __future__ import annotations

import copy
import json
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Mapping, Sequence

GENESIS_ROOT = Path(__file__).resolve().parents[4]
for _p in (GENESIS_ROOT, GENESIS_ROOT / "_warehouse" / "tools" / "system_health"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

#: Where variant boundaries are materialised, repo-relative. Inside the workflow prefix on purpose:
#: the owner route is a function of the path (see module docstring).
EXPERIMENT_ROOT_REL = "FOREST/ip_pipeline/runs/_cf"

#: Kernel cap on how many files one unit may see. The variant set is capped to the same order so a
#: variant cannot silently exceed what a real dispatch could read.
ADD_ONE_CAP = 4
SINGLE_CAP = 3

_ID_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def posix(value: str | Path) -> str:
    return PurePosixPath(str(value).replace("\\", "/")).as_posix()


def slug(value: str, limit: int = 44) -> str:
    text = _ID_SAFE.sub("-", posix(value)).strip("-")
    return text[:limit] or "file"


def route_owner_for(boundary_rel: str) -> dict[str, Any]:
    """The registry's verdict for a boundary path. Imported lazily: it needs GENESIS_ROOT."""
    from routing_registry import route_path  # noqa: PLC0415  (path set above)

    return route_path(GENESIS_ROOT, boundary_rel)


def assert_route_preserved(original_boundary: str, variant_boundary: str) -> None:
    """Refuse a variant whose boundary would route to a different owner than the real unit."""
    original = route_owner_for(original_boundary)
    variant = route_owner_for(variant_boundary)
    if original.get("owner") != variant.get("owner"):
        raise RuntimeError(
            f"variant boundary {variant_boundary!r} routes to owner {variant.get('owner')!r} "
            f"({variant.get('matched_rule')}) but the real boundary {original_boundary!r} routes "
            f"to {original.get('owner')!r}; the variant would measure the router, not the evidence")


# --------------------------------------------------------------------------- reading the unit


def load_manifest(manifest_path: str | Path) -> dict[str, Any]:
    return json.loads(Path(manifest_path).read_text(encoding="utf-8"))


def load_unit(manifest_path: str | Path, work_unit: str) -> dict[str, Any]:
    manifest = load_manifest(manifest_path)
    for unit in manifest.get("units") or []:
        if unit.get("work_unit") == work_unit:
            return copy.deepcopy(unit)
    raise KeyError(f"{work_unit} is not in {manifest_path}")


def output_rel_inside_boundary(unit: Mapping[str, Any]) -> str:
    """The artefact path relative to the boundary, so the copy can reproduce it exactly."""
    boundary = posix(unit["boundary"]).rstrip("/")
    output = posix(unit["output_file"])
    if not output.startswith(boundary + "/"):
        raise ValueError(
            f"{unit['work_unit']}: output_file {output!r} is not inside boundary {boundary!r}; "
            f"the kernel would refuse the write, so no variant can be built from it")
    return output[len(boundary) + 1:]


def boundary_files(unit: Mapping[str, Any], root: Path | None = None) -> list[str]:
    """Every file the kernel would see, boundary-relative, forward slashes, own output excluded.

    Own output is excluded because ``_write_unit_evidence`` excludes it too (``own_output_paths``);
    including it in a variant would be a different experiment - a self-contamination one.
    """
    root = Path(root or GENESIS_ROOT)
    boundary = root / posix(unit["boundary"])
    own = {posix(output_rel_inside_boundary(unit))}
    if not boundary.exists():
        return []
    files = []
    for path in boundary.rglob("*"):
        if not path.is_file() or ".git" in path.parts:
            continue
        rel = posix(path.relative_to(boundary))
        if rel in own:
            continue
        files.append(rel)
    return sorted(files, key=str.lower)


# --------------------------------------------------------------------------- variant record


@dataclass
class Variant:
    variant_id: str
    kind: str
    unit: str
    files_included: list[str]
    files_excluded: list[str]
    boundary_rel: str
    output_file_rel: str
    run_id: str
    variant_dir: str
    manifest_path: str
    notes: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "variant_id": self.variant_id, "kind": self.kind, "unit": self.unit,
            "files_included": list(self.files_included),
            "files_excluded": list(self.files_excluded),
            "boundary": self.boundary_rel, "output_file": self.output_file_rel,
            "run_id": self.run_id, "variant_dir": self.variant_dir,
            "manifest_path": self.manifest_path, "notes": list(self.notes),
            "aliases": list(self.aliases),
        }


def _unique(seq: Iterable[str]) -> list[str]:
    seen, out = set(), []
    for item in seq:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def plan_variants(unit: Mapping[str, Any], *, candidates: Sequence[str],
                  planner_set: Sequence[str] | None = None,
                  add_pool: Sequence[str] = (),
                  rank_order: Sequence[str] | None = None,
                  add_cap: int = ADD_ONE_CAP, single_cap: int = SINGLE_CAP,
                  named_sets: Sequence[Mapping[str, Any]] = (),
                  loo_files: Sequence[str] | None = None) -> list[dict[str, Any]]:
    """The variant PLAN - no files written, no manifests. Pure, so it is testable.

    (a) FULL     the planner's actual set (default: every candidate the boundary offers)
    (b) NAMED    explicitly declared sets, e.g. MINIMAL = exactly the files a first experiment
                 called necessary. These are the sets the decisive experiment exists to test.
    (c) LOO      leave-one-out for each file in FULL (``loo_files`` narrows it to named files)
    (d) ADD      add-one for files NOT in FULL (capped, ordered by JEV rank when supplied)
    (e) EMPTY    no evidence at all - the floor
    (f) SINGLE   the top ``single_cap`` files of FULL by JEV rank, one file each
    """
    universe = _unique([posix(c) for c in candidates])
    full = _unique([posix(c) for c in (planner_set if planner_set is not None else universe)])
    for name in full:
        if name not in universe:
            raise ValueError(f"planner set names {name!r}, which is not a candidate in the boundary")
    outside = _unique([posix(c) for c in list(universe) + list(add_pool) if posix(c) not in full])
    loo_targets = ([posix(f) for f in loo_files] if loo_files is not None
                   else sorted(full, key=str.lower))
    for name in loo_targets:
        if name not in full:
            raise ValueError(f"loo_files names {name!r}, which is not in the planner set")


    def order(pool: Sequence[str]) -> list[str]:
        if not rank_order:
            return list(pool)
        rank_index = {posix(name): i for i, name in enumerate(rank_order)}
        return sorted(pool, key=lambda name: (rank_index.get(name, 10**6), name.lower()))

    plan: list[dict[str, Any]] = []
    seen: dict[frozenset[str], str] = {}

    def add(kind: str, files: Sequence[str], preferred_id: str, note: str = "") -> None:
        key = frozenset(posix(f) for f in files)
        if key in seen:
            for row in plan:
                if row["variant_id"] == seen[key]:
                    row["aliases"].append(preferred_id)
                    if note:
                        row["notes"].append(f"{preferred_id}: {note}")
            return
        variant_id = preferred_id
        seen[key] = variant_id
        plan.append({"variant_id": variant_id, "kind": kind, "files": sorted(files, key=str.lower),
                     "files_excluded": [f for f in universe if f not in key],
                     "notes": [note] if note else [], "aliases": []})

    add("full", full, "FULL", "the planner's actual set")
    add("empty", [], "EMPTY", "no evidence at all")
    for entry in named_sets:
        files = [posix(f) for f in entry["files"]]
        unknown = [f for f in files if f not in universe]
        if unknown:
            raise ValueError(f"named set {entry['variant_id']} names {unknown!r}, "
                             f"which are not candidates in the boundary")
        add(str(entry.get("kind") or "named"), files, str(entry["variant_id"]),
            str(entry.get("note") or ""))
    for index, name in enumerate(loo_targets, start=1):
        note = "" if len(full) > 1 else "FULL holds one file, so its leave-one-out IS the empty set"
        add("loo", [f for f in full if f != name], f"LOO-{index:02d}-{slug(name)}",
            note or f"without {name}")
    for index, name in enumerate(order(outside)[:add_cap], start=1):
        add("add", list(full) + [name], f"ADD-{index:02d}-{slug(name)}", f"FULL plus {name}")
    for index, name in enumerate(order(full)[:single_cap], start=1):
        add("single", [name], f"SINGLE-{index:02d}-{slug(name)}", f"only {name}")
    return plan


# --------------------------------------------------------------------------- materialising


def materialise_files(source_boundary: Path, files: Sequence[str], dest_boundary: Path) -> list[str]:
    """Copy exactly ``files`` from the source boundary into the destination, same relative paths.

    Nothing else is copied: the subset IS the treatment. Every copy is left on disk so a variant
    can be inspected after the fact.
    """
    if dest_boundary.exists():
        shutil.rmtree(dest_boundary)
    dest_boundary.mkdir(parents=True, exist_ok=True)
    written = []
    for rel in files:
        source = source_boundary / rel
        if not source.is_file():
            raise FileNotFoundError(f"candidate {rel!r} is not a file under {source_boundary}")
        target = dest_boundary / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        written.append(rel)
    return written


def build_variant_manifest(base_manifest: Mapping[str, Any], unit: Mapping[str, Any], *,
                           variant_id: str, kind: str, files: Sequence[str],
                           experiment_id: str, root: Path | None = None,
                           notes: Sequence[str] = ()) -> dict[str, Any]:
    """Write the copy + the manifest for one variant, and describe it.

    The unit dict differs from the original in exactly two keys: ``boundary`` and ``output_file``.
    """
    root = Path(root or GENESIS_ROOT)
    original_boundary = posix(unit["boundary"])
    out_rel = output_rel_inside_boundary(unit)
    variant_dir_rel = f"{EXPERIMENT_ROOT_REL}/{experiment_id}/{variant_id}"
    # The EVIDENCE lives one level below the variant dir: the manifest and the run log must never
    # sit inside the boundary, or the kernel's rglob would hand the worker the experiment's own
    # description of itself as evidence.
    boundary_rel = f"{variant_dir_rel}/boundary"
    assert_route_preserved(original_boundary, boundary_rel)

    materialise_files(root / original_boundary, files, root / boundary_rel)

    variant_unit = copy.deepcopy(dict(unit))
    variant_unit["boundary"] = boundary_rel
    variant_unit["output_file"] = f"{boundary_rel}/{out_rel}"

    run_id = _ID_SAFE.sub("-", f"cf-{experiment_id}-{variant_id}")[:70]
    manifest = {
        "run_name": f"{base_manifest.get('run_name', 'CF')}-CF-{variant_id}",
        "workflow_run_id": base_manifest.get("workflow_run_id"),
        "description": (
            f"Counterfactual variant {variant_id} ({kind}) of {unit['work_unit']} from "
            f"{base_manifest.get('run_name')}. Unit dict is byte-identical to the original except "
            f"`boundary` and `output_file`, which point at this variant's materialised copy of the "
            f"unit's input directory. files_included={list(files)}"),
        # Only the copy is watched: a variant must not report changes to the real run tree.
        "watch_roots": [boundary_rel],
        "ignore_globs": list(base_manifest.get("ignore_globs") or []),
        "units": [variant_unit],
    }
    manifest_path = root / variant_dir_rel / "variant_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (root / variant_dir_rel / "variant.json").write_text(json.dumps({
        "variant_id": variant_id, "kind": kind, "unit": unit["work_unit"],
        "files_included": list(files), "notes": list(notes),
        "source_boundary": original_boundary, "source_manifest_unit": dict(unit),
    }, indent=2), encoding="utf-8")

    return Variant(
        variant_id=variant_id, kind=kind, unit=str(unit["work_unit"]),
        files_included=list(files),
        files_excluded=[],  # filled by build_experiment, which knows the universe
        boundary_rel=boundary_rel, output_file_rel=variant_unit["output_file"], run_id=run_id,
        variant_dir=variant_dir_rel, manifest_path=posix(manifest_path.relative_to(root)),
        notes=list(notes),
    ).to_dict()


def build_experiment(manifest_path: str | Path, work_unit: str, experiment_id: str, *,
                     planner_set: Sequence[str] | None = None,
                     add_pool: Sequence[str] = (), rank_order: Sequence[str] | None = None,
                     max_candidates: int | None = None,
                     named_sets: Sequence[Mapping[str, Any]] = (),
                     loo_files: Sequence[str] | None = None,
                     add_cap: int = ADD_ONE_CAP, single_cap: int = SINGLE_CAP,
                     root: Path | None = None) -> dict[str, Any]:
    """Materialise the whole variant set for ONE unit and write ``variants.json``."""
    root = Path(root or GENESIS_ROOT)
    base = load_manifest(manifest_path)
    unit = load_unit(manifest_path, work_unit)
    candidates = boundary_files(unit, root)
    if max_candidates is not None and max_candidates > 0:
        # Shrink deterministically: smallest files first is NOT used (that would bias which file is
        # the small one); the caller says what to keep, otherwise take the first N by path order.
        candidates = candidates[:max_candidates]
    if not candidates:
        raise RuntimeError(f"{work_unit}: boundary {unit['boundary']} holds no candidate evidence")
    plan = plan_variants(unit, candidates=candidates, planner_set=planner_set,
                         add_pool=add_pool, rank_order=rank_order, add_cap=add_cap,
                         single_cap=single_cap, named_sets=named_sets, loo_files=loo_files)
    variants = []
    for row in plan:
        variants.append(build_variant_manifest(
            base, unit, variant_id=row["variant_id"], kind=row["kind"], files=row["files"],
            experiment_id=experiment_id, root=root, notes=row["notes"]))
        variants[-1]["files_excluded"] = row["files_excluded"]
        variants[-1]["aliases"] = row["aliases"]

    record = {
        "experiment_id": experiment_id,
        "unit": work_unit,
        "source_manifest": posix(Path(manifest_path).resolve().relative_to(root))
        if Path(manifest_path).resolve().is_relative_to(root) else str(manifest_path),
        "source_boundary": posix(unit["boundary"]),
        "candidates": list(candidates),
        "planner_set": list(planner_set) if planner_set is not None else None,
        "named_sets": [dict(entry) for entry in named_sets],
        "loo_files": list(loo_files) if loo_files is not None else None,
        "output_rel_inside_boundary": output_rel_inside_boundary(unit),
        "variants": variants,
        "experiment_dir": f"{EXPERIMENT_ROOT_REL}/{experiment_id}",
    }
    out = root / EXPERIMENT_ROOT_REL / experiment_id / "variants.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record


def load_experiment(experiment_id: str, root: Path | None = None) -> dict[str, Any]:
    root = Path(root or GENESIS_ROOT)
    path = root / EXPERIMENT_ROOT_REL / experiment_id / "variants.json"
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- CLI


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    from _warehouse.tools.jev.counterfactual import score as score_mod

    ap = argparse.ArgumentParser(description="build counterfactual evidence variants for one unit")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--unit", required=True)
    ap.add_argument("--experiment", required=True)
    ap.add_argument("--max-candidates", type=int, default=None,
                    help="use only the first N candidates by path order (say what you skipped)")
    ap.add_argument("--add-pool", nargs="*", default=[],
                    help="boundary-relative extra files eligible for ADD-ONE (files not in FULL)")
    ap.add_argument("--planner-set", nargs="*", default=None,
                    help="the planner's actual file selection; default = every candidate")
    ap.add_argument("--loo-files", nargs="*", default=None,
                    help="boundary-relative files to build a leave-one-out for; default = every "
                         "file in the planner set")
    ap.add_argument("--named-set", action="append", default=[], metavar="ID=FILES",
                    help="an explicitly named file set to run, e.g. "
                         "MINIMAL=99_inputs/a.md,99_inputs/b.md (repeatable). Comma-separated, "
                         "boundary-relative")
    ap.add_argument("--add-cap", type=int, default=ADD_ONE_CAP,
                    help="how many ADD-ONE variants to build (0 = none)")
    ap.add_argument("--no-single", action="store_true",
                    help="skip the SINGLE (one-file) variants")
    args = ap.parse_args(argv)

    named_sets = []
    for entry in args.named_set:
        if "=" not in entry:
            ap.error(f"--named-set wants ID=FILES, got {entry!r}")
        variant_id, files = entry.split("=", 1)
        named_sets.append({"variant_id": variant_id.strip(), "kind": "named",
                           "files": [f for f in files.split(",") if f.strip()]})

    unit = load_unit(args.manifest, args.unit)
    candidates = boundary_files(unit)
    rank_order = None
    try:
        rank_order = [c["path"] for c in score_mod.jev_rank(unit, candidates)]
    except Exception as exc:  # ranking is an input to SINGLE ordering, never to materialisation
        print(f"WARNING: JEV rank unavailable ({type(exc).__name__}: {exc}); "
              f"SINGLE variants fall back to path order", file=sys.stderr)
    record = build_experiment(args.manifest, args.unit, args.experiment,
                              planner_set=args.planner_set, add_pool=args.add_pool,
                              rank_order=rank_order, max_candidates=args.max_candidates,
                              named_sets=named_sets, loo_files=args.loo_files,
                              add_cap=args.add_cap,
                              single_cap=0 if args.no_single else SINGLE_CAP)
    print(f"experiment {record['experiment_id']}: {len(record['variants'])} variant(s) "
          f"from {len(record['candidates'])} candidate(s)")
    for variant in record["variants"]:
        print(f"  {variant['variant_id']:<46} {variant['kind']:<7} "
              f"{len(variant['files_included'])} file(s)  boundary={variant['boundary']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
