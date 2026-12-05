"""Grounded <=60w synthesis gateway with FAKE_LLM=1 offline mode and optional live API."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any


def _trim_to_word_budget(text: str, max_words: int = 60) -> str:
    """Enforce sidecar <=60w cap cleanly on sentence/whitespace boundaries."""
    words = text.split()
    if len(words) <= max_words:
        return text.strip()
    return " ".join(words[:max_words]).rstrip(",;:") + "..."


def _summarize_chunk_snippet(chunk: dict[str, Any], max_words: int = 24) -> str:
    """Create a concise, readable one-line summary directly from bounded chunk text."""
    raw = chunk["text"]
    ch_num = chunk["chapter_num"]
    if chunk["has_code"]:
        lines = [
            ln.strip()
            for ln in raw.splitlines()
            if ln.strip() and not ln.strip().startswith("```")
        ]
        # Skip leading bare REPL output tokens (e.g. 'ACME', '>>>') to show the meaningful statement.
        meaningful = next(
            (ln for ln in lines if ln != ">>>" and not re.fullmatch(r"['\"].{1,12}['\"]|\d+", ln)),
            lines[0] if lines else "Code example",
        )
        fn_match = re.search(r"def\s+([a-zA-Z_]\w*\([^)]*\))", raw)
        imp_match = re.search(r"(from\s+[\w.]+\s+import\s+[\w,\s]+)", raw)
        if fn_match:
            hint = f"Defines `{fn_match.group(1)}` — `{meaningful.lstrip('# ')[:70]}`"
        elif imp_match:
            hint = f"Uses `{imp_match.group(1)}` — `{meaningful.lstrip('# ')[:70]}`"
        else:
            hint = f"`{meaningful.lstrip('# ')[:85]}`"
        return f"{hint} [Ch. {ch_num}]"

    clean = re.sub(r"\s+", " ", raw).strip()
    sents = re.split(r"(?<=[.!?])\s+", clean)
    chosen = next((s for s in sents if len(s.split()) >= 5), sents[0] if sents else clean)
    words = chosen.split()[:max_words]
    suffix = "..." if len(chosen.split()) > max_words else ""
    return f"{' '.join(words)}{suffix} [Ch. {ch_num}]"


def _clean_chapter_label(title: str) -> str:
    """Turn 'Chapter 2. Strings and Text' -> 'Strings and Text' cleanly."""
    cleaned = re.sub(r"^(?:Chapter|CHAPTER)\s+\d+\.?\s*", "", (title or "").strip())
    return cleaned or title or "Section"


def _strip_chapter_header(text: str, ch_title: str) -> str:
    """Remove leading 'CHAPTER N <Title>' boilerplate from extracted chapter intro text."""
    clean = re.sub(r"\s+", " ", text).strip()
    core = _clean_chapter_label(ch_title)
    if core:
        clean = re.sub(rf"^(?:CHAPTER|Chapter)\s+\d+\.?\s*{re.escape(core)}\s*", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"^(?:CHAPTER|Chapter)\s+\d+\.?\s*", "", clean)
    return clean.strip()


def _extract_prose_insight(ch_chunks: list[dict[str, Any]], ch_title: str, max_words: int = 18, latest: bool = False) -> str:
    """Pick one crisp, complete prose sentence from a chapter's bounded chunks."""
    prose = [c for c in ch_chunks if not c.get("has_code")]
    pool = list(reversed(prose)) if latest else prose
    for c in pool:
        body = _strip_chapter_header(c["text"], ch_title)
        sents = re.split(r"(?<=[.!?])\s+", body)
        for s in sents:
            words = s.split()
            if len(words) < 6:
                continue
            if len(words) <= max_words:
                return s
            return " ".join(words[:max_words]).rstrip(",;:") + "..."
    return ""


def _extract_topics_and_tools(pack: dict[str, Any] | None, ch_chunks: list[dict[str, Any]]) -> list[str]:
    """Extract concise API symbols and subtopic names from a chapter up to the bookmark."""
    tools: list[str] = []
    for c in ch_chunks:
        if c.get("has_code"):
            for m in re.finditer(r"\b([a-zA-Z_]\w*\.[a-zA-Z_]\w*|deque|heapq|Decimal|round|fnmatch|sorted|zip|yield)\b", c["text"]):
                sym = m.group(1)
                if sym.lower().endswith((".txt", ".py", ".csv", ".json", ".xml", ".html", ".md", ".log")):
                    continue
                tok = f"`{sym}`"
                if tok not in tools:
                    tools.append(tok)
                if len(tools) >= 2:
                    break
        if len(tools) >= 2:
            break

    topics: list[str] = []
    if pack and pack.get("static_summary"):
        raw = pack["static_summary"]
        if "):" in raw:
            raw = raw.split("):", 1)[1].strip()
        for part in raw.split(";"):
            topic = re.sub(r"^\d+\.\d+\.?\s*", "", part.strip()).strip().rstrip(".")
            if topic and len(topic) <= 44 and topic not in topics:
                topics.append(topic)
            if len(topics) >= 2:
                break

    return (tools + topics)[:4]


