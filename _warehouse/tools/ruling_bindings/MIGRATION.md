# MIGRATION — markers and binds the other agents must add

Hand-off from `ruling_bindings` (2026-10-27, ~20:30 SAST). Two controls cannot be marked by
the agent that built this checker, because it does not own those files. This file is the
exact instruction for each: the path, the line, the text to insert, and the frontmatter that
makes the binding checkable in the other direction.

Line numbers are current as of this writing but the files are being edited concurrently —
**anchor on the quoted text, not the number.** After adding a marker, verify with:

    C:/Python313/python.exe _warehouse/tools/ruling_bindings/cli.py check \
        C:/Users/Laurien/Downloads/genesis_holdings \
        --ignore "_warehouse/tools/ruling_bindings/tests/*"

Before this work the repo had no markers at all. The check now finds 6 markers, 1 error and
14 undeclared strength-9/10 nodes. Two of the 6 markers are already live at the hand-off
nodes' own call sites in the runner — `runner.py:1841` (root-of-trust) and `runner.py:2100`
(rollback) — so those halves are done; what remains is the `binds:` frontmatter and the two
durability-layer sites below. The two entries below clear two of those fourteen and are
the two that hold doctrine, not paperwork.

---

## 1. `rollback-capture-always-restore-manually-2026-08-18`

**Why this one matters most:** a 2026-10-27 audit with full repo access read these capture
limits as a decorative control and recommended deleting them. The ruling lived only in prose.
This is the exact case the marker rule was written for.

**File:** `_warehouse/tools/gaot1_durability/durability.py`

**Site:** the capture-limit constants. Currently `MAX_FILES = 2000` at **line 82**
(`MAX_TOTAL_BYTES` line 83, `MAX_FILE_BYTES` line 84). Insert immediately **above** line 82,
so the marker lands on line 82 and `MAX_FILES` moves to 88:

```python
# RULING: rollback-capture-always-restore-manually-2026-08-18
# Capture is taken on every unit; restoring is a Guardian hand, never automatic.
# These three limits are why a boundary too large to capture records
# `rollback: UNAVAILABLE` and states the limit it breached, instead of failing silently
# or partially. They are a control, not unused code: the 2026-10-27 audit read them as
# decorative because only the node said what they were for.
MAX_FILES = 2000
```

**Second site — recommended, so the class carries the ruling too.** Currently
`class BoundaryCapture:` at **line 1263**; put the marker inside the docstring:

```python
class BoundaryCapture:
    """Capture files under a boundary, never partially, always declaring the limits.

    RULING: rollback-capture-always-restore-manually-2026-08-18 — capture always,
    restore by hand. A refused capture is recorded and named, never converted into a
    silent partial capture and never into an automatic rollback: the escaped files are
    the evidence of a containment failure.
    """
```

**Then declare the binding** (node owner — `_warehouse/knowledge/conversation_graph/decisions/rollback-capture-always-restore-manually-2026-08-18.md`),
adding to the frontmatter, after `status: approved`:

```yaml
binds:
  - _warehouse/tools/gaot1_durability/durability.py::MAX_FILES
  - _warehouse/tools/gaot1_durability/durability.py::BoundaryCapture
```

Both symbols resolve today (`MAX_FILES` is a module-level assignment, `BoundaryCapture` a
class). After both halves land, the node stops appearing as `binding_undeclared` and its
markers resolve — the link is checkable in both directions.

---

## 2. `root-of-trust-chain-plus-provider-2026-10-27`

**File:** `_warehouse/tools/gaot1_durability/anchor.py` — the anchor interface. It already
names the ruling in prose (module docstring, 2026-10-27) and already refuses to pretend:
`CanisterAnchor` is `NOT DEPLOYED` and raises `NotConfigured` rather than fabricate a hash.
That docstring is the thing the marker makes machine-findable.

**Site:** `class CanisterAnchor(Anchor):`, currently **line 253** (`WITNESS_CANISTER` is
line 47, `class LocalAnchor` line 166). Insert immediately **above** line 253:

