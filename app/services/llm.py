"""Grounded <=60w synthesis gateway with FAKE_LLM=1 offline mode and optional live API."""

from __future__ import annotations

import http.client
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
        body = re.sub(r"\s*\|\s*\d+\b", " ", body)
        body = re.sub(r"^(?:Problem|Solution|Discussion)\s+", "", body)
        sents = re.split(r"(?<=[.!?])\s+", body)
        for s in sents:
            s_clean = re.sub(r"\s+", " ", s).strip()
            words = s_clean.split()
            if len(words) < 6 or s_clean.startswith(("For example:", "If you get this error")):
                continue
            if len(words) <= max_words:
                return s_clean
            return " ".join(words[:max_words]).rstrip(",;:") + "..."
    return ""


def _extract_distinct_main_points(
    ch_chunks: list[dict[str, Any]],
    ch_title: str,
    count: int = 3,
    max_words_each: int = 16,
) -> list[tuple[str, dict[str, Any]]]:
    """Sample distinct prose main points + their exact source chunks across one chapter."""
    prose = [c for c in ch_chunks if not c.get("has_code")]
    if not prose:
        return []

    solutions: list[tuple[str, dict[str, Any]]] = []
    for chunk in prose:
        clean = re.sub(r"\s+", " ", chunk["text"]).strip()
        for m in re.finditer(r"\bSolution\s+([^.?!]{22,110}\.)", clean):
            s = m.group(1).strip()
            low = s.lower()
            if s.endswith(("functools.", "e.g.", "i.e.")) or len(s.split()) < 6:
                continue
            if low.startswith(("simply ", "this problem is easily")) or "this task" in low:
                continue
            words = s.split()
            txt = s if len(words) <= max_words_each else (" ".join(words[:max_words_each]).rstrip(",;:") + "...")
            solutions.append((txt, chunk))
    if len(solutions) >= 2:
        if len(solutions) <= count:
            return solutions
        step = (len(solutions) - 1) / max(count - 1, 1)
        return [solutions[round(i * step)] for i in range(count)]

    points: list[tuple[str, dict[str, Any]]] = []
    seen_prefixes: set[str] = set()
    if len(prose) <= count:
        selected = prose
    else:
        step = (len(prose) - 1) / max(count - 1, 1)
        selected = [prose[round(i * step)] for i in range(count)]

    for chunk in selected:
        pt = _extract_prose_insight([chunk], ch_title, max_words=max_words_each, latest=False)
        key = pt[:24].lower()
        if pt and key not in seen_prefixes and not pt.lower().startswith(("all programs need", "as you can see", "last, but not least")):
            seen_prefixes.add(key)
            points.append((pt, chunk))
    if not points:
        fallback = _extract_prose_insight(prose, ch_title, max_words=max_words_each, latest=False)
        if fallback:
            points.append((fallback, prose[0]))
    return points


def _extract_topics_and_tools(pack: dict[str, Any] | None, ch_chunks: list[dict[str, Any]]) -> list[str]:
    """Extract concise API symbols and subtopic names from a chapter up to the bookmark."""
    tools: list[str] = []
    api_pat = re.compile(
        r"\b([a-zA-Z_]\w*\.[a-zA-Z_]\w*|(?:open|print|round|sorted|zip|gzip|bz2|pickle|csv|json|deque|heapq|Decimal|StringIO|fnmatch|yield)\b)"
    )
    for c in ch_chunks:
        for m in api_pat.finditer(c["text"]):
            sym = m.group(1)
            low = sym.lower()
            if low.endswith((".txt", ".py", ".csv", ".json", ".xml", ".html", ".md", ".log", ".bin", ".gz", ".bz2")):
                continue
            if low.startswith(("chapter.", "e.g")) or sym[0].isdigit():
                continue
            tok = f"`{sym}`"
            if tok not in tools:
                tools.append(tok)
            if len(tools) >= 3:
                break
        if len(tools) >= 3:
            break

    topics: list[str] = []
    if pack and pack.get("static_summary"):
        raw = pack["static_summary"]
        if "):" in raw:
            raw = raw.split("):", 1)[1].strip()
        for part in raw.split(";"):
            topic = re.sub(r"^\d+\.\d+\.?\s*", "", part.strip()).strip().rstrip(".")
            if topic:
                if len(topic) > 46:
                    topic = topic[:43].rsplit(" ", 1)[0] + "..."
                if topic not in topics:
                    topics.append(topic)
            if len(topics) >= 3:
                break

    # Also scan section headings inside retrieved chapter chunks for broader coverage.
    for c in ch_chunks:
        for m in re.finditer(r"\b\d+\.\d+\.\s+([A-Z][^|.\n]{5,46})", c["text"]):
            t = m.group(1).strip().rstrip(".")
            if t not in topics and not any(t.lower() in x.lower() for x in topics):
                topics.append(t)
            if len(topics) >= 4:
                break
        if len(topics) >= 4:
            break

    return (tools + topics)[:5]


