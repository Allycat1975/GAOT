---
skill: legacy-data-graph
version: 1.0
status: active
warehouse: genesis_holdings/_warehouse/skills/legacy-data-graph/
---

# SKILL: Legacy Data Knowledge Graph

## Purpose
Transform any folder of legacy documents into a queryable knowledge graph.
Supports Excel (full depth), Word, PDF, CSV, and Markdown.
Output: JSON nodes/edges + SQLite DB + interactive D3.js graph visualization.

## When to invoke
- User wants to query their documents, spreadsheets, or legacy data
- "analyse my folder", "query my files", "what formulas reference X", "find all VBA functions"
- Any question requiring understanding of file relationships or content at scale

---

## STEP 1 — Install dependencies (first time only)

```powershell
cd "C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\skills\legacy-data-graph"
pip install -r requirements.txt
```

---

## STEP 2 — Build the graph

```powershell
python "C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\skills\legacy-data-graph\extract.py" "FOLDER_PATH"
```

Optional: specify output dir (default is `FOLDER_PATH\_graph_output\`):
```powershell
python extract.py "FOLDER_PATH" --output "OUTPUT_PATH"
```

The extractor will print a summary. Output files land in `_graph_output\`.

---

## STEP 3 — Query the graph

```powershell
# Graph summary (node/edge counts by type)
python query.py "FOLDER_PATH\_graph_output\graph.db" --summary

# Full-text search across all nodes
python query.py "FOLDER_PATH\_graph_output\graph.db" "revenue"

# Filter by node type
python query.py "FOLDER_PATH\_graph_output\graph.db" "" --type VBAFunction
python query.py "FOLDER_PATH\_graph_output\graph.db" "" --type NamedRange
python query.py "FOLDER_PATH\_graph_output\graph.db" "profit" --type Cell

# Increase result limit
python query.py "FOLDER_PATH\_graph_output\graph.db" "cashflow" --limit 20

# Raw JSON (for programmatic use)
python query.py "FOLDER_PATH\_graph_output\graph.db" "tax" --json
```

**Node types available:**
| Type | Description |
|------|-------------|
| `File` | Top-level file (Excel, Word, PDF, CSV) |
| `Sheet` | Excel worksheet |
| `Cell` | Formula cell (=SUM, =VLOOKUP, etc.) |
| `NamedRange` | Excel named range |
| `Table` | Excel Table or Word/PDF table |
| `Column` | Table column or CSV column |
| `VBAModule` | VBA code module |
| `VBAFunction` | VBA Sub or Function declaration |
| `Section` | Heading section in Word/Markdown/PDF |

---

## STEP 4 — Visual graph

Tell the user to open this file in their browser:
```
FOLDER_PATH\_graph_output\graph_visualization.html
```

Features: force-directed layout, filter by node type, click nodes to inspect, search/highlight.

---

## What gets extracted

### Excel (.xlsx / .xlsm / .xlsb / .xls)
- Workbook metadata: creator, title, dates, company, category
- All sheets: name, state (hidden/visible), dimensions, row count, headers, data sample (5 rows)
- **All formula cells**: formula string, data type, row/column, comment, parsed references
- **Cell dependency graph**: cross-sheet reference edges (Sheet A → Sheet B)
- External workbook references flagged as edges
- Named ranges: name + `refers_to` expression
- Excel Tables: name, range, column schema (all columns)
- **VBA modules**: full code extracted via oletools
- **VBA Sub/Function declarations**: name, type, parameters, body (up to 3000 chars)
- Named range usage wired as edges from Cell → NamedRange

### Word (.docx / .doc)
- Core properties: author, title, subject, word count
- Heading → Section nodes with content
- Embedded tables: headers + sample rows

### PDF
- Page count, metadata
- Page text (up to 6000 chars/page)
- Extracted tables with headers and sample rows

### CSV
- Headers as Column nodes
- Data sample, row/column counts

### Text / Markdown
- Full content (up to 20k chars)
- Heading-based Section nodes for Markdown

---

## Output files

| File | Description |
|------|-------------|
| `graph_nodes.json` | All nodes as JSON array |
| `graph_edges.json` | All edges/relationships as JSON array |
| `graph_index.md` | Human-readable node index by type |
| `graph.db` | SQLite database with FTS5 full-text search |
| `graph_visualization.html` | Self-contained D3.js interactive visualization |

---

## Productisation roadmap (notes for Phase 2+)

**Phase 2 — Semantic search:** Add `sentence-transformers` + `chromadb` for embedding-based
natural language querying ("find formulas that calculate margin") without exact keyword matching.

**Phase 3 — True graph DB:** Swap SQLite for Neo4j. Enables Cypher queries like
`MATCH (c:Cell)-[:CROSS_SHEET_REFERENCE]->(s:Sheet) RETURN c,s`.

**Phase 4 — REST API:** Wrap `extract.py` + `query.py` in FastAPI. Endpoints:
- `POST /ingest` — trigger extraction on a folder
- `GET /query?q=revenue&type=Cell` — query the graph
- `GET /graph/{id}/neighbors` — get neighbors of a node
- `GET /summary` — stats

This becomes a self-hosted or cloud-hosted service sellable per-workspace or per-query.
