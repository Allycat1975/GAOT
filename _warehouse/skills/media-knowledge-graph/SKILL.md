---
skill: media-knowledge-graph
version: 1.0
status: active
warehouse: genesis_holdings/_warehouse/skills/media-knowledge-graph/
---

# SKILL: Media & Bookmark Knowledge Graph

## Purpose
Transform YouTube videos, playlists, browser bookmarks, and URL lists into a
queryable knowledge graph with full transcripts, visual frame analysis (Claude Vision),
topic extraction, and D3.js visualization.

## When to invoke
- "process my bookmarks", "analyse this playlist", "build a knowledge graph from these URLs"
- "what topics appear across all these videos", "find frames about X"
- Any question requiring synthesis across multiple videos, articles, or bookmarked content

## Mandatory creative-memory preflight

For any creative request involving an effect, visual treatment, style, motion behavior or image direction, search Genesis prior work before proposing or generating:

```powershell
python creative_memory.py preflight "<requested effect or method>"
```

This searches the trusted Creative Director media graph together with owned techniques, approved assets, decisions and known failure controls. Record what transfers and what must not transfer in the project brief or decision trace.

Audit transcript coverage with:

```powershell
python creative_memory.py audit
```

---

## STEP 1 — Install dependencies

```powershell
cd "C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\skills\media-knowledge-graph"
pip install -r requirements.txt

# ffmpeg (required for frame extraction) — if not already installed:
winget install ffmpeg
```

---

## STEP 2 — Set API key for visual frame analysis

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
$env:GENESIS_ALLOW_EXTERNAL_VISION = "1"
```

The second variable is a separate explicit opt-in because frame bytes leave the workspace. Or add
the values to `~/.config/watch/.env`. Without the opt-in, frame extraction still runs but no
external visual description is requested, even when a key is present.

---

## STEP 3 — Ingest

### YouTube video
```powershell
python ingest.py "https://youtube.com/watch?v=VIDEO_ID"
```

### YouTube playlist
```powershell
python ingest.py "https://youtube.com/playlist?list=PLAYLIST_ID"
python ingest.py "https://youtube.com/playlist?list=PLAYLIST_ID" --max-videos 20
```

### Browser bookmarks (Chrome/Firefox HTML export)
```powershell
python ingest.py "C:\Users\Laurien\Downloads\bookmarks.html"
```

### URL list (text file, one URL per line)
```powershell
python ingest.py "C:\path\to\urls.txt"
```

### Folder of URL/bookmark files
```powershell
python ingest.py "C:\path\to\url_folder\"
```

### Single webpage
```powershell
python ingest.py "https://example.com/article"
```

### Local video file
```powershell
python ingest.py "C:\path\to\video.mp4"
```

### Common options
```powershell
--output "C:\path\to\output"    # custom output dir
--frames-every 60               # frame every 60s (default: 120)
--max-frames 30                 # cap frames per video (default: 20)
--no-download                   # captions + metadata only, no video (faster)
--keep-video                    # don't delete video file after frame extraction
--max-videos 10                 # limit playlist to first N videos
```

---

## STEP 4 — Query

```powershell
cd "_media_graph_output"

# Summary stats
python query.py graph.db --summary

# Top topics across all content
python query.py graph.db --topics

# Full-text search
python query.py graph.db "machine learning"

# Filter by node type
python query.py graph.db "" --type Video
python query.py graph.db "" --type Frame
python query.py graph.db "neural network" --type Frame    # find frames about X
python query.py graph.db "chapter" --type Chapter         # find specific chapters

# More results
python query.py graph.db "pricing" --limit 20

# Raw JSON
python query.py graph.db "tokenomics" --json
```

### Strategic reasoning
```powershell
# Build a higher-order synthesis over states + transcript evidence
python reason.py graph.db "How should we think about market timing here?"

# Add project context
python reason.py graph.db "What should we do next?" --project "theFOREST theSOUK"

# Consult trusted graphs from the registry as well
python reason.py graph.db "What should we do next?" --project "theFOREST" --registry ".\graph_registry.json"

