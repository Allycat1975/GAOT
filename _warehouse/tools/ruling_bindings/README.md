# ruling_bindings

Makes the Guardian's ruling **rulings-must-be-findable-in-code-2026-10-27** checkable
in both directions:

> "A control that is defined but not enforced is not a control. A ruling recorded only in
> prose is defined and not enforced."

A control carries its ruling as a marker at the site of the control; the node names the
code it binds. This tool reports where either direction is missing. **It never edits the
kernel** — a report, not a rewrite.

## Run it

    python cli.py check <repo-root>                 # human-readable
    python cli.py check <repo-root> --json          # machine-readable
    python cli.py check <repo-root> --ignore 'tests/*' --controls controls.json

Exit codes: `1` on any error, `0` otherwise (warnings are printed but do not fail), `2`
on a usage error. On this repo the invocation used is:

    C:/Python313/python.exe cli.py check C:/Users/Laurien/Downloads/genesis_holdings \
        --ignore "_warehouse/tools/ruling_bindings/tests/*"

The `--ignore` is not cosmetic: this tool's own test fixtures contain the marker form
deliberately, and a check that fails on its own fixtures gets switched off.

## The marker form

    RULING: <node-name>

In a comment, a docstring or a constant — the scanner does not parse the host language,
so the same rule works in Python, TypeScript, Solidity or shell. Examples:

    # RULING: rollback-capture-always-restore-manually-2026-08-18
    """RULING: role-binding-fail-closed-ruling — fail closed, never open."""
    RULING_NODE = "RULING: root-of-trust-chain-plus-provider-2026-10-27"

Rules the scanner enforces:

- Case-sensitive prefix. `ruling:` is not the form.
- The name must be a kebab-case slug (`[A-Za-z0-9][A-Za-z0-9_-]*`); text after it on the
  same line is prose and is ignored.
- A placeholder (`RULING: <node-name>`) never counts as a marker.
- An identifier that merely ends in the word (`CONTROL_WITHOUT_RULING: WARNING`) does not
  count either.
- **Prose that mentions the form must not leave a bare word after the colon.** Write
  "a `RULING:`-marker" or "a RULING marker", not "a RULING: marker" — the last one names a
  node called `marker`, and the check will say so.
- `.md` files are not scanned: the decision nodes quote the form in prose. A marker in
  prose is the failure this tool exists to catch.

## The four outcomes

| outcome | severity | meaning |
|---|---|---|
| `marker_without_node` | error | a marker names a node that does not exist |
| `node_without_code` | error | a node's declared `binds` path or symbol is gone |
| `binding_undeclared` | warning | a strength ≥9 node looks like it binds a control but declares no `binds` and has no exclusion |
| `control_without_ruling` | warning | a site listed in `controls.json` carries no marker |

`node_without_code` reads the optional `binds` list in node frontmatter:

    binds:
      - _warehouse/tools/gaot1_durability/durability.py::BoundaryCapture
      - _warehouse/tools/gaot1_durability/anchor.py::CanisterAnchor

`path::symbol`, or `path` alone when the whole file is the binding. `::` takes a function,
a class, a method or a module-level constant. **Ruling nodes carry no `binds` today** — that
is the known gap — so an absent `binds` is *undeclared*, never an error.

`binding_undeclared` is a heuristic and says so: a node looks control-binding when it has a
control-ish tag (`rollback`, `containment`, `fail-closed`, `licence-gate`, `overwatch`, …)
or a control-ish body phrase (`fail closed`, `enforced`, `invariant`, `never automatic`, …).
Which prose decision constrains which line is not decidable, so the finding is a warning and
names the reason it fired.

## Exclusions

`bindings_exclusions.json` acknowledges, with a reason, a high-strength node that genuinely
binds no code:

    {
      "j1-genesis-holdings-naming": "The holding entity's name. Naming: no control to enforce."
    }

An entry with a blank reason is ignored and reported in the notes, so an exclusion cannot be
made silently. An entry naming a node that does not exist is reported as stale.

## Control inventory

`control_without_ruling` needs `controls.json`, because "is this line a control?" is not
decidable from text — and a tool that guessed would be the next audit that mistakes a
control for a defect:

    [
      {"path": "_warehouse/tools/gaot1_durability/durability.py",
       "symbol": "BoundaryCapture", "line": 865},
      {"path": "factory/oracle/authenticity.py", "symbol": "_seal"}
    ]

`line` is optional and only improves the report; the check is at file level. No inventory is
shipped: that list is a judgement about which sites are controls, and it belongs to whoever
owns those sites. Without the file the outcome is skipped with a note.

## Tests

    C:/Python313/python.exe -m unittest discover -s tests -t tests

Plain `unittest`, no dependencies, no mocking of the filesystem: every test builds a real
tree in a temp directory. `nodes.py` cross-checks its dependency-free frontmatter reader
against PyYAML on the real corpus for the minority of nodes where PyYAML can parse the
frontmatter at all (`related: [[a]], [[b]]` wiki links break YAML flow sequences) — most of
this corpus is not valid YAML, which is why the reader does not depend on it.

See `MIGRATION.md` for the markers other agents still have to add.