def _build_catchup_variations(
    current_chapter: int,
    current_pct: float,
    chunks: list[dict[str, Any]],
    packs: list[dict[str, Any]],
) -> dict[str, str]:
    """Generate 3 distinct, zero-spoiler recap formats grounded strictly in bounded content."""
    pack_by_ch = {int(p["chapter_num"]): p for p in packs}
    content_packs = [
        p for p in packs
        if not any(w in p["title"].lower() for w in ("front matter", "copyright", "preface", "table of contents", "index"))
    ]
    target_packs = (content_packs or packs)[-3:]

    by_ch: dict[int, list[dict[str, Any]]] = {}
    for c in chunks:
        by_ch.setdefault(int(c["chapter_num"]), []).append(c)

    # Variation 1: Key Takeaways (conceptual 1-sentence prose insight per chapter)
    v1_lines = [f"Key takeaways up to Ch. {current_chapter} ({current_pct:.0f}%):"]
    for p in target_packs[-2:]:
        ch_n = int(p["chapter_num"])
        label = _clean_chapter_label(p["title"])
        insight = _extract_prose_insight(by_ch.get(ch_n, []), p["title"], max_words=17, latest=False)
        if not insight:
            tools = _extract_topics_and_tools(p, by_ch.get(ch_n, []))
            insight = ", ".join(tools[:2]) if tools else "Core concepts introduced"
        v1_lines.append(f"- {label}: {insight} [Ch. {ch_n}]")

    # Variation 2: Concepts & Tools Cheat-Sheet (concrete APIs, patterns, & subtopics)
    v2_lines = [f"Concepts & tools covered ({current_pct:.0f}%):"]
    for p in target_packs[-2:]:
        ch_n = int(p["chapter_num"])
        label = _clean_chapter_label(p["title"])
        tools = _extract_topics_and_tools(p, by_ch.get(ch_n, []))
        detail = "; ".join(tools[:3]) if tools else _extract_prose_insight(by_ch.get(ch_n, []), p["title"], max_words=12)
        v2_lines.append(f"- {label}: {detail} [Ch. {ch_n}]")

    # Variation 3: Continuity Bridge (What you finished earlier -> Right where you paused)
    v3_lines = [f"Where you left off ({current_pct:.0f}%):"]
    if len(target_packs) >= 2:
        prev_p = target_packs[-2]
        cur_p = target_packs[-1]
        prev_n, cur_n = int(prev_p["chapter_num"]), int(cur_p["chapter_num"])
        prev_tools = _extract_topics_and_tools(prev_p, by_ch.get(prev_n, []))
        prev_sum = ", ".join(prev_tools[:2]) or _extract_prose_insight(by_ch.get(prev_n, []), prev_p["title"], max_words=12)
        cur_spot = _extract_prose_insight(by_ch.get(cur_n, []), cur_p["title"], max_words=16, latest=True) or "Started chapter"
        v3_lines.append(f"- Earlier ({_clean_chapter_label(prev_p['title'])}): {prev_sum}. [Ch. {prev_n}]")
        v3_lines.append(f"- Right here ({_clean_chapter_label(cur_p['title'])}): {cur_spot} [Ch. {cur_n}]")
    elif target_packs:
        cur_p = target_packs[-1]
        cur_n = int(cur_p["chapter_num"])
        cur_spot = _extract_prose_insight(by_ch.get(cur_n, []), cur_p["title"], max_words=22, latest=True)
        v3_lines.append(f"- {_clean_chapter_label(cur_p['title'])}: {cur_spot} [Ch. {cur_n}]")

    return {
        "takeaways": _trim_to_word_budget("\n".join(v1_lines), 60),
        "toolkit": _trim_to_word_budget("\n".join(v2_lines), 60),
        "bridge": _trim_to_word_budget("\n".join(v3_lines), 60),
    }


