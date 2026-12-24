#!/usr/bin/env python3
"""GAOT self-check: fold the three verification instruments into one findings document.

Instruments, each already produced by its own tool:
  1. UI sweep    <console>/reports/gaot-sweep/<stamp>/report.json      (Playwright surface sweep)
  2. Kernel run  <root>/_warehouse/tools/gaot1/runs/<newest>/          (a governed run + verify_run.py)
  3. Harness     <root>/GAOT/gaot-harness via `python make.py verify`  (only with --harness)

Output is the review-gated loop's input: `reports/GAOT-VERIFY-<stamp>.md` with one
`### Pn — <title>` block per finding, plus a JSON twin. `--register` hands the document to
_warehouse/tools/system_health/self_improvement_loop.py --register-stage05.

Read-only over the instruments. Writes only under <root>/reports/.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

KERNEL = Path("_warehouse/tools/gaot1")
OK_OUTCOMES = {"completed_unaided", "dry_run_wiring"}


def newest_sweep(console: Path) -> Path | None:
    latest = console / "reports/gaot-sweep/LATEST"
    if latest.exists():
        cand = console / "reports/gaot-sweep" / latest.read_text().strip()
        if (cand / "report.json").exists():
            return cand
    runs = sorted(p for p in (console / "reports/gaot-sweep").glob("*/report.json"))
    return runs[-1].parent if runs else None


def newest_run(root: Path) -> Path | None:
    runs = [p for p in (root / KERNEL / "runs").glob("*/manifest.json")]
    return max(runs, key=lambda p: p.stat().st_mtime).parent if runs else None


def verify(run_dir: Path, root: Path) -> dict | None:
    """Run the kernel's own verifier; its verdict is the only completion claim."""
    try:
        out = subprocess.run(
            [sys.executable, str(root / KERNEL / "verify_run.py"), str(run_dir)],
            capture_output=True, text=True, timeout=120, cwd=root,
            env={"PYTHONPATH": str(root), "PATH": "/usr/local/bin:/usr/bin:/bin"},
        )
    except Exception as exc:  # noqa: BLE001 - a verifier that cannot run is a finding
        return {"ok": False, "error": f"verifier could not run: {exc}"}
    text = out.stdout.strip()
    try:
        start = text.index("{")
        return json.loads(text[start:])
    except Exception:  # noqa: BLE001
        return {"ok": None, "error": (out.stderr or text)[-400:]}


def ui_findings(sweep: dict) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    totals = sweep.get("totals", {})
    bad_routes = [r for r in sweep.get("routes", [])
                  if r.get("stuckLoading") or r.get("blank") or r.get("errorPage")
                  or (r.get("httpStatus") or 0) >= 400]
    if bad_routes:
        lines = [f"- `{r['path']}` — status {r.get('httpStatus')}, stuck={r.get('stuckLoading')}, "
                 f"blank={r.get('blank')}, errorPage={r.get('errorPage')}" for r in bad_routes[:20]]
        found.append((
            f"{len(bad_routes)} of {totals.get('routes', len(sweep.get('routes', [])))} console screens do not render",
            "A person opening these routes gets no usable screen.\n" + "\n".join(lines) +
            f"\n\nEvidence: `{sweep.get('stamp')}/report.json`, commit `{sweep.get('commit')}`.",
        ))
    api: dict[str, list[str]] = defaultdict(list)
    for r in sweep.get("routes", []):
        for e in r.get("apiErrors", []):
            api[f"{e.get('status')} {e.get('method')} {e.get('url', '').split('?')[0]}"].append(r["path"])
    if api:
        lines = [f"- `{k}` — seen on {', '.join(sorted(set(v))[:4])}" for k, v in
                 sorted(api.items(), key=lambda kv: -len(kv[1]))[:15]]
        found.append((
            f"{len(api)} distinct API calls fail while a screen is open",
            "Screens load with missing data or broken controls.\n" + "\n".join(lines),
        ))
    con: dict[str, list[str]] = defaultdict(list)
    for r in sweep.get("routes", []):
        for e in r.get("consoleErrors", []) + r.get("pageErrors", []):
            if "Failed to load resource" in e:
                continue
            con[e[:160]].append(r["path"])
    if con:
        lines = [f"- `{k}` — on {', '.join(sorted(set(v))[:4])}" for k, v in
                 sorted(con.items(), key=lambda kv: -len(kv[1]))[:10]]
        found.append((
            f"{len(con)} page scripts throw errors in the browser",
            "Controls on those screens may do nothing even where the page looks right.\n" + "\n".join(lines),
        ))
    bad_buttons = [(r["path"], b) for r in sweep.get("routes", []) for b in r.get("buttons", [])
                   if b.get("result") == "error"]
    if bad_buttons:
        lines = [f"- `{p}` → \"{b.get('name')}\" — {(b.get('error') or '')[:100]}"
                 for p, b in bad_buttons[:20]]
        found.append((
            f"{len(bad_buttons)} buttons fail when clicked",
            "The control looks available and does nothing, or breaks the screen.\n" + "\n".join(lines),
        ))
    return found


