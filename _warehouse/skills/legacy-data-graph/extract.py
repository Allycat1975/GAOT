"""
Legacy Data Knowledge Graph Builder
Usage: python extract.py <folder_path> [--output <output_dir>]

Extracts ALL content from Excel, Word, PDF, CSV, and text files into a
queryable knowledge graph (JSON + SQLite + D3.js visualization).
"""

import sys
import os
import json
import re
import sqlite3
import csv
import argparse
from pathlib import Path
from datetime import datetime
import uuid


# ── GRAPH MODEL ──────────────────────────────────────────────────────────────

class Node:
    def __init__(self, node_type, label, properties=None, source_file=None):
        self.id = uuid.uuid4().hex  # 32 hex chars — collision-free at any realistic scale
        self.type = node_type
        self.label = label
        self.properties = properties or {}
        self.source_file = source_file
        self.created_at = datetime.now().isoformat()


class Edge:
    def __init__(self, source_id, target_id, edge_type, properties=None):
        self.id = uuid.uuid4().hex
        self.source_id = source_id
        self.target_id = target_id
        self.type = edge_type
        self.properties = properties or {}


class Graph:
    def __init__(self):
        self.nodes = {}
        self.edges = []

    def add_node(self, node):
        self.nodes[node.id] = node
        return node.id

    def add_edge(self, source_id, target_id, edge_type, properties=None):
        if source_id and target_id and source_id != target_id:
            edge = Edge(source_id, target_id, edge_type, properties)
            self.edges.append(edge)
            return edge

    def to_dict(self):
        return {
            "nodes": [
                {
                    "id": n.id,
                    "type": n.type,
                    "label": n.label,
                    "properties": n.properties,
                    "source_file": n.source_file,
                    "created_at": n.created_at,
                }
                for n in self.nodes.values()
            ],
            "edges": [
                {
                    "id": e.id,
                    "source": e.source_id,
                    "target": e.target_id,
                    "type": e.type,
                    "properties": e.properties,
                }
                for e in self.edges
            ],
        }


# ── FORMULA REFERENCE PARSER ─────────────────────────────────────────────────

EXCEL_FUNCTIONS = {
    'SUM','AVERAGE','COUNT','COUNTA','COUNTIF','COUNTIFS','IF','IFS','AND','OR','NOT',
    'TRUE','FALSE','VLOOKUP','HLOOKUP','INDEX','MATCH','XLOOKUP','LEFT','RIGHT','MID',
    'LEN','TRIM','UPPER','LOWER','CONCATENATE','CONCAT','TEXTJOIN','TEXT','DATE','TODAY',
    'NOW','YEAR','MONTH','DAY','MAX','MIN','LARGE','SMALL','RANK','SUMIF','SUMIFS',
    'AVERAGEIF','AVERAGEIFS','IFERROR','ISBLANK','ISNUMBER','ISTEXT','ROUND','ROUNDUP',
    'ROUNDDOWN','INT','MOD','ABS','OFFSET','INDIRECT','ROW','COLUMN','ROWS','COLUMNS',
    'CHOOSE','SWITCH','LOOKUP','TRANSPOSE','NPV','IRR','PMT','PV','FV','RATE','UNIQUE',
    'SORT','FILTER','LET','LAMBDA','BYROW','BYCOL','MAP','REDUCE','SCAN','STOCKHISTORY',
    'PRICE','YIELD','VALUE','DATEVALUE','TIMEVALUE','EDATE','EOMONTH','NETWORKDAYS',
    'WORKDAY','DAYS','DATEDIF','SUBSTITUTE','REPLACE','FIND','SEARCH','EXACT','REPT',
    'CHAR','CODE','CLEAN','PROPER','FIXED','DOLLAR','HYPERLINK','N','NA','TYPE',
    'INFO','CELL','ERROR','ISERROR','ISERR','ISNA','ISREF','ISFORMULA','ISODD','ISEVEN',
    'ODD','EVEN','CEILING','FLOOR','TRUNC','SIGN','POWER','SQRT','LOG','LOG10','EXP',
    'LN','PI','SIN','COS','TAN','ASIN','ACOS','ATAN','ATAN2','DEGREES','RADIANS',
    'SUMPRODUCT','MMULT','MINVERSE','MDETERM','TRANSPOSE','FREQUENCY','PERCENTILE',
    'PERCENTRANK','QUARTILE','STDEV','STDEVP','VAR','VARP','MEDIAN','MODE','CORREL',
    'COVAR','FORECAST','GROWTH','TREND','LINEST','LOGEST','NORMDIST','NORMINV',
    'NORMSDIST','NORMSINV','TDIST','TINV','FDIST','FINV','CHIDIST','CHIINV','CONFIDENCE',
    'CRITBINOM','BINOMDIST','HYPGEOMDIST','POISSON','EXPONDIST','WEIBULL','LOGNORMDIST',
    'LOGINV','ZTEST','TTEST','FTEST','CHITEST','INDEX','AREAS','ADDRESS',
}


def parse_formula_references(formula):
    """Return all cell refs, sheet refs, and named range refs from a formula string."""
    if not formula or not formula.startswith('='):
        return []

    refs = []

    # External workbook: [Book.xlsx]Sheet!A1
    ext = re.finditer(r'\[([^\]]+)\]\'?([^\'!]+)\'?!(\$?[A-Z]+\$?[0-9]+(?::\$?[A-Z]+\$?[0-9]+)?)', formula, re.I)
    for m in ext:
        refs.append({"type": "external", "workbook": m.group(1), "sheet": m.group(2).strip("'"), "range": m.group(3)})

    # Scrub external refs before further parsing
    clean = re.sub(r'\[[^\]]+\][^\s,)]+', '', formula)

    # Cross-sheet: 'Sheet Name'!A1 or Sheet1!A1
    cross = re.finditer(r"'([^']+)'!(\$?[A-Z]+\$?[0-9]+(?::\$?[A-Z]+\$?[0-9]+)?)|([A-Za-z_][A-Za-z0-9_]*)!(\$?[A-Z]+\$?[0-9]+(?::\$?[A-Z]+\$?[0-9]+)?)", clean)
    matched_spans = []
    for m in cross:
        sheet = m.group(1) or m.group(3)
        ref_range = m.group(2) or m.group(4)
        refs.append({"type": "cross_sheet", "sheet": sheet, "range": ref_range})
        matched_spans.append((m.start(), m.end()))

    # Remove cross-sheet refs from clean string
    for start, end in sorted(matched_spans, reverse=True):
        clean = clean[:start] + ' ' * (end - start) + clean[end:]

    # Local ranges: A1:B10
    for m in re.finditer(r'\b(\$?[A-Z]{1,3}\$?[0-9]{1,7}):(\$?[A-Z]{1,3}\$?[0-9]{1,7})\b', clean, re.I):
        refs.append({"type": "range", "range": f"{m.group(1)}:{m.group(2)}"})

    # Named ranges (capitalised identifiers that are not Excel functions)
    for m in re.finditer(r'\b([A-Z][A-Z0-9_]{2,})\b', clean):
        name = m.group(1)
        if name not in EXCEL_FUNCTIONS:
            refs.append({"type": "named_range", "name": name})

    return refs


