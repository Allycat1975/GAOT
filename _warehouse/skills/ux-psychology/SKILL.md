# SKILL: ux-psychology
## Psychology-First UX Research and Design Authority
### Version: 1.0 | Date: 2026-06-05
### Warehouse: genesis_holdings/_warehouse/skills/ux-psychology/
### Status: ACTIVE
### Authority: ARIA Workspace Study — 44,085 words | 200+ academic citations

---

## WHAT THIS SKILL DOES

The `ux-psychology` skill enables an agent to conduct psychology-first UX analysis, make evidence-based design decisions, and audit interfaces against behavioral science research — all without the Guardian having to specify which psychological principles apply.

This skill exists because interface design decisions are psychological decisions. Every CTA, every form field, every loading state, every color choice — each produces measurable behavioral effects grounded in decades of cognitive science research. The `ux-psychology` skill makes that research operationally accessible to any agent working on any Genesis Holdings venture.

**Founding research:** This skill was built from the ARIA Workspace Study (2026-06-05), a parallel six-stream research project covering 44,085 words of peer-reviewed psychology applied to UI/UX, with specific focus on Web3 and IP platform contexts.

---

## WHEN TO USE THIS SKILL

Invoke `ux-psychology` when:
- A platform is about to launch and needs a psychological UX audit
- A new feature is being designed and the team needs to know what will actually work
- Conversion/retention is underperforming and the team needs a behavioral diagnosis
- A new user archetype is being targeted and their psychology needs mapping
- Any copy, CTA, or onboarding flow is being written
- The team is debating between design choices and needs evidence, not preference

**Do NOT use for:**
- Visual design decisions that are purely aesthetic (color scheme, font selection without behavioral context)
- Technical implementation decisions
- Legal compliance questions

---

## THE 5 LAWS OF UX PSYCHOLOGY

These are the synthesized laws from the ARIA Workspace Study. They override any conflicting design opinion.

### Law 1: The Trust Primacy Law
*Every interface element either builds or erodes trust. There is no neutral design.*

**Basis:** Mayer et al. (1995) ABI model; Fogg (2003) credibility theory; ARIA Stream 4
**Application:** Audit every element against: Does this build Ability trust? Benevolence trust? Integrity trust? If it does none of these, it may be eroding trust by signaling carelessness.

### Law 2: The Cognitive Cost Law
*Every step in the user journey costs working memory. The design must earn that cost.*

**Basis:** Cowan (2001) WM capacity; Sweller (1988) CLT; Kahneman (2011) System 1/2; ARIA Stream 1
**Application:** Count the working memory demands of every screen. Anything above 4 chunks of new information demands simplification or chunking. Irreversible actions must trigger System 2 — add deliberate confirmation friction. Routine actions must be System 1 — remove all unnecessary friction.

### Law 3: The Identity Engagement Law
*Language determines which user identity is active. Activated identities drive behavior.*

**Basis:** Oyserman possible-selves; Bartle archetypes; ARIA Stream 5 + 6
**Application:** Before writing any CTA or label, ask: which identity does this language activate? "Submit your idea" activates applicant identity. "Protect your invention" activates inventor identity. Always choose the identity that motivates action toward the user's actual goal.

### Law 4: The Commitment Gradient Law
*Never ask for the highest-commitment action before micro-commitments have been established.*

**Basis:** Cialdini (2001) commitment & consistency; foot-in-door research; ARIA Stream 2
**Application:** Map every onboarding journey as a gradient from lowest to highest commitment. Each step should be the smallest step that meaningfully advances toward the next. Wallet connection should NEVER be the first ask. Value demonstration must precede commitment requests.

### Law 5: The Progressive Revelation Law
*Introduce concepts in order of user necessity, not technical precedence.*

**Basis:** MAYA Principle (Loewy); Berlyne novelty curve; ARIA Stream 5 + 6
**Application:** For Web3 platforms: introduce protection → blockchain proof → wallet → tokens — in that order. Users must understand their goal before they understand the mechanism that delivers it.