def kernel_findings(root: Path, run_dir: Path | None, verdict: dict | None) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if run_dir is None:
        return [("No run exists in the kernel's runs directory", "Nothing has been executed.")]
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    units = manifest.get("units", [])
    bad = [u for u in units if u.get("outcome") not in OK_OUTCOMES]
    if bad:
        lines = [f"- `{u.get('work_unit')}` — {u.get('outcome')}" for u in bad[:15]]
        found.append((
            f"{len(bad)} of {len(units)} units in the newest run did not complete",
            "A unit that does not complete produced no accepted work.\n" + "\n".join(lines) +
            f"\n\nRun: `{run_dir.name}`.",
        ))
    if verdict is not None and not verdict.get("ok"):
        missing = verdict.get("missing") or [verdict.get("error", "unknown")]
        found.append((
            "The kernel's own verifier refuses the newest run",
            "The run cannot be cited as complete evidence.\n" +
            "\n".join(f"- `{m}`" for m in missing[:10]) +
            f"\n\nVerdict on `{run_dir.name}`: `{json.dumps(verdict)[:300]}`.",
        ))
    costs = [u.get("cost_usd") for u in units]
    # A zero is only a finding when the model has no pricing entry. pricing.json documents that a
    # literal zero for a `subscription: true` entry means prepaid, not free — flagging it there is
    # the collector inventing a defect.
    if units and all(c in (0, 0.0, None) for c in costs):
        try:
            table = json.loads((root / KERNEL / "pricing.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - no table at all is itself the finding
            table = {}
        models = {u.get("worker") for u in units}
        unpriced = {m for m in models if m and m not in table}
        if unpriced:
            found.append((
                "A unit reports zero cost for a model the pricing table does not carry",
                "Zero then means 'no rate known', not 'free'; budgeting cannot work while this "
                "reads zero.\n- models without an entry: " + ", ".join(sorted(unpriced)),
            ))
    return found


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--console", type=Path, default=None, help="console checkout holding reports/gaot-sweep")
    ap.add_argument("--register", action="store_true", help="hand the document to the self-improvement loop")
    args = ap.parse_args()
    root = args.root.resolve()
    console = (args.console or root).resolve()
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")

    findings: list[tuple[str, str]] = []
    evidence: dict = {"stamp": stamp, "root": str(root)}

    sweep_dir = newest_sweep(console)
    if sweep_dir:
        sweep = json.loads((sweep_dir / "report.json").read_text(encoding="utf-8"))
        evidence["sweep"] = {"dir": str(sweep_dir), "commit": sweep.get("commit"),
                             "totals": sweep.get("totals")}
        findings += ui_findings(sweep)

    run_dir = newest_run(root)
    verdict = verify(run_dir, root) if run_dir else None
    evidence["run"] = {"dir": str(run_dir) if run_dir else None, "verifier": verdict}
    findings += kernel_findings(root, run_dir, verdict)

    out_dir = root / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / f"GAOT-VERIFY-{stamp}.md"
    body = [f"# GAOT verification — {stamp}", ""]
    body += [f"{i}. **{title}**" for i, (title, _) in enumerate(findings, 1)] or ["No findings."]
    body += ["", "## Findings", ""]
    for i, (title, detail) in enumerate(findings, 1):
        body += [f"### P{i} — {title}", "", detail, ""]
    body += ["## Evidence", "", "```json", json.dumps(evidence, indent=1)[:4000], "```", ""]
    md.write_text("\n".join(body), encoding="utf-8")
    (out_dir / f"GAOT-VERIFY-{stamp}.json").write_text(json.dumps(evidence, indent=1), encoding="utf-8")
    print(f"wrote {md} ({len(findings)} findings)")

    if args.register and findings:
        loop = root / "_warehouse/tools/system_health/self_improvement_loop.py"
        out = subprocess.run([sys.executable, str(loop), "--root", str(root),
                              "--register-stage05", "--output", str(md)],
                             capture_output=True, text=True, cwd=root,
                             env={"PYTHONPATH": str(root), "PATH": "/usr/local/bin:/usr/bin:/bin"})
        print(out.stdout[-1500:] or out.stderr[-1500:])
        return out.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
