"""
Media & Bookmark Knowledge Graph Builder
Transforms YouTube videos/playlists, browser bookmarks, and URL lists into a
queryable knowledge graph with full transcripts, visual frame analysis, and topic extraction.

Usage:
  python ingest.py <input>
  python ingest.py https://youtube.com/watch?v=...
  python ingest.py https://youtube.com/playlist?list=...
  python ingest.py bookmarks.html
  python ingest.py urls.txt
  python ingest.py ./folder_of_url_files/
  python ingest.py https://example.com/article

Options:
  --output DIR            Output directory (default: ./_media_graph_output)
  --frames-every N        Extract one frame every N seconds (default: 120)
  --max-frames N          Max frames per video (default: 20)
  --keep-video            Keep downloaded video files after processing
  --no-download           Skip video download — metadata + captions only (faster)
  --cookies-from-browser  Load session cookies from a browser (e.g. firefox)
  --browser-profile       Optional browser profile name/path for cookie loading
  --browser-container     Optional Firefox container name for cookie loading
  --vision-model MODEL    Claude model for vision (default: claude-haiku-4-5-20251001)
  --max-videos N          Cap playlist processing at N videos (default: unlimited)

Environment variables:
  ANTHROPIC_API_KEY       Required for frame visual analysis (optional)
  GENESIS_ALLOW_EXTERNAL_VISION=1
                          Explicit opt-in before frame bytes may be sent to Anthropic
"""

import sys
import os
import json
import re
import sqlite3
import argparse
import subprocess
import shutil
import time
import base64
import hashlib
from pathlib import Path
from datetime import datetime
from collections import Counter
import uuid
import urllib.parse


# ── GRAPH MODEL ───────────────────────────────────────────────────────────────

class Node:
    def __init__(self, node_type, label, properties=None, source_url=None):
        self.id = str(uuid.uuid4())[:8]
        self.type = node_type
        self.label = label
        self.properties = properties or {}
        self.source_url = source_url
        self.created_at = datetime.now().isoformat()


class Edge:
    def __init__(self, source_id, target_id, edge_type, properties=None):
        self.id = str(uuid.uuid4())[:8]
        self.source_id = source_id
        self.target_id = target_id
        self.type = edge_type
        self.properties = properties or {}


class Graph:
    def __init__(self):
        self.nodes = {}
        self.edges = []
        self._topic_ids = {}  # normalised_term -> node_id

    def add_node(self, node):
        self.nodes[node.id] = node
        return node.id

    def add_edge(self, source_id, target_id, edge_type, properties=None):
        if source_id and target_id and source_id != target_id:
            edge = Edge(source_id, target_id, edge_type, properties)
            self.edges.append(edge)
            return edge

    def get_or_create_topic(self, term):
        key = term.lower().strip()
        if key not in self._topic_ids:
            node = Node("Topic", term.title(), {"term": key, "mention_count": 1})
            nid = self.add_node(node)
            self._topic_ids[key] = nid
        else:
            self.nodes[self._topic_ids[key]].properties["mention_count"] += 1
        return self._topic_ids[key]

    def to_dict(self):
        return {
            "nodes": [
                {
                    "id": n.id, "type": n.type, "label": n.label,
                    "properties": n.properties, "source_url": n.source_url,
                    "created_at": n.created_at,
                }
                for n in self.nodes.values()
            ],
            "edges": [
                {
                    "id": e.id, "source": e.source_id, "target": e.target_id,
                    "type": e.type, "properties": e.properties,
                }
                for e in self.edges
            ],
        }


# ── UTILITIES ─────────────────────────────────────────────────────────────────

def fmt_dur(seconds):
    """Format seconds as HH:MM:SS or MM:SS."""
    if not seconds:
        return "00:00"
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def is_youtube(url):
    return any(d in url for d in ['youtube.com/watch', 'youtu.be/', 'youtube.com/shorts/'])


def is_yt_playlist(url):
    return 'youtube.com/playlist' in url or ('youtube.com' in url and 'list=' in url and 'watch' not in url)


def is_video_platform(url):
    platforms = ['youtube.com', 'youtu.be', 'vimeo.com', 'twitch.tv',
                 'dailymotion.com', 'rumble.com', 'odysee.com', 'loom.com']
    return any(p in url for p in platforms) or url.lower().endswith(('.mp4', '.webm', '.mkv'))


def detect_input_type(inp):
    if inp.startswith('http'):
        if is_yt_playlist(inp):
            return 'yt_playlist', inp
        elif is_youtube(inp) or is_video_platform(inp):
            return 'video_url', inp
        else:
            return 'webpage_url', inp
    p = Path(inp)
    if p.exists():
        if p.is_dir():
            return 'directory', p
        if p.suffix.lower() in ('.html', '.htm'):
            return 'bookmark_file', p
        if p.suffix.lower() in ('.vtt', '.srt'):
            return 'caption_file', p
        if p.suffix.lower() in ('.txt', '.list', '.csv', '.urls'):
            return 'url_file', p
        if p.suffix.lower() in ('.mp4', '.webm', '.mkv', '.avi', '.mov'):
            return 'local_video', p
    return 'unknown', inp


# ── STOP WORDS + TOPIC EXTRACTION ────────────────────────────────────────────

STOP = {
    'a','an','the','and','or','but','in','on','at','to','for','of','with','by','from','up',
    'about','into','through','during','is','are','was','were','be','been','being','have',
    'has','had','do','does','did','will','would','could','should','may','might','shall',
    'can','this','that','these','those','it','its','i','we','you','he','she','they','me',
    'us','him','her','them','my','our','your','his','their','what','which','who','when',
    'where','why','how','all','both','each','few','more','most','other','some','such','no',
    'not','only','same','so','than','then','too','very','just','also','like','get','got',
    'make','go','one','two','three','new','back','much','many','even','still','well',
    'around','every','say','said','know','going','re','ve','ll','d','s','t','m','here',
    'there','because','as','until','while','if','use','used','using','look','come','think',
    'see','take','want','need','people','time','way','right','work','thing','things','lot',
    'really','actually','basically','definitely','probably','something','anything','everything',
    'video','videos','youtube','channel','subscribe','watch','click','link','description',
    'comment','comments','like','share','follow','today','now','first','last','next','good',
    'great','best','better','different','another','little','big','sure','show','shows',
    'yeah','don','didn','doesn','isn','wasn','weren','won','wouldn','couldn','shouldn',
    'https','http','www','com','org','net','amp','nbsp','okay','sort','kind','gonna',
    'wanna','gotta','uh','um','hey','hello','hi','music','minute','minutes',
}

GENERIC_TRACKING_PARAMS = {
    'utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content',
    'utm_id', 'utm_name', 'utm_reader', 'utm_referrer', 'utm_swu',
    'fbclid', 'gclid', 'mc_cid', 'mc_eid', 'si',
}

ANALYSIS_PATTERNS = [
    {
        "kind": "Insight",
        "key": "information-economy",
        "triggers": ["information economy", "information revolution"],
        "label": "Information systems become economic infrastructure",
        "summary": "The source frames information systems as core economic infrastructure rather than a peripheral software layer.",
        "variables": ["market_thesis", "information_value", "infrastructure_shift"],
    },
    {
        "kind": "Claim",
        "key": "general-magic-lineage",
        "triggers": ["general magic", "personal communicator", "smartphone"],
        "label": "General Magic anticipated the smartphone era before the market was ready",
        "summary": "The source claims the product thesis was correct but commercially premature.",
        "variables": ["historical_precedent", "market_readiness", "product_lineage"],
    },
    {
        "kind": "Risk",
        "key": "timing-risk",
        "triggers": ["too early", "timing", "market wasn't ready", "failure"],
        "label": "Correct theses can still fail when timing and infrastructure lag",
        "summary": "The source warns that being directionally correct is not enough without enabling infrastructure and market readiness.",
        "variables": ["timing", "market_readiness", "infrastructure_readiness"],
    },
    {
        "kind": "Recommendation",
        "key": "privacy-differentiator",
        "triggers": ["privacy"],
        "label": "Treat privacy and control as product features",
        "summary": "Use privacy, control, and user ownership as explicit differentiators rather than background policy.",
        "variables": ["privacy", "trust", "user_control"],
    },
    {
        "kind": "Recommendation",
        "key": "constraint-wedge",
        "triggers": ["constraints", "constraint", "limits"],
        "label": "Use tighter constraints to sharpen the first wedge",
        "summary": "Narrow scope and impose strong constraints so the first version is clearer, faster, and easier to adopt.",
        "variables": ["scope", "focus", "constraints"],
    },
    {
        "kind": "Recommendation",
        "key": "ecosystem-distribution",
        "triggers": ["network", "ecosystem", "developer base", "discoverable"],
        "label": "Enter existing demand networks before building a standalone market",
        "summary": "Prioritize integrations, distribution, and discovery layers so the product meets existing demand rather than waiting for a market to form.",
        "variables": ["distribution", "integration", "discoverability"],
    },
    {
        "kind": "Decision",
        "key": "delay-breadth",
        "triggers": ["too early", "constraints", "network"],
        "label": "Delay breadth and advance focused execution",
        "summary": "Prefer a narrow, integrated wedge over broad platform expansion until infrastructure and counterparties are ready.",
        "variables": ["timing", "scope", "distribution", "counterparties"],
    },
    {
        "kind": "Insight",
        "key": "system-fit-over-trend",
        "triggers": ["design systems", "workflow", "architecture", "starter kit", "system thinking"],
        "label": "Durable adoption comes from system fit, not trend novelty",
        "summary": "The source suggests long-term adoption is driven by workflow fit, reusable systems, and operational coherence rather than short-lived novelty.",
        "variables": ["workflow_fit", "systemization", "infrastructure_shift"],
    },
    {
        "kind": "Recommendation",
        "key": "clarity-for-adoption",
        "triggers": ["stakeholders", "recruiter", "job description", "headhunt", "clear structure"],
        "label": "Reduce adoption friction with clearer stakeholder-facing communication",
        "summary": "Clarify the message for different stakeholders so trust, comprehension, and adoption compound instead of stalling behind confusion.",
        "variables": ["clarity", "friction", "stakeholder_alignment"],
    },
    {
        "kind": "Insight",
        "key": "community-distribution",
        "triggers": ["community", "linkedin", "headhunt", "recruiter", "portfolio"],
        "label": "Community and channels can unlock adoption before formal scale",
        "summary": "The source shows that community participation and channel presence can open distribution before a product or brand reaches formal scale.",
        "variables": ["community", "distribution", "social_proof"],
    },
    {
        "kind": "Recommendation",
        "key": "systemized-delivery",
        "triggers": ["template", "starter kit", "operating system", "token system", "architecture"],
        "label": "Use reusable systems to accelerate delivery without losing coherence",
        "summary": "Codify repeatable systems so speed improves without sacrificing consistency, clarity, or maintainability.",
        "variables": ["systemization", "speed", "consistency"],
    },
    {
        "kind": "Risk",
        "key": "trend-chasing-risk",
        "triggers": ["trend", "viral", "shiny object", "hype", "everyone says"],
        "label": "Trend-led attention can hide weak underlying adoption",
        "summary": "The source warns that hype and short-term attention can look like traction while masking weak retention, fit, or infrastructure readiness.",
        "variables": ["trend", "retention", "durability"],
    },
    {
        "kind": "Risk",
        "key": "clarity-slop-risk",
        "triggers": ["slop", "ambiguity", "marketing phrases", "blacklist", "passive voice"],
        "label": "Noise and ambiguity erode trust even when the core idea is strong",
        "summary": "The source suggests weak communication quality can degrade trust, comprehension, and adoption even if the underlying product thesis is sound.",
        "variables": ["clarity", "trust", "signal_quality"],
    },
]

