# SKILL: auto-research
## Autonomous Research, Synthesis, and Evidence Building
### Version: 1.0 | Date: 2026-05-16
### Warehouse: genesis_holdings/_warehouse/skills/auto-research/
### Status: ACTIVE

---

## WHAT THIS SKILL DOES

The `auto-research` skill enables an agent to conduct comprehensive, academically rigorous research on any topic relevant to a Genesis Holdings venture — autonomously, without the Guardian having to specify every search query. It combines web search, document reading, paper synthesis, and structured output into a single workflow.

**This skill exists because:** Research tasks require breadth (many sources), depth (reading full papers), synthesis (connecting findings to specific claims), and structured output (usable in patent filings and academic papers). No single tool call does all of this. The skill orchestrates them.

---

## WHEN TO USE THIS SKILL

Invoke `auto-research` when:
- A venture has claims that need peer-reviewed support
- A new technology area needs mapping before IP work begins
- An ARIA research project phase requires a literature review
- The Guardian says "find everything relevant to X"
- A paper draft needs citations and the underlying science filled in
- A prior art search needs academic (not just patent) context

---

## RESEARCH STANDARDS (Non-Negotiable)

```
1. ACADEMIC RIGOUR FIRST. Every claim in a research output must be traceable 
   to a specific source: paper title, authors, journal, year, DOI where possible.
   "General knowledge" is not a citation.

2. DISTINGUISH SOURCE QUALITY:
   - Tier 1: Peer-reviewed journals (highest weight)
   - Tier 2: Conference proceedings, preprints (arXiv, SSRN) with institutional affiliation
   - Tier 3: Technical reports, government publications
   - Tier 4: Commercial sources, manufacturer claims (lowest weight — note explicitly)
   Never present Tier 4 claims as scientific fact.

3. REPORT WHAT THE EVIDENCE ACTUALLY SAYS. If the literature contradicts the 
   venture's current claims, report that directly. Research that confirms only 
   what we want to believe is worthless.

4. QUANTIFY WHERE POSSIBLE. "Reduces friction" is useless. "Reduces friction 
   factor by 12–18% at Re = 8,000–15,000 (Smith et al., 2019)" is useful.

5. NOTE GAPS. If a specific claim has no peer-reviewed support, say so clearly. 
   That gap is a research opportunity — either for the ARIA project or for 
   commissioning external research.

6. NO PSEUDOSCIENCE. Flag any source that makes claims contradicting established 
   physics (perpetual motion, negative friction, over-unity energy). Note it as 
   such. Do not cite it as evidence.
```

---

## SKILL OPERATIONS

### Operation 1: DOMAIN_SURVEY
**Trigger:** "Survey the research landscape for [topic]" or at the start of any ARIA research project

**What it does:** Maps the entire academic field relevant to a venture's claims. Identifies the key papers, the key researchers, the key journals, the state of consensus, and the open questions.

**Steps:**
1. Identify 5–8 core search queries covering the domain from multiple angles
2. Run all searches (web search + academic databases if accessible)
3. Read the top 3–5 most relevant papers found in full
4. Read any papers already present in the brand's `research/` folder
5. Identify: (a) what is established consensus, (b) what is actively debated, (c) what has no peer-reviewed literature
6. Map findings to the venture's specific claims — which claims are supported, which are contested, which have no support
7. Produce: `research/papers/literature_review.md` with full citations

**Output format:** See `templates/literature_review_template.md`

---

### Operation 2: CLAIM_EVIDENCE_BUILD
**Trigger:** "Build evidence for [specific claim]" or when a patent claim needs academic backing

**What it does:** Targeted search for peer-reviewed evidence supporting (or challenging) a specific IP claim. More focused than DOMAIN_SURVEY.

**Steps:**
1. State the claim precisely in scientific language
2. Identify the underlying physical/chemical mechanism the claim depends on
3. Search for peer-reviewed papers on that mechanism
4. Extract quantitative data from those papers (numbers, units, conditions)
5. Assess whether the data supports the claim as stated, or requires reframing
6. If reframing needed: propose the revised claim language supported by the evidence
7. Produce: `research/papers/evidence_[claim_name].md`

---

### Operation 3: PAPER_SYNTHESIS
**Trigger:** "Read and synthesise [paper/document]" or when specific documents need extracting

**What it does:** Reads a specific paper (PDF, docx, or web page) and extracts structured information relevant to the venture.

**Steps:**
1. Read the full document
2. Extract: abstract, methodology, key results (with numbers), conclusions, limitations
3. Map to venture claims: which claims does this paper support? challenge? inform?
4. Extract exact quotable passages (with page numbers if available)
5. Note citation details for the bibliography
6. Produce: a structured note in `research/papers/notes/[paper_author_year].md`

---

### Operation 4: COMPETITIVE_INTELLIGENCE
**Trigger:** "Research competitors in [space]" or when a new competitor is identified

**What it does:** Maps the competitive landscape — commercial products, academic research groups, patent holders — relevant to a venture's technology area.

**Steps:**
1. Identify commercial products in the space (what exists, what it claims, what evidence supports those claims)
2. Identify academic research groups working in the area
3. Identify patent holders (cross-reference with Marcus Webb prior art work)
4. Assess: how does the venture differentiate from each?
5. Produce: `research/competitive_intelligence.md`

---

## PDF READING PROTOCOL (Windows)

When PDFs are present in the workspace and pdftoppm is unavailable:

```python
# Use PyMuPDF (installed: PyMuPDF 1.27.2)
import fitz  # PyMuPDF
doc = fitz.open("path/to/paper.pdf")
text = ""
for page in doc:
    text += page.get_text()
print(text)
```

Run via: `python -c "import fitz; doc=fitz.open('PATH'); [print(p.get_text()) for p in doc]"`

---

## SEARCH STRATEGY GUIDE

For any technical research topic, use this query structure:

**Layer 1 — Core mechanism:** `"[specific phenomenon]" pipe flow Reynolds number`
**Layer 2 — Application:** `"[phenomenon]" irrigation "distribution uniformity"`  
**Layer 3 — Materials:** `PTFE surface "drag reduction" OR "friction factor" pipe`
**Layer 4 — Prior art academic:** `"[inventor/Schauberger]" vortex water flow review`
**Layer 5 — Quantitative:** `"friction factor" "swirl flow" pipe "experimental" results`
**Layer 6 — Review papers:** `"review" "vortex flow" pipe "energy" irrigation`

Always search for **review papers** first — they synthesise the field and contain the key citations already assembled.

---

## INSTALLATION

Copy to adapter skills directory:
```
_warehouse/skills/auto-research/ → adapters/claude-local/skills/auto-research/
```

---

*auto-research skill | v1.0 | Genesis Holdings Warehouse | 2026-05-16*