# ── EXCEL EXTRACTOR ───────────────────────────────────────────────────────────

def process_excel(filepath, graph):
    try:
        import openpyxl
    except ImportError:
        print(f"  [SKIP] openpyxl not installed — pip install openpyxl")
        return

    print(f"  [EXCEL] {filepath.name}")
    rel = str(filepath)

    file_node = Node("File", filepath.name, {
        "extension": filepath.suffix,
        "size_bytes": filepath.stat().st_size,
        "path": rel,
        "file_type": "excel",
    }, rel)
    file_id = graph.add_node(file_node)

    try:
        wb = openpyxl.load_workbook(filepath, data_only=False, keep_vba=True)
    except Exception as e:
        print(f"    [ERROR] Cannot open: {e}")
        return

    # Workbook properties
    props = wb.properties
    if props:
        file_node.properties.update({k: v for k, v in {
            "creator": props.creator,
            "last_modified_by": props.lastModifiedBy,
            "created": str(props.created) if props.created else None,
            "modified": str(props.modified) if props.modified else None,
            "title": props.title,
            "description": getattr(props, "description", None),
            "company": props.company,
            "category": props.category,
            "keywords": props.keywords,
        }.items() if v})

    # Named ranges (workbook-level)
    named_range_ids = {}
    try:
        for name, defn in wb.defined_names.items():
            refers_to = defn.attr_text if hasattr(defn, 'attr_text') else str(defn)
            nr = Node("NamedRange", name, {
                "refers_to": refers_to,
                "scope": "workbook",
                "workbook": filepath.name,
            }, rel)
            nr_id = graph.add_node(nr)
            graph.add_edge(file_id, nr_id, "DEFINES_NAMED_RANGE")
            named_range_ids[name.upper()] = nr_id
    except Exception:
        pass

    # Sheets
    sheet_ids = {}
    all_formula_cells = {}  # (sheet_name, coord) -> cell_node_id

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]

        sheet_node = Node("Sheet", f"{filepath.name} → {sheet_name}", {
            "sheet_name": sheet_name,
            "workbook": filepath.name,
            "sheet_state": ws.sheet_state,
            "max_row": ws.max_row,
            "max_column": ws.max_column,
            "dimensions": ws.dimensions,
        }, rel)
        sheet_id = graph.add_node(sheet_node)
        graph.add_edge(file_id, sheet_id, "CONTAINS")
        sheet_ids[sheet_name] = sheet_id

        # Excel Tables
        try:
            for tbl in ws.tables.values():
                tbl_name = tbl.displayName or tbl.name or f"Table_{sheet_name}"
                tbl_node = Node("Table", tbl_name, {
                    "table_ref": tbl.ref,
                    "sheet": sheet_name,
                    "workbook": filepath.name,
                    "style": tbl.tableStyleInfo.name if tbl.tableStyleInfo else None,
                }, rel)
                tbl_id = graph.add_node(tbl_node)
                graph.add_edge(sheet_id, tbl_id, "CONTAINS")

                for col in tbl.tableColumns:
                    col_node = Node("Column", f"{tbl_name}.{col.name}", {
                        "column_name": col.name,
                        "column_id": col.id,
                        "table": tbl_name,
                        "sheet": sheet_name,
                        "workbook": filepath.name,
                        "totals_function": col.totalsRowFunction,
                        "calculated_formula": col.calculatedColumnFomula,
                    }, rel)
                    col_id = graph.add_node(col_node)
                    graph.add_edge(tbl_id, col_id, "HAS_COLUMN")
        except Exception:
            pass

        # Cells: collect headers + formulas
        formula_cells = []
        header_row = None
        data_sample = []
        row_count = 0

        for r_idx, row in enumerate(ws.iter_rows()):
            row_count += 1
            for cell in row:
                if cell.value is None:
                    continue
                is_formula = isinstance(cell.value, str) and cell.value.startswith('=')
                if is_formula:
                    formula_cells.append(cell)
                if r_idx == 0 and header_row is None:
                    header_row = [str(c.value) if c.value is not None else '' for c in row]
                elif r_idx < 6 and len(data_sample) < 5:
                    data_sample.append([str(c.value) if c.value is not None else '' for c in row])

        sheet_node.properties["formula_count"] = len(formula_cells)
        sheet_node.properties["row_count"] = row_count
        if header_row:
            sheet_node.properties["headers"] = header_row
        if data_sample:
            sheet_node.properties["data_sample"] = data_sample

        # Create Cell nodes for formula cells
        for cell in formula_cells:
            refs = parse_formula_references(cell.value)
            cell_node = Node("Cell", f"{sheet_name}!{cell.coordinate}", {
                "address": cell.coordinate,
                "sheet": sheet_name,
                "workbook": filepath.name,
                "formula": cell.value,
                "data_type": cell.data_type,
                "row": cell.row,
                "column": cell.column,
                "comment": str(cell.comment.text).strip() if cell.comment else None,
                "parsed_references": refs,
            }, rel)
            cell_id = graph.add_node(cell_node)
            graph.add_edge(sheet_id, cell_id, "CONTAINS_FORMULA")
            all_formula_cells[(sheet_name, cell.coordinate)] = cell_id

            # Named range references
            for ref in refs:
                if ref["type"] == "named_range":
                    nr_id = named_range_ids.get(ref["name"].upper())
                    if nr_id:
                        graph.add_edge(cell_id, nr_id, "REFERENCES_NAMED_RANGE")

    # Cross-sheet dependency edges (sheet → sheet level + cell → cell where resolvable)
    for sheet_name, sheet_id in sheet_ids.items():
        ws = wb[sheet_name]
        seen_cross = set()
        for row in ws.iter_rows():
            for cell in row:
                if not (isinstance(cell.value, str) and cell.value.startswith('=')):
                    continue
                refs = parse_formula_references(cell.value)
                for ref in refs:
                    if ref["type"] == "cross_sheet":
                        target_sheet = ref["sheet"]
                        if target_sheet in sheet_ids and (sheet_name, target_sheet) not in seen_cross:
                            graph.add_edge(sheet_id, sheet_ids[target_sheet], "CROSS_SHEET_REFERENCE", {
                                "example_cell": cell.coordinate,
                                "target_sheet": target_sheet,
                            })
                            seen_cross.add((sheet_name, target_sheet))
                    elif ref["type"] == "external":
                        graph.add_edge(sheet_id, file_id, "EXTERNAL_WORKBOOK_REFERENCE", {
                            "from_cell": cell.coordinate,
                            "external_workbook": ref["workbook"],
                            "external_sheet": ref["sheet"],
                        })

    wb.close()

    # VBA extraction
    _extract_vba(filepath, graph, file_id)