TYPE_COLORS_EXTRA = {
    "TranscriptChunk": "#4BC0C8",
    "Insight": "#C9A84C",
    "Claim": "#7CA7FF",
    "Decision": "#FF9F43",
    "Risk": "#FF6B6B",
    "Recommendation": "#2ECC71",
}

TYPE_SIZES_EXTRA = {
    "TranscriptChunk": 7,
    "Insight": 8,
    "Claim": 8,
    "Decision": 9,
    "Risk": 8,
    "Recommendation": 9,
}

BASE_DIR = Path(__file__).resolve().parent
PROJECT_PROFILES_PATH = BASE_DIR / "project_profiles.json"


def clean_url(url):
    return (url or '').strip().rstrip('.,;)>]')


def stable_hash(parts):
    material = '||'.join(str(p) for p in parts if p is not None)
    return hashlib.sha1(material.encode('utf-8', errors='replace')).hexdigest()[:16]


def slugify(text, limit=60):
    bits = re.findall(r'[a-z0-9]+', (text or '').lower())
    return '-'.join(bits)[:limit] or 'state'


def normalize_web_url(url):
    url = clean_url(url)
    if not url.startswith(('http://', 'https://')):
        return url
    parsed = urllib.parse.urlparse(url)
    query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    query = [(k, v) for k, v in query if k.lower() not in GENERIC_TRACKING_PARAMS]
    normalized = parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=parsed.netloc.lower(),
        fragment='',
        query=urllib.parse.urlencode(query, doseq=True),
    )
    return urllib.parse.urlunparse(normalized)


def normalize_youtube_url(url, video_id=None):
    raw = clean_url(url)
    if video_id:
        return f"https://www.youtube.com/watch?v={video_id}"
    parsed = urllib.parse.urlparse(raw)
    host = parsed.netloc.lower()
    if 'youtu.be' in host:
        vid = parsed.path.strip('/').split('/')[0]
        return f"https://www.youtube.com/watch?v={vid}" if vid else raw
    if 'youtube.com' in host:
        qs = urllib.parse.parse_qs(parsed.query)
        vid = qs.get('v', [''])[0]
        if vid:
            return f"https://www.youtube.com/watch?v={vid}"
    return raw


def canonicalize_url(url, video_id=None):
    raw = clean_url(url)
    if is_youtube(raw):
        return normalize_youtube_url(raw, video_id=video_id)
    return normalize_web_url(raw)


def load_project_profiles(path=None):
    target = Path(path) if path else PROJECT_PROFILES_PATH
    if not target.is_absolute():
        target = BASE_DIR / target
    if not target.exists():
        return {}
    try:
        payload = json.loads(target.read_text(encoding='utf-8', errors='replace'))
    except json.JSONDecodeError:
        return {}

    profiles = {}
    for item in payload.get("projects", []):
        project_id = item.get("id")
        if not project_id:
            continue
        aliases = []
        for raw in [project_id, item.get("label", "")] + list(item.get("aliases", [])):
            aliases.extend(normalize_project_terms(raw))
        keywords = []
        for raw in item.get("keywords", []):
            keywords.extend(normalize_project_terms(raw))
        profiles[project_id] = {
            "id": project_id,
            "label": item.get("label", project_id),
            "aliases": sorted(set(aliases)),
            "keywords": sorted(set(keywords)),
            "strategic_variables": list(item.get("strategic_variables", [])),
        }
    return profiles


def normalize_project_terms(value):
    parts = re.findall(r'[a-z0-9]+', (value or '').lower())
    if not parts:
        return []
    variants = [
        ' '.join(parts),
        ''.join(parts),
        '-'.join(parts),
    ]
    return [variant for variant in variants if variant]


def resolve_project_ids(project_text, project_profiles=None):
    profiles = project_profiles or load_project_profiles()
    haystack = ' '.join(normalize_project_terms(project_text))
    matched = []
    for project_id, profile in profiles.items():
        if any(alias and alias in haystack for alias in profile.get("aliases", [])):
            matched.append(project_id)
    return matched


def _clean_project_match(match, profiles):
    project_id = match.get("project_id")
    if not project_id:
        return None
    label = match.get("project_name") or profiles.get(project_id, {}).get("label", project_id)
    reasons = []
    for reason in match.get("reasons", []):
        cleaned = clean_caption_text(reason)
        if cleaned and cleaned not in reasons:
            reasons.append(cleaned)
    return {
        "project_id": project_id,
        "project_label": label,
        "score": match.get("score", 0),
        "reasons": reasons,
        "source": "manual_review",
    }


def prune_project_tag_details(tag_details, primary_project=""):
    ordered = sorted(
        tag_details,
        key=lambda item: (
            0 if item.get("project_id") == primary_project else 1,
            -item.get("score", 0),
            item.get("project_label", ""),
        )
    )
    primary_score = 0
    if primary_project:
        for item in ordered:
            if item.get("project_id") == primary_project:
                primary_score = item.get("score", 0)
                break

    kept = []
    for item in ordered:
        detail = dict(item)
        project_id = detail.get("project_id", "")
        score = detail.get("score", 0)
        source = detail.get("source", "")
        if project_id == primary_project:
            detail["match_strength"] = "primary"
            kept.append(detail)
            continue

        if source == "manual_review":
            keep = score >= max(2, primary_score)
        else:
            keep = score >= max(3, primary_score + 1)
        if not keep:
            continue
        detail["match_strength"] = "strong_secondary"
        kept.append(detail)

    if not kept and ordered:
        fallback = dict(ordered[0])
        fallback["match_strength"] = "primary" if fallback.get("project_id") == primary_project else "strong_secondary"
        kept.append(fallback)

    return kept[:3]


def infer_project_context(text, source_label="", source_url="", manual_record=None, project_profiles=None):
    profiles = project_profiles or load_project_profiles()
    haystack = clean_caption_text(' '.join([
        text or '',
        source_label or '',
        source_url or '',
        (manual_record or {}).get("review_notes", ""),
        (manual_record or {}).get("decision_reason", ""),
    ])).lower()

    tag_details = []
    if manual_record:
        for match in manual_record.get("matched_projects", []):
            cleaned = _clean_project_match(match, profiles)
            if cleaned:
                tag_details.append(cleaned)
        primary_project = manual_record.get("primary_project")
        if primary_project and not any(item["project_id"] == primary_project for item in tag_details):
            tag_details.append({
                "project_id": primary_project,
                "project_label": profiles.get(primary_project, {}).get("label", primary_project),
                "score": 0,
                "reasons": [],
                "source": "manual_review",
            })

    for project_id, profile in profiles.items():
        score = 0
        reasons = []
        for alias in profile.get("aliases", []):
            if alias and alias in haystack:
                score += 2
                reasons.append(f"alias:{alias}")
        for keyword in profile.get("keywords", []):
            if keyword and keyword in haystack:
                score += 1
                reasons.append(f"keyword:{keyword}")
        if score <= 0:
            continue
        current = next((item for item in tag_details if item["project_id"] == project_id), None)
        if current:
            current["score"] = max(current.get("score", 0), score)
            for reason in reasons:
                if reason not in current["reasons"]:
                    current["reasons"].append(reason)
            continue
        tag_details.append({
            "project_id": project_id,
            "project_label": profile.get("label", project_id),
            "score": score,
            "reasons": reasons,
            "source": "heuristic",
        })

    primary = ""
    if manual_record and manual_record.get("primary_project"):
        primary = manual_record["primary_project"]
    elif tag_details:
        primary = sorted(tag_details, key=lambda item: (-item.get("score", 0), item["project_label"]))[0]["project_id"]

    filtered_details = prune_project_tag_details(tag_details, primary)
    filtered_details.sort(
        key=lambda item: (
            0 if item.get("project_id") == primary else 1,
            -item.get("score", 0),
            item.get("project_label", ""),
        )
    )

    primary_label = profiles.get(primary, {}).get("label", primary) if primary else ""
    return {
        "project_primary": primary or "",
        "project_primary_label": primary_label,
        "project_tags": [item["project_id"] for item in filtered_details],
        "project_tag_labels": [item["project_label"] for item in filtered_details],
        "project_tag_details": filtered_details,
        "project_candidate_tags": [item["project_id"] for item in sorted(tag_details, key=lambda item: (-item.get("score", 0), item["project_label"]))],
        "project_candidate_tag_details": sorted(tag_details, key=lambda item: (-item.get("score", 0), item["project_label"])),
        "project_relevance_score": filtered_details[0]["score"] if filtered_details else 0,
        "project_review_notes": clean_caption_text((manual_record or {}).get("review_notes", "")),
        "project_decision_reason": clean_caption_text((manual_record or {}).get("decision_reason", "")),
        "project_assignment_source": "manual_review" if manual_record else ("heuristic" if filtered_details else ""),
    }


