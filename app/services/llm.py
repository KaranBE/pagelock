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
    """Create a concise one-line summary directly from bounded chunk text."""
    raw = chunk["text"]
    if chunk["has_code"]:
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip() and not ln.strip().startswith("```")]
        preview = lines[0].lstrip("# ") if lines else "Code listing"
        return f"`{preview[:90]}` [Ch. {chunk['chapter_num']}]"
    first_sent = re.split(r"(?<=[.!?])\s+", raw.strip())[0]
    words = first_sent.split()[:max_words]
    suffix = "..." if len(first_sent.split()) > max_words else ""
    return f"{' '.join(words)}{suffix} [Ch. {chunk['chapter_num']}]"


def _deterministic_synthesis(
    query_text: str,
    current_chapter: int,
    current_pct: float,
    retrieval: dict[str, Any],
) -> dict[str, Any]:
    """Deterministic zero-spoiler synthesis used when FAKE_LLM=1 or API unavailable."""
    chunks = retrieval["chunks"]
    intent = retrieval["intent"]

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
        selected: list[dict[str, Any]] = []
        seen_ch: set[int] = set()
        for c in reversed(chunks):
            if c["chapter_num"] not in seen_ch:
                selected.append(c)
                seen_ch.add(c["chapter_num"])
            if len(selected) == 2:
                break
        selected.reverse()
        bullets = [f"- {_summarize_chunk_snippet(c, max_words=20)}" for c in selected]
        ans = f"Catch-up up to Ch. {current_chapter} ({current_pct:.0f}%):\n" + "\n".join(bullets)
    else:
        bullets = [f"- {_summarize_chunk_snippet(c, max_words=22)}" for c in chunks[:2]]
        ans = "\n".join(bullets)

    return {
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
) -> dict[str, Any]:
    """Synthesize a <=60w cited answer or fall back cleanly to Static Chapter-Packs."""
    t0 = time.monotonic()

    # Never invoke an LLM when boundary evidence is missing; issue deterministic refusal immediately.
    if retrieval["insufficient_within_boundary"] or os.environ.get("FAKE_LLM", "1") == "1":
        res = _deterministic_synthesis(query_text, current_chapter, current_pct, retrieval)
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