def _chunk_ref(chunk: dict[str, Any] | None) -> dict[str, Any] | None:
    """Build lightweight navigation reference (page_num + chunk_id) for clickable jump links."""
    if not chunk:
        return None
    return {
        "chunk_id": int(chunk["id"]),
        "chapter_num": int(chunk["chapter_num"]),
        "page_num": int(chunk["page_num"]) if chunk.get("page_num") else None,
    }


def _build_catchup_variations(
    current_chapter: int,
    current_pct: float,
    chunks: list[dict[str, Any]],
    packs: list[dict[str, Any]],
    target_chapter: int | None = None,
    prior_only: bool = False,
) -> tuple[dict[str, str], list[dict[str, Any]], dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Generate 3 zero-spoiler recap styles + matching citations, jump refs, & structured revision notes."""
    pack_by_ch = {int(p["chapter_num"]): p for p in packs}
    content_packs = [
        p for p in packs
        if not any(w in p["title"].lower() for w in ("front matter", "copyright", "preface", "table of contents", "index"))
    ]

    by_ch: dict[int, list[dict[str, Any]]] = {}
    for c in chunks:
        by_ch.setdefault(int(c["chapter_num"]), []).append(c)

    def _pack_to_revision_entry(p: dict[str, Any]) -> dict[str, Any]:
        return {
            "chapter_num": int(p["chapter_num"]),
            "title": p["title"],
            "notes": list(p.get("revision_notes") or []),
        }

    # Specific-chapter recap mode (e.g. "Recap chapter 5"): focus entirely on that chapter's main points.
    if target_chapter is not None and target_chapter in pack_by_ch:
        tp = pack_by_ch[target_chapter]
        t_chunks = by_ch.get(target_chapter, [])
        t_title = tp["title"]
        t_short = _clean_chapter_label(t_title)

        pts_with_chunks = _extract_distinct_main_points(t_chunks, t_title, count=3, max_words_each=15)
        if pts_with_chunks:
            main_pts = [pt for pt, _ in pts_with_chunks]
            cited = [ch for _, ch in pts_with_chunks][:3]
        else:
            tools = _extract_topics_and_tools(tp, t_chunks)
            main_pts = [", ".join(tools[:3])] if tools else ["Covers core recipes in this chapter."]
            cited = t_chunks[:3]
        v1 = f"{t_title} — Main Points:\n" + "\n".join(f"- {pt} [Ch. {target_chapter}]" for pt in main_pts[:3])
        v1_links = [r for r in (_chunk_ref(c) for c in cited) if r]

        tools_and_topics = _extract_topics_and_tools(tp, t_chunks)
        v2 = f"{t_short} — Concepts & Tools:\n- " + "; ".join(tools_and_topics[:5]) + f" [Ch. {target_chapter}]"
        first_ref = _chunk_ref(t_chunks[0]) if t_chunks else (v1_links[0] if v1_links else None)
        v2_links = [first_ref] if first_ref else []

        cur_pack = pack_by_ch.get(current_chapter)
        cur_label = _clean_chapter_label(cur_pack["title"]) if cur_pack else f"Ch. {current_chapter}"
        v3 = (
            f"{t_short} recap (you are at {cur_label}, {current_pct:.0f}%):\n"
            f"- Core takeaway: {main_pts[0]} [Ch. {target_chapter}]\n"
            f"- Key tools: {', '.join(tools_and_topics[:3])}. [Ch. {target_chapter}]"
        )
        v3_links = [r for r in (_chunk_ref(cited[0]) if cited else first_ref, _chunk_ref(t_chunks[-1]) if t_chunks else first_ref) if r]
        return (
            {
                "takeaways": _trim_to_word_budget(v1, 60),
                "toolkit": _trim_to_word_budget(v2, 60),
                "bridge": _trim_to_word_budget(v3, 60),
            },
            cited,
            {"takeaways": v1_links, "toolkit": v2_links, "bridge": v3_links},
            [_pack_to_revision_entry(tp)],
        )

    # Prior chapters mode: retrieve ALL content chapters strictly BEFORE current_chapter when >=2 exist.
    pool = content_packs or packs
    prior_packs = [p for p in pool if int(p["chapter_num"]) < current_chapter]
    selected_packs = prior_packs if (prior_only and prior_packs) else pool
    revision_notes_out = [_pack_to_revision_entry(p) for p in selected_packs]

    # When multiple prior chapters exist, pack concise 1-line summary across up to 4 prior chapters (<=60w).
    summary_packs = selected_packs[-4:] if len(selected_packs) > 2 else selected_packs[-2:]
    v1_header = (
        f"Prior chapters before Ch. {current_chapter} ({current_pct:.0f}%):"
        if (prior_only and prior_packs)
        else f"Key takeaways up to Ch. {current_chapter} ({current_pct:.0f}%):"
    )
    v1_lines = [v1_header]
    v1_links: list[dict[str, Any]] = []
    v2_links: list[dict[str, Any]] = []
    cited_general: list[dict[str, Any]] = []
    max_w_per_line = 9 if len(summary_packs) >= 3 else 17

    for p in summary_packs:
        ch_n = int(p["chapter_num"])
        ch_list = by_ch.get(ch_n, [])
        label = _clean_chapter_label(p["title"])
        notes = p.get("revision_notes") or []
        if notes:
            first_note = notes[0]
            words = first_note["summary"].split()[:max_w_per_line]
            insight = " ".join(words).rstrip(",;:") + ("..." if len(first_note["summary"].split()) > max_w_per_line else "")
            ref1 = {"chunk_id": first_note["chunk_id"], "chapter_num": ch_n, "page_num": first_note.get("page_num")}
        else:
            insight = _extract_prose_insight(ch_list, p["title"], max_words=max_w_per_line, latest=False)
            if not insight:
                tools = _extract_topics_and_tools(p, ch_list)
                insight = ", ".join(tools[:2]) if tools else "Core concepts introduced"
            prose_match = next((c for c in ch_list if not c.get("has_code")), ch_list[0] if ch_list else None)
            ref1 = _chunk_ref(prose_match)
        v1_lines.append(f"- {label}: {insight} [Ch. {ch_n}]")
        prose_match = next((c for c in ch_list if not c.get("has_code")), ch_list[0] if ch_list else None)
        if prose_match:
            cited_general.append(prose_match)
        if ref1:
            v1_links.append(ref1)
        code_match = next((c for c in ch_list if c.get("has_code")), prose_match)
        if code_match:
            ref2 = _chunk_ref(code_match)
            if ref2:
                v2_links.append(ref2)

    # Variation 2: Concepts & Tools Cheat-Sheet across selected chapters
    v2_lines = [f"Concepts & tools covered ({current_pct:.0f}%):"]
    for p in summary_packs:
        ch_n = int(p["chapter_num"])
        label = _clean_chapter_label(p["title"])
        notes = p.get("revision_notes") or []
        note_apis = [a for n in notes for a in (n.get("apis") or [])]
        unique_apis = list(dict.fromkeys(note_apis))[:3]
        if unique_apis:
            detail = "; ".join(f"`{a}`" for a in unique_apis)
            if len(summary_packs) <= 2 and notes:
                detail += f" ({notes[0]['topic'][:34]})"
        else:
            tools = _extract_topics_and_tools(p, by_ch.get(ch_n, []))
            detail = "; ".join(tools[:3]) if tools else _extract_prose_insight(by_ch.get(ch_n, []), p["title"], max_words=10)
        v2_lines.append(f"- {label}: {detail} [Ch. {ch_n}]")

    # Variation 3: Continuity Bridge (Prior chapters -> Current spot)
    v3_lines = [f"Where you left off ({current_pct:.0f}%):"]
    v3_links: list[dict[str, Any]] = []
    if len(pool) >= 2:
        prev_p = pool[-2]
        cur_p = pool[-1]
        prev_n, cur_n = int(prev_p["chapter_num"]), int(cur_p["chapter_num"])
        prev_list, cur_list = by_ch.get(prev_n, []), by_ch.get(cur_n, [])
        prev_tools = _extract_topics_and_tools(prev_p, prev_list)
        prev_sum = ", ".join(prev_tools[:2]) or _extract_prose_insight(prev_list, prev_p["title"], max_words=12)
        cur_spot = _extract_prose_insight(cur_list, cur_p["title"], max_words=16, latest=True)
        if not cur_spot:
            cur_tools = _extract_topics_and_tools(cur_p, cur_list)
            cur_spot = cur_tools[0] if cur_tools else "Beginning this chapter"
        v3_lines.append(f"- Earlier ({_clean_chapter_label(prev_p['title'])}): {prev_sum}. [Ch. {prev_n}]")
        v3_lines.append(f"- Right here ({_clean_chapter_label(cur_p['title'])}): {cur_spot} [Ch. {cur_n}]")
        for lst in (prev_list, list(reversed(cur_list))):
            if lst:
                r = _chunk_ref(lst[0])
                if r:
                    v3_links.append(r)
    elif pool:
        cur_p = pool[-1]
        cur_n = int(cur_p["chapter_num"])
        cur_list = by_ch.get(cur_n, [])
        cur_spot = _extract_prose_insight(cur_list, cur_p["title"], max_words=22, latest=True)
        v3_lines.append(f"- {_clean_chapter_label(cur_p['title'])}: {cur_spot} [Ch. {cur_n}]")
        if cur_list:
            r = _chunk_ref(cur_list[-1])
            if r:
                v3_links.append(r)

    return (
        {
            "takeaways": _trim_to_word_budget("\n".join(v1_lines), 60),
            "toolkit": _trim_to_word_budget("\n".join(v2_lines), 60),
            "bridge": _trim_to_word_budget("\n".join(v3_lines), 60),
        },
        cited_general or chunks[:3],
        {"takeaways": v1_links, "toolkit": v2_links, "bridge": v3_links},
        revision_notes_out,
    )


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
    pack_by_ch = {int(p["chapter_num"]): p for p in packs}
    intent = retrieval["intent"]
    recap_variations: dict[str, str] | None = None
    recap_variation_links: dict[str, list[dict[str, Any]]] | None = None
    revision_notes_out: list[dict[str, Any]] | None = None
    cited_chunks = chunks[:3]
    answer_links: list[dict[str, Any]] = []

    if retrieval["insufficient_within_boundary"]:
        missing = ", ".join(retrieval["missing_terms"]) if retrieval["missing_terms"] else "this topic"
        ans = (
            f"Up to Ch. {current_chapter} ({current_pct:.0f}%), the book has not covered {missing} in your read chapters yet. "
            "No spoiler-safe answer is available beyond your locked progress boundary."
        )
        return {
            "answer_text": _trim_to_word_budget(ans),
            "citations": [{"chunk_id": c["id"], "chapter_num": c["chapter_num"], "chapter_title": pack_by_ch.get(int(c["chapter_num"]), {}).get("title", ""), "page_num": c.get("page_num"), "pct": c["progress_pct_end"], "text": c["text"]} for c in chunks[:2]],
            "model_used": "fake-llm-guardrail-v1",
            "fallback_used": False,
            "cost_usd": 0.0,
        }

    if intent == "ambiguous_shorthand" and len(chunks) >= 2:
        bullets = [f"- {_summarize_chunk_snippet(c, max_words=18)}" for c in chunks[:2]]
        ans = "Two earlier concepts match within your boundary:\n" + "\n".join(bullets)
        answer_links = [r for r in (_chunk_ref(c) for c in chunks[:2]) if r]
    elif intent == "catchup_break_delta":
        recap_variations, cited_chunks, recap_variation_links, revision_notes_out = _build_catchup_variations(
            current_chapter,
            current_pct,
            chunks,
            packs,
            target_chapter=retrieval.get("target_chapter"),
            prior_only=bool(retrieval.get("prior_only", False)),
        )
        ans = recap_variations.get(recap_style, recap_variations["takeaways"])
        answer_links = recap_variation_links.get(recap_style, recap_variation_links["takeaways"])
    elif intent == "code_walkthrough":
        code_chunk = next((c for c in chunks if c.get("has_code")), chunks[0])
        prose_chunk = next((c for c in chunks if not c.get("has_code")), None)
        bullets = [f"- {_summarize_chunk_snippet(code_chunk, max_words=22)}"]
        used = [code_chunk]
        if prose_chunk:
            bullets.append(f"- Context: {_summarize_chunk_snippet(prose_chunk, max_words=24)}")
            used.append(prose_chunk)
        ans = f"Code walkthrough up to Ch. {current_chapter} ({current_pct:.0f}%):\n" + "\n".join(bullets)
        answer_links = [r for r in (_chunk_ref(c) for c in used) if r]
    else:
        bullets = [f"- {_summarize_chunk_snippet(c, max_words=22)}" for c in chunks[:2]]
        ans = "\n".join(bullets)
        answer_links = [r for r in (_chunk_ref(c) for c in chunks[:2]) if r]

    out: dict[str, Any] = {
        "answer_text": _trim_to_word_budget(ans),
        "answer_links": answer_links,
        "citations": [
            {
                "chunk_id": c["id"],
                "chapter_num": c["chapter_num"],
                "chapter_title": pack_by_ch.get(int(c["chapter_num"]), {}).get("title", ""),
                "page_num": c.get("page_num"),
                "pct": c["progress_pct_end"],
                "text": c["text"],
            }
            for c in cited_chunks[:3]
        ],
        "model_used": "fake-llm-v2",
        "fallback_used": False,
        "cost_usd": 0.0,
    }
    if recap_variations is not None:
        out["recap_variations"] = recap_variations
        out["recap_variation_links"] = recap_variation_links
    if revision_notes_out is not None:
        out["revision_notes"] = revision_notes_out
    return out


def _call_gemini(prompt: str, timeout_s: float = 8.0) -> tuple[str, str]:
    """Call Gemini REST API cleanly with bounded output and non-thinking config on 2.5 models."""
    api_key = os.environ["GEMINI_API_KEY"].strip()
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    gen_cfg: dict[str, Any] = {"temperature": 0.2, "maxOutputTokens": 240}
    if "2.5" in model:
        gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg,
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    parts = data["candidates"][0]["content"]["parts"]
    text = " ".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    if not text:
        raise ValueError("Empty Gemini response")
    return _trim_to_word_budget(text, 60), model


def _build_gemini_context(retrieval: dict[str, Any], base_citations: list[dict[str, Any]]) -> tuple[str, str]:
    """Build a compact bounded context (~10 chunks max) + target instruction for Gemini."""
    target_ch = retrieval.get("target_chapter")
    packs = retrieval.get("chapter_packs", [])
    chunks = retrieval.get("chunks", [])

    # Prioritize cited chunks, then evenly sampled prose/code chunks within budget.
    seen_ids: set[int] = set()
    selected: list[dict[str, Any]] = []
    cited_ids = {int(c["chunk_id"]) for c in base_citations if c.get("chunk_id") is not None}
    for c in chunks:
        cid = int(c["id"])
        if cid in cited_ids and cid not in seen_ids:
            seen_ids.add(cid)
            selected.append(c)

    if len(selected) < 10 and chunks:
        step = max(1, len(chunks) // 8)
        for c in chunks[::step]:
            cid = int(c["id"])
            if cid not in seen_ids:
                seen_ids.add(cid)
                selected.append(c)
            if len(selected) >= 10:
                break

    ctx_lines: list[str] = []
    relevant_packs = [p for p in packs if target_ch is None or int(p["chapter_num"]) == int(target_ch)]
    for p in relevant_packs[-4:]:
        notes = p.get("revision_notes") or []
        note_topics = "; ".join(n["topic"] for n in notes[:6])
        summary_line = f"[Chapter Pack Ch. {p['chapter_num']} | {p['title']}] {p['static_summary']}"
        if note_topics:
            summary_line += f" Topics: {note_topics}."
        ctx_lines.append(summary_line)

    for c in selected[:10]:
        snippet = re.sub(r"\s+", " ", c["text"]).strip()[:420]
        ctx_lines.append(f"[Ch. {c['chapter_num']} | p.{c.get('page_num') or '?'} | {c['progress_pct_end']}%] {snippet}")

    target_rule = ""
    if target_ch is not None and relevant_packs:
        t_title = relevant_packs[0]["title"]
        target_rule = (
            f" Focus specifically on '{t_title}' ([Ch. {target_ch}]). "
            f"Format as concise '- ... [Ch. {target_ch}]' bullet points."
        )
    elif retrieval.get("intent") == "catchup_break_delta":
        target_rule = " Format as concise '- ... [Ch. X]' bullet points."

    return "\n".join(ctx_lines), target_rule


def synthesize_answer(
    book_title: str,
    query_text: str,
    current_chapter: int,
    current_pct: float,
    retrieval: dict[str, Any],
    recap_style: str = "takeaways",
) -> dict[str, Any]:
    """Synthesize a <=60w cited answer or fall back cleanly to deterministic bounded packs."""
    t0 = time.monotonic()

    fake_env = os.environ.get("FAKE_LLM")
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    use_fake = retrieval["insufficient_within_boundary"] or (fake_env == "1") or not api_key
    if use_fake:
        res = _deterministic_synthesis(query_text, current_chapter, current_pct, retrieval, recap_style=recap_style)
        res["latency_ms"] = int((time.monotonic() - t0) * 1000)
        return res

    # Always prepare bounded citations, jump links, recap variations & revision notes first.
    base = _deterministic_synthesis(query_text, current_chapter, current_pct, retrieval, recap_style=recap_style)
    context_block, target_rule = _build_gemini_context(retrieval, base.get("citations", []))
    prompt = (
        f"You are PageLock, a spoiler-free technical book companion for '{book_title}'. Reader is at Ch. {current_chapter} ({current_pct}%).\n"
        "STRICT RULES: Answer ONLY using BOUNDED_CONTEXT below. Never mention later chapters or external facts. "
        f"Output <= 60 words total, zero preamble, and cite [Ch. X] inline.{target_rule}\n\n"
        f"BOUNDED_CONTEXT:\n{context_block}\n\nQUERY: {query_text}"
    )
    try:
        ans, model_name = _call_gemini(prompt, timeout_s=8.0)
        res = dict(base)
        res["answer_text"] = ans
        res["model_used"] = model_name
        res["fallback_used"] = False
        res["cost_usd"] = 0.0018
        res["latency_ms"] = int((time.monotonic() - t0) * 1000)

        bullet_cnt = sum(1 for ln in ans.splitlines() if ln.strip().startswith("- "))
        if bullet_cnt > 0 and res.get("citations"):
            refs = [
                {"chunk_id": c["chunk_id"], "chapter_num": c["chapter_num"], "page_num": c.get("page_num")}
                for c in res["citations"]
            ]
            links = list(res.get("answer_links") or refs)
            while len(links) < bullet_cnt:
                links.append(refs[len(links) % len(refs)])
            res["answer_links"] = links[:bullet_cnt]

        if "recap_variations" in res:
            vars_copy = dict(res["recap_variations"])
            vars_copy[recap_style] = ans
            res["recap_variations"] = vars_copy
            if "recap_variation_links" in res and "answer_links" in res:
                var_links = dict(res["recap_variation_links"])
                var_links[recap_style] = res["answer_links"]
                res["recap_variation_links"] = var_links
        return res
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError, OSError, http.client.HTTPException):
        # Clean timeout/API fallback -> preserves target chapter, citations, jump links & revision notes.
        fallback_res = dict(base)
        fallback_res["model_used"] = "static-chapter-pack-fallback"
        fallback_res["fallback_used"] = True
        fallback_res["cost_usd"] = 0.0
        fallback_res["latency_ms"] = int((time.monotonic() - t0) * 1000)
        return fallback_res