def _deterministic_synthesis(
    query_text: str,
    current_chapter: int,
    current_pct: float,
    retrieval: dict[str, Any],
    recap_style: str = "takeaways",
) -> dict[str, Any]:
    """Deterministic zero-spoiler synthesis used when FAKE_LLM=1 or API unavailable."""
    chunks = retrieval["chunks"]
    packs = retrieval.get("chapter_packs") or []
    intent = retrieval["intent"]
    recap_variations: dict[str, str] | None = None

    if retrieval["insufficient_within_boundary"]:
        missing = ", ".join(retrieval["missing_terms"]) if retrieval["missing_terms"] else "this topic"
        ans = (
            f"Up to Ch. {current_chapter} ({current_pct:.0f}%), the book has not covered {missing} in your read chapters yet. "
            "No spoiler-safe answer is available beyond your locked progress boundary."
        )
        return {
            "answer_text": _trim_to_word_budget(ans),
            "citations": [{"chunk_id": c["id"], "chapter_num": c["chapter_num"], "pct": c["progress_pct_end"], "text": c["text"]} for c in chunks[:2]],
            "model_used": "fake-llm-guardrail-v1",
            "fallback_used": False,
            "cost_usd": 0.0,
        }

    if intent == "ambiguous_shorthand" and len(chunks) >= 2:
        bullets = [f"- {_summarize_chunk_snippet(c, max_words=18)}" for c in chunks[:2]]
        ans = "Two earlier concepts match within your boundary:\n" + "\n".join(bullets)
    elif intent == "catchup_break_delta":
        recap_variations = _build_catchup_variations(current_chapter, current_pct, chunks, packs)
        ans = recap_variations.get(recap_style, recap_variations["takeaways"])
    elif intent == "code_walkthrough":
        code_chunk = next((c for c in chunks if c.get("has_code")), chunks[0])
        prose_chunk = next((c for c in chunks if not c.get("has_code")), None)
        bullets = [f"- {_summarize_chunk_snippet(code_chunk, max_words=22)}"]
        if prose_chunk:
            bullets.append(f"- Context: {_summarize_chunk_snippet(prose_chunk, max_words=24)}")
        ans = f"Code walkthrough up to Ch. {current_chapter} ({current_pct:.0f}%):\n" + "\n".join(bullets)
    else:
        bullets = [f"- {_summarize_chunk_snippet(c, max_words=22)}" for c in chunks[:2]]
        ans = "\n".join(bullets)

    out: dict[str, Any] = {
        "answer_text": _trim_to_word_budget(ans),
        "citations": [
            {
                "chunk_id": c["id"],
                "chapter_num": c["chapter_num"],
                "pct": c["progress_pct_end"],
                "text": c["text"],
            }
            for c in chunks[:3]
        ],
        "model_used": "fake-llm-v2",
        "fallback_used": False,
        "cost_usd": 0.0,
    }
    if recap_variations is not None:
        out["recap_variations"] = recap_variations
    return out


def _call_gemini(prompt: str, timeout_s: float = 2.5) -> tuple[str, str]:
    """Call Gemini REST API with strict 2.5s timeout budget."""
    api_key = os.environ["GEMINI_API_KEY"]
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
    return _trim_to_word_budget(text, 60), model


def synthesize_answer(
    book_title: str,
    query_text: str,
    current_chapter: int,
    current_pct: float,
    retrieval: dict[str, Any],
    recap_style: str = "takeaways",
) -> dict[str, Any]:
    """Synthesize a <=60w cited answer or fall back cleanly to Static Chapter-Packs."""
    t0 = time.monotonic()

    # Never invoke an LLM when boundary evidence is missing; issue deterministic refusal immediately.
    if retrieval["insufficient_within_boundary"] or os.environ.get("FAKE_LLM", "1") == "1":
        res = _deterministic_synthesis(query_text, current_chapter, current_pct, retrieval, recap_style=recap_style)
        res["latency_ms"] = int((time.monotonic() - t0) * 1000)
        return res

    # Live API path when FAKE_LLM=0 and key provided.
    if os.environ.get("GEMINI_API_KEY"):
        context_block = "\n".join(
            f"[Ch. {c['chapter_num']} | chunk#{c['id']} | {c['progress_pct_end']}%] {c['text']}"
            for c in retrieval["chunks"]
        )
        prompt = (
            f"You are a Kindle Technical Ebook Companion for '{book_title}'. Reader is at Ch. {current_chapter} ({current_pct}%).\n"
            "STRICT RULES: Answer ONLY using BOUNDED_CONTEXT below. Never mention later chapters or external facts. "
            "Output <= 60 words total, zero preamble, and cite [Ch. X] inline.\n\n"
            f"BOUNDED_CONTEXT:\n{context_block}\n\nQUERY: {query_text}"
        )
        try:
            ans, model_name = _call_gemini(prompt, timeout_s=2.5)
            return {
                "answer_text": ans,
                "citations": [
                    {"chunk_id": c["id"], "chapter_num": c["chapter_num"], "pct": c["progress_pct_end"], "text": c["text"]}
                    for c in retrieval["chunks"][:3]
                ],
                "model_used": model_name,
                "fallback_used": False,
                "cost_usd": 0.0018,
                "latency_ms": int((time.monotonic() - t0) * 1000),
            }
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError):
            # 2.5s timeout fallback -> Alt 1 Static Chapter-Pack
            packs = retrieval["chapter_packs"][-2:]
            fallback_text = "Static Chapter-Pack Fallback:\n" + "\n".join(f"- {p['static_summary']}" for p in packs)
            return {
                "answer_text": _trim_to_word_budget(fallback_text, 60),
                "citations": [],
                "model_used": "static-chapter-pack-fallback",
                "fallback_used": True,
                "cost_usd": 0.0,
                "latency_ms": int((time.monotonic() - t0) * 1000),
            }

    res = _deterministic_synthesis(query_text, current_chapter, current_pct, retrieval)
    res["latency_ms"] = int((time.monotonic() - t0) * 1000)
    return res