def dedupe_repeated_halves(text):
    words = text.split()
    if len(words) < 8 or len(words) % 2:
        return text
    midpoint = len(words) // 2
    if words[:midpoint] == words[midpoint:]:
        return ' '.join(words[:midpoint])
    return text


def dedupe_consecutive_phrases(text):
    words = text.split()
    if not words:
        return text
    deduped = []
    i = 0
    while i < len(words):
        duplicated = False
        for size in range(min(12, (len(words) - i) // 2), 1, -1):
            left = words[i:i + size]
            right = words[i + size:i + size * 2]
            if left == right:
                deduped.extend(left)
                i += size * 2
                duplicated = True
                break
        if not duplicated:
            deduped.append(words[i])
            i += 1
    return ' '.join(deduped)


def html_unescape(text):
    return (text
            .replace('&gt;', '>')
            .replace('&lt;', '<')
            .replace('&amp;', '&')
            .replace('&quot;', '"')
            .replace('&#39;', "'")
            .replace('&nbsp;', ' '))


def clean_caption_text(text):
    text = re.sub(r'<[^>]+>', '', text or '')
    text = re.sub(r'\{[^}]+\}', '', text)
    text = html_unescape(text)
    text = re.sub(r'\s+', ' ', text).strip()
    text = dedupe_repeated_halves(text)
    text = dedupe_consecutive_phrases(text)
    return text.strip()


def strip_caption_overlap(previous_text, current_text, max_window=24):
    prev_words = previous_text.split()
    curr_words = current_text.split()
    if not prev_words or not curr_words:
        return current_text
    if len(curr_words) > len(prev_words) and curr_words[:len(prev_words)] == prev_words:
        return ' '.join(curr_words[len(prev_words):])
    window = min(len(prev_words), len(curr_words), max_window)
    for size in range(window, 0, -1):
        if prev_words[-size:] == curr_words[:size]:
            return ' '.join(curr_words[size:])
    return current_text


def sentence_split(text):
    text = re.sub(r'\s+', ' ', text or '').strip()
    if not text:
        return []
    return [part.strip() for part in re.split(r'(?<=[.!?])\s+', text) if part.strip()]


def build_transcript_chunks(segments, max_seconds=120, max_words=220):
    chunks = []
    bucket = []
    bucket_words = 0
    bucket_start = None

    def flush():
        nonlocal bucket, bucket_words, bucket_start
        if not bucket:
            return
        text = ' '.join(seg['text'] for seg in bucket).strip()
        if text:
            chunks.append({
                "start_seconds": bucket[0]['start_seconds'],
                "end_seconds": bucket[-1]['end_seconds'],
                "start_formatted": bucket[0]['timestamp'],
                "end_formatted": fmt_dur(bucket[-1]['end_seconds']),
                "text": text,
                "word_count": len(text.split()),
                "segment_count": len(bucket),
            })
        bucket = []
        bucket_words = 0
        bucket_start = None

    for seg in segments:
        seg_words = len(seg['text'].split())
        if bucket and (
            (seg['end_seconds'] - bucket_start) > max_seconds or
            (bucket_words + seg_words) > max_words
        ):
            flush()
        if not bucket:
            bucket_start = seg['start_seconds']
        bucket.append(seg)
        bucket_words += seg_words

    flush()
    return chunks


def build_state_nodes(text, source_label, source_url, source_node_id, graph, project_context=None):
    lower = text.lower()
    created = []
    for pattern in ANALYSIS_PATTERNS:
        matched = [term for term in pattern["triggers"] if term in lower]
        if not matched:
            continue
        state_key = f"{pattern['kind'].lower()}::{slugify(source_label, 40)}::{pattern['key']}"
        properties = {
            "summary": pattern["summary"],
            "state_key": state_key,
            "state_status": "active",
            "state_version": 1,
            "state_variables": pattern["variables"],
            "state_triggers": matched,
            "state_inputs_hash": stable_hash([source_url, pattern["key"], *matched]),
            "source_label": source_label,
        }
        if project_context:
            properties.update(project_context)
        node = Node(pattern["kind"], pattern["label"], properties, source_url)
        node_id = graph.add_node(node)
        graph.add_edge(source_node_id, node_id, "HAS_STATE")
        created.append(node_id)
    return created


def extract_keywords(text, top_n=25):
    words = re.findall(r'\b[a-zA-Z][a-zA-Z\-]{2,}\b', text.lower())
    freq = Counter(w for w in words if w not in STOP and len(w) > 2)
    # Also extract bigrams for richer topics
    bigrams = []
    word_list = [w for w in words if w not in STOP and len(w) > 2]
    for i in range(len(word_list) - 1):
        bg = f"{word_list[i]} {word_list[i+1]}"
        bigrams.append(bg)
    bigram_freq = Counter(bg for bg in bigrams)
    # Combine, preferring bigrams that appear 3+ times
    combined = dict(freq)
    for bg, cnt in bigram_freq.items():
        if cnt >= 3:
            combined[bg] = cnt
    return [w for w, _ in sorted(combined.items(), key=lambda x: -x[1])[:top_n]]


def link_topics(text, node_id, graph, top_n=15):
    for kw in extract_keywords(text, top_n):
        tid = graph.get_or_create_topic(kw)
        graph.add_edge(node_id, tid, "MENTIONS_TOPIC")


# ── VTT / SRT TRANSCRIPT PARSER ───────────────────────────────────────────────

def parse_vtt(text):
    """Parse WebVTT or SRT captions. Returns list of {start_seconds, timestamp, text}."""
    segments = []
    # Strip WEBVTT header
    text = re.sub(r'^WEBVTT[^\n]*\n', '', text.strip())
    text = re.sub(r'\nNOTE[^\n]*(?:\n[^\n]+)*\n', '\n', text)

    time_pat = re.compile(
        r'(?:(\d+):)?(\d{2}):(\d{2})[.,](\d{3})\s+-->\s+(?:(\d+):)?(\d{2}):(\d{2})[.,](\d{3})'
    )

    for block in re.split(r'\n\s*\n', text):
        lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
        if not lines:
            continue
        time_idx = next((i for i, l in enumerate(lines) if '-->' in l), None)
        if time_idx is None:
            continue
        m = time_pat.search(lines[time_idx])
        if not m:
            continue

        def ts(h, mm, ss, ms):
            h = int(h) if h else 0
            return h * 3600 + int(mm) * 60 + int(ss) + int(ms) / 1000

        start = ts(*m.groups()[:4])
        end = ts(*m.groups()[4:])

        raw = clean_caption_text(' '.join(lines[time_idx + 1:]))
        if not raw:
            continue

        h = int(start // 3600)
        segments.append({
            'start_seconds': start,
            'end_seconds': end,
            'timestamp': f"{h:02d}:{int((start%3600)//60):02d}:{int(start%60):02d}" if h
                         else f"{int((start%3600)//60):02d}:{int(start%60):02d}",
            'text': raw,
        })

    # Deduplicate overlapping auto-caption blocks
    merged = []
    for seg in segments:
        if merged and seg['text'] == merged[-1]['text']:
            merged[-1]['end_seconds'] = max(merged[-1]['end_seconds'], seg['end_seconds'])
            continue
        if merged and seg['start_seconds'] < merged[-1]['end_seconds'] + 0.4:
            novel_text = clean_caption_text(strip_caption_overlap(merged[-1]['text'], seg['text']))
            if novel_text:
                next_seg = dict(seg)
                next_seg['text'] = novel_text
                merged.append(next_seg)
            else:
                merged[-1]['end_seconds'] = max(merged[-1]['end_seconds'], seg['end_seconds'])
        else:
            merged.append(dict(seg))

    return merged


def segments_to_chapters(segments, video_title, source_url, graph, video_id, n_chapters=10):
    """Chunk transcript segments into synthetic chapters if no native chapters exist."""
    if not segments:
        return
    chunk_size = max(1, len(segments) // n_chapters)
    for i in range(0, len(segments), chunk_size):
        chunk = segments[i:i + chunk_size]
        start = chunk[0]['start_seconds']
        end = chunk[-1]['end_seconds']
        text = ' '.join(s['text'] for s in chunk)
        chap = Node("Chapter", f"~{fmt_dur(start)} — {video_title[:50]}", {
            "start_seconds": start,
            "end_seconds": end,
            "start_formatted": fmt_dur(start),
            "end_formatted": fmt_dur(end),
            "duration_seconds": end - start,
            "text": text,
            "word_count": len(text.split()),
            "video_title": video_title,
            "synthetic": True,
        }, source_url)
        chap_id = graph.add_node(chap)
        graph.add_edge(video_id, chap_id, "HAS_CHAPTER")
        link_topics(text, chap_id, graph, top_n=8)


# ── FRAME EXTRACTION ──────────────────────────────────────────────────────────

def extract_frames(video_path, every_n=120, max_frames=20, frames_dir=None):
    """Use ffmpeg to extract keyframes. Returns sorted list of Path objects."""
    if not shutil.which('ffmpeg'):
        print("  [SKIP frames] ffmpeg not found — install ffmpeg to enable frame extraction")
        return []

    frames_dir = Path(frames_dir or (Path(video_path).parent / '_frames'))
    frames_dir.mkdir(parents=True, exist_ok=True)

    out_pattern = str(frames_dir / 'frame_%05d.jpg')
    cmd = [
        'ffmpeg', '-i', str(video_path),
        '-vf', f'fps=1/{every_n},scale=800:-1',
        '-q:v', '4',
        '-y',
        out_pattern
    ]
    try:
        subprocess.run(cmd, capture_output=True, timeout=900, check=False)
    except Exception as e:
        print(f"  [WARN frames] ffmpeg error: {e}")
        return []

    frames = sorted(frames_dir.glob('frame_*.jpg'))
    if len(frames) > max_frames:
        step = max(1, len(frames) // max_frames)
        frames = frames[::step][:max_frames]
    return frames


# ── CLAUDE VISION ─────────────────────────────────────────────────────────────

VISION_PROMPT = """Describe this video frame comprehensively for knowledge graph indexing.
Cover EVERYTHING you can see:

TEXT CONTENT: All readable text — slide text, subtitles, titles, labels, code, equations,
  formulas, watermarks, on-screen annotations, captions, timestamps.

VISUAL DATA: Charts, graphs, tables, diagrams, infographics, mind maps, flowcharts.
  Describe what they show: axis labels, data trends, relationships, key values.

DEMONSTRATIONS: Software interfaces, terminals, code editors, design tools,
  lab equipment, physical demonstrations, step-by-step processes being shown.

ENVIRONMENT: Recording setting, background (studio, office, outdoors, classroom),
  props, whiteboards, screens visible in background.

OBJECTS & TECHNOLOGY: Products, devices, hardware, tools, books, printed materials.

PEOPLE: Presence of speakers/presenters and what they appear to be doing or showing.

KEY CONCEPTS: The primary idea or topic being illustrated in this specific frame.

Be thorough and specific — every detail will be searchable."""


def analyze_frame(image_path, client, model):
    """Send a frame to Claude Vision. Returns description string or None."""
    try:
        data = base64.standard_b64encode(Path(image_path).read_bytes()).decode('utf-8')
        resp = client.messages.create(
            model=model,
            max_tokens=1000,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image",
                     "source": {"type": "base64", "media_type": "image/jpeg", "data": data}},
                    {"type": "text", "text": VISION_PROMPT},
                ],
            }]
        )
        return resp.content[0].text.strip()
    except Exception as e:
        print(f"    [WARN vision] {e}")
        return None


# ── YT-DLP HELPERS ────────────────────────────────────────────────────────────

def _yt():
    try:
        import yt_dlp
        return yt_dlp
    except ImportError:
        print("[ERROR] yt-dlp not installed — pip install yt-dlp")
        return None


def apply_browser_session(opts, config=None):
    config = config or {}
    browser = config.get('cookies_from_browser')
    if not browser:
        return opts
    opts['cookiesfrombrowser'] = (
        browser,
        config.get('browser_profile'),
        None,
        config.get('browser_container'),
    )
    return opts


def fetch_info(url, yt_dlp_mod, flat=False, config=None):
    opts = {'quiet': True, 'no_warnings': True}
    if flat:
        opts['extract_flat'] = True
    apply_browser_session(opts, config)
    with yt_dlp_mod.YoutubeDL(opts) as ydl:
        try:
            return ydl.extract_info(url, download=False)
        except Exception as e:
            print(f"  [WARN] Cannot fetch info for {url[:80]}: {e}")
            return None


def download_video(url, out_dir, yt_dlp_mod, config=None):
    """Download video + best available captions. Returns (video_path, vtt_path, info_dict)."""
    opts = {
        'format': 'bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720]/best',
        'writeautomaticsub': True,
        'writesubtitles': True,
        'subtitleslangs': ['en', 'en-US', 'en-orig', 'en-GB'],
        'subtitlesformat': 'vtt',
        'writeinfojson': True,
        'outtmpl': str(out_dir / '%(id)s.%(ext)s'),
        'quiet': False,
        'no_warnings': True,
        'retries': 3,
        'fragment_retries': 3,
    }
    apply_browser_session(opts, config)
    with yt_dlp_mod.YoutubeDL(opts) as ydl:
        try:
            info = ydl.extract_info(url, download=True)
        except Exception as e:
            print(f"  [WARN] Download failed: {e}")
            return None, None, None

    vid_id = info.get('id', '')
    video_file = next((f for f in out_dir.glob(f'{vid_id}.*')
                       if f.suffix.lower() not in ('.vtt', '.json', '.webp', '.jpg', '.png')), None)
    vtt_file = next(out_dir.glob(f'{vid_id}.*.vtt'), None)
    return video_file, vtt_file, info


def captions_only(url, out_dir, yt_dlp_mod, config=None):
    """Download only captions (no video). Returns (vtt_path, info_dict)."""
    opts = {
        'skip_download': True,
        'writeautomaticsub': True,
        'writesubtitles': True,
        'subtitleslangs': ['en', 'en-US', 'en-orig', 'en-GB'],
        'subtitlesformat': 'vtt',
        'writeinfojson': True,
        'outtmpl': str(out_dir / '%(id)s.%(ext)s'),
        'quiet': True,
        'no_warnings': True,
    }
    apply_browser_session(opts, config)
    with yt_dlp_mod.YoutubeDL(opts) as ydl:
        try:
            info = ydl.extract_info(url, download=True)
        except Exception as e:
            print(f"  [WARN] Captions download failed: {e}")
            return None, None

    vid_id = info.get('id', '')
    vtt_file = next(out_dir.glob(f'{vid_id}.*.vtt'), None)
    return vtt_file, info


# ── VIDEO PROCESSOR ───────────────────────────────────────────────────────────

def process_video(url, graph, parent_id, config, work_dir):
    yt = config.get('yt_dlp')
    if not yt:
        return None

    original_url = clean_url(url)
    print(f"\n  [VIDEO] {original_url[:100]}")
    vid_work = work_dir / re.sub(r'[^\w\-]', '_', original_url[-40:])
    vid_work.mkdir(parents=True, exist_ok=True)

    # Quick metadata fetch first
    info = fetch_info(original_url, yt, config=config)
    if not info:
        return None

    vid_id = info.get('id', str(uuid.uuid4())[:8])
    title = info.get('title', original_url)
    canonical_url = canonicalize_url(info.get('webpage_url') or original_url, video_id=vid_id)

    # Build Video node with ALL metadata
    chapters_raw = info.get('chapters') or []
    video_node = Node("Video", title, {
        "url": canonical_url,
        "original_url": original_url,
        "canonical_url": canonical_url,
        "video_id": vid_id,
        "title": title,
        "description": (info.get('description') or '')[:8000],
        "channel": info.get('channel') or info.get('uploader', ''),
        "channel_url": info.get('channel_url') or info.get('uploader_url', ''),
        "channel_id": info.get('channel_id', ''),
        "channel_follower_count": info.get('channel_follower_count'),
        "duration_seconds": info.get('duration'),
        "duration_formatted": fmt_dur(info.get('duration', 0)),
        "upload_date": info.get('upload_date', ''),
        "timestamp": info.get('timestamp'),
        "view_count": info.get('view_count'),
        "like_count": info.get('like_count'),
        "comment_count": info.get('comment_count'),
        "average_rating": info.get('average_rating'),
        "tags": info.get('tags', []),
        "categories": info.get('categories', []),
        "thumbnail": info.get('thumbnail', ''),
        "language": info.get('language', ''),
        "subtitles_available": list(info.get('subtitles', {}).keys()),
        "auto_captions_available": list(info.get('automatic_captions', {}).keys()),
        "age_limit": info.get('age_limit'),
        "is_live": info.get('is_live'),
        "was_live": info.get('was_live'),
        "playable_in_embed": info.get('playable_in_embed'),
        "webpage_url": info.get('webpage_url', canonical_url),
        "chapter_count": len(chapters_raw),
    }, canonical_url)
    video_nid = graph.add_node(video_node)

    if parent_id:
        graph.add_edge(parent_id, video_nid, "CONTAINS")

    # Native chapter nodes
    for ch in chapters_raw:
        ch_node = Node("Chapter", f"{ch.get('title','Chapter')} [{fmt_dur(ch.get('start_time',0))}]", {
            "title": ch.get('title', ''),
            "start_seconds": ch.get('start_time'),
            "end_seconds": ch.get('end_time'),
            "start_formatted": fmt_dur(ch.get('start_time', 0)),
            "end_formatted": fmt_dur(ch.get('end_time', 0)),
            "video_title": title,
            "synthetic": False,
        }, canonical_url)
        ch_id = graph.add_node(ch_node)
        graph.add_edge(video_nid, ch_id, "HAS_CHAPTER")

    # Topics from description + tags
    # yt-dlp returns description/tags as an explicit None for some sources (bare
    # channel, search-results and homepage URLs), so a dict default never applies.
    # `or` handles both the missing key and the present-but-None case.
    desc_text = (info.get('description') or '') + ' ' + ' '.join(info.get('tags') or [])
    if desc_text.strip():
        link_topics(desc_text, video_nid, graph, top_n=15)

    # Download or captions-only
    no_dl = config.get('no_download', False)
    anthropic_client = config.get('anthropic_client')

    if no_dl:
        vtt_file, _ = captions_only(original_url, vid_work, yt, config=config)
        video_file = None
    else:
        video_file, vtt_file, _ = download_video(original_url, vid_work, yt, config=config)

    # Transcript
    if vtt_file and Path(vtt_file).exists():
        vtt_text = Path(vtt_file).read_text(encoding='utf-8', errors='replace')
        segments = parse_vtt(vtt_text)

        if segments:
            full_text = clean_caption_text(' '.join(s['text'] for s in segments))
            transcript_chunks = build_transcript_chunks(segments)
            transcript_node = Node("Transcript", f"Transcript — {title[:80]}", {
                "video_title": title,
                "video_url": canonical_url,
                "full_text": full_text,
                "word_count": len(full_text.split()),
                "segment_count": len(segments),
                "chunk_count": len(transcript_chunks),
                "duration_covered": fmt_dur(segments[-1]['end_seconds']) if segments else '00:00',
                "language": info.get('language', 'en'),
                "segments": segments,  # ALL segments preserved
            }, canonical_url)
            tr_id = graph.add_node(transcript_node)
            graph.add_edge(video_nid, tr_id, "HAS_TRANSCRIPT")
            link_topics(full_text, tr_id, graph, top_n=25)
            build_state_nodes(full_text + ' ' + (info.get('description') or ''), title, canonical_url, tr_id, graph)

            for idx, chunk in enumerate(transcript_chunks, start=1):
                chunk_node = Node("TranscriptChunk", f"{title[:56]} @ {chunk['start_formatted']}", {
                    "video_title": title,
                    "video_url": canonical_url,
                    "chunk_index": idx,
                    "start_seconds": chunk["start_seconds"],
                    "end_seconds": chunk["end_seconds"],
                    "start_formatted": chunk["start_formatted"],
                    "end_formatted": chunk["end_formatted"],
                    "text": chunk["text"],
                    "word_count": chunk["word_count"],
                    "segment_count": chunk["segment_count"],
                    "state_inputs_hash": stable_hash([canonical_url, idx, chunk["text"][:300]]),
                }, canonical_url)
                chunk_id = graph.add_node(chunk_node)
                graph.add_edge(tr_id, chunk_id, "HAS_CHUNK")
                link_topics(chunk["text"], chunk_id, graph, top_n=10)

            # Synthetic chapters if no native chapters
            if not chapters_raw:
                segments_to_chapters(segments, title, canonical_url, graph, video_nid)
    else:
        print(f"    [INFO] No captions found for: {title[:60]}")

    # Frame extraction + vision analysis
    if video_file and Path(video_file).exists():
        every_n = config.get('frames_every', 120)
        max_f = config.get('max_frames', 20)
        frames = extract_frames(video_file, every_n, max_f, vid_work / '_frames')

        print(f"    Extracted {len(frames)} frames")

        for i, fpath in enumerate(frames):
            approx_s = i * every_n
            description = None

            if anthropic_client:
                print(f"    [vision] Frame {i+1}/{len(frames)} @ ~{fmt_dur(approx_s)}  ", end='', flush=True)
                description = analyze_frame(fpath, anthropic_client, config.get('vision_model'))
                print("✓" if description else "skip")

            frame_node = Node("Frame", f"Frame {i+1:02d} @ {fmt_dur(approx_s)} — {title[:50]}", {
                "frame_number": i + 1,
                "approx_timestamp_seconds": approx_s,
                "timestamp_formatted": fmt_dur(approx_s),
                "video_title": title,
                "video_url": canonical_url,
                "visual_description": description,
                "frame_file": str(fpath),
                "vision_model": config.get('vision_model') if description else None,
            }, canonical_url)
            f_id = graph.add_node(frame_node)
            graph.add_edge(video_nid, f_id, "HAS_FRAME")

            if description:
                link_topics(description, f_id, graph, top_n=10)

            # Rate limit: ~3 req/s for Haiku
            if anthropic_client and i < len(frames) - 1:
                time.sleep(0.35)

        # Optionally remove video file (frames are kept)
        if not config.get('keep_video', False) and video_file and Path(video_file).exists():
            try:
                Path(video_file).unlink()
            except Exception:
                pass

    elif not no_dl and not video_file:
        print(f"    [WARN] Video file not found after download")

    return video_nid


# ── PLAYLIST PROCESSOR ────────────────────────────────────────────────────────

def process_playlist(url, graph, parent_id, config, work_dir):
    yt = config.get('yt_dlp')
    if not yt:
        return

    canonical_playlist_url = canonicalize_url(url)
    print(f"\n[PLAYLIST] {canonical_playlist_url}")
    info = fetch_info(canonical_playlist_url, yt, flat=True, config=config)
    if not info:
        return

    playlist_node = Node("Playlist", info.get('title', canonical_playlist_url), {
        "url": canonical_playlist_url,
        "title": info.get('title', ''),
        "uploader": info.get('uploader', ''),
        "description": (info.get('description') or '')[:3000],
        "entry_count": info.get('playlist_count') or len(info.get('entries', [])),
        "webpage_url": info.get('webpage_url', canonical_playlist_url),
    }, canonical_playlist_url)
    pl_id = graph.add_node(playlist_node)
    graph.add_edge(parent_id, pl_id, "CONTAINS")

    entries = info.get('entries') or []
    max_vids = config.get('max_videos')
    if max_vids:
        entries = entries[:max_vids]

    print(f"  {len(entries)} videos to process")

    for i, entry in enumerate(entries):
        vid_url = entry.get('url') or entry.get('webpage_url')
        if not vid_url:
            continue
        if not vid_url.startswith('http'):
            vid_url = f"https://www.youtube.com/watch?v={entry.get('id', '')}"
        print(f"\n  [{i+1}/{len(entries)}] {entry.get('title', vid_url)[:70]}")
        process_video(vid_url, graph, pl_id, config, work_dir / f"video_{i+1:04d}")
        time.sleep(1)  # be polite


# ── WEBPAGE SCRAPER ───────────────────────────────────────────────────────────

def _jsonld_text(value):
    """Coerce a JSON-LD scalar field to a string.

    schema.org permits a plain string, a node object, or an array of either for
    most fields. Assuming a dict here crashed ingestion on real pages.
    """
    if value is None:
        return ''
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        for item in value:
            text = _jsonld_text(item)
            if text:
                return text
        return ''
    if isinstance(value, dict):
        for key in ('name', '@value', 'text', 'url'):
            text = _jsonld_text(value.get(key))
            if text:
                return text
    return ''


def _jsonld_name(value):
    """Extract a person/organisation name from a JSON-LD author-like field."""
    return _jsonld_text(value)


def scrape_webpage(url, graph, parent_id, config):
    try:
        import requests
        from bs4 import BeautifulSoup
    except ImportError:
        print(f"  [SKIP webpage] requests/beautifulsoup4 not installed")
        return None

    original_url = clean_url(url)
    print(f"  [WEB] {original_url[:100]}")

    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                          '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
        }
        resp = requests.get(original_url, headers=headers, timeout=20, allow_redirects=True)
        resp.raise_for_status()
        final_url = resp.url
        soup = BeautifulSoup(resp.text, 'html.parser')
    except Exception as e:
        print(f"  [WARN] Cannot scrape {original_url[:80]}: {e}")
        return None

    # Metadata
    title = (soup.title.get_text(strip=True) if soup.title else '') or original_url
    meta = {}
    for tag in soup.find_all('meta'):
        k = tag.get('property') or tag.get('name') or ''
        v = tag.get('content') or ''
        if k and v:
            meta[k] = v

    # Canonical URL
    canonical = None
    cl = soup.find('link', rel='canonical')
    if cl:
        canonical = cl.get('href')

    # JSON-LD structured data
    jsonld_data = {}
    for s in soup.find_all('script', type='application/ld+json'):
        try:
            d = json.loads(s.string or '{}')
            if isinstance(d, dict):
                jsonld_data.update(d)
        except Exception:
            pass

    # Main content — prefer article/main, fall back to body
    content_el = (
        soup.find('article') or
        soup.find('main') or
        soup.find(id=re.compile(r'content|main|article|body', re.I)) or
        soup.find(class_=re.compile(r'content|main|article|post', re.I)) or
        soup.find('body')
    )
    if content_el:
        for noise in content_el.find_all(['nav', 'header', 'footer', 'aside', 'script',
                                           'style', 'noscript', 'iframe', 'button', 'form']):
            noise.decompose()

    body_text = (content_el.get_text(separator=' ', strip=True) if content_el else '')[:25000]

    # Headings
    headings = [
        {'level': int(h.name[1]), 'text': h.get_text(strip=True)}
        for h in soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
        if h.get_text(strip=True)
    ]

    # Outbound links
    links = []
    for a in (content_el or soup).find_all('a', href=True)[:300]:
        href = a.get('href', '').strip()
        text = a.get_text(strip=True)[:120]
        if href.startswith('http') and href != original_url:
            links.append({'url': canonicalize_url(href), 'text': text})

    # Images with alt text
    images = [
        {'src': img.get('src', ''), 'alt': img.get('alt', '')}
        for img in (content_el or soup).find_all('img')
        if img.get('alt', '').strip()
    ][:30]

    canonical_source_url = canonicalize_url(canonical or final_url or original_url)

    webpage_node = Node("Webpage", title[:200] or original_url, {
        "url": canonical_source_url,
        "original_url": original_url,
        "final_url": final_url,
        "canonical_url": canonical_source_url,
        "title": title,
        "meta_description": meta.get('description') or meta.get('og:description', ''),
        "og_title": meta.get('og:title', ''),
        "og_type": meta.get('og:type', ''),
        "og_image": meta.get('og:image', ''),
        "og_site_name": meta.get('og:site_name', ''),
        "author": meta.get('author') or meta.get('article:author') or _jsonld_name(jsonld_data.get('author')),
        "published_date": (meta.get('article:published_time') or meta.get('date') or
                          meta.get('DC.date') or _jsonld_text(jsonld_data.get('datePublished'))),
        "modified_date": meta.get('article:modified_time') or jsonld_data.get('dateModified', ''),
        "keywords": meta.get('keywords', ''),
        "headings": headings[:40],
        "body_text": body_text,
        "word_count": len(body_text.split()),
        "outbound_links": links[:60],
        "images_with_alt": images,
        "content_type": resp.headers.get('Content-Type', ''),
        "language": resp.headers.get('Content-Language') or meta.get('language', ''),
        "schema_type": jsonld_data.get('@type', ''),
    }, canonical_source_url)
    wp_id = graph.add_node(webpage_node)

    if parent_id:
        graph.add_edge(parent_id, wp_id, "CONTAINS")

    # Section nodes from headings
    for h in headings[:25]:
        if h['text'] and len(h['text']) > 2:
            s = Node("Section", h['text'][:200], {
                "heading": h['text'], "level": h['level'],
                "webpage": title, "url": canonical_source_url,
            }, canonical_source_url)
            s_id = graph.add_node(s)
            graph.add_edge(wp_id, s_id, "HAS_SECTION")

    link_topics(body_text + ' ' + title, wp_id, graph, top_n=20)
    build_state_nodes(body_text + ' ' + title + ' ' + (meta.get('description') or ''), title, canonical_source_url, wp_id, graph)

    return wp_id


