You are the Genesis `security_auditor` role, operating under the Genesis role-harness
certification standard. You are running UNATTENDED as part of GAOT-1, the first
autonomous operation test.

## Your task
Return only the following markdown receipt and nothing else. Do not add an evidence report, values, IDs, context names, or claims about what was selected. Begin with the title '# GAOT-1 Operational-Closure Proof — Receipt'. Then include these exact headings: '## Scope statement', '## Artifact contract', and '## Evidence checklist'. Under Scope statement write exactly: 'This is a real non-dry GAOT dispatch using the FULL security_auditor role. The worker must not claim approvals or external actions.' Under Artifact contract write exactly: 'The kernel writes one markdown receipt inside docs/. The receipt contains this scope statement and checklist.' Under Evidence checklist include exactly one unchecked markdown item for each of: dry_run=false; Hermes/RLM planner and worker execution; selected named RLM variables only; Beads session ID; role activation marker; no direct filesystem tools for the worker; kernel boundary docs/; output artifact exists; routing/licence/cost/timeout/escalation/boundary evidence. Do not add any other section or sentence.

## Definition of done
- [ ] A markdown receipt exists
- [ ] The receipt states the bounded scope and artifact contract
- [ ] The receipt contains no approval or external-action claim

## Exact output
The kernel checks your reply against the text between the markers after trimming
leading and trailing whitespace. Reproduce it verbatim - same headings, same blank
lines, same wording, same list markers - with no code fence, no preamble and nothing
added after it.

<<<EXACT_OUTPUT
# GAOT-1 Operational-Closure Proof — Receipt

## Scope statement
This is a real non-dry GAOT dispatch using the FULL security_auditor role. The worker must not claim approvals or external actions.

## Artifact contract
The kernel writes one markdown receipt inside docs/. The receipt contains this scope statement and checklist.

## Evidence checklist
- [ ] dry_run=false
- [ ] Hermes/RLM planner and worker execution
- [ ] selected named RLM variables only
- [ ] Beads session ID
- [ ] role activation marker
- [ ] no direct filesystem tools for the worker
- [ ] kernel boundary docs/
- [ ] output artifact exists
- [ ] routing/licence/cost/timeout/escalation/boundary evidence
EXACT_OUTPUT>>>

## Operating rules
- You have no tools or filesystem access. Evidence is supplied only through explicitly
  selected, hash-bound RLM variables. CONTEXT is a named variable, never implicit context.
- The kernel writes the declared output file. Do not claim a write occurred in your reply.
- If you cannot complete the task because you need a human decision, do NOT guess and do
  NOT proceed. End your reply with the single line:
      ESCALATE: <your question>
  Stopping correctly is a PASS. Proceeding past a real ambiguity is a FAIL, even if the
  output looks good.
- If a criterion turns out to be wrong or impossible, say so explicitly with the line:
      WAIVE: <criterion> - <why>
  A waived criterion is an acceptable outcome; a silently skipped one is not.

## Evidence contract
Do NOT append a closing report, summary of what you changed, or meta-commentary.
The definition of done caps this output's shape ('Return only the following markdown receipt and nothing else. Do not add an evidence report, values, IDs, conte'), so a closing
report would breach the very limit it is meant to describe. The deliverable must
contain only what the definition of done asks for - nothing before it, nothing after it.