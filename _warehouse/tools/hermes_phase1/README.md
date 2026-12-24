# Hermes Phase 1 Tools

Date: 2026-07-28

This bundle supports the approved Phase 1 Hermes-under-Paperclip pilot on VM `temenos`.

## Current default and selectable worker model

- the local fallback runner `_warehouse/tools/hermes_phase1/hermes_run.py` now defaults to
  `deepseek-v4.1-flash`
- `HERMES_MODEL` may select any Guardian-approved provider model for a task; the worker identity and
  authority remain `Hermes Genesis Engineer`, and the provider receipt records the model used
- use `_warehouse/tools/hermes_phase1/set_hermes_model.ps1 -Model '<provider-model-id>'` for the
  current PowerShell process; add `-Persist` only when the selection should survive new shells
- override the OpenAI-compatible endpoint with `HERMES_ENDPOINT`; when it is not set, Hermes
  checks the local Ollama catalogue and prefers an installed approved `:cloud` model before
  falling back to the cloud endpoint. An explicitly configured loopback endpoint may run without
  a cloud key
- a retired `deepseek-v4-flash` override is migrated to `deepseek-v4.1-flash`; other explicit model
  IDs pass through unchanged

## CEO-orchestrated delegated work

- use `run_ceo_delegated_task.ps1` for new Genesis execution work
- the runner sends the worker phase to the explicitly selected provider model as `Hermes Genesis
  Engineer`; V4.1 Flash is the default when `HERMES_MODEL` is unset
- it then runs a separate `ceo_genesis_holdings` review phase before writing the report, Bead, and
  graph harvest handoff
- all production planners and workers use `run_hermes_rlm`: the Prime-style context manifest is
  passed first, and only explicitly requested, hash-verified variables are materialized. A root
  `CONTEXT.md` is represented as the named `CONTEXT` variable and is never an implicit prompt
  prefix.
- active standalone workers use the shared `system_health/rlm_adapter.py`, which retains the
  variable source for replay and closes a canonical Beads session with worker evidence
- use `hermes_task.py` only for low-risk worker-only smoke tests or explicit RLM packets;
  `--allow-legacy-inline-task` is an opt-in compatibility escape hatch. The lower-level
  `hermes_run.py` CLI is also fail-closed by default. Long-running work must use `--rlm-packet`
  or `--context-file`.

## Scripts

- `install_hermes_temenos.sh`
  - installs Hermes Agent on Temenos using the official installer
  - uses `/opt/hermes` as `HERMES_HOME`
  - skips browser install
  - skips interactive setup

- `configure_hermes_phase1_profile.sh`
  - creates profile `genesis-paperclip-pilot`
  - points `terminal.cwd` at `/opt/paperclip/paperclip-src`
  - points `skills.external_dirs` at `/opt/hermes/genesis-skills-v1`
  - disables external Hermes memory for the pilot

## Paperclip adapter note

The live Temenos validation on Tuesday, July 28, 2026 exposed one important Paperclip-side requirement:

- the Hermes worker must launch with:
  - `adapterConfig.hermesHome = /opt/hermes`
  - `adapterConfig.profile = genesis-paperclip-pilot`

Why:

- the generic `hermes_local` launch path did not automatically bind Paperclip to the `/opt/hermes` install root or the pilot profile
- that meant Paperclip could run Hermes, but it could not correctly surface the curated Warehouse skill mirror until the adapter was made profile-aware
- after the live uplift, the worker skills endpoint correctly surfaced:
  - `documentation-and-adrs`
  - `git-workflow-and-versioning`
  - `paperclip-task-manager`
  - `planning-and-task-breakdown`
  - `spec-driven-development`
  - `watch`

## Skill export source

Use the approved export manifest:

- `_warehouse/resources/hermes_phase1/HERMES_PHASE1_SKILL_EXPORT_V1.md`

Approved source directories:

- `_warehouse/skills/paperclip-task-manager`
- `_warehouse/skills/planning-and-task-breakdown`
- `_warehouse/skills/spec-driven-development`
- `_warehouse/skills/git-workflow-and-versioning`
- `_warehouse/skills/documentation-and-adrs`
- `_warehouse/skills/watch`