---

## THE THREE USER ARCHETYPES (Web3 / IP Context)

### Archetype 1: The Garage Innovator
**Who:** Non-technical solo inventor, 35-65, emotionally invested in their IP
**Fear:** Exploitation (someone steals their idea), feeling stupid
**Motivation:** Recognition, legacy, protection, fair financial return
**Web3 literacy:** Near zero — "blockchain" triggers scam associations
**Design language:** Protection-first, legal-adjacent, human-centred, minimal jargon
**Trust threshold:** Requires substantial trust-building before any Web3 concept is introduced
**Critical do:** Lead with what they get (protected forever), not how it works (blockchain)

### Archetype 2: The IP Investor
**Who:** Sophisticated investor, angel/VC/family office, 30-55
**Fear:** Poor deal quality, regulatory exposure, illiquid assets
**Motivation:** Portfolio diversification, asymmetric upside, early access to IP licensing
**Web3 literacy:** Moderate skepticism — understands crypto but prefers familiar financial frameworks
**Design language:** Deal quality, governance, audit reports, legal clarity
**Trust threshold:** Requires transparency about governance and legal structure before wallet connection
**Critical do:** Show deals before showing platform; show governance before showing tokens

### Archetype 3: The Web3 Native
**Who:** DeFi/NFT participant, DAO contributor, 22-40, technically fluent
**Fear:** Rugs, centralization theater, unfair tokenomics, founder control
**Motivation:** Token appreciation, governance participation, early position in important infrastructure
**Web3 literacy:** High — reads contract code, checks audit reports, tracks token distribution
**Design language:** On-chain transparency, fair tokenomics, real governance, technical depth
**Trust threshold:** Requires contract addresses, audits, and real governance before committing
**Critical do:** Show contracts and tokenomics prominently; DAO governance must be real and visible

---

## SKILL OPERATIONS

### Operation 1: UX_AUDIT
**Trigger:** "Audit the UX of [platform/component]" or when a product is approaching launch
**Output:** Component-by-component psychological audit with priority matrix (P0/P1/P2)

**Steps:**
1. Read all frontend components (pages, components, routing)
2. Map against the 5 Laws — which are violated and how?
3. Identify archetype mismatch points — where does the design fail specific archetypes?
4. Audit copy against Identity Engagement Law
5. Audit onboarding flow against Commitment Gradient Law
6. Map trust signal presence at each stage (T1/T2/T3/T4)
7. Produce priority matrix: P0 (pre-launch), P1 (V1), P2 (V2)

**Output format:** `ARIA_[Platform]_UX_Audit.md` in `docs/aria-ux-study/`

---

### Operation 2: ARCHETYPE_PROFILE
**Trigger:** "Profile the users of [platform]" or "Who are we designing for?"
**Output:** Full psychological profile of 2-4 user archetypes with design implications

**Steps:**
1. Identify the primary user types from product context
2. Map each against: Fear / Motivation / Mental Models / Trust Baseline / Web3 Literacy
3. Identify archetype conflicts (contradictory design needs)
4. Propose resolution strategy (segmented paths, progressive disclosure)
5. Write design language guide per archetype

**Output format:** Section in UX Audit or standalone `ARIA_[Platform]_User_Psychology.md`

---

### Operation 3: COPY_AUDIT
**Trigger:** "Review the copy on [page/component]" or "Improve this CTA"
**Output:** Psychological copy rewrite with principle citation

**Checklist:**
- Identity activation: Which user identity does this language activate? Is it the right one?
- Fluency: Is this as easy to understand as possible? (Reber & Schwarz, 1999)
- Framing: Is this framed as gain or loss? Is that the right frame for the intended behavior?
- Commitment language: Does this ask match the commitment level the user has reached?
- Error messages: Are they blame-free and action-oriented? (Norman, 2013 Gulf of Evaluation)

**Rewrite format:**
```
| Current | Proposed | Principle |
|---|---|---|
| [current copy] | [proposed copy] | [psychological basis] |
```

---

