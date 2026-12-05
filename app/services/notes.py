"""Detailed per-chapter revision notes extraction and progress-boundary filtering."""

from __future__ import annotations

import json
import re
from typing import Any

_HEADING_PAT = re.compile(r"(?:^|\n)\s*(\d+\.\d+\.?\s+[A-Z][^\n|]{4,68})")
_API_PAT = re.compile(
    r"\b([a-zA-Z_]\w*\.[a-zA-Z_]\w*|(?:open|print|round|sorted|zip|gzip|bz2|pickle|csv|json|deque|heapq|Decimal|StringIO|fnmatch|yield|mmap|tempfile|WAL|LSM|MVCC|2PL|Raft)\b)"
)
_SKIP_API_EXTS = (".txt", ".py", ".csv", ".json", ".xml", ".html", ".md", ".log", ".bin", ".gz", ".bz2")


def _clean_prose(text: str, ch_title: str) -> str:
    """Normalize PDF/EPUB prose by stripping headers, page markers, and extra whitespace."""
    clean = re.sub(r"\s*\|\s*\d+\b", " ", text)
    clean = re.sub(r"\s+", " ", clean).strip()
    core = re.sub(r"^(?:Chapter|CHAPTER)\s+\d+\.?\s*", "", (ch_title or "").strip())
    if core:
        clean = re.sub(rf"^(?:CHAPTER|Chapter)\s+\d+\.?\s*{re.escape(core)}\s*", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"^(?:CHAPTER|Chapter)\s+\d+\.?\s*", "", clean)
    return clean.strip()


def _extract_apis(text: str, limit: int = 4) -> list[str]:
    """Collect distinct technical APIs/terms from a note segment."""
    found: list[str] = []
    for m in _API_PAT.finditer(text):
        sym = m.group(1)
        low = sym.lower()
        if low.endswith(_SKIP_API_EXTS) or low.startswith(("chapter.", "e.g", "i.e")) or sym[0].isdigit():
            continue
        if sym not in found:
            found.append(sym)
        if len(found) >= limit:
            break
    return found


def _summarize_bucket(texts: list[str], ch_title: str, max_words: int = 38) -> str:
    """Build a coherent 1-2 sentence detailed revision note from bucket prose."""
    joined = " ".join(_clean_prose(t, ch_title) for t in texts if t.strip())
    # Prefer Problem/Solution/Discussion essence cleanly without mid-word cutoffs.
    sol_m = re.search(r"\bSolution\s+([^?!]{22,220}\.)", joined)
    if sol_m:
        candidate = sol_m.group(1).strip()
        # Include second clarifying sentence if concise.
        rest = joined[sol_m.end() :].strip()
        extra_sents = re.split(r"(?<=[.!?])\s+", rest)
        if extra_sents and len(extra_sents[0].split()) >= 5:
            combined = f"{candidate} {extra_sents[0]}".strip()
            if len(combined.split()) <= max_words:
                return combined
        words = candidate.split()
        return candidate if len(words) <= max_words else (" ".join(words[:max_words]).rstrip(",;:") + "...")

    cleaned = re.sub(r"^\d+\.\d+\.?\s+[A-Z][^.\n]{4,68}\s*", "", joined).strip()
    cleaned = re.sub(r"^(?:Problem|Solution|Discussion)\s+", "", cleaned).strip()
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if len(s.split()) >= 5]
    picked: list[str] = []
    word_count = 0
    for s in sents:
        w = len(s.split())
        if picked and word_count + w > max_words:
            break
        picked.append(s)
        word_count += w
        if word_count >= max_words or len(picked) >= 2:
            break
    if not picked:
        words = cleaned.split()[:max_words]
        return " ".join(words).rstrip(",;:") + ("..." if len(cleaned.split()) > max_words else "")
    res = " ".join(picked)
    if len(res.split()) > max_words:
        res = " ".join(res.split()[:max_words]).rstrip(",;:") + "..."
    return res