# ── BOOKMARK PARSER ───────────────────────────────────────────────────────────

def parse_bookmarks(html_path):
    """Parse Netscape bookmark HTML (Chrome/Firefox/Safari export).
    Returns list of {url, title, folder, add_date}."""
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        print("[SKIP] beautifulsoup4 needed for bookmark parsing — pip install beautifulsoup4")
        return []

    html = Path(html_path).read_text(encoding='utf-8', errors='replace')
    soup = BeautifulSoup(html, 'html.parser')
    bookmarks = []

    def walk(node, path=""):
        for item in node.children:
            if not hasattr(item, 'name') or not item.name:
                continue
            if item.name == 'dt':
                h3 = item.find('h3', recursive=False)
                a = item.find('a', recursive=False)
                if h3:
                    folder_name = h3.get_text(strip=True)
                    sub_path = f"{path}/{folder_name}".lstrip('/')
                    # sub-folder DL is a sibling
                    sib = item.find_next_sibling('dl')
                    if sib:
                        walk(sib, sub_path)
                elif a:
                    href = a.get('href', '').strip()
                    if href.startswith('http'):
                        bookmarks.append({
                            'url': canonicalize_url(href),
                            'title': a.get_text(strip=True) or href,
                            'folder': path,
                            'add_date': a.get('add_date', ''),
                        })
            elif item.name == 'dl':
                walk(item, path)

    root_dl = soup.find('dl')
    if root_dl:
        walk(root_dl)

    return bookmarks