### Operation 4: ONBOARDING_DESIGN
**Trigger:** "Design the onboarding flow for [platform]" or "Why are users dropping off at [point]?"
**Output:** Step-by-step onboarding architecture with commitment gradient mapping

**Framework:**
1. Map current onboarding steps and their commitment levels
2. Identify where commitment level jumps sharply (the drop-off point is always there)
3. Insert micro-commitment steps between the jump
4. Apply Progressive Revelation Law — what must user understand before each step?
5. Design trust signals for each stage (T1/T2/T3/T4)

---

### Operation 5: TRUST_ARCHITECTURE
**Trigger:** "Build trust for [platform]" or "Users are not converting at [step]"
**Output:** Trust signal map + design specifications for each trust stage

**Trust signal inventory:**
| Signal Type | T1 | T2 | T3 | T4 |
|---|---|---|---|---|
| Design quality | Primary | Supporting | - | - |
| Social proof numbers | Supporting | Primary | - | Supporting |
| Case studies / real projects | - | Primary | Supporting | - |
| Audit reports | - | Supporting | Primary | - |
| Safety guarantees | - | - | Primary | - |
| Contract addresses | - | Supporting | Primary | - |
| Community belonging | - | - | Supporting | Primary |
| Recognition / identity | - | - | - | Primary |

---

## PSYCHOLOGICAL PRINCIPLES REFERENCE

The following principles are the most frequently needed in Genesis Holdings UX work. Full citations in individual ARIA Stream documents.

| Principle | Research Basis | Stream | Key Finding |
|---|---|---|---|
| Working Memory Limit | Cowan (2001) | 1 | 3-4 chunks, not 7 — Cowan revised Miller |
| Cognitive Load Theory | Sweller (1988) | 1 | Extraneous load must be eliminated; split-attention causes failure |
| Pre-attentive Processing | Treisman & Gelade (1980) | 1 | Color/size/motion for critical elements; they bypass attention |
| Gestalt Proximity | Wertheimer (1912) | 1 | Close = grouped; spacing encodes meaning |
| Fitts' Law | Fitts (1954) | 1 | Target time = a + b×log₂(2A/W); bigger targets, shorter distances |
| Hick's Law | Hick (1952) | 1 | RT increases logarithmically with choices; chunk aggressively |
| Cognitive Fluency | Reber & Schwarz (1999) | 1 | Easy to read = perceived as true and credible |
| Peak-End Rule | Kahneman (2000) | 1+3 | Users judge by peak + ending, not average |
| Loss Aversion | Kahneman & Tversky (1979) | 2 | Losses loom 2-2.5× larger than equivalent gains |
| Choice Architecture | Thaler & Sunstein (2008) | 2 | Defaults are the most powerful UX tool |
| Social Proof | Cialdini (2001) | 2 | What others do is the strongest behavioral guide |
| Commitment & Consistency | Cialdini (2001) | 2 | Small commitments predict large ones |
| Aesthetics-Usability Effect | Kurosu & Kashimura (1995) | 3 | Beautiful ≈ perceived as working better |
| Emotional Contagion | Hatfield et al. (1993) | 3 | UI tone transmits emotional state to users |
| ABI Trust Model | Mayer et al. (1995) | 4 | Trust = Ability + Benevolence + Integrity |
| Fogg Credibility | Fogg (2003) | 4 | Design quality is the primary first-visit credibility proxy |
| Self-Determination Theory | Deci & Ryan (1985) | 5 | Autonomy + Competence + Relatedness drive engagement |
| Flow State | Csikszentmihalyi (1990) | 5 | Challenge matching skill — calibrate difficulty to user level |
| Zeigarnik Effect | Zeigarnik (1927) | 5 | Incomplete tasks persist in working memory — use progress mechanics |
| MAYA Principle | Loewy (1951) | 5 | Most Advanced Yet Acceptable — novelty balanced with familiarity |
| Web3 Cognitive Tax | Stream 6 synthesis | 6 | 12-18 novel concepts in standard Web3 onboarding vs. 3-4 WM limit |
| Wallet Anxiety | Stream 6 synthesis | 6 | Irreversibility + key management = max loss aversion state |
| IP-NFT Ownership | Belk (1988/2013) applied | 6 | Extended self theory — digital ownership can trigger ownership psychology |
| Creator's Curse | Stream 6 synthesis | 6 | Innovators likely undervalue their own IP at pricing stage |

