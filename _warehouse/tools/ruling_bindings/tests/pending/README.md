# Pending ruling-binding tests — NOT implemented, named here rather than deleted

Written on 2026-10-27 by the fix wave that was **interrupted mid-flight** (delegation stalled
6h20m, killed). They test eight improvements to the checker; the implementation kept only the
parts that were already there.

**Live suite: 123 tests, OK — 1 skipped by name.**

The skip is `test_check.ReportTests.test_to_dict_is_json_serialisable_and_has_four_outcomes`,
which asserts report outcomes that do not exist. It is skipped with a message naming them
rather than satisfied by emitting empty keys — an empty `binding_without_marker` list would
pass the test while the property stayed false, which is precisely the failure this tool exists
to catch.

## What each module demands, and what is missing

| Module | Tests | Missing |
|---|---|---|
| `test_bind_marker.py` | 10 | **The bind-to-marker direction — item 1 of the brief and the whole point.** Today `check.py` verifies marker→node and that a declared bind's path/symbol exist, but never that a file carrying a `binds:` entry carries a marker naming that node. A node can claim a code binding and the code can be silent, and the report is green. |
| `test_symbol_resolution.py` | 13 | The symbol test resolves on things that are not controls: an indented local inside a function, text inside a docstring, a bare word in a comment for non-Python files, a path-only bind to a gutted file, and `../outside.py` without containment. |
| `test_scan_coverage.py` | 15 | The marker scanner is blind to `.json` (`.claude/settings.json` is a live control site), extensionless build files, `.md` frontmatter (where the 42 `.claude/agents/*.md` authority bindings live), files over `MAX_SCAN_BYTES` (counted as scanned while never read), `_archive/` trees, and markers split across lines. |
| `test_heuristics.py` | 18 | The `binding_undeclared` heuristic fires on "enforced" and misses "must never", "blocked unless", "refused at the gate", "forbids", "checked before spend". |
| `test_exclusions.py` | 11 | The exclusion schema does not distinguish "binds no code" from "binds a control that is not yet enforced". `dec-004-temenos-mainnet` and `temenos-live-trading-launched-hyperliquid` are filed under the first using a reason that states the second. |
| `test_invocation.py` | 13 | Nothing invokes the checker, and the bare documented command exits 1 on its own fixtures. |

## Fixed from that wave (live and verified)

- MIGRATION.md's cited line numbers were stale (`MAX_FILES` 76→82, `BoundaryCapture` 865→1263,
  runner call sites 1766/2011→1841/2100) because other agents shifted those files while the doc
  was being written. The doc now matches the source, and the two tests that pinned a magic line
  number were changed to assert doc↔source agreement instead — the pin went stale the moment
  someone else edited the file, which is the defect the test exists to catch.

## Consequence to keep in view

Until `test_bind_marker` is implemented, the checker **cannot** catch the case it was written
for: a ruling that declares a code binding while the code carries no marker. The property it
was built to make checkable is still unchecked in that direction.
