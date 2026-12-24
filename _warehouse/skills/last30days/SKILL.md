# SKILL: last30days
## Real-Time Multi-Platform Research Sweep
### Version: 1.0 | Date: 2026-06-14
### Warehouse: genesis_holdings/_warehouse/skills/last30days/
### Source: github.com/addyosmani/last30days-skill | Author: Addy Osmani
### Status: ACTIVE — available to all Genesis Holdings companies
### ARIA tier: Tier 1 extended (replaces single-source Perplexity for trend/community research)

---

## WHAT THIS SKILL DOES

Searches 8+ live platforms simultaneously for what communities are actually discussing, upvoting, and sharing on any topic in the past 30 days. Returns synthesised findings with real citations, engagement data, and cross-platform convergence signals.

**This is not academic research.** For peer-reviewed literature, use `auto-research`. This skill finds what practitioners, communities, and markets are saying *right now* — the signal that academic databases have a 12-24 month lag on.

**Genesis applications:**
- Market research: "What are people saying about IP tokenisation in the last 30 days?"
- Competitor intelligence: "What is the community saying about [competitor product]?"
- Technology pulse: "What's trending on ZK proofs / algorithmic trading / DeFi attestation?"
- Research currency: "What has emerged on [our research topic] since we last looked?"
- Brand intelligence: "What do communities think of [market category] right now?"
- Prediction markets: "What are people betting on in [domain] via Polymarket?"

---

## WHEN TO USE THIS SKILL

| Trigger | Who invokes | Frequency |
|---|---|---|
| ARIA Tier 1 for trend/community data | Any Avatar with research function | As needed |
| Before a board meeting — market update | CEO avatars | Monthly |
| Before competitor analysis | market_development, CEO avatars | Before any outreach sprint |
| Research update sweep — existing topic | Any Avatar on a research task | Quarterly minimum |
| Validation of new market assumption | CEO, CFO avatars | Before any major commercial decision |
| Technology monitoring | senior_developer, board_cto_platform | Monthly for active tech areas |

**Use `auto-research` instead when:** the task requires peer-reviewed sources, patent prior art, or academic depth. These skills are complementary — last30days first to understand the live landscape, then auto-research to build the evidence base.

---

## INVOCATION

**Basic:**
```
/last30days [topic]
```

**With flags:**
```
/last30days [topic] --days=60          # extend lookback window
/last30days [topic] --quick            # faster, fewer sources (8-12 per platform)
/last30days [topic] --deep             # comprehensive (50-70 per source)
/last30days [topic] --sources=reddit   # single platform
/last30days "X vs Y"                   # comparative mode (3 parallel passes + side-by-side table)
```

**Genesis standard invocation for market research:**
```
/last30days "[topic relevant to the company]" --deep
```

**Genesis standard invocation for technology monitoring:**
```
/last30days "[technology area]" --sources=hn --sources=reddit
```

---

## SOURCES SEARCHED

| Source | API required | Cost |
|---|---|---|
| Reddit | ScrapeCreators (preferred) or OpenAI web search fallback | Paid / Fallback |
| X / Twitter | Browser auth tokens (CT0 + AUTH_TOKEN) or xAI API | Free cookies or paid |
| YouTube | yt-dlp (local install) | Free |
| Hacker News | Algolia API | **Free — no key needed** |
| Polymarket | Gamma API | **Free — no key needed** |
| Bluesky | App password credentials | **Free** |
| TikTok | ScrapeCreators | Paid |
| Instagram Reels | ScrapeCreators | Paid |
| Web | Brave / Parallel AI / OpenRouter | Optional — paid |

**Minimum viable (zero paid APIs):** Hacker News + YouTube + Bluesky + Reddit fallback via OpenAI web search. Covers HN community signal + video discourse + Bluesky tech commentary + Reddit via search.

**Full coverage:** Add ScrapeCreators key for Reddit/TikTok/Instagram and X auth tokens.

---

## OUTPUT STRUCTURE