# Add extra graphs or scan a graph root
python reason.py graph.db "What should we do next?" --extra-graph "C:\path\to\another\graph.db"
python reason.py graph.db "What should we do next?" --graph-root "_warehouse\knowledge"

# Machine-readable output
python reason.py graph.db "What should we do next?" --project "theFOREST" --json
```

`reason.py` stores lightweight snapshots in `reasoning_memory.db`, so repeated runs can mark surfaced
states as `new`, `stable`, `changed`, or `retired`. When `--project` is supplied it now also:
- pulls project-tagged states directly from trusted graphs
- translates adjacent graph evidence into project-specific transfer briefs
- shows which variables make an outside graph relevant to `theFOREST`, `theSOUK`, or other projects

**Node types:**
| Type | Description |
|------|-------------|
| `Source` | The root input (playlist URL, bookmark file, URL list) |
| `Playlist` | YouTube playlist |
| `BookmarkFolder` | Browser bookmark folder |
| `Video` | A video with full metadata |
| `Webpage` | A scraped web page |
| `Transcript` | Full timestamped transcript |
| `Chapter` | Timed segment (native or synthetic) |
| `Frame` | Keyframe with Claude Vision description |
| `Section` | Heading section in a webpage |
| `Topic` | Cross-content keyword/concept node |

---

## STEP 5 — Open visual graph

Open in browser (do NOT open in VS Code preview):
```
_media_graph_output\graph_visualization.html
```

Features: force-directed layout, filter by node type (click legend buttons), search/highlight, click any node for details + URL.

---

## What gets extracted — complete list

### YouTube / Video
- **Metadata:** title, description (up to 8000 chars), channel, channel URL, channel ID,
  follower count, duration, upload date, timestamp, view count, like count, comment count,
  tags, categories, thumbnail URL, language, available subtitle/auto-caption languages,
  age limit, live/was-live status, embed status
- **Native chapters** → Chapter nodes with start/end time, title
- **Transcript:** full text, word count, segment count, ALL timed segments preserved,
  language. Synthetic chapters created if no native chapters exist.
- **Frames:** extracted via ffmpeg (every 120s by default), Claude Vision describes
  ALL visible content in each frame: text/slides, charts/diagrams, code, demos,
  environment, objects, people, key concepts
- **Topics:** extracted from description + tags + transcript + every frame description
  → shared Topic nodes enable cross-video/cross-content queries

### Webpage / Bookmark
- **Metadata:** title, meta description, og:title/type/image/site_name, author,
  published/modified date, keywords, JSON-LD structured data, content-type, language
- **Canonical URL** + final redirected URL
- **Headings** (h1-h6) → Section nodes
- **Body text** (up to 25,000 chars, noise-stripped: nav/footer/scripts removed)
- **Outbound links** (up to 60) with link text
- **Images** with alt text (up to 30)
- **Topics** extracted from title + body text

### Bookmark file
- Full folder hierarchy → BookmarkFolder nodes
- add_date preserved
- Each URL processed as video or webpage

---

## Output files

| File | Description |
|------|-------------|
| `graph_nodes.json` | All nodes (complete, untruncated) |
| `graph_edges.json` | All edges/relationships |
| `graph_index.md` | Human-readable node index |
| `graph.db` | SQLite with FTS5 full-text search |
| `graph_visualization.html` | Interactive D3.js graph |
| `_work/` | Temporary working files (frames, VTT files) |

---

## Productisation roadmap

| Phase | Addition | Value |
|-------|----------|-------|
| 2 | Embeddings + ChromaDB | Semantic search: "find content about pricing models" |
| 3 | Neo4j | Cypher queries; relationship traversal at scale |
| 4 | FastAPI REST API | `/ingest`, `/query`, `/topics`, `/graph/{id}/neighbors` |
| 5 | Speaker diarisation | Who said what, when |
| 6 | Entity extraction | Named entities linked across content |

**Commercial positioning:** "Point it at any YouTube playlist, bookmarks export, or URL list
and get a queryable knowledge graph with visual frame analysis" — immediately useful to
researchers, analysts, content creators, and enterprise knowledge management teams.