def _extract_vba(filepath, graph, file_id):
    """Extract VBA modules and Sub/Function declarations from Excel files."""
    try:
        from oletools.olevba import VBA_Parser
    except ImportError:
        return  # oletools optional

    rel = str(filepath)
    try:
        vba = VBA_Parser(str(filepath))
        if not vba.detect_vba_macros():
            vba.close()
            return

        for (_, stream_path, vba_filename, code) in vba.extract_macros():
            module_name = vba_filename or stream_path or "VBAModule"

            module_node = Node("VBAModule", f"{filepath.name}::{module_name}", {
                "module_name": module_name,
                "workbook": filepath.name,
                "stream_path": stream_path,
                "code": code,
                "code_length": len(code),
            }, rel)
            mod_id = graph.add_node(module_node)
            graph.add_edge(file_id, mod_id, "CONTAINS_VBA_MODULE")

            # Parse Sub / Function declarations
            fn_pattern = re.compile(
                r'(?:^|\n)[ \t]*(?:Public[ \t]+|Private[ \t]+|Friend[ \t]+)?'
                r'(Sub|Function)[ \t]+(\w+)[ \t]*\(([^)]*)\)',
                re.IGNORECASE | re.MULTILINE
            )
            for m in fn_pattern.finditer(code):
                fn_type = m.group(1)
                fn_name = m.group(2)
                fn_params = m.group(3).strip()

                # Grab body up to matching End Sub/Function
                body_start = m.end()
                end_pat = re.compile(r'\bEnd\s+' + fn_type + r'\b', re.IGNORECASE)
                end_m = end_pat.search(code, body_start)
                body = code[body_start:end_m.start()].strip() if end_m else ""

                fn_node = Node("VBAFunction", f"{module_name}.{fn_name}", {
                    "function_name": fn_name,
                    "function_type": fn_type,
                    "parameters": fn_params,
                    "module": module_name,
                    "workbook": filepath.name,
                    "body": body[:3000],
                    "body_length": len(body),
                }, rel)
                fn_id = graph.add_node(fn_node)
                graph.add_edge(mod_id, fn_id, "CONTAINS_FUNCTION")

        vba.close()
    except Exception:
        pass


# ── WORD EXTRACTOR ────────────────────────────────────────────────────────────

def process_word(filepath, graph):
    try:
        from docx import Document
    except ImportError:
        print(f"  [SKIP] python-docx not installed — pip install python-docx")
        return

    print(f"  [WORD] {filepath.name}")
    rel = str(filepath)

    file_node = Node("File", filepath.name, {
        "extension": filepath.suffix,
        "size_bytes": filepath.stat().st_size,
        "path": rel,
        "file_type": "word",
    }, rel)
    file_id = graph.add_node(file_node)

    try:
        doc = Document(filepath)
    except Exception as e:
        print(f"    [ERROR] {e}")
        return

    cp = doc.core_properties
    file_node.properties.update({k: v for k, v in {
        "title": cp.title,
        "author": cp.author,
        "created": str(cp.created) if cp.created else None,
        "modified": str(cp.modified) if cp.modified else None,
        "subject": cp.subject,
        "description": getattr(cp, "description", None),  # python-docx 1.2.0 raises AttributeError here, not None — fixed 2026-08-14
        "word_count": sum(len(p.text.split()) for p in doc.paragraphs if p.text.strip()),
    }.items() if v})

    # Parse headings → Sections
    current_section = None
    current_section_id = None
    body_buffer = []

    def flush_section():
        if current_section and body_buffer:
            current_section.properties["content"] = "\n".join(body_buffer)
            current_section.properties["word_count"] = len(" ".join(body_buffer).split())

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        if para.style.name.startswith("Heading"):
            flush_section()
            body_buffer = []
            try:
                level = int(para.style.name.split()[-1])
            except ValueError:
                level = 1
            section_node = Node("Section", text[:200], {
                "heading": text,
                "level": level,
                "document": filepath.name,
            }, rel)
            current_section = section_node
            current_section_id = graph.add_node(section_node)
            graph.add_edge(file_id, current_section_id, "CONTAINS")
        else:
            body_buffer.append(text)

    flush_section()

    # No headings — store full text on file node
    if not any(n.type == "Section" for n in graph.nodes.values() if n.source_file == rel):
        file_node.properties["full_text"] = "\n".join(
            p.text.strip() for p in doc.paragraphs if p.text.strip()
        )[:15000]

    # Tables
    for i, tbl in enumerate(doc.tables):
        try:
            rows_data = [[c.text.strip() for c in row.cells] for row in tbl.rows]
        except Exception:
            continue
        headers = rows_data[0] if rows_data else []
        tbl_node = Node("Table", f"Table {i+1} — {filepath.name}", {
            "headers": headers,
            "sample_rows": rows_data[1:5],
            "row_count": len(rows_data),
            "col_count": len(headers),
            "document": filepath.name,
        }, rel)
        tbl_id = graph.add_node(tbl_node)
        graph.add_edge(file_id, tbl_id, "CONTAINS")


# ── PATENT EXTRACTOR ─────────────────────────────────────────────────────────

# USPTO INID codes (bibliographic field markers)
_INID = re.compile(r'\((\d{2})\)\s*(.+?)(?=\(\d{2}\)|$)', re.DOTALL)

# Section boundary patterns — order matters (most specific first)
_SECTION_MARKERS = [
    (r'(?:^|\n)\s*ABSTRACT\s*\n',                                'Abstract'),
    (r'(?:^|\n)\s*FIELD\s+OF\s+(?:THE\s+)?INVENTION\s*\n',      'Field'),
    (r'(?:^|\n)\s*BACKGROUND\s+OF\s+(?:THE\s+)?INVENTION\s*\n', 'Background'),
    (r'(?:^|\n)\s*BACKGROUND\s*\n',                              'Background'),
    (r'(?:^|\n)\s*SUMMARY\s+OF\s+(?:THE\s+)?INVENTION\s*\n',    'Summary'),
    (r'(?:^|\n)\s*SUMMARY\s*\n',                                 'Summary'),
    (r'(?:^|\n)\s*BRIEF\s+DESCRIPTION\s+OF\s+(?:THE\s+)?DRAW',  'Brief Description of Drawings'),
    (r'(?:^|\n)\s*DETAILED\s+DESCRIPTION\b',                     'Detailed Description'),
    (r'(?:^|\n)\s*DESCRIPTION\s+OF\s+(?:THE\s+)?(?:PREFERRED\s+)?EMBODIMENT', 'Detailed Description'),
    (r'(?:^|\n)\s*CLAIMS?\s*\n',                                 'Claims'),
    (r'(?:^|\n)\s*What\s+is\s+claimed\s+is\s*[:\-]?\s*\n',      'Claims'),
    (r'(?:^|\n)\s*I\s+claim\s*[:\-]?\s*\n',                     'Claims'),
    (r'(?:^|\n)\s*We\s+claim\s*[:\-]?\s*\n',                    'Claims'),
    (r'(?:^|\n)\s*The\s+(?:inventor|applicant)\s+claims?\b',     'Claims'),
    (r'(?:^|\n)\s*REFERENCES?\s+CITED\b',                        'References'),
]


