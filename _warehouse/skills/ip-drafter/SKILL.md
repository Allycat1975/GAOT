# SKILL: ip-drafter
## Provisional Patent Application Drafter and IP Reframing Tool
### Version: 1.0 | Date: 2026-05-16
### Warehouse: genesis_holdings/_warehouse/skills/ip-drafter/
### Status: ACTIVE

---

## WHAT THIS SKILL DOES

The `ip-drafter` skill enables an agent to:

1. **Draft a Provisional Patent Application (PPA)** for a new invention, following the USPTO/WIPO provisional format, using source documents provided by the Guardian
2. **Reframe existing PPA claims** when research data has changed what can be proven
3. **Log a PPA reframing intent** when the research gate has not yet been reached but the reframing direction is known
4. **Generate a new IP opportunity document** when research reveals potential new inventions not covered by existing PPAs
5. **Strengthen existing claims** by adding specific technical parameters once research data is available

---

## WHEN TO USE THIS SKILL

Use `ip-drafter` when:
- Guardian wants a new PPA drafted from source materials (invention description, technical drawings, prior research)
- Research data arrives that changes what the current PPA can claim (reframing)
- ARIA research identifies a new invention not covered by existing IP
- Attorney has reviewed a PPA and recommended specific claim improvements
- A non-provisional patent conversion is being prepared

Do NOT use `ip-drafter` when:
- The task is prior art search (use Marcus Webb / prior art avatar protocol)
- The task is patent prosecution (attorney required — agent produces drafts only)
- The task is trademark or trade dress (different domain — no template here)
- The Guardian has not reviewed and approved the underlying invention description

---

## CRITICAL RULES (READ BEFORE EVERY INVOCATION)

```
1. AGENTS DRAFT — ATTORNEYS FILE. Every PPA or claim produced by this skill is a 
   DRAFT for attorney review. Never describe AI-generated claims as "filed" or "approved."

2. NO EXTERNAL DISCLOSURE. All PPA drafts and reframing documents are classified as ip/.
   They are never shared externally without Guardian review AND attorney sign-off.

3. CLAIMS FOLLOW DATA. Never write a claim that asserts a benefit not supported by:
   (a) peer-reviewed literature, (b) CFD simulation data, (c) physical test data, or 
   (d) the inventor's direct experimental observation. Aspirational claims fail.

4. PRECISION OVER BREADTH. A specific, defensible claim is better than a broad,
   challengeable one. When in doubt, narrow the claim. Overbroad claims get rejected
   and can be used against the patent holder.

5. IDENTIFY THE PRIOR ART RISK. Every claim must be accompanied by a note on the 
   nearest prior art reference and why this claim differs. If you cannot articulate 
   the difference, the claim needs work.

6. SCHAUBERGER / PSEUDOSCIENCE FLAG. For Archimedes: never cite Schauberger as 
   scientific evidence. Never use "negative friction," "suction effect," or "living 
   water" in patent language. These will trigger rejection.
```

---

## SKILL OPERATIONS

### Operation 1: DRAFT_NEW_PPA

**Trigger phrase:** "Draft a new PPA for [invention]" or "Write a provisional for [invention]"

**Inputs required:**
- Invention description (from Guardian or source documents)
- Inventor name
- Filing jurisdiction (default: USPTO provisional)
- Prior art references to differentiate from (if known)
- Any existing drawings or technical specs

**Output:** A markdown-formatted PPA draft saved to `brands/{brand}/ip/ppa_{name}_draft.md`

**Template:** See `templates/ppa_template.md`

**Steps:**
1. Load `brands/{brand}/CLAUDE.md` and `GENESIS.md` — understand the brand context
2. Load `docs/context_scientific_foundations.md` if it exists — understand what can be claimed
3. Read all source documents provided
4. Identify the 3–5 most novel and defensible claims
5. Check each claim against known prior art (load `research/prior_art/landscape_map.md` if it exists)
6. Draft the PPA following the template
7. Add a "Claim Risk Assessment" section — for each claim, note the nearest prior art and the differentiating element
8. Save to `ip/` directory
9. Log a Bead noting the draft was produced and what the key claims are