---

## ANTI-PATTERNS (Dark Patterns — Never Use)

Per ARIA Stream 2, the following are prohibited in all Genesis Holdings products. They violate the "Game B / regenerative economics" founding principle.

1. **Confirmshaming:** CTA declines that shame the user ("No thanks, I don't want to succeed")
2. **Hidden unsubscribe:** Burying opt-out in ways that prevent users from leaving
3. **Roach motel:** Easy to enter, deliberately hard to exit (e.g., subscription cancellation designed to exhaust users)
4. **Artificial scarcity:** "Only 3 left!" when supply is not actually limited
5. **Misdirection:** Visually prominent "wrong" option and visually hidden "right" option
6. **Trick questions:** Pre-ticked consent boxes or double negatives ("Uncheck to not receive emails")
7. **Countdown clocks:** Manufactured urgency timers that reset when they expire
8. **Privacy zuckering:** Designing consent flows to harvest maximum data under the guise of helping users

---

## ETHICAL FRAMEWORK

The `ux-psychology` skill operates within the Genesis Holdings "Game B" ethical framework:

- **Persuasion, not manipulation:** Every psychological technique applied must leave the user better off than they would have been without it. Helping users overcome friction to achieve their genuine goal is ethical. Exploiting psychological vulnerabilities for platform metrics is not.
- **Transparency by design:** If we wouldn't want users to know we're using a specific technique, we shouldn't use it.
- **Alignment test:** Does this UX decision serve the user's interests and the platform's interests simultaneously? If only the platform benefits, it is a dark pattern.

---

## INSTALLATION

Copy to project-level workspace:
```
_warehouse/skills/ux-psychology/ → [project]/ai_workspace/skills/ux-psychology/
```

Link in CLAUDE.md:
```
## SKILLS
- ux-psychology: See ai_workspace/skills/ux-psychology/SKILL.md
  Use for: UX audits, archetype profiling, copy review, onboarding design, trust architecture
```

---

## RESEARCH FOUNDATION

This skill is grounded in the ARIA Workspace Study (2026-06-05). Full research available:

| Stream | File | Size |
|---|---|---|
| Stream 1: Cognitive Architecture | `docs/aria-ux-study/ARIA_Research_Stream_1_Cognitive_Architecture.md` | ~8,000w |
| Stream 2: Behavioral Economics | `docs/reports/ARIA_Research_Stream_2_Behavioral_Economics_UX.md` | ~7,400w |
| Stream 3: Emotional Design | `docs/reports/ARIA_Research_Stream_3_Emotional_Design_Aesthetic_Psychology.md` | ~7,900w |
| Stream 4: Trust Psychology | `ARIA_Research_Stream4_Trust_Psychology.md` | ~6,800w |
| Stream 5: Motivation & Engagement | `research/ARIA_Research_Stream_5_Motivation_Engagement_Habit_Formation.md` | ~6,800w |
| Stream 6: Web3 UX Psychology | `research/ARIA-Stream-6-Web3-UX-Psychology.md` | ~8,585w |

| Paper | File |
|---|---|
| Paper 2: Trust in Decentralized Systems | `docs/aria-ux-study/ARIA_Paper_2_Trust_in_Web3.md` |
| Paper 3: The Innovator's Interface | `docs/aria-ux-study/ARIA_Paper_3_Innovators_Interface.md` |

---

*ux-psychology SKILL | v1.0 | Genesis Holdings Warehouse | 2026-06-05*
*Founding research: ARIA Workspace Study | Researcher: Claude Code (claude-sonnet-4-6)*
*Guardian: Alastair Finlayson-King*