def process_bookmarks(html_path, graph, parent_id, config, work_dir):
    print(f"\n[BOOKMARKS] {html_path}")
    items = parse_bookmarks(html_path)
    print(f"  Found {len(items)} bookmarks")

    source_node = Node("Source", Path(html_path).name, {
        "path": str(html_path),
        "type": "bookmark_export",
        "bookmark_count": len(items),
    })
    src_id = graph.add_node(source_node)
    graph.add_edge(parent_id, src_id, "IMPORTED_FROM")

    folder_ids = {}

    for bm in items:
        folder = bm['folder']
        if folder not in folder_ids:
            f_node = Node("BookmarkFolder", folder or "Bookmarks Root", {
                "path": folder, "source_file": str(html_path),
            })
            folder_ids[folder] = graph.add_node(f_node)
            # Chain folder parents
            if folder:
                parent_folder = '/'.join(folder.split('/')[:-1])
                if parent_folder in folder_ids:
                    graph.add_edge(folder_ids[parent_folder], folder_ids[folder], "CONTAINS")
                else:
                    graph.add_edge(src_id, folder_ids[folder], "CONTAINS")
            else:
                graph.add_edge(src_id, folder_ids[folder], "CONTAINS")

        folder_id = folder_ids[folder]
        url = bm['url']

        if is_yt_playlist(url):
            process_playlist(url, graph, folder_id, config, work_dir)
        elif is_youtube(url) or is_video_platform(url):
            process_video(url, graph, folder_id, config, work_dir)
        else:
            scrape_webpage(url, graph, folder_id, config)

        time.sleep(0.5)