def _is_patent(filepath, first_page_text):
    """Detect USPTO/EPO patents by filename pattern or document text."""
    name = filepath.stem.upper()
    if re.match(r'^US\d', name) or re.match(r'^EP\d', name):
        return True
    triggers = ['united states patent', 'patent office', 'what is claimed', 'claims\n']
    text_lower = first_page_text.lower()
    return any(t in text_lower for t in triggers)


def _extract_bib(full_text, filename):
    """Extract bibliographic fields from USPTO patent text."""
    bib = {}

    # Modern USPTO INID codes: (54) Title  (75) Inventors  (73) Assignee etc.
    inid_map = {
        '10': 'patent_number', '11': 'patent_number',
        '21': 'application_number',
        '22': 'filed',         '43': 'published',
        '45': 'date_of_patent',
        '54': 'title',
        '57': 'abstract_inline',
        '60': 'related_applications',
        '71': 'applicant',
        '72': 'inventors',     '75': 'inventors',
        '73': 'assignee',
        '51': 'int_cl',        '52': 'us_cl',  '58': 'field_of_search',
    }
    for m in _INID.finditer(full_text[:3000]):
        code, value = m.group(1), m.group(2).strip()
        key = inid_map.get(code)
        if key and value:
            bib[key] = value[:400]

    # Fallback: plain-text patterns for older patents
    if 'patent_number' not in bib:
        pn = re.search(r'(?:Patent\s+No\.?|US)\s*([0-9,]+(?:\s*[A-Z]\d?)?)', full_text[:500], re.I)
        if pn:
            bib['patent_number'] = pn.group(1).replace(',', '').strip()

    if 'title' not in bib:
        # Old format: ALL CAPS title line near top
        title_m = re.search(r'\n([A-Z][A-Z\s,\-\.]{10,80})\n', full_text[:1000])
        if title_m:
            bib['title'] = title_m.group(1).strip()

    if 'inventors' not in bib:
        # Match "Inventor: First Last" or "By First Last" at the start of lines only.
        # Stops at newline to avoid absorbing body paragraphs.
        inv = re.search(
            r'(?:^|\n)\s*(?:Inventor[s]?|Patentee)[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,4})',
            full_text[:2000], re.I | re.MULTILINE
        )
        if inv:
            bib['inventors'] = inv.group(1).strip()

    # CPC / IPC classifications
    cpcs = re.findall(r'\b([A-H]\d{2}[A-Z]\s*\d+/\d+)\b', full_text[:3000])
    if cpcs:
        bib['classifications'] = list(dict.fromkeys(cpcs))  # deduplicated

    # Try to get patent number from filename as last resort
    fn_match = re.match(r'(US\d+[A-Z]?\d*)', filename.stem, re.I)
    if fn_match and 'patent_number' not in bib:
        bib['patent_number'] = fn_match.group(1)

    return bib


def _split_sections(full_text):
    """Split patent text into named sections. Returns list of (name, text)."""
    positions = []
    for pattern, name in _SECTION_MARKERS:
        for m in re.finditer(pattern, full_text, re.IGNORECASE | re.MULTILINE):
            positions.append((m.start(), m.end(), name))

    if not positions:
        # Last-resort: scan for "1." followed by numbered items that look like claims
        # (handles patents that just start listing numbered claims without a header)
        claim_start = re.search(r'(?:^|\n)\s*1\.\s+[A-Z]', full_text)
        if claim_start and claim_start.start() > 200:
            return [
                ('Full Text', full_text[:claim_start.start()].strip()),
                ('Claims',    full_text[claim_start.start():].strip()),
            ]
        return [('Full Text', full_text)]

    positions.sort(key=lambda x: x[0])
    # Deduplicate overlapping matches — keep earliest per section name
    seen = {}
    unique = []
    for start, end, name in positions:
        if name not in seen:
            seen[name] = True
            unique.append((start, end, name))

    sections = []
    for i, (start, end, name) in enumerate(unique):
        next_start = unique[i + 1][0] if i + 1 < len(unique) else len(full_text)
        body = full_text[end:next_start].strip()
        if body:
            sections.append((name, body))

    # Prepend everything before first section marker as bibliographic header
    header = full_text[:unique[0][0]].strip() if unique else ''
    if header:
        sections.insert(0, ('Bibliographic', header))

    return sections


def _parse_claims(claims_text):
    """
    Parse numbered claims. Returns list of dicts:
      {number, text, claim_type, depends_on: [int]}

    Split pattern requirements (all must hold to avoid false splits on numbered
    sub-elements inside claim bodies):
      - Claim number is at the very start of a line with at most 3 spaces indent
      - Number is 1–3 digits (covers patents with up to 999 claims)
      - Followed immediately by an uppercase letter — patent claims always open
        with "A", "An", "The", "A method", etc.; sub-elements use lowercase
        or parenthetical labels like "(a) a first step..."
    """
    parts = re.split(r'(?m)^ {0,3}(\d{1,3})\.\s+(?=[A-Z])', claims_text)
    # parts: [preamble, num, body, num, body, ...]
    claims = []
    i = 1
    while i + 1 <= len(parts) - 1:
        num_str = parts[i].strip()
        body = parts[i + 1].strip() if i + 1 < len(parts) else ''
        if not num_str.isdigit() or not body:
            i += 2
            continue
        num = int(num_str)

        # Detect dependent claim references
        dep_matches = re.findall(r'claim[s]?\s+(\d+)', body, re.I)
        deps = [int(d) for d in dep_matches if int(d) != num]

        claim_type = 'dependent' if deps else 'independent'

        claims.append({
            'number': num,
            'text': body[:2000],
            'claim_type': claim_type,
            'depends_on': deps,
        })
        i += 2

    return claims