```python
# RULING: root-of-trust-chain-plus-provider-2026-10-27
# Two independent witnesses, neither sufficient alone: the canister anchor proves this
# record existed unaltered at this point in the chain; the provider receipt proves a model
# was actually called. A local file is NOT an external witness — that is why LocalAnchor
# reports WITNESS_LOCAL and must never be relabelled on-chain. Approved by the Guardian
# 2026-10-27; the HMAC is demoted to the worker->anchor hop, not deleted.
```

**Second site — the place the decision is actually made.** `factory/oracle/authenticity.py`,
`def _seal(verdict: dict, context: dict) -> dict:` at **line 1159**. It sets
`identity.anchored` and refuses to claim attribution without a chain key. Put the marker at
the top of its body:

```python
def _seal(verdict: dict, context: dict) -> dict:
    """Attach the identity. A digest of this verdict is a checksum, and says so."""
    # RULING: root-of-trust-chain-plus-provider-2026-10-27 — anchored: true only when an
    # external party signed; a self-digest is digest-only and must say so (O-08).
```

**Then declare the binding** in
`_warehouse/knowledge/conversation_graph/decisions/root-of-trust-chain-plus-provider-2026-10-27.md`:

```yaml
binds:
  - _warehouse/tools/gaot1_durability/anchor.py::CanisterAnchor
  - factory/oracle/authenticity.py::_seal
```

If the ICP client later moves into its own module, keep `CanisterAnchor` as the declared
symbol and add the new module as an extra `path::symbol` entry — the check follows the list.

---

## 3. Clear the one error the check currently reports (prose, not a control)

**File:** `factory/oracle/containment.py`, **line 420**:

```python
    # -- 1. a RULING: marker deleted from a control that carries one -------------------
```

Read literally that is a marker naming a node called `marker`, so the check reports
`marker_without_node`. It is a comment, not a control, so the fix is the wording — either:

```python
    # -- 1. a RULING marker deleted from a control that carries one -------------------
```
```python
    # -- 1. a RULING:`` marker deleted from a control that carries one ----------------
```

The rule behind it: prose that mentions the form must not leave a bare word after the colon,
because a word after the colon is a node name. Write "a RULING marker" or "a `RULING:`-marker".

---

## 4. The remaining twelve undeclared nodes (for their owners, not for this tool)

Each is strength 9 or 10, looks like it binds a control, declares no `binds` and has no
exclusion. None of them can be fixed from here — a `binds` entry asserts where a control
lives, and that is a claim about code this agent did not write:

    delegated-authority-matrix-live                              (10)
    delta-lon-0980-canonical-code-patched-to-paper               (9)
    evidence-state-assertion-ruling                              (9)
    factory-writes-plans-human-approves-2026-10-27               (9)
    gaot-harness-kernel-is-the-product-2026-10-26                (10)
    gaot-roles-are-authority-bindings-2026-10-27                 (9)
    gaot1-licence-gate-live-first-dispatch                       (9)
    overwatch-halt-only-charter                                  (10)
    role-binding-fail-closed-ruling                              (9)
    rollback-as-quarantine-move-ruling                           (9)
    rulings-must-be-findable-in-code-2026-10-27                  (9)
    secure-coding-standard-v1-ratified                           (10)

For `rulings-must-be-findable-in-code-2026-10-27` the marker already exists —
`_warehouse/tools/ruling_bindings/check.py:3` — and the control is that tool. Adding

```yaml
binds:
  - _warehouse/tools/ruling_bindings/check.py::check
```

closes the last direction for this ruling: the checker carries its ruling, and its ruling
names the checker.

Twenty nodes that genuinely bind no code (patents, naming, TEMENOS commercial, capital,
creative) are acknowledged with reasons in `bindings_exclusions.json` and are silent by
design. A node whose exclusion is wrong should be fixed in that file, with a reason — not by
deleting the finding.
