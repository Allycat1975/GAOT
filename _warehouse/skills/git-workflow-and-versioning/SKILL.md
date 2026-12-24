# SKILL: git-workflow-and-versioning
## Commit messages explain WHY. The diff explains what.
### Version: 1.0 | Date: 2026-06-14
### Warehouse: genesis_holdings/_warehouse/skills/git-workflow-and-versioning/
### Source: addyosmani/agent-skills (MIT)
### Status: ACTIVE — Tier 1, required for all nodes with code or structured document artefacts

---

## WHAT THIS SKILL DOES

Enforces consistent git discipline across all Genesis nodes: meaningful commit messages, clean branching strategy, protected main/master, PR-based review flow, and semantic versioning for Warehouse components.

---

## COMMIT MESSAGE STANDARD

**Format:**
```
<type>(<scope>): <subject>

[optional body — the WHY, not the WHAT]

[optional footer — references]
```

**Types:** `feat` | `fix` | `docs` | `refactor` | `test` | `chore` | `security`

**Subject line rules:**
- ≤72 characters
- Imperative mood ("add", not "added" or "adds")
- No period at the end
- Explains WHAT changed (the diff already shows this — be specific)

**Body rules (include when the change is non-obvious):**
- Explains WHY this change was made
- Explains what was tried and rejected if relevant
- References the Paperclip issue ID
- Never references internal variable names or implementation details that will rot

**Examples:**
```
feat(attestation): add ZK soundness proof to TRUSTI oracle module

Prior implementation relied on oracle self-attestation without cryptographic
proof. This adds the missing soundness property required for legal validity
under UK attestation standards. See PRB review P09 for formal proof.

Paperclip: TRUA-47
```

```
fix(gas): cap MMR batch size at 500 to prevent block gas limit breach

Unconstrained batch size caused deployment failure on mainnet fork at 850+
entries. Cap set at 500 with explicit revert on overflow. See audit finding
CF-07.
```

---

## BRANCHING STRATEGY

```
main / master    ← protected, production-ready only
  └── develop    ← integration branch (optional for larger nodes)
        └── feature/[issue-id]-[short-description]
        └── fix/[issue-id]-[short-description]
        └── security/[issue-id]-[description]  ← never describe vulnerability in branch name
```

**Branch naming:**
- Always prefix with `feature/`, `fix/`, `security/`, `docs/`, `chore/`
- Include Paperclip issue ID: `feature/IPA-47-zk-oracle-soundness`
- Keep descriptions short and non-sensitive (security branches especially)

---

## PROTECTED BRANCHES

`main` and `master` are always protected:
- No direct pushes — all changes via PR
- Requires at least one review (board_cto_platform for security/architecture changes)
- CI must pass before merge
- No force-push (ever — git history is the audit trail)

---

## SEMANTIC VERSIONING FOR WAREHOUSE COMPONENTS

Warehouse skills, avatars, and roles follow semantic versioning: `MAJOR.MINOR.PATCH`

| Change type | Version bump | Example |
|---|---|---|
| Breaking change to interface or persona | MAJOR | v1.0 → v2.0 |
| New capability added, backwards compatible | MINOR | v1.0 → v1.1 |
| Bug fix, clarification, typo | PATCH | v1.0 → v1.0.1 |

Old versions are **archived, never deleted** — the git history and the `_warehouse/` folder history are the version archive.

---

## GENESIS-SPECIFIC NOTES

The ARIA Tier 2 AutoResearch pattern uses **git as the experiment log** — each iteration is a commit, rollback is `git revert`. Apply this skill's commit discipline to ARIA iterations: each experiment commit explains the hypothesis being tested and the metric result.

Warehouse component updates (J.7) go through a PR flow: Stage 05 proposes → Guardian reviews → merge to main. The PR is the Guardian approval artefact.

---

## ANTI-RATIONALISATIONS

| Excuse | Response |
|---|---|
| "I'll write a better commit message later." | You will not. Write it now. |
| "The code is self-documenting." | The WHAT is in the code. The WHY is in the commit message. |
| "It's a small fix, it doesn't need a branch." | Small fixes that break main are the most expensive. Always branch. |
| "Force-pushing fixes history." | Force-pushing destroys the audit trail. Revert instead. |

---

*git-workflow-and-versioning | v1.0 | Warehouse Tier 1 | 2026-06-14*
*Source: addyosmani/agent-skills (MIT). Required for all nodes with code or versioned document artefacts.*