def build_chapter_revision_notes(
    ch_title: str,
    chunk_records: list[dict[str, Any]],
    subtopics: list[str] | None = None,
    max_notes: int = 12,
) -> list[dict[str, Any]]:
    """Build structured, progress-stamped revision notes for every key concept in a chapter."""
    if not chunk_records:
        return []

    buckets: list[dict[str, Any]] = []
    cur_bucket: dict[str, Any] | None = None

    for ch in chunk_records:
        raw_text = str(ch["text"])
        heading_m = _HEADING_PAT.search(raw_text)
        if heading_m:
            topic = re.sub(r"\s+", " ", heading_m.group(1)).strip().rstrip(".")
            if cur_bucket and (cur_bucket["prose"] or cur_bucket["all_text"]):
                buckets.append(cur_bucket)
            cur_bucket = {
                "topic": topic,
                "prose": [] if ch.get("has_code") else [raw_text],
                "all_text": [raw_text],
                "chunk_id": int(ch["id"]),
                "page_num": int(ch["page_num"]) if ch.get("page_num") else None,
                "pct_end": round(float(ch["progress_pct_end"]), 2),
            }
            continue

        if cur_bucket is None:
            fallback_topic = subtopics[0] if subtopics else re.sub(r"^(?:Chapter|CHAPTER)\s+\d+\.?\s*", "", ch_title).strip() or ch_title
            cur_bucket = {
                "topic": fallback_topic,
                "prose": [],
                "all_text": [],
                "chunk_id": int(ch["id"]),
                "page_num": int(ch["page_num"]) if ch.get("page_num") else None,
                "pct_end": round(float(ch["progress_pct_end"]), 2),
            }

        cur_bucket["all_text"].append(raw_text)
        if not ch.get("has_code"):
            cur_bucket["prose"].append(raw_text)
            if cur_bucket["page_num"] is None and ch.get("page_num"):
                cur_bucket["page_num"] = int(ch["page_num"])
        cur_bucket["pct_end"] = max(cur_bucket["pct_end"], round(float(ch["progress_pct_end"]), 2))

        # Split non-recipe prose-heavy chapters into clean ~3-chunk concept notes.
        if not _HEADING_PAT.search(raw_text) and len(cur_bucket["prose"]) >= 3 and len(buckets) < max_notes:
            buckets.append(cur_bucket)
            cur_bucket = None

    if cur_bucket and (cur_bucket["prose"] or cur_bucket["all_text"]):
        buckets.append(cur_bucket)

    notes: list[dict[str, Any]] = []
    for idx, b in enumerate(buckets[:max_notes]):
        source_texts = b["prose"] or b["all_text"]
        summary = _summarize_bucket(source_texts, ch_title, max_words=38)
        if not summary:
            continue
        topic = b["topic"]
        if len(buckets) > 1 and topic == buckets[0]["topic"] and idx > 0:
            topic = f"{re.sub(r'^(?:Chapter|CHAPTER)\\s+\\d+\\.?\\s*', '', ch_title).strip()} — Concept {idx + 1}"
        apis = _extract_apis(" ".join(b["all_text"]), limit=4)
        notes.append(
            {
                "topic": topic,
                "summary": summary,
                "apis": apis,
                "chunk_id": b["chunk_id"],
                "page_num": b["page_num"],
                "pct_end": b["pct_end"],
            }
        )
    return notes


def parse_and_filter_notes(revision_notes_json: str | None, current_pct: float) -> list[dict[str, Any]]:
    """Safely deserialize chapter revision notes and enforce pct_end <= current_pct."""
    if not revision_notes_json:
        return []
    try:
        items = json.loads(revision_notes_json)
    except (ValueError, TypeError):
        return []
    if not isinstance(items, list):
        return []
    return [
        n for n in items
        if isinstance(n, dict) and float(n.get("pct_end", 0.0)) <= float(current_pct)
    ]
