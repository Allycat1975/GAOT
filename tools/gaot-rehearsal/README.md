# GAOT canonical acceptance rehearsal (G-07)

These scripts were executed on 24 December 2026 against the real Mycelium API
(`127.0.0.1:3200`) and the real GAOT harness (`127.0.0.1:3230`) on the VPS.

They mint short-lived HS256 actor tokens from the canonical `SUPABASE_JWT_SECRET`
for the already-provisioned actors (Guardian human, Independent Critic agent,
GAOT Harness Worker agent) and drive the real command surface:

1. `01_intent_to_run.py` — confirm the PREVIEW plan, dispatch the work unit to the
   harness worker, and `run/start`; prints the canonical run id.
2. `02_complete_and_review.py` — `run/complete` with the archived verifier report
   digest, attach verified evidence, record the independent Critic `PASS`.
3. `03_evidence_and_accept.py` — attach the verifier report as verified
   evidence and submit the Guardian `ACCEPT` verdict bound to the exact run and
   evidence id.
4. `04_negative_checks.py` — duplicate acceptance, wrong run, Guardian attempting
   a Critic review, Critic attempting a Guardian verdict, and empty rationale.

Evidence recorded on the VPS: `/home/hermes/backup/stage2-20261224/` and the
canonical database (`mycelium.work_units` c77664d7… ACCEPTED, run 3d3a5294…
SUCCEEDED, evidence 8cc80952… verified, critic review PASS, guardian decision ACCEPT).

Secret values are read from `/home/hermes/gaot/.env.mycelium` at runtime and are
never printed.
