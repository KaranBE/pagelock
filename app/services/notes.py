"""Detailed per-chapter revision notes extraction and progress-boundary filtering."""

from __future__ import annotations

import json
import re
from typing import Any

_HEADING_PAT = re.compile(r"(?:^|\n|\s)(\d+\.\d+\.?\s+[A-Z][^\n|]{4,80})")
_API_PAT = re.compile(
    r"\b([a-zA-Z_]\w*\.[a-zA-Z_]\w*|(?:open|print|round|sorted|zip|gzip|bz2|pickle|csv|json|deque|heapq|Decimal|StringIO|fnmatch|yield|mmap|tempfile|WAL|LSM|MVCC|2PL|Raft)\b)"
)
_SKIP_API_TLDS = (".txt", ".py", ".csv", ".json", ".xml", ".html", ".md", ".log", ".bin", ".gz", ".bz2", ".com", ".org", ".net", ".edu", ".csp", ".io")


def _clean_prose(text: str, ch_title: str) -> str:
    """Normalize PDF/EPUB prose by stripping headers, page markers, and extra whitespace."""
    clean = re.sub(r"\s*\|\s*\d+\b", " ", text)
    clean = re.sub(r"\d+\.\d+\.\s+[A-Z][^\n|]{4,75}(?=\s+(?:Problem|Solution|Discussion)\b)", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    core = re.sub(r"^(?:Chapter|CHAPTER)\s+\d+\.?\s*", "", (ch_title or "").strip())
    if core:
        clean = re.sub(rf"^(?:CHAPTER|Chapter)\s+\d+\.?\s*{re.escape(core)}\s*", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"^(?:CHAPTER|Chapter)\s+\d+\.?\s*", "", clean)
    return clean.strip()


def _extract_apis(text: str, limit: int = 4) -> list[str]:
    """Collect distinct technical APIs/terms from a note segment (excluding domains/filenames)."""
    found: list[str] = []
    for m in _API_PAT.finditer(text):
        sym = m.group(1)
        low = sym.lower()
        if low.endswith(_SKIP_API_TLDS) or low.startswith(("chapter.", "e.g", "i.e", "my.", "www.", "errata.")) or sym[0].isdigit():
            continue
        if sym not in found:
            found.append(sym)
        if len(found) >= limit:
            break
    return found


def _polish_summary_text(text: str, max_words: int = 38) -> str:
    """Drop trailing 'For example:' colons, code tracebacks, and mid-sentence fragments cleanly."""
    clean = re.sub(r"\s+For example:\s*$", ".", text).strip()
    clean = re.sub(r"^[^A-Z\"']{0,2}[a-z][^A-Z]{0,60}?\.\s+", "", clean)
    sents = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", clean)
        if len(s.split()) >= 5 and s[0].isupper() and not s.startswith(("Traceback ", "File \""))
    ]
    picked: list[str] = []
    word_count = 0
    for s in sents:
        s_fixed = re.sub(r"\s*For example:\s*$", ".", s)
        w = len(s_fixed.split())
        if picked and word_count + w > max_words:
            break
        picked.append(s_fixed)
        word_count += w
        if word_count >= max_words or len(picked) >= 2:
            break
    if not picked:
        words = clean.split()[:max_words]
        res = " ".join(words).rstrip(",;:")
        return res + ("..." if len(clean.split()) > max_words else "")
    res = " ".join(picked)
    if len(res.split()) > max_words:
        res = " ".join(res.split()[:max_words]).rstrip(",;:") + "..."
    return res


def _summarize_bucket(texts: list[str], ch_title: str, max_words: int = 38) -> str:
    """Build a coherent 1-2 sentence detailed revision note from bucket prose."""
    joined = " ".join(_clean_prose(t, ch_title) for t in texts if t.strip())
    sol_m = re.search(r"\bSolution\s+([^?!]{22,260}\.)", joined)
    if sol_m:
        candidate = sol_m.group(1).strip()
        rest = joined[sol_m.end() :].strip()
        combined = f"{candidate} {rest}".strip() if rest else candidate
        return _polish_summary_text(combined, max_words=max_words)

    cleaned = re.sub(r"^(?:Problem|Solution|Discussion)\s+", "", joined).strip()
    return _polish_summary_text(cleaned, max_words=max_words)