The skill produces:
1. Narrative summary — "what's actually being said" synthesis
2. 3-5 key patterns with source attribution (community voice first, journalism second)
3. Engagement data — "8 Reddit threads (455 upvotes) + 31 X posts (183 likes)"
4. Cross-platform convergence flags — when the same signal appears across multiple platforms simultaneously
5. Follow-up suggestions — contextual next steps

**Auto-save:** Every run exports a full markdown briefing to `~/Documents/Last30Days/[topic].md`

---

## GENESIS INTEGRATION PROTOCOL

### Step 1 — Invoke and save output
Run the skill. The auto-save creates `~/Documents/Last30Days/[topic].md`.

### Step 2 — Copy output to node working artifacts
Copy the briefing to the appropriate Layer 4 location:
```
[company_root]/research/last30days/[date]_[topic].md
```

### Step 3 — Log Bead
```powershell
& "GENESIS_HOLDINGS_PATH\_warehouse\skills\paperclip-task-manager\scripts\beads_log.ps1" `
  -Level "COMPANY" `
  -Node "[current company node]" `
  -PaperclipIssueId "[issue ID]" `
  -Tags "skill:last30days,research:trend,topic:[topic keyword]" `
  -Content "last30days sweep: [topic] | Key findings: [2-3 sentence summary] | Source: ~/Documents/Last30Days/[topic].md | Engagement signal: [top signal] | Next action: [what this research informs]"
```

### Step 4 — Feed into ARIA pipeline if warranted
If the sweep surfaces a significant market signal → escalate to ARIA Tier 2 (auto-research) for depth.
If the sweep surfaces a technology development relevant to TRUSTI/IP ACCESS → flag to board_cto_platform.
If the sweep surfaces a competitor development → flag to CEO avatar at the relevant company.

---

## INSTALLATION

**Recommended (Claude Code marketplace):**
```
/plugin marketplace add mvanhorn/last30days-skill
/plugin install last30days@last30days-skill
```

**Manual:**
```bash
git clone https://github.com/addyosmani/last30days-skill.git ~/.claude/skills/last30days
```

**Prerequisites:**
- Node.js 22+ (required for X search functionality)
- yt-dlp (for YouTube): `pip install yt-dlp`

**Environment configuration** — `~/.config/last30days/.env` (chmod 600):
```
# Free paths (no paid APIs needed)
BSKY_HANDLE=your.handle.bsky.social
BSKY_APP_PASSWORD=xxxx-xxxx-xxxx-xxxx

# For full Reddit coverage (paid)
SCRAPECREATORS_API_KEY=sk-...

# For X/Twitter (browser cookie method — free)
AUTH_TOKEN=...
CT0=...

# Optional web search expansion
BRAVE_API_KEY=...
```

**Guardian note:** ScrapeCreators (Reddit/TikTok/Instagram) is the primary paid dependency. HN + YouTube + Bluesky provide meaningful coverage at zero cost. Recommend starting with the free path and evaluating whether paid Reddit coverage adds enough signal for the investment.

---

## PERFORMANCE

- **Typical runtime:** 2-8 minutes (parallel across all enabled sources)
- **Quick mode:** 8-12 results per source, skips supplemental phase
- **Deep mode:** 50-70 results per source, extended supplemental search

---

## SKILL LIMITATIONS

- Does not replace peer-reviewed academic research — see `auto-research` for that
- Social platform data reflects community discourse, not expert consensus
- Engagement metrics (upvotes, likes) measure resonance, not accuracy
- Paid API dependency for full Reddit/TikTok/Instagram coverage
- Runtime 2-8 minutes is too slow for synchronous within-session use — treat as an async task: invoke, continue other work, read briefing when complete

---

*last30days skill | v1.0 | Genesis Holdings Warehouse | 2026-06-14*
*Source: addyosmani/last30days-skill (MIT) | ARIA Tier 1 extension*
*Available to: all Genesis Holdings companies and avatars with research function*
