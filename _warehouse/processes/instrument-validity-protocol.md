# INSTRUMENT VALIDITY PROTOCOL
## Verify the measure before you act on it

**Status:** STANDING — Guardian-approved 2026-08-18
**Applies to:** every automated pass/fail instrument in Genesis — role harness
certification, licence gates at dispatch, drift detection, audit scores, readiness
scores, conformance suites, and any future metric that gates an action.

---

## THE RULE

> **Before acting at scale on what an instrument reports, hand-verify a sample of its
> output in both error directions. An instrument's failure is usually indistinguishable
> from its success.**

Acting at scale means: remediating a batch, dispatching or refusing work, promoting or
blocking a role, or reporting a number to the Guardian as fact.

---

## WHY — the shape of the problem

A measuring instrument can be wrong in two directions, and they are not equally visible:

| Error | What it looks like | How it is normally caught |
|---|---|---|
| **False negative** — good asset scored bad | Identical to a correct refusal | **Nothing catches it.** Only reading the asset by hand |
| **False positive** — bad asset scored good | Identical to a correct pass | Nothing catches it either, and it is the more dangerous of the two |

Neither error announces itself. A refusal looks like the control working. A pass looks
like the asset being sound. **The instrument reports the same thing whether it is right
or wrong**, which is why a green dashboard is not evidence.

## THE CASE THAT ESTABLISHED THIS

On 2026-08-18, `security_auditor` stood at `licence_state=BLOCKED`, and GAOT-1's
dispatch gate had refused it on first run. The decision record read that refusal as the
control working correctly.

It was not. Read by hand, the asset was **substantively complete** — all three authority
boundaries stated, six processes and two workflows named, KB, tools, evidence contract
and renewal triggers all present. It failed because `has_authority_contract()` requires
the literal string `"can act autonomously"` and the file says *"Can do without
escalation"*, and because link detection requires full `_warehouse/processes/X.md`
paths where the asset writes bare filenames.

**The role responsible for security review had been locked out of the autonomous system
by a string-matching artifact, and the refusal was logged as a success.**

Two further facts from the same morning:

- A remediation of "39 BLOCKED assets" was nearly executed on a figure that was three
  weeks stale. Live state was 82 FULL of 84. **Thirty-nine production assets were one
  command away from being edited for no reason.**
- In that 18/08 snapshot, the remaining CONDITIONAL asset (`ceo_daily_bread`) was **correctly**
  refused because Guardian ratification was still pending; its shared interim KB was a valid
  source contract but did not grant authority. The 08/09/2026 rebaseline found fourteen more
  assets with the same pending-ratification condition; see
  `docs/ROLE_HARNESS_AUDIT_REBASELINE_2026-09-08.md`.
  Two refusals, same appearance, opposite validity. Only hand-reading separated them.

---

## HOW TO APPLY

**1. Sample before you act.** Read at least three assets by hand against the standard's
*intent*, not its regex. Include at least one the instrument passed and one it failed.

**2. Check both directions.** Ask of a failure: *is this asset actually deficient, or
does it merely not match the pattern?* Ask of a pass: *is this asset actually sound, or
does it merely use the expected words?*

**3. Re-measure at the point of use.** Counts in a moving system are perishable. Never
cite an inventory figure from a document; re-run the instrument. If a number is going
to the Guardian or into a remediation plan, it must be measured today.

**4. Never edit the asset to satisfy the instrument.** If content is sound and the
instrument cannot see it, **fix the instrument**. Rewording an asset to match a detector
changes the score and nothing else. This is metric gaming, and the ARIA authority model
lists it under *never permitted*: *"optimize a metric by violating the underlying
construct."*

**5. Prefer existence checks to string checks.** A detector that verifies a cited file
resolves on disk is measuring something real. A detector matching a phrase is measuring
house style.

**6. The builder does not certify the build.** Whoever writes an instrument or a control
does not also write its validity test. A suite written by the component's author tests
what the author imagined, not what the specification implies.

---

## WHEN AN INSTRUMENT IS CORRECTED

Treat it as a re-baselining event, not a bug fix:

1. Back up the instrument and record its hash.
2. Capture the full distribution **before**.
3. Apply the fix.
4. Capture the distribution **after**, and diff it asset by asset.
5. Any asset whose state changed must be named, with the reason it changed.
6. State plainly whether the previous distribution was materially wrong, and what was
   done or refused on the strength of it.

A silent re-baseline destroys the evidence that the instrument was ever wrong.

---

## THE STANDING SENTENCE

**A false negative is indistinguishable from a correct refusal unless someone reads the
asset by hand.** Build the hand-read into the process, because nothing else will catch it.

---
*instrument-validity-protocol.md | Genesis Holdings Warehouse | Guardian-approved 2026-08-18*
*Origin: `security_auditor` false negative discovered while refusing to bulk-certify without looking.*