def _match_section_heading(raw_text: str, expected_ch_prefix: str | None) -> tuple[str, str] | None:
    """Detect a real numbered section heading (e.g. '1.3. Keeping the Last N Items') in a chunk."""
    for m in _HEADING_PAT.finditer(raw_text):
        prefix_start = max(0, m.start() - 12)
        before = raw_text[prefix_start : m.start()].lower()
        if "recipe" in before or "section" in before or "see" in before:
            continue
        raw_h = re.sub(r"\s+", " ", m.group(1)).strip()
        num_m = re.match(r"^(\d+\.\d+)\.?\s+(.+)$", raw_h)
        if not num_m:
            continue
        sec_num, title_rest = num_m.group(1), num_m.group(2)
        if expected_ch_prefix and not sec_num.startswith(f"{expected_ch_prefix}."):
            continue
        # Strip trailing 'Problem ...' / '| 23' noise from inline headings.
        title_rest = re.split(r"\s+(?:Problem|Solution|Discussion)\b", title_rest)[0].strip().rstrip(".,:")
        if len(title_rest) < 4:
            continue
        return sec_num, f"{sec_num}. {title_rest}"
    return None


def build_chapter_revision_notes(
    ch_title: str,
    chunk_records: list[dict[str, Any]],
    subtopics: list[str] | None = None,
    max_notes: int = 24,
) -> list[dict[str, Any]]:
    """Build structured, progress-stamped revision notes for every key concept in a chapter."""
    if not chunk_records:
        return []

    ch_num_m = re.match(r"^(?:Chapter|CHAPTER)\s+(\d+)\b", (ch_title or "").strip())
    expected_prefix = ch_num_m.group(1) if ch_num_m else None

    buckets: list[dict[str, Any]] = []
    bucket_by_sec: dict[str, dict[str, Any]] = {}
    cur_bucket: dict[str, Any] | None = None
    saw_numbered_sections = False

    for ch in chunk_records:
        raw_text = str(ch["text"])
        heading = _match_section_heading(raw_text, expected_prefix)
        if heading:
            saw_numbered_sections = True
            sec_num, full_topic = heading
            if sec_num in bucket_by_sec:
                # Re-point active bucket to existing recipe when encountering running page header.
                cur_bucket = bucket_by_sec[sec_num]
                if len(full_topic) > len(cur_bucket["topic"]):
                    cur_bucket["topic"] = full_topic
            else:
                cur_bucket = {
                    "sec_num": sec_num,
                    "topic": full_topic,
                    "prose": [],
                    "all_text": [],
                    "chunk_id": int(ch["id"]),
                    "page_num": int(ch["page_num"]) if ch.get("page_num") else None,
                    "pct_end": round(float(ch["progress_pct_end"]), 2),
                }
                buckets.append(cur_bucket)
                bucket_by_sec[sec_num] = cur_bucket

        if cur_bucket is None:
            fallback_topic = subtopics[0] if subtopics else re.sub(r"^(?:Chapter|CHAPTER)\s+\d+\.?\s*", "", ch_title).strip() or ch_title
            cur_bucket = {
                "sec_num": "",
                "topic": fallback_topic,
                "prose": [],
                "all_text": [],
                "chunk_id": int(ch["id"]),
                "page_num": int(ch["page_num"]) if ch.get("page_num") else None,
                "pct_end": round(float(ch["progress_pct_end"]), 2),
            }
            buckets.append(cur_bucket)

        cur_bucket["all_text"].append(raw_text)
        if not ch.get("has_code"):
            cur_bucket["prose"].append(raw_text)
            if cur_bucket["page_num"] is None and ch.get("page_num"):
                cur_bucket["page_num"] = int(ch["page_num"])
        cur_bucket["pct_end"] = max(cur_bucket["pct_end"], round(float(ch["progress_pct_end"]), 2))

        # Only chunk prose into multiple Concept buckets when a chapter has no numbered subsections.
        if not saw_numbered_sections and len(cur_bucket["prose"]) >= 4 and len(buckets) < max_notes:
            cur_bucket = None

    notes: list[dict[str, Any]] = []
    for idx, b in enumerate(buckets[:max_notes]):
        source_texts = b["prose"] or b["all_text"]
        summary = _summarize_bucket(source_texts, ch_title, max_words=38)
        if not summary:
            continue
        topic = b["topic"]
        if len(buckets) > 1 and topic == buckets[0]["topic"] and idx > 0 and not b["sec_num"]:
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