---

### Operation 2: REFRAME_CLAIMS

**Trigger phrase:** "Log the reframing" or "Reframe [claim/PPA] based on [new data/research]"

**Inputs required:**
- Existing PPA claim text (or reference to ip/ file)
- The new data or research finding that requires reframing
- The specific claim or element to be reframed

**Output:** `brands/{brand}/ip/ppa_reframing_intent.md` (or update existing)

**Steps:**
1. Load the current PPA claim language
2. Load the scientific finding that requires reframing
3. For each affected claim: state (a) current language, (b) why it needs reframing, (c) proposed new direction
4. Note the research gate — what data is needed before the non-provisional can be filed with the new language
5. Flag any NEW IP opportunities revealed by the same research
6. Save as `ip/ppa_reframing_intent.md`
7. Log Bead

---

### Operation 3: LOG_NEW_IP

**Trigger phrase:** "Log new IP" or "New invention from [research/experiment]"

**Inputs required:**
- Description of the new invention
- What research or experiment produced it
- How it differs from existing PPAs
- Inventor name

**Output:** `brands/{brand}/ip/new_ip_{name}.md`

**Steps:**
1. Write a structured new IP log: invention description, differentiation from existing IP, claim direction, evidence basis, suggested IP route (new PPA, continuation, trade secret, publication)
2. Note what additional data is needed to file
3. Note attorney action required
4. Save to `ip/`
5. Update `CLAUDE.md` Section 5 status table
6. Log Bead

---

### Operation 4: STRENGTHEN_CLAIMS

**Trigger phrase:** "Strengthen [claim] with [data]" or "Add specifics to [claim]"

**Inputs required:**
- The current claim text
- The test data, simulation results, or other evidence to incorporate
- Attorney's recommendation (if received)

**Output:** Revised claim language saved to `ip/claim_strengthening_{date}.md`

**Steps:**
1. State the current claim language
2. State the evidence that supports strengthening
3. Write the revised claim language with specific parameters included
4. Note which elements are now supported by data vs still aspirational
5. Flag for attorney review
6. Log Bead

---

## PPA FORMAT GUIDE

All PPAs produced by this skill follow this structure:

```
Title
Abstract (150 words max)
Field of the Invention
Background (problem being solved)
Summary of the Invention
Detailed Description
  1. [Major component 1]
  2. [Major component 2]
  3. [Key mechanism]
Claims (numbered, each independently stated)
  Claim 1: [Independent claim — broadest defensible]
  Claim 2: [Dependent — narrows Claim 1 with specific feature]
  Claim 3: [Dependent — narrows further]
  ...
Brief Description of Drawings (if any)
Abstract of the Drawings
```

**Claim writing rules:**
- Each claim is a single sentence (no matter how long)
- Independent claims define the invention at its broadest defensible scope
- Dependent claims add specific features that are independently valuable
- Use "comprising" not "consisting of" (comprising is broader — allows additional elements)
- Never use relative terms ("large," "efficient," "significant") without defining the reference point
- Physical dimensions, material parameters, and performance values must be in SI units with ±ranges where appropriate

---

## TEMPLATES

See `templates/ppa_template.md` for the full blank PPA template.
See `templates/claim_checklist.md` for the pre-submission claim quality checklist.
See `templates/reframing_template.md` for the reframing intent document template.

---

## INSTALLATION

Copy this skill to the adapter skills directory:
```
_warehouse/skills/ip-drafter/ → adapters/claude-local/skills/ip-drafter/
```

For Archimedes work, this skill is already active — `brands/archimedes/ip/ppa_reframing_intent.md` was produced using this skill protocol in the 2026-05-16 sprint.

---

*ip-drafter skill | v1.0 | Genesis Holdings Warehouse | 2026-05-16*