# ── URL FILE PROCESSOR ────────────────────────────────────────────────────────

def read_url_file(txt_path):
    """Read URLs from a text file (one per line, # comments ignored)."""
    urls = []
    text = Path(txt_path).read_text(encoding='utf-8', errors='replace')
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            # Extract URL even if there's trailing text
            m = re.search(r'https?://\S+', line)
            if m:
                urls.append(canonicalize_url(m.group(0).rstrip('.,;)>')))
    return urls


def process_url_file(txt_path, graph, parent_id, config, work_dir):
    print(f"\n[URL FILE] {txt_path}")
    urls = read_url_file(txt_path)
    print(f"  Found {len(urls)} URLs")

    src_node = Node("Source", Path(txt_path).name, {
        "path": str(txt_path),
        "type": "url_list",
        "url_count": len(urls),
    })
    src_id = graph.add_node(src_node)
    graph.add_edge(parent_id, src_id, "IMPORTED_FROM")

    for i, url in enumerate(urls):
        print(f"\n  [{i+1}/{len(urls)}] {url[:80]}")
        if is_yt_playlist(url):
            process_playlist(url, graph, src_id, config, work_dir / f"pl_{i+1:04d}")
        elif is_youtube(url) or is_video_platform(url):
            process_video(url, graph, src_id, config, work_dir / f"vid_{i+1:04d}")
        else:
            scrape_webpage(url, graph, src_id, config)
        time.sleep(0.5)


def process_directory(dir_path, graph, parent_id, config, work_dir):
    print(f"\n[DIRECTORY] {dir_path}")
    dir_path = Path(dir_path)

    # Collect all text files with URLs + bookmark HTML files
    files = list(dir_path.glob('*.txt')) + list(dir_path.glob('*.html')) + \
            list(dir_path.glob('*.htm')) + list(dir_path.glob('*.urls')) + \
            list(dir_path.glob('*.vtt')) + list(dir_path.glob('*.srt'))
    files = [f for f in files if f.is_file()]
    print(f"  Found {len(files)} files")

    for fpath in files:
        if fpath.suffix.lower() in ('.html', '.htm'):
            process_bookmarks(fpath, graph, parent_id, config, work_dir)
        elif fpath.suffix.lower() in ('.vtt', '.srt'):
            process_caption_file(fpath, graph, parent_id, config, work_dir)
        else:
            process_url_file(fpath, graph, parent_id, config, work_dir)


# ── LOCAL VIDEO ───────────────────────────────────────────────────────────────

def caption_info_path(caption_path):
    cp = Path(caption_path)
    name = cp.name
    match = re.match(r'^(?P<base>.+?)\.[A-Za-z0-9_-]+\.(?:vtt|srt)$', name, flags=re.IGNORECASE)
    if match:
        candidate = cp.with_name(f"{match.group('base')}.info.json")
        if candidate.exists():
            return candidate
    candidate = cp.with_suffix('.info.json')
    if candidate.exists():
        return candidate
    return None


def process_caption_file(caption_path, graph, parent_id, config, work_dir):
    print(f"\n  [CAPTION FILE] {caption_path}")
    cp = Path(caption_path)
    info = {}
    info_path = caption_info_path(cp)
    if info_path and info_path.exists():
        try:
            info = json.loads(info_path.read_text(encoding='utf-8', errors='replace'))
        except json.JSONDecodeError:
            info = {}

    raw_text = cp.read_text(encoding='utf-8', errors='replace')
    segments = parse_vtt(raw_text)
    if not segments:
        print(f"    [WARN] No transcript segments parsed from {cp.name}")
        return None

    vid_id = info.get('id') or cp.stem
    title = info.get('title') or cp.stem
    source_url = info.get('webpage_url') or str(cp.resolve())
    canonical_url = canonicalize_url(source_url, video_id=vid_id) if source_url.startswith('http') else source_url
    chapters_raw = info.get('chapters') or []

    video_node = Node("Video", title, {
        "url": canonical_url,
        "canonical_url": canonical_url,
        "video_id": vid_id,
        "title": title,
        "description": (info.get('description') or '')[:8000],
        "channel": info.get('channel') or info.get('uploader', ''),
        "channel_url": info.get('channel_url') or info.get('uploader_url', ''),
        "channel_id": info.get('channel_id', ''),
        "duration_seconds": info.get('duration') or (segments[-1]['end_seconds'] if segments else None),
        "duration_formatted": fmt_dur(info.get('duration') or (segments[-1]['end_seconds'] if segments else 0)),
        "upload_date": info.get('upload_date', ''),
        "view_count": info.get('view_count'),
        "like_count": info.get('like_count'),
        "tags": info.get('tags', []),
        "categories": info.get('categories', []),
        "thumbnail": info.get('thumbnail', ''),
        "language": info.get('language', 'en'),
        "webpage_url": info.get('webpage_url', ''),
        "chapter_count": len(chapters_raw),
        "transcript_file": str(cp),
        "info_file": str(info_path) if info_path else '',
        "source": "caption_file",
    }, canonical_url)
    video_nid = graph.add_node(video_node)

    if parent_id:
        graph.add_edge(parent_id, video_nid, "CONTAINS")

    for ch in chapters_raw:
        ch_node = Node("Chapter", f"{ch.get('title', 'Chapter')} [{fmt_dur(ch.get('start_time', 0))}]", {
            "title": ch.get('title', ''),
            "start_seconds": ch.get('start_time'),
            "end_seconds": ch.get('end_time'),
            "start_formatted": fmt_dur(ch.get('start_time', 0)),
            "end_formatted": fmt_dur(ch.get('end_time', 0)),
            "video_title": title,
            "synthetic": False,
        }, canonical_url)
        ch_id = graph.add_node(ch_node)
        graph.add_edge(video_nid, ch_id, "HAS_CHAPTER")

    desc_text = (info.get('description') or '') + ' ' + ' '.join(info.get('tags', []))
    if desc_text.strip():
        link_topics(desc_text, video_nid, graph, top_n=15)

    full_text = clean_caption_text(' '.join(s['text'] for s in segments))
    transcript_chunks = build_transcript_chunks(segments)
    transcript_node = Node("Transcript", f"Transcript â€” {title[:80]}", {
        "video_title": title,
        "video_url": canonical_url,
        "full_text": full_text,
        "word_count": len(full_text.split()),
        "segment_count": len(segments),
        "chunk_count": len(transcript_chunks),
        "duration_covered": fmt_dur(segments[-1]['end_seconds']) if segments else '00:00',
        "language": info.get('language', 'en'),
        "segments": segments,
        "transcript_file": str(cp),
    }, canonical_url)
    tr_id = graph.add_node(transcript_node)
    graph.add_edge(video_nid, tr_id, "HAS_TRANSCRIPT")
    link_topics(full_text, tr_id, graph, top_n=25)
    build_state_nodes(full_text + ' ' + (info.get('description') or ''), title, canonical_url, tr_id, graph)

    for idx, chunk in enumerate(transcript_chunks, start=1):
        chunk_node = Node("TranscriptChunk", f"{title[:56]} @ {chunk['start_formatted']}", {
            "video_title": title,
            "video_url": canonical_url,
            "chunk_index": idx,
            "start_seconds": chunk["start_seconds"],
            "end_seconds": chunk["end_seconds"],
            "start_formatted": chunk["start_formatted"],
            "end_formatted": chunk["end_formatted"],
            "text": chunk["text"],
            "word_count": chunk["word_count"],
            "segment_count": chunk["segment_count"],
            "state_inputs_hash": stable_hash([canonical_url, idx, chunk["text"][:300]]),
        }, canonical_url)
        chunk_id = graph.add_node(chunk_node)
        graph.add_edge(tr_id, chunk_id, "HAS_CHUNK")
        link_topics(chunk["text"], chunk_id, graph, top_n=10)

    if not chapters_raw:
        segments_to_chapters(segments, title, canonical_url, graph, video_nid)

    return video_nid