def process_patent_pdf(filepath, graph, full_text):
    """Create Patent → PatentSection + Claim nodes from extracted PDF text."""
    rel = str(filepath)
    bib = _extract_bib(full_text, filepath)

    patent_label = bib.get('patent_number') or filepath.stem
    title = bib.get('title', filepath.stem)

    patent_node = Node("Patent", patent_label, {
        **bib,
        "filename": filepath.name,
        "title": title,
    }, rel)
    patent_id = graph.add_node(patent_node)

    # Sections
    sections = _split_sections(full_text)
    claim_ids = {}  # claim_number -> node_id (for DEPENDS_ON edges)

    for sec_name, sec_body in sections:
        if sec_name == 'Claims':
            # Parse individual claims
            claims = _parse_claims(sec_body)
            if claims:
                for claim in claims:
                    label = f"Claim {claim['number']} — {patent_label}"
                    c_node = Node("Claim", label, {
                        'claim_number': claim['number'],
                        'claim_type': claim['claim_type'],
                        'text': claim['text'],
                        'depends_on': claim['depends_on'],
                        'patent': patent_label,
                    }, rel)
                    c_id = graph.add_node(c_node)
                    graph.add_edge(patent_id, c_id, "HAS_CLAIM")
                    claim_ids[claim['number']] = c_id
                # Wire dependency edges
                for claim in claims:
                    c_id = claim_ids.get(claim['number'])
                    for dep_num in claim['depends_on']:
                        dep_id = claim_ids.get(dep_num)
                        if dep_id:
                            graph.add_edge(c_id, dep_id, "DEPENDS_ON")
                continue  # Don't also create a section node for Claims

        sec_node = Node("PatentSection", f"{sec_name} — {patent_label}", {
            'section': sec_name,
            'content': sec_body[:6000],
            'word_count': len(sec_body.split()),
            'patent': patent_label,
        }, rel)
        sec_id = graph.add_node(sec_node)
        graph.add_edge(patent_id, sec_id, "CONTAINS")

        # Extract cited patent numbers from the References section.
        # Require an explicit patent-office prefix so phone numbers, dates,
        # dollar amounts, and page numbers are not captured as citations.
        if sec_name == 'References':
            cited_nums = re.findall(
                r'\b((?:US|EP|WO|GB|DE|FR|JP|CN|AU|CA)\s*[\d,/]{4,}(?:\s*[A-Z]\d?)?)\b',
                sec_body, re.I
            )
            seen_cites = set()
            for raw in cited_nums:
                num = re.sub(r'[\s,]', '', raw).upper()
                if num in seen_cites:
                    continue
                seen_cites.add(num)
                cite_node = Node("CitedPatent", num, {
                    'patent_number': num,
                    'cited_by': patent_label,
                }, rel)
                cite_id = graph.add_node(cite_node)
                graph.add_edge(patent_id, cite_id, "CITES")

    return patent_id


# ── PDF EXTRACTOR ─────────────────────────────────────────────────────────────

def _words_to_lines(word_list):
    """Reassemble a list of pdfplumber word dicts into a text string, sorted by Y then X."""
    if not word_list:
        return ""
    sorted_words = sorted(word_list, key=lambda w: (round(w['top'] / 3) * 3, w['x0']))
    lines, line, line_top = [], [], None
    for w in sorted_words:
        if line_top is None or abs(w['top'] - line_top) <= 4:
            line.append(w['text'])
            line_top = w['top'] if line_top is None else min(line_top, w['top'])
        else:
            lines.append(' '.join(line))
            line, line_top = [w['text']], w['top']
    if line:
        lines.append(' '.join(line))
    return '\n'.join(lines)


