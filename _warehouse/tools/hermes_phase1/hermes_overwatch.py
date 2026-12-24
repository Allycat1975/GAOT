#!/usr/bin/env python3
"""
Hermes Overwatch — observe + FLAG, never edit.

Hermes (gpt-oss:120b) has a confirmed tic: it invents plausible-but-fake operational
specifics — file paths, filenames, and specific unsourced figures — when "helpfully"
adding detail. It does NOT fabricate domain facts, but its operational specifics cannot
be trusted without checking. Per Guardian directive (08/08): watch this very carefully;
put Overwatch over its shoulder.

This module scans a Hermes output and produces a flag report:
  - RED   : file paths / filenames Hermes cited that DO NOT EXIST on disk (likely fabricated).
  - GREEN : paths it cited that DO exist (verified).
  - AMBER : specific figures (R/ZAR amounts, %, day/week/month counts, etc.) that are
            unsourced and — given the tic — must be independently verified before use.

Overwatch NEVER rewrites Hermes's text. It annotates. The human/board decides.
Follows the Genesis Overwatch principle: observe / flag / HALT — never DO.
"""
from __future__ import annotations

import os
import re

_GH_ROOT = r"C:\Users\Laurien\Downloads\genesis_holdings"
_EXTRA_ROOTS = [r"C:\Users\Laurien\theSOUK", r"C:\Users\Laurien"]

# Tokens that strongly signal a Genesis file/dir reference even without an extension.
_DIR_TOKENS = ("_warehouse/", "_warehouse\\", "boards/", "boards\\", "docs/", "docs\\",
               "_beads/", "_beads\\", "beads/", "beads\\", "groups/", "groups\\",
               "aria_", "_inventory/", "_config/", "knowledge/", "harvest_queue/")

# A path-like token: has at least one separator and a segment; optional drive/leading dots.
_PATH_RE = re.compile(r"(?:[A-Za-z]:[\\/])?(?:\.{0,2}[\\/])?[\w.\-]+(?:[\\/][\w.\-]+)+")
# Backticked spans (often used to quote paths).
_BACKTICK_RE = re.compile(r"`([^`]+)`")
# Unsourced figures the tic tends to invent.
_FIGURE_RE = re.compile(
    r"(?:R\s?\d[\d,]*(?:\.\d+)?|ZAR\s?\d[\d,]*|\d+(?:\.\d+)?\s?%|"
    r"\b\d+(?:\.\d+)?\s?(?:days?|weeks?|months?|sprints?|metres?|m\b|MTBF|hours?)\b)",
    re.I,
)


_DATE_RE = re.compile(r"^\d{1,4}[/\\]\d{1,2}(?:[/\\]\d{1,4})?$")


def _looks_like_path(s: str) -> bool:
    s = s.strip().strip("`").strip()
    if not s:
        return False
    if _DATE_RE.match(s):  # dd/mm/yyyy and similar are dates, not paths
        return False
    has_sep = ("/" in s) or ("\\" in s)
    has_ext = bool(re.search(r"\.\w{1,6}$", s))
    has_token = any(t.lower() in s.lower() for t in _DIR_TOKENS)
    return (has_sep and has_ext) or has_token or (has_sep and s.count("/") + s.count("\\") >= 2)


def _exists(path: str) -> bool:
    p = path.strip().strip("`").strip().rstrip(".,);:")
    # Normalise forward/back slashes for Windows.
    candidates = [p, p.replace("/", "\\"), p.replace("\\", "/")]
    for c in list(candidates):
        if os.path.isabs(c) or re.match(r"^[A-Za-z]:", c):
            if os.path.exists(c):
                return True
        else:
            for root in [_GH_ROOT] + _EXTRA_ROOTS:
                if os.path.exists(os.path.join(root, c.replace("/", os.sep).replace("\\", os.sep))):
                    return True
    return False


def overwatch_scan(text: str) -> dict:
    found: dict[str, None] = {}
    for m in _BACKTICK_RE.finditer(text):
        cand = m.group(1).strip()
        if _looks_like_path(cand):
            found[cand.strip("`").strip().rstrip(".,);:")] = None
    for m in _PATH_RE.finditer(text):
        cand = m.group(0)
        if _looks_like_path(cand):
            found[cand.strip().rstrip(".,);:")] = None

    verified, fabricated = [], []
    for path in found:
        (verified if _exists(path) else fabricated).append(path)

    figures = sorted({m.group(0).strip() for m in _FIGURE_RE.finditer(text)})

    return {
        "fabricated_paths": sorted(set(fabricated)),
        "verified_paths": sorted(set(verified)),
        "unsourced_figures": figures,
    }


def format_report(scan: dict) -> str:
    red = scan["fabricated_paths"]
    green = scan["verified_paths"]
    amber = scan["unsourced_figures"]
    status = "RED — FABRICATED PATH(S) DETECTED" if red else ("AMBER — figures to verify" if amber else "GREEN — clean")
    lines = [f"### HERMES OVERWATCH — {status}", ""]
    if red:
        lines.append("**RED — cited path(s) that DO NOT exist on disk (treat as fabricated unless confirmed):**")
        lines += [f"  - ❌ `{p}`" for p in red]
        lines.append("")
    if green:
        lines.append("**GREEN — cited path(s) verified to exist:**")
        lines += [f"  - ✅ `{p}`" for p in green]
        lines.append("")
    if amber:
        lines.append("**AMBER — specific figures Hermes stated (unsourced; verify before use):**")
        lines.append("  " + " · ".join(amber))
        lines.append("")
    lines.append("*Overwatch observes and flags only — it does not edit Hermes's output. A human/board verifies.*")
    return "\n".join(lines)


def has_red(scan: dict) -> bool:
    return bool(scan["fabricated_paths"])


if __name__ == "__main__":
    import sys
    txt = sys.stdin.read()
    print(format_report(overwatch_scan(txt)))