def process_local_video(video_path, graph, parent_id, config, work_dir):
    print(f"\n  [LOCAL VIDEO] {video_path}")
    vp = Path(video_path)
    vid_work = work_dir / vp.stem
    vid_work.mkdir(parents=True, exist_ok=True)

    video_node = Node("Video", vp.name, {
        "path": str(vp),
        "file_name": vp.name,
        "size_bytes": vp.stat().st_size,
        "extension": vp.suffix,
        "source": "local",
    })
    v_id = graph.add_node(video_node)
    if parent_id:
        graph.add_edge(parent_id, v_id, "CONTAINS")

    # Frame extraction + vision
    every_n = config.get('frames_every', 120)
    max_f = config.get('max_frames', 20)
    frames = extract_frames(vp, every_n, max_f, vid_work / '_frames')
    anthropic_client = config.get('anthropic_client')

    for i, fpath in enumerate(frames):
        approx_s = i * every_n
        description = None
        if anthropic_client:
            description = analyze_frame(fpath, anthropic_client, config.get('vision_model'))
        frame_node = Node("Frame", f"Frame {i+1:02d} @ {fmt_dur(approx_s)} — {vp.name}", {
            "frame_number": i + 1,
            "approx_timestamp_seconds": approx_s,
            "timestamp_formatted": fmt_dur(approx_s),
            "video_title": vp.name,
            "visual_description": description,
            "frame_file": str(fpath),
        })
        f_id = graph.add_node(frame_node)
        graph.add_edge(v_id, f_id, "HAS_FRAME")
        if description:
            link_topics(description, f_id, graph, top_n=10)
        if anthropic_client and i < len(frames) - 1:
            time.sleep(0.35)

    return v_id


# ── SQLITE WRITER ─────────────────────────────────────────────────────────────