def _find_column_split(words, page_width):
    """
    Return the x-coordinate of the natural column gutter, or None if single-column.

    Uses 5 horizontal bands across the page height.  A gutter is only declared
    when a gap >= 5% of page width appears in the center 40% of at least 3 of
    the 5 bands — and all detected gutter positions cluster within 10% of each
    other.  This prevents a single wide inter-word space (justified text, a
    centred figure) from being mistaken for a two-column layout.
    """
    if len(words) < 20:
        return None

    lo_x, hi_x = page_width * 0.30, page_width * 0.70
    min_gap = page_width * 0.05

    tops = [w['top'] for w in words]
    min_top, max_top = min(tops), max(tops)
    page_height = max_top - min_top
    if page_height < 10:
        return None

    N_BANDS = 5
    band_size = page_height / N_BANDS
    gap_centers = []

    for b in range(N_BANDS):
        band_top = min_top + b * band_size
        band_bot = band_top + band_size
        center_mids = sorted(
            (w['x0'] + w['x1']) / 2
            for w in words
            if band_top <= w['top'] < band_bot
            and lo_x <= (w['x0'] + w['x1']) / 2 <= hi_x
        )
        if len(center_mids) < 3:
            continue
        gaps = [
            (center_mids[i + 1] - center_mids[i], (center_mids[i] + center_mids[i + 1]) / 2)
            for i in range(len(center_mids) - 1)
        ]
        band_gap, band_center = max(gaps, key=lambda g: g[0])
        if band_gap >= min_gap:
            gap_centers.append(band_center)

    # Require the gutter to be present in at least 3 bands
    if len(gap_centers) < 3:
        return None

    # All detected gutter positions must cluster within 10% of page width
    spread = max(gap_centers) - min(gap_centers)
    if spread > page_width * 0.10:
        return None

    split_x = sorted(gap_centers)[len(gap_centers) // 2]  # median

    # Final sanity: both sides must have substantial word counts
    all_mids = [(w['x0'] + w['x1']) / 2 for w in words]
    if sum(1 for x in all_mids if x < split_x) < 10:
        return None
    if sum(1 for x in all_mids if x >= split_x) < 10:
        return None

    return split_x


def _extract_page_text(page):
    """
    Column-aware text extraction — three-tier strategy:

    Tier 1 — Word bounding-box clustering (native/embedded-text PDFs):
        Finds the natural gutter gap in word x-midpoints and splits columns
        precisely, then reconstructs each column in Y→X reading order.

    Tier 2 — within_bbox crop split (scanned/OCR PDFs with sparse word data):
        Falls back to cropping the page at 52%/48% and concatenating the two
        text streams.  Applied only when both crops have substantial content.

    Tier 3 — Standard extract_text() (single-column or diagram pages):
        Used when neither column strategy detects two columns.
    """
    page_width  = page.width
    page_height = page.height

    # ── Tier 1: word-level clustering ────────────────────────────────────────
    words = page.extract_words(x_tolerance=3, y_tolerance=3)
    if len(words) >= 30:
        split_x = _find_column_split(words, page_width)
        if split_x is not None:
            left_words  = [w for w in words if (w['x0'] + w['x1']) / 2 <  split_x]
            right_words = [w for w in words if (w['x0'] + w['x1']) / 2 >= split_x]
            return _words_to_lines(left_words) + "\n" + _words_to_lines(right_words)

    # ── Tier 2: bbox crop split (handles scanned/OCR PDFs) ───────────────────
    left_crop  = page.within_bbox((0,                0, page_width * 0.52, page_height))
    right_crop = page.within_bbox((page_width * 0.48, 0, page_width,       page_height))
    left_text  = left_crop.extract_text()  or ""
    right_text = right_crop.extract_text() or ""

    right_substantial = len(right_text.strip()) >= max(80, len(left_text.strip()) * 0.25)
    if right_substantial:
        return left_text.rstrip() + "\n" + right_text.lstrip()

    # ── Tier 3: single-column fallback ───────────────────────────────────────
    return page.extract_text() or ""


def process_pdf(filepath, graph):
    try:
        import pdfplumber
    except ImportError:
        print(f"  [SKIP] pdfplumber not installed — pip install pdfplumber")
        return

    rel = str(filepath)

    try:
        with pdfplumber.open(filepath) as pdf:
            pages_text = [_extract_page_text(page) for page in pdf.pages]
            full_text = "\n".join(pages_text)
            first_page = pages_text[0] if pages_text else ""

            if _is_patent(filepath, first_page):
                print(f"  [PATENT] {filepath.name}")
                # Clean up common OCR hyphenation artifacts
                clean = re.sub(r'(\w)-\n(\w)', r'\1\2', full_text)
                patent_id = process_patent_pdf(filepath, graph, clean)

                # Also attach a File node so the patent is browsable by file
                file_node = Node("File", filepath.name, {
                    "extension": filepath.suffix,
                    "size_bytes": filepath.stat().st_size,
                    "path": rel,
                    "file_type": "patent_pdf",
                    "page_count": len(pages_text),
                }, rel)
                file_id = graph.add_node(file_node)
                graph.add_edge(file_id, patent_id, "CONTAINS_PATENT")
                return

            # Generic PDF
            print(f"  [PDF] {filepath.name}")
            file_node = Node("File", filepath.name, {
                "extension": filepath.suffix,
                "size_bytes": filepath.stat().st_size,
                "path": rel,
                "file_type": "pdf",
                "page_count": len(pages_text),
            }, rel)
            if pdf.metadata:
                file_node.properties.update({k: v for k, v in {
                    "title": pdf.metadata.get("Title"),
                    "author": pdf.metadata.get("Author"),
                    "subject": pdf.metadata.get("Subject"),
                    "creator": pdf.metadata.get("Creator"),
                }.items() if v})
            file_id = graph.add_node(file_node)

            for i, (page, text) in enumerate(zip(pdf.pages, pages_text)):
                page_node = Node("Section", f"Page {i+1} — {filepath.name}", {
                    "page_number": i + 1,
                    "content": text[:6000],
                    "word_count": len(text.split()),
                    "document": filepath.name,
                }, rel)
                page_id = graph.add_node(page_node)
                graph.add_edge(file_id, page_id, "CONTAINS")

                for j, tbl in enumerate(page.extract_tables() or []):
                    if not tbl:
                        continue
                    headers = [str(c) for c in tbl[0]] if tbl else []
                    tbl_node = Node("Table", f"Table p{i+1}/{j+1} — {filepath.name}", {
                        "headers": headers,
                        "sample_rows": [[str(c) for c in row] for row in tbl[1:5]],
                        "row_count": len(tbl),
                        "page": i + 1,
                        "document": filepath.name,
                    }, rel)
                    tbl_id = graph.add_node(tbl_node)
                    graph.add_edge(page_id, tbl_id, "CONTAINS")

    except Exception as e:
        print(f"    [ERROR] {e}")


# ── CSV EXTRACTOR ─────────────────────────────────────────────────────────────

def process_csv(filepath, graph):
    print(f"  [CSV]  {filepath.name}")
    rel = str(filepath)

    file_node = Node("File", filepath.name, {
        "extension": filepath.suffix,
        "size_bytes": filepath.stat().st_size,
        "path": rel,
        "file_type": "csv",
    }, rel)
    file_id = graph.add_node(file_node)

    try:
        with open(filepath, "r", encoding="utf-8-sig", errors="replace") as f:
            reader = csv.reader(f)
            rows = []
            for i, row in enumerate(reader):
                rows.append(row)
                if i > 5000:
                    break

        headers = rows[0] if rows else []
        data_sample = rows[1:6] if len(rows) > 1 else []
        file_node.properties.update({
            "headers": headers,
            "column_count": len(headers),
            "row_count": len(rows) - 1,
            "data_sample": data_sample,
        })

        for col_name in headers:
            if not col_name:
                continue
            col_node = Node("Column", f"{filepath.name}::{col_name}", {
                "column_name": col_name,
                "file": filepath.name,
            }, rel)
            col_id = graph.add_node(col_node)
            graph.add_edge(file_id, col_id, "HAS_COLUMN")

    except Exception as e:
        print(f"    [ERROR] {e}")


# ── TEXT / MARKDOWN EXTRACTOR ─────────────────────────────────────────────────

def process_text(filepath, graph):
    print(f"  [TEXT] {filepath.name}")
    rel = str(filepath)

    try:
        content = filepath.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        print(f"    [ERROR] {e}")
        return

    file_node = Node("File", filepath.name, {
        "extension": filepath.suffix,
        "size_bytes": filepath.stat().st_size,
        "path": rel,
        "file_type": "text",
        "word_count": len(content.split()),
        "content": content[:20000],
    }, rel)
    file_id = graph.add_node(file_node)

    if filepath.suffix.lower() in ('.md', '.markdown'):
        # Split on headings
        parts = re.split(r'\n(#{1,6})\s+(.+)', content)
        # parts[0] = preamble, then groups of (hashes, heading, body)
        i = 1
        while i + 2 < len(parts):
            hashes, heading, body = parts[i], parts[i+1], parts[i+2]
            sec_node = Node("Section", heading.strip(), {
                "heading": heading.strip(),
                "level": len(hashes),
                "content": body.strip()[:4000],
                "document": filepath.name,
            }, rel)
            sec_id = graph.add_node(sec_node)
            graph.add_edge(file_id, sec_id, "CONTAINS")
            i += 3


# ── OUTPUT BUILDERS ───────────────────────────────────────────────────────────

def build_sqlite(graph, output_dir):
    db_path = output_dir / "graph.db"
    conn = sqlite3.connect(db_path)
    c = conn.cursor()

    # Rebuild from scratch each run — re-runs are fully idempotent.
    # Node IDs are random per-run so INSERT OR REPLACE would never dedup;
    # and FTS5 virtual tables don't honour PK semantics anyway.
    c.executescript("""
        DROP TABLE IF EXISTS nodes_fts;
        DROP TABLE IF EXISTS nodes;
        DROP TABLE IF EXISTS edges;
        CREATE TABLE nodes (
            id TEXT PRIMARY KEY,
            type TEXT NOT NULL,
            label TEXT NOT NULL,
            properties TEXT,
            source_file TEXT,
            created_at TEXT
        );
        CREATE TABLE edges (
            id TEXT PRIMARY KEY,
            source_id TEXT NOT NULL,
            target_id TEXT NOT NULL,
            type TEXT NOT NULL,
            properties TEXT
        );
        CREATE INDEX idx_nodes_type   ON nodes(type);
        CREATE INDEX idx_nodes_label  ON nodes(label);
        CREATE INDEX idx_edges_source ON edges(source_id);
        CREATE INDEX idx_edges_target ON edges(target_id);
        CREATE INDEX idx_edges_type   ON edges(type);
        CREATE VIRTUAL TABLE nodes_fts USING fts5(
            id UNINDEXED, label, type, properties, source_file
        );
    """)

    for node in graph.nodes.values():
        props_json = json.dumps(node.properties)
        c.execute("INSERT INTO nodes VALUES (?,?,?,?,?,?)",
                  (node.id, node.type, node.label, props_json, node.source_file, node.created_at))
        c.execute("INSERT INTO nodes_fts VALUES (?,?,?,?,?)",
                  (node.id, node.label, node.type, props_json, node.source_file or ""))

    for edge in graph.edges:
        c.execute("INSERT INTO edges VALUES (?,?,?,?,?)",
                  (edge.id, edge.source_id, edge.target_id, edge.type, json.dumps(edge.properties)))

    conn.commit()
    conn.close()
    return db_path


NODE_COLORS = {
    "File":          "#4A90D9",
    "Sheet":         "#7BC67E",
    "Cell":          "#F0A500",
    "NamedRange":    "#E07B54",
    "Table":         "#9B59B6",
    "Column":        "#C8A2C8",
    "VBAModule":     "#E74C3C",
    "VBAFunction":   "#C0392B",
    "Document":      "#3498DB",
    "Section":       "#1ABC9C",
    # Patent types
    "Patent":        "#FFD700",
    "PatentSection": "#B8860B",
    "Claim":         "#FF8C00",
}


def build_visualization(graph, output_dir):
    graph_data = graph.to_dict()

    HEAVY_KEYS = {"code", "body", "content", "full_text", "formulas", "data_sample",
                  "sample_rows", "parsed_references"}

    viz_nodes = []
    for n in graph_data["nodes"]:
        props = {k: v for k, v in n["properties"].items()
                 if k not in HEAVY_KEYS and v is not None}
        viz_nodes.append({
            "id": n["id"],
            "type": n["type"],
            "label": n["label"][:70],
            "color": NODE_COLORS.get(n["type"], "#888"),
            "source_file": n.get("source_file", ""),
            "props": props,
        })

    viz_edges = [{"source": e["source"], "target": e["target"], "type": e["type"]}
                 for e in graph_data["edges"]]

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Legacy Data Knowledge Graph</title>
<script src="https://d3js.org/d3.v7.min.js"></script>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#0d0d1a;color:#e0e0e0;font-family:'Segoe UI',sans-serif;overflow:hidden}}
#wrap{{display:flex;width:100vw;height:100vh}}
svg{{flex:1;cursor:grab}}
svg:active{{cursor:grabbing}}
#panel{{width:340px;background:#141426;border-left:1px solid #2a2a4a;padding:16px;
         overflow-y:auto;display:flex;flex-direction:column;gap:12px;flex-shrink:0}}