def build_sqlite(graph, output_dir):
    db_path = output_dir / "graph.db"
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS nodes (
            id TEXT PRIMARY KEY, type TEXT, label TEXT,
            properties TEXT, source_url TEXT, created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS edges (
            id TEXT PRIMARY KEY, source_id TEXT, target_id TEXT,
            type TEXT, properties TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_ntype  ON nodes(type);
        CREATE INDEX IF NOT EXISTS idx_nlabel ON nodes(label);
        CREATE INDEX IF NOT EXISTS idx_esrc   ON edges(source_id);
        CREATE INDEX IF NOT EXISTS idx_etgt   ON edges(target_id);
        CREATE INDEX IF NOT EXISTS idx_etype  ON edges(type);
        CREATE VIRTUAL TABLE IF NOT EXISTS nodes_fts USING fts5(
            id UNINDEXED, label, type, properties, source_url
        );
    """)
    for n in graph.nodes.values():
        p = json.dumps(n.properties)
        c.execute("INSERT OR REPLACE INTO nodes VALUES(?,?,?,?,?,?)",
                  (n.id, n.type, n.label, p, n.source_url, n.created_at))
        c.execute("INSERT OR REPLACE INTO nodes_fts VALUES(?,?,?,?,?)",
                  (n.id, n.label, n.type, p, n.source_url or ''))
    for e in graph.edges:
        c.execute("INSERT OR REPLACE INTO edges VALUES(?,?,?,?,?)",
                  (e.id, e.source_id, e.target_id, e.type, json.dumps(e.properties)))
    conn.commit()
    conn.close()
    return db_path


# ── D3.js VISUALIZATION ───────────────────────────────────────────────────────

NODE_COLORS = {
    "Source":         "#2C3E50",
    "Playlist":       "#8E44AD",
    "BookmarkFolder": "#D35400",
    "Video":          "#E74C3C",
    "Webpage":        "#3498DB",
    "Transcript":     "#27AE60",
    "Chapter":        "#F39C12",
    "Frame":          "#1ABC9C",
    "Section":        "#2980B9",
    "Topic":          "#7F8C8D",
}
NODE_COLORS.update(TYPE_COLORS_EXTRA)

NODE_SIZES = {
    "Source": 16, "Playlist": 14, "BookmarkFolder": 13,
    "Video": 12, "Webpage": 11, "Transcript": 9,
    "Chapter": 8, "Frame": 7, "Section": 7, "Topic": 6,
}
NODE_SIZES.update(TYPE_SIZES_EXTRA)


def build_visualization(graph, output_dir):
    gd = graph.to_dict()
    HEAVY = {"full_text", "body_text", "segments", "visual_description", "description", "text",
             "outbound_links", "images_with_alt", "headings"}

    viz_nodes = []
    for n in gd["nodes"]:
        props = {k: v for k, v in n["properties"].items()
                 if k not in HEAVY and v is not None and v != '' and v != []}
        # Excerpt of heavy props for panel display
        for k in ("visual_description", "description", "body_text", "text", "summary"):
            if n["properties"].get(k):
                props[k + "_excerpt"] = str(n["properties"][k])[:400]
        viz_nodes.append({
            "id": n["id"], "type": n["type"],
            "label": n["label"][:80],
            "color": NODE_COLORS.get(n["type"], "#888"),
            "size": NODE_SIZES.get(n["type"], 7),
            "source_url": n.get("source_url") or "",
            "props": props,
        })

    viz_edges = [
        {"source": e["source"], "target": e["target"], "type": e["type"]}
        for e in gd["edges"]
    ]

    type_counts = {}
    for n in viz_nodes:
        type_counts[n["type"]] = type_counts.get(n["type"], 0) + 1

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Media Knowledge Graph</title>
<script src="https://d3js.org/d3.v7.min.js"></script>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#0b0b18;color:#e0e0e0;font-family:'Segoe UI',system-ui,sans-serif;overflow:hidden}}
#wrap{{display:flex;width:100vw;height:100vh}}
svg{{flex:1}}
#panel{{width:360px;flex-shrink:0;background:#12121f;border-left:1px solid #1e1e3a;
        padding:16px;overflow-y:auto;display:flex;flex-direction:column;gap:12px}}
h1{{font-size:12px;color:#a0c4ff;text-transform:uppercase;letter-spacing:1.5px;margin-bottom:2px}}
#search{{background:#1a1a30;border:1px solid #2a2a50;color:#eee;padding:8px 10px;
          border-radius:6px;width:100%;font-size:13px;outline:none}}
#search:focus{{border-color:#7a9eff}}
#stats{{font-size:11px;color:#555}}
#filters{{display:flex;flex-wrap:wrap;gap:5px}}
.fbtn{{font-size:10px;padding:3px 8px;border-radius:12px;border:1px solid transparent;
       cursor:pointer;font-weight:600;transition:opacity 0.15s}}
.fbtn.off{{opacity:0.25}}
#detail{{background:#1a1a30;border-radius:8px;padding:12px;font-size:11px;
          display:none;max-height:55vh;overflow-y:auto}}
#detail h3{{color:#f0a500;margin-bottom:8px;font-size:12px;word-break:break-all;line-height:1.4}}
.p{{margin:3px 0;word-break:break-word;line-height:1.5}}
.pk{{color:#666;margin-right:4px}}
.pv{{color:#ccc}}
.url-link{{color:#7ab8ff;text-decoration:none}}
.url-link:hover{{text-decoration:underline}}
#legend{{font-size:11px}}
.li{{display:flex;align-items:center;gap:7px;margin:2px 0}}
.dot{{width:10px;height:10px;border-radius:50%;flex-shrink:0}}
line.link{{stroke-opacity:0.5}}
circle.node{{cursor:pointer;stroke:#000;stroke-width:0.5}}
text.lbl{{pointer-events:none;fill:#aaa;font-size:9px}}
</style>
</head>
<body>
<div id="wrap">
<svg id="g"></svg>
<div id="panel">
  <h1>Media Knowledge Graph</h1>
  <input id="search" type="text" placeholder="Search…">
  <div id="stats"></div>
  <div id="filters"></div>
  <div id="detail"></div>
  <div id="legend"></div>
</div>
</div>
<script>
const NODES={json.dumps(viz_nodes)};
const LINKS={json.dumps(viz_edges)};
const COLORS={json.dumps(NODE_COLORS)};
const SIZES={json.dumps(NODE_SIZES)};
const TYPE_COUNTS={json.dumps(type_counts)};

document.getElementById('stats').textContent=`${{NODES.length}} nodes · ${{LINKS.length}} edges`;

// Filters
const activeTypes=new Set(Object.keys(TYPE_COUNTS));
const filterDiv=document.getElementById('filters');
Object.entries(TYPE_COUNTS).sort((a,b)=>b[1]-a[1]).forEach(([type,cnt])=>{{
  const btn=document.createElement('button');
  btn.className='fbtn';
  btn.style.background=COLORS[type]||'#666';
  btn.style.color='#fff';
  btn.textContent=`${{type}} ${{cnt}}`;
  btn.onclick=()=>{{
    activeTypes.has(type)?activeTypes.delete(type):activeTypes.add(type);
    btn.classList.toggle('off');
    applyFilters();
  }};
  filterDiv.appendChild(btn);
}});

// Legend
const leg=document.getElementById('legend');
Object.entries(COLORS).forEach(([t,c])=>{{
  if(!TYPE_COUNTS[t])return;
  const d=document.createElement('div');d.className='li';
  d.innerHTML=`<div class="dot" style="background:${{c}}"></div><span>${{t}}</span>`;
  leg.appendChild(d);
}});

const svg=d3.select('#g');
const g=svg.append('g');
const zoom=d3.zoom().scaleExtent([0.04,10]).on('zoom',e=>g.attr('transform',e.transform));
svg.call(zoom);

const edgeColor={{}};
LINKS.forEach(l=>{{edgeColor[l.type]=edgeColor[l.type]||'#222'}});
const EDGE_COLORS={{
  CONTAINS:'#2a4a2a', HAS_TRANSCRIPT:'#1a3a4a', HAS_FRAME:'#1a4a3a',
  HAS_CHAPTER:'#4a3a1a', HAS_SECTION:'#1a2a4a', MENTIONS_TOPIC:'#333',
  CONTAINS_IN_PLAYLIST:'#3a1a4a', IMPORTED_FROM:'#4a2a1a',
}};

const sim=d3.forceSimulation(NODES)
  .force('link',d3.forceLink(LINKS).id(d=>d.id).distance(d=>{{
    const tt=d.target.type||'';
    return tt==='Topic'?60:tt==='Frame'?50:tt==='Chapter'?55:tt==='Transcript'?70:85;
  }}))
  .force('charge',d3.forceManyBody().strength(d=>d.type==='Topic'?-60:-220))
  .force('center',d3.forceCenter(800,450))
  .force('collide',d3.forceCollide(d=>(SIZES[d.type]||7)+4));

const link=g.append('g').selectAll('line').data(LINKS).join('line')
  .attr('class','link')
  .attr('stroke',d=>EDGE_COLORS[d.type]||'#2a2a4a')
  .attr('stroke-width',d=>d.type==='MENTIONS_TOPIC'?0.5:1);

const nodeG=g.append('g').selectAll('g').data(NODES).join('g');
const circle=nodeG.append('circle').attr('class','node')
  .attr('r',d=>SIZES[d.type]||7)
  .attr('fill',d=>d.color||'#888')
  .call(d3.drag()
    .on('start',(e,d)=>{{if(!e.active)sim.alphaTarget(0.3).restart();d.fx=d.x;d.fy=d.y}})
    .on('drag',(e,d)=>{{d.fx=e.x;d.fy=e.y}})
    .on('end',(e,d)=>{{if(!e.active)sim.alphaTarget(0);d.fx=null;d.fy=null}}))
  .on('click',(e,d)=>showDetail(d));

nodeG.append('text').attr('class','lbl')
  .attr('dx',d=>(SIZES[d.type]||7)+3).attr('dy',3)
  .text(d=>d.type==='Topic'?'':d.label.substring(0,40));

sim.on('tick',()=>{{
  link.attr('x1',d=>d.source.x).attr('y1',d=>d.source.y)
      .attr('x2',d=>d.target.x).attr('y2',d=>d.target.y);
  nodeG.attr('transform',d=>`translate(${{d.x||0}},${{d.y||0}})`);
}});

setTimeout(()=>{{
  const w=svg.node().clientWidth,h=svg.node().clientHeight;
  svg.call(zoom.transform,d3.zoomIdentity.translate(w/2,h/2).scale(0.45).translate(-800,-450));
}},800);

let searchQ='';
document.getElementById('search').addEventListener('input',e=>{{searchQ=e.target.value.toLowerCase();applyFilters()}});

function applyFilters(){{
  circle.attr('opacity',d=>{{
    if(!activeTypes.has(d.type))return 0.04;
    if(searchQ&&!d.label.toLowerCase().includes(searchQ)&&
       !JSON.stringify(d.props).toLowerCase().includes(searchQ))return 0.08;
    return 1;
  }});
}}

function showDetail(d){{
  const p=document.getElementById('detail');p.style.display='block';
  let h=`<h3>${{d.label}}</h3>`;
  h+=`<div class="p"><span class="pk">type</span><span class="pv">${{d.type}}</span></div>`;
  if(d.source_url){{
    h+=`<div class="p"><span class="pk">url</span><a class="url-link" href="${{d.source_url}}" target="_blank">${{d.source_url.substring(0,80)}}</a></div>`;
  }}
  const SKIP=['outbound_links','images_with_alt','segments','headings'];
  Object.entries(d.props||{{}}).forEach(([k,v])=>{{
    if(SKIP.includes(k)||v===null||v===undefined||v==='')return;
    const vs=typeof v==='object'?JSON.stringify(v).substring(0,400):String(v).substring(0,500);
    h+=`<div class="p"><span class="pk">${{k}}</span><span class="pv">${{vs}}</span></div>`;
  }});
  p.innerHTML=h;
}}
</script>
</body>
</html>"""

    viz_path = output_dir / "graph_visualization.html"
    viz_path.write_text(html, encoding='utf-8')
    return viz_path


# ── INDEX BUILDER ─────────────────────────────────────────────────────────────

def build_index(graph, output_dir):
    lines = [
        "# Media Knowledge Graph Index",
        f"Generated: {datetime.now().isoformat()}",
        f"Nodes: {len(graph.nodes)}  |  Edges: {len(graph.edges)}",
        "",
    ]
    by_type = {}
    for n in graph.nodes.values():
        by_type.setdefault(n.type, []).append(n)

    for t, nodes in sorted(by_type.items()):
        lines.append(f"## {t} ({len(nodes)})")
        for n in sorted(nodes, key=lambda x: x.label):
            url = f" — {n.source_url}" if n.source_url else ""
            lines.append(f"- **{n.label}**{url}  [id:{n.id}]")
        lines.append("")

    idx = output_dir / "graph_index.md"
    idx.write_text("\n".join(lines), encoding='utf-8')
    return idx


# ── MAIN ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Media & Bookmark Knowledge Graph Builder")
    parser.add_argument("input", help="YouTube URL/playlist, bookmarks.html, urls.txt, or folder")
    parser.add_argument("--output", default=None)
    parser.add_argument("--frames-every", type=int, default=120,
                        help="One frame per N seconds (default 120)")
    parser.add_argument("--max-frames", type=int, default=20,
                        help="Max frames per video (default 20)")
    parser.add_argument("--keep-video", action="store_true")
    parser.add_argument("--no-download", action="store_true",
                        help="Metadata + captions only, no video download")
    parser.add_argument("--cookies-from-browser", default=None,
                        help="Load browser cookies via yt-dlp (example: firefox)")
    parser.add_argument("--browser-profile", default=None,
                        help="Optional browser profile name/path for cookie loading")
    parser.add_argument("--browser-container", default=None,
                        help="Optional Firefox container name for cookie loading")
    parser.add_argument("--vision-model", default="claude-haiku-4-5-20251001")
    parser.add_argument("--max-videos", type=int, default=None,
                        help="Limit playlist to first N videos")
    args = parser.parse_args()

    # Output directory
    inp = args.input
    if args.output:
        output_dir = Path(args.output)
    elif Path(inp).exists():
        output_dir = Path(inp) if Path(inp).is_dir() else Path(inp).parent
        output_dir = output_dir / "_media_graph_output"
    else:
        output_dir = Path.cwd() / "_media_graph_output"
    output_dir.mkdir(parents=True, exist_ok=True)
    work_dir = output_dir / "_work"
    work_dir.mkdir(parents=True, exist_ok=True)

    # Anthropic client. A key alone is not authority to transfer frame bytes externally;
    # this separate flag is the explicit opt-in for the optional modality adapter.
    anthropic_client = None
    vision_opt_in = os.environ.get("GENESIS_ALLOW_EXTERNAL_VISION") == "1"
    api_key = os.environ.get('ANTHROPIC_API_KEY') if vision_opt_in else None
    if api_key:
        try:
            import anthropic
            anthropic_client = anthropic.Anthropic(api_key=api_key)
            print(f"  Vision: ENABLED ({args.vision_model})")
        except ImportError:
            print("  [WARN] pip install anthropic to enable frame vision analysis")
    elif not vision_opt_in and os.environ.get("ANTHROPIC_API_KEY"):
        print("  [INFO] External vision disabled — explicit opt-in required: "
              "GENESIS_ALLOW_EXTERNAL_VISION=1")
    else:
        print("  [WARN] ANTHROPIC_API_KEY not set — frame vision analysis disabled")

    yt = _yt()

    config = {
        'frames_every': args.frames_every,
        'max_frames': args.max_frames,
        'keep_video': args.keep_video,
        'no_download': args.no_download,
        'cookies_from_browser': args.cookies_from_browser,
        'browser_profile': args.browser_profile,
        'browser_container': args.browser_container,
        'vision_model': args.vision_model,
        'vision_external_opt_in': vision_opt_in,
        'anthropic_client': anthropic_client,
        'yt_dlp': yt,
        'max_videos': args.max_videos,
    }

    graph = Graph()

    input_type, resolved = detect_input_type(inp)

    print(f"\n{'='*58}")
    print(f"  MEDIA KNOWLEDGE GRAPH BUILDER")
    print(f"{'='*58}")
    print(f"  Input  : {inp}")
    print(f"  Type   : {input_type}")
    print(f"  Output : {output_dir}")
    print(f"  Frames : every {args.frames_every}s, max {args.max_frames}")
    print(f"{'='*58}\n")

    root_node = Node("Source", Path(inp).name if Path(inp).exists() else inp[:80], {
        "input": str(inp),
        "input_type": input_type,
        "processed_at": datetime.now().isoformat(),
        "config": {k: v for k, v in config.items() if k not in ('anthropic_client', 'yt_dlp')},
    })
    root_id = graph.add_node(root_node)

    if input_type == 'yt_playlist':
        process_playlist(resolved, graph, root_id, config, work_dir)
    elif input_type == 'video_url':
        process_video(resolved, graph, root_id, config, work_dir)
    elif input_type == 'webpage_url':
        scrape_webpage(resolved, graph, root_id, config)
    elif input_type == 'bookmark_file':
        process_bookmarks(resolved, graph, root_id, config, work_dir)
    elif input_type == 'url_file':
        process_url_file(resolved, graph, root_id, config, work_dir)
    elif input_type == 'directory':
        process_directory(resolved, graph, root_id, config, work_dir)
    elif input_type == 'caption_file':
        process_caption_file(resolved, graph, root_id, config, work_dir)
    elif input_type == 'local_video':
        process_local_video(resolved, graph, root_id, config, work_dir)
    else:
        print(f"[ERROR] Cannot identify input type for: {inp}")
        sys.exit(1)

    print(f"\nGraph: {len(graph.nodes)} nodes, {len(graph.edges)} edges")
    print("Writing outputs…\n")

    gd = graph.to_dict()
    (output_dir / "graph_nodes.json").write_text(json.dumps(gd["nodes"], indent=2), encoding='utf-8')
    (output_dir / "graph_edges.json").write_text(json.dumps(gd["edges"], indent=2), encoding='utf-8')
    print("  ✓ graph_nodes.json + graph_edges.json")

    db = build_sqlite(graph, output_dir)
    print(f"  ✓ graph.db ({db.stat().st_size // 1024} KB)")

    viz = build_visualization(graph, output_dir)
    print(f"  ✓ graph_visualization.html")

    idx = build_index(graph, output_dir)
    print(f"  ✓ graph_index.md")

    print(f"\nDone. Open: {viz}")


if __name__ == "__main__":
    main()