h1{{font-size:13px;color:#a0c4ff;text-transform:uppercase;letter-spacing:1px}}
#search{{background:#1e1e38;border:1px solid #3a3a5a;color:#eee;padding:8px 10px;
          border-radius:6px;width:100%;font-size:13px;outline:none}}
#search:focus{{border-color:#a0c4ff}}
#stats{{font-size:11px;color:#666}}
#filters{{display:flex;flex-wrap:wrap;gap:4px}}
.filter-btn{{font-size:10px;padding:3px 7px;border-radius:4px;border:none;cursor:pointer;opacity:0.7}}
.filter-btn.active{{opacity:1;font-weight:600}}
#detail{{background:#1e1e38;border-radius:8px;padding:12px;font-size:11px;display:none}}
#detail h3{{color:#f0a500;margin-bottom:8px;font-size:12px;word-break:break-all}}
.prop{{margin:3px 0;word-break:break-all;line-height:1.4}}
.prop .k{{color:#888}}
#legend{{font-size:11px}}
.li{{display:flex;align-items:center;gap:6px;margin:3px 0;cursor:pointer}}
.dot{{width:10px;height:10px;border-radius:50%;flex-shrink:0}}
line.link{{stroke:#2a2a5a;stroke-opacity:0.8}}
circle.node{{cursor:pointer;stroke:#000;stroke-width:0.5;transition:r 0.1s}}
text.lbl{{pointer-events:none;fill:#bbb;font-size:9px}}
</style>
</head>
<body>
<div id="wrap">
<svg id="g"></svg>
<div id="panel">
  <h1>Knowledge Graph</h1>
  <input id="search" type="text" placeholder="Search nodes…">
  <div id="stats"></div>
  <div id="filters"></div>
  <div id="detail"></div>
  <div id="legend"></div>
</div>
</div>
<script>
const NODES={json.dumps(viz_nodes).replace("</", "<\\/")};
const LINKS={json.dumps(viz_edges).replace("</", "<\\/")};
const COLORS={json.dumps(NODE_COLORS).replace("</", "<\\/")};

// Type counts + filters
const typeCounts={{}};
NODES.forEach(n=>{{typeCounts[n.type]=(typeCounts[n.type]||0)+1}});
document.getElementById('stats').textContent=`${{NODES.length}} nodes · ${{LINKS.length}} edges`;

const filterDiv=document.getElementById('filters');
let activeTypes=new Set(Object.keys(typeCounts));
Object.entries(typeCounts).sort((a,b)=>b[1]-a[1]).forEach(([type,cnt])=>{{
  const btn=document.createElement('button');
  btn.className='filter-btn active';
  btn.style.background=COLORS[type]||'#888';
  btn.style.color='#000';
  btn.textContent=`${{type}} ${{cnt}}`;
  btn.onclick=()=>{{
    if(activeTypes.has(type)){{activeTypes.delete(type);btn.style.opacity='0.3';btn.classList.remove('active')}}
    else{{activeTypes.add(type);btn.style.opacity='1';btn.classList.add('active')}}
    applyFilters();
  }};
  filterDiv.appendChild(btn);
}});

const legend=document.getElementById('legend');
Object.entries(typeCounts).forEach(([type])=>{{
  const div=document.createElement('div');
  div.className='li';
  div.innerHTML=`<div class="dot" style="background:${{COLORS[type]||'#888'}}"></div><span>${{type}}</span>`;
  legend.appendChild(div);
}});

const svg=d3.select('#g');
const g=svg.append('g');
const zoom=d3.zoom().scaleExtent([0.05,8]).on('zoom',e=>g.attr('transform',e.transform));
svg.call(zoom);

const sim=d3.forceSimulation(NODES)
  .force('link',d3.forceLink(LINKS).id(d=>d.id).distance(90))
  .force('charge',d3.forceManyBody().strength(-250))
  .force('center',d3.forceCenter(700,400))
  .force('collide',d3.forceCollide(18));

const link=g.append('g').selectAll('line').data(LINKS).join('line').attr('class','link');

const nodeG=g.append('g').selectAll('g').data(NODES).join('g');

const nodeSize=d=>d.type==='File'?13:d.type==='Sheet'?9:d.type==='VBAModule'?8:6;

const circle=nodeG.append('circle').attr('class','node')
  .attr('r',nodeSize)
  .attr('fill',d=>d.color||'#888')
  .call(d3.drag()
    .on('start',(e,d)=>{{if(!e.active)sim.alphaTarget(0.3).restart();d.fx=d.x;d.fy=d.y}})
    .on('drag',(e,d)=>{{d.fx=e.x;d.fy=e.y}})
    .on('end',(e,d)=>{{if(!e.active)sim.alphaTarget(0);d.fx=null;d.fy=null}}))
  .on('click',(e,d)=>showDetail(d));

nodeG.append('text').attr('class','lbl').attr('dx',nodeSize({{type:'x'}})+2).attr('dy',3)
  .text(d=>d.label.substring(0,35));

sim.on('tick',()=>{{
  link.attr('x1',d=>d.source.x).attr('y1',d=>d.source.y)
      .attr('x2',d=>d.target.x).attr('y2',d=>d.target.y);
  nodeG.attr('transform',d=>`translate(${{d.x||0}},${{d.y||0}})`);
}});

setTimeout(()=>{{
  const w=svg.node().clientWidth,h=svg.node().clientHeight;
  svg.call(zoom.transform,d3.zoomIdentity.translate(w/2,h/2).scale(0.5).translate(-700,-400));
}},600);

let searchQ='';
document.getElementById('search').addEventListener('input',e=>{{
  searchQ=e.target.value.toLowerCase();
  applyFilters();
}});

function applyFilters(){{
  circle.attr('opacity',d=>{{
    if(!activeTypes.has(d.type))return 0.05;
    if(searchQ&&!d.label.toLowerCase().includes(searchQ)&&!d.type.toLowerCase().includes(searchQ))return 0.1;
    return 1;
  }});
}}

function esc(s){{
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
                  .replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}}
function showDetail(d){{
  const panel=document.getElementById('detail');
  panel.style.display='block';
  let h=`<h3>${{esc(d.label)}}</h3>`;
  h+=`<div class="prop"><span class="k">type</span> ${{esc(d.type)}}</div>`;
  if(d.source_file)h+=`<div class="prop"><span class="k">file</span> ${{esc(d.source_file.split(/[/\\\\]/).pop())}}</div>`;
  Object.entries(d.props||{{}}).slice(0,20).forEach(([k,v])=>{{
    if(v===null||v===undefined||v==='')return;
    const vs=typeof v==='object'?JSON.stringify(v).substring(0,300):String(v).substring(0,300);
    h+=`<div class="prop"><span class="k">${{esc(k)}}</span> ${{esc(vs)}}</div>`;
  }});
  panel.innerHTML=h;
}}
</script>
</body>
</html>"""

    viz_path = output_dir / "graph_visualization.html"
    viz_path.write_text(html, encoding="utf-8")
    return viz_path


def build_index(graph, output_dir):
    lines = [
        "# Knowledge Graph Index",
        f"Generated: {datetime.now().isoformat()}",
        f"Nodes: {len(graph.nodes)}  |  Edges: {len(graph.edges)}",
        "",
    ]
    by_type = {}
    for node in graph.nodes.values():
        by_type.setdefault(node.type, []).append(node)

    for node_type, nodes in sorted(by_type.items()):
        lines.append(f"## {node_type} ({len(nodes)})")
        for node in sorted(nodes, key=lambda n: n.label):
            src = f" — `{Path(node.source_file).name}`" if node.source_file else ""
            lines.append(f"- **{node.label}**{src}  [id:{node.id}]")
        lines.append("")

    idx_path = output_dir / "graph_index.md"
    idx_path.write_text("\n".join(lines), encoding="utf-8")
    return idx_path


# ── FILE TYPE DISPATCH ────────────────────────────────────────────────────────

def _unsupported(filepath, graph, reason):
    """Explicit no-op for formats that cannot be parsed by the bundled libraries."""
    print(f"  [SKIP] {filepath.name} — {reason}")


def _skip_xlsb(fp, g):
    _unsupported(fp, g, ".xlsb (binary Excel) requires openpyxl >= 1.6 with xlsb plugin or convert to .xlsx first")

def _skip_xls(fp, g):
    _unsupported(fp, g, ".xls (Excel 97-2003) requires xlrd; convert to .xlsx or pip install xlrd==1.2.0")

def _skip_doc(fp, g):
    _unsupported(fp, g, ".doc (Word 97-2003) requires LibreOffice or antiword; convert to .docx first")


HANDLERS = {
    ".xlsx":     process_excel,
    ".xlsm":     process_excel,
    ".xlsb":     _skip_xlsb,   # binary format — openpyxl cannot read it
    ".xls":      _skip_xls,    # legacy format — openpyxl cannot read it
    ".docx":     process_word,
    ".doc":      _skip_doc,    # binary format — python-docx reads .docx only
    ".pdf":      process_pdf,
    ".csv":      process_csv,
    ".txt":      process_text,
    ".md":       process_text,
    ".markdown": process_text,
}


# ── MAIN ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Legacy Data Knowledge Graph Builder")
    parser.add_argument("folder", help="Folder to scan")
    parser.add_argument("--output", default=None, help="Output directory (default: <folder>/_graph_output)")
    args = parser.parse_args()

    folder = Path(args.folder).resolve()
    if not folder.exists():
        print(f"ERROR: Folder not found: {folder}")
        sys.exit(1)

    output_dir = Path(args.output).resolve() if args.output else folder / "_graph_output"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*50}")
    print(f"  LEGACY DATA KNOWLEDGE GRAPH BUILDER")
    print(f"{'='*50}")
    print(f"  Source : {folder}")
    print(f"  Output : {output_dir}")
    print(f"{'='*50}\n")

    graph = Graph()

    files = [
        f for f in folder.rglob("*")
        if f.is_file()
        and f.suffix.lower() in HANDLERS
        and "_graph_output" not in str(f)
        and not f.name.startswith("~$")  # skip Excel temp files
    ]

    print(f"Found {len(files)} supported file(s)\n")

    for fp in files:
        handler = HANDLERS.get(fp.suffix.lower())
        if handler:
            try:
                handler(fp, graph)
            except Exception as e:
                print(f"    [ERROR] {fp.name}: {e}")

    print(f"\nGraph: {len(graph.nodes)} nodes, {len(graph.edges)} edges")
    print("Writing output files…\n")

    gd = graph.to_dict()
    (output_dir / "graph_nodes.json").write_text(json.dumps(gd["nodes"], indent=2), encoding="utf-8")
    (output_dir / "graph_edges.json").write_text(json.dumps(gd["edges"], indent=2), encoding="utf-8")
    print(f"  ✓ graph_nodes.json + graph_edges.json")

    db_path = build_sqlite(graph, output_dir)
    print(f"  ✓ graph.db (SQLite — {db_path.stat().st_size // 1024} KB)")

    viz_path = build_visualization(graph, output_dir)
    print(f"  ✓ graph_visualization.html")

    idx_path = build_index(graph, output_dir)
    print(f"  ✓ graph_index.md")

    print(f"\nDone.\nOpen: {viz_path}")


if __name__ == "__main__":
    main()
