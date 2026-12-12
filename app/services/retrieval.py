"""Data-layer SQL progress boundary retrieval, intent detection, and TOC updates."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

from app.db import utc_now_iso
from app.services.notes import parse_and_filter_notes
from app.services.telemetry import log_event

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "what", "when", "where",
    "which", "about", "does", "book", "earlier", "before", "after", "here", "there",
    "how", "why", "into", "between", "catch", "me", "up", "on", "read", "thing",
    "recap", "prior", "chapter", "chapters", "concept", "concepts", "example", "examples",
    "explain", "walk", "through", "find", "show", "keep", "reading", "far",
    "work", "works", "using", "used", "use",
}


def classify_intent(query_text: str) -> str:
    """Classify reader request into one of the five PRD intent paths."""
    q = query_text.lower()
    if any(k in q for k in ("catch me up", "recap", "summarize", "summary", "main points", "break", "remind me", "forgot", "before i read", "prior chapter", "revise", "review chapter")):
        return "catchup_break_delta"
    if any(k in q for k in ("listing", "code", "function", "snippet", "walk through", "walkthrough", "example")):
        return "code_walkthrough"
    if any(k in q for k in ("lock thing", "earlier thing", "that thing", "which one", "earlier concept", "find an earlier")):
        return "ambiguous_shorthand"
    if any(k in q for k in ("what is", "explain", "compare", "vs", "why avoid", "consensus", "mean")):
        return "concept_xray"
    return "concept_xray"


def _resolve_requested_chapter(conn: sqlite3.Connection, book_id: int, query_text: str) -> sqlite3.Row | None:
    """Match an explicit 'chapter N' / 'ch. N' mention against book chapter titles or numbers."""
    m = re.search(r"\b(?:chapter|ch\.?|chap\.?)\s*(\d+)\b", query_text, re.I)
    if not m:
        return None
    req_num = int(m.group(1))
    all_chs = conn.execute(
        "SELECT chapter_num, title, progress_pct_start, progress_pct_end, static_summary FROM chapters WHERE book_id = ? ORDER BY chapter_num ASC",
        (book_id,),
    ).fetchall()
    pat = re.compile(rf"\b(?:chapter|ch\.?)\s*{req_num}\b|^\s*{req_num}(?:\b|\.)", re.I)
    for row in all_chs:
        if pat.search(row["title"]):
            return row
    for row in all_chs:
        if int(row["chapter_num"]) == req_num:
            return row
    return None


def _extract_keywords(query_text: str) -> list[str]:
    """Extract clean alphanumeric search tokens excluding stopwords."""
    tokens = re.findall(r"[a-zA-Z0-9_]{2,}", query_text.lower())
    return [t for t in tokens if t not in STOP_WORDS]


def _is_front_matter_title(title: str) -> bool:
    t = title.lower()
    return any(w in t for w in ("front matter", "copyright", "table of contents", "preface", "index", "about the authors"))


def get_bounded_chunks(
    conn: sqlite3.Connection,
    book_id: int,
    current_pct: float,
    query_text: str,
    limit: int = 5,
) -> dict[str, Any]:
    """Single data-layer gateway: retrieve ONLY chunks with progress_pct_end <= current_pct."""
    if current_pct < 0 or current_pct > 100:
        raise ValueError(f"Invalid current_pct={current_pct}; must be in [0, 100].")

    intent = classify_intent(query_text)
    keywords = _extract_keywords(query_text)

    if intent == "catchup_break_delta":
        req_ch = _resolve_requested_chapter(conn, book_id, query_text)
        if req_ch is not None:
            ch_n = int(req_ch["chapter_num"])
            if float(req_ch["progress_pct_start"]) > current_pct:
                return _build_retrieval_result(
                    conn,
                    book_id,
                    current_pct,
                    intent,
                    keywords,
                    [],
                    target_chapter=ch_n,
                    forced_missing=[req_ch["title"]],
                )
            prose_rows = conn.execute(
                """
                SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
                FROM chunks
                WHERE book_id = ? AND chapter_num = ? AND progress_pct_end <= ? AND has_code = 0 AND LENGTH(text) >= 50
                ORDER BY seq_idx ASC
                """,
                (book_id, ch_n, current_pct),
            ).fetchall()
            code_rows = conn.execute(
                """
                SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
                FROM chunks
                WHERE book_id = ? AND chapter_num = ? AND progress_pct_end <= ? AND has_code = 1
                ORDER BY seq_idx ASC
                LIMIT 4
                """,
                (book_id, ch_n, current_pct),
            ).fetchall()
            sampled_prose: list[dict[str, Any]] = []
            if len(prose_rows) <= 32:
                sampled_prose = [dict(r) for r in prose_rows]
            else:
                step = (len(prose_rows) - 1) / 31.0
                idxs = sorted({round(i * step) for i in range(32)})
                sampled_prose = [dict(prose_rows[i]) for i in idxs]
            selected = sampled_prose + [dict(r) for r in code_rows]
            selected.sort(key=lambda c: float(c["progress_pct_end"]))
            return _build_retrieval_result(conn, book_id, current_pct, intent, keywords, selected, target_chapter=ch_n)

        # Retrieve representative chunks across ALL chapters read (or strictly prior chapters if 'prior' asked).
        packs = conn.execute(
            """
            SELECT chapter_num, title, progress_pct_start, progress_pct_end
            FROM chapters
            WHERE book_id = ? AND progress_pct_start <= ?
            ORDER BY chapter_num ASC
            """,
            (book_id, current_pct),
        ).fetchall()
        real_packs = [p for p in packs if not _is_front_matter_title(p["title"])]
        pool_packs = real_packs or list(packs)
        prior_only = "prior" in query_text.lower()
        if prior_only and len(pool_packs) >= 2:
            target_packs = pool_packs[:-1]
        else:
            target_packs = pool_packs
        selected_chunks: list[dict[str, Any]] = []
        seen_ids: set[int] = set()
        for p in target_packs:
            ch_n = int(p["chapter_num"])
            candidates = [
                conn.execute(
                    """
                    SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
                    FROM chunks
                    WHERE book_id = ? AND chapter_num = ? AND progress_pct_end <= ? AND has_code = 0 AND LENGTH(text) >= 60
                    ORDER BY seq_idx ASC
                    LIMIT 1
                    """,
                    (book_id, ch_n, current_pct),
                ).fetchone(),
                conn.execute(
                    """
                    SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
                    FROM chunks
                    WHERE book_id = ? AND chapter_num = ? AND progress_pct_end <= ? AND has_code = 0 AND LENGTH(text) >= 60
                    ORDER BY progress_pct_end DESC
                    LIMIT 1
                    """,
                    (book_id, ch_n, current_pct),
                ).fetchone(),
                conn.execute(
                    """
                    SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
                    FROM chunks
                    WHERE book_id = ? AND chapter_num = ? AND progress_pct_end <= ? AND has_code = 1
                    ORDER BY progress_pct_end DESC
                    LIMIT 1
                    """,
                    (book_id, ch_n, current_pct),
                ).fetchone(),
            ]
            for row in candidates:
                if row and int(row["id"]) not in seen_ids:
                    seen_ids.add(int(row["id"]))
                    selected_chunks.append(dict(row))
            if not any(c["chapter_num"] == ch_n for c in selected_chunks):
                fallback = conn.execute(
                    """
                    SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
                    FROM chunks
                    WHERE book_id = ? AND chapter_num = ? AND progress_pct_end <= ?
                    ORDER BY progress_pct_end DESC
                    LIMIT 1
                    """,
                    (book_id, ch_n, current_pct),
                ).fetchone()
                if fallback and int(fallback["id"]) not in seen_ids:
                    seen_ids.add(int(fallback["id"]))
                    selected_chunks.append(dict(fallback))
        selected_chunks.sort(key=lambda c: float(c["progress_pct_end"]))
        if not selected_chunks:
            rows = conn.execute(
                """
                SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
                FROM chunks
                WHERE book_id = ? AND progress_pct_end <= ?
                ORDER BY progress_pct_end DESC
                LIMIT ?
                """,
                (book_id, current_pct, limit),
            ).fetchall()
            selected_chunks = [dict(r) for r in reversed(rows)]
        return _build_retrieval_result(
            conn,
            book_id,
            current_pct,
            intent,
            keywords,
            selected_chunks,
            prior_only=prior_only,
        )

    if intent == "code_walkthrough":
        code_matches: list[dict[str, Any]] = []
        if keywords:
            fts_query = " OR ".join(f'"{tok}"' for tok in keywords)
            rows = conn.execute(
                """
                SELECT c.id, c.chapter_num, c.seq_idx, c.page_num, c.progress_pct_start, c.progress_pct_end,
                       c.text, c.has_code, bm25(chunks_fts) AS rank
                FROM chunks_fts
                JOIN chunks c ON chunks_fts.rowid = c.id
                WHERE chunks_fts MATCH ? AND c.book_id = ? AND c.progress_pct_end <= ? AND c.has_code = 1
                ORDER BY CASE WHEN LENGTH(c.text) >= 60 THEN 0 ELSE 1 END ASC, rank ASC
                LIMIT ?
                """,
                (fts_query, book_id, current_pct, limit),
            ).fetchall()
            code_matches = [dict(r) for r in rows]
        if not code_matches:
            rows = conn.execute(
                """
                SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
                FROM chunks
                WHERE book_id = ? AND progress_pct_end <= ? AND has_code = 1
                ORDER BY CASE WHEN LENGTH(text) >= 60 THEN 0 ELSE 1 END ASC, progress_pct_end DESC
                LIMIT 3
                """,
                (book_id, current_pct),
            ).fetchall()
            code_matches = [dict(r) for r in rows]
        if code_matches:
            # Attach preceding prose context if available cleanly within boundary for better walkthroughs.
            lead = code_matches[0]
            ctx = conn.execute(
                """
                SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
                FROM chunks
                WHERE book_id = ? AND chapter_num = ? AND seq_idx < ? AND has_code = 0 AND progress_pct_end <= ?
                ORDER BY seq_idx DESC
                LIMIT 1
                """,
                (book_id, int(lead["chapter_num"]), int(lead["seq_idx"]), current_pct),
            ).fetchone()
            if ctx:
                code_matches = [code_matches[0], dict(ctx)]
            return _build_retrieval_result(conn, book_id, current_pct, intent, keywords, code_matches)

    # Normal Concept X-Ray / Shorthand search via FTS5 strictly filtered in SQL (prose explanations first).
    fts_matches: list[dict[str, Any]] = []
    if keywords:
        fts_query = " OR ".join(f'"{tok}"' for tok in keywords)
        rows = conn.execute(
            """
            SELECT c.id, c.chapter_num, c.seq_idx, c.page_num, c.progress_pct_start, c.progress_pct_end,
                   c.text, c.has_code, bm25(chunks_fts) AS rank
            FROM chunks_fts
            JOIN chunks c ON chunks_fts.rowid = c.id
            WHERE chunks_fts MATCH ? AND c.book_id = ? AND c.progress_pct_end <= ?
            ORDER BY c.has_code ASC, rank ASC
            LIMIT ?
            """,
            (fts_query, book_id, current_pct, limit),
        ).fetchall()
        fts_matches = [dict(r) for r in rows]

    # Disambiguation: on lock/shorthand queries check 2PL/MVCC candidates; otherwise surface distinct early chapter concepts.
    if intent == "ambiguous_shorthand":
        distinct: list[dict[str, Any]] = []
        seen_ch: set[int] = set()
        want_locks = "lock" in query_text.lower()
        if want_locks:
            rows = conn.execute(
                """
                SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
                FROM chunks
                WHERE book_id = ? AND progress_pct_end <= ?
                  AND (LOWER(text) LIKE '%two-phase locking%' OR LOWER(text) LIKE '%mvcc%' OR LOWER(text) LIKE '%lock%')
                ORDER BY CASE WHEN LOWER(text) LIKE '%mvcc%' OR LOWER(text) LIKE '%two-phase locking%' THEN 0 ELSE 1 END ASC,
                         progress_pct_end ASC
                LIMIT 6
                """,
                (book_id, current_pct),
            ).fetchall()
            for r in rows:
                ch_num = int(r["chapter_num"])
                if ch_num not in seen_ch:
                    distinct.append(dict(r))
                    seen_ch.add(ch_num)
                if len(distinct) == 2:
                    break
        if not distinct:
            packs = conn.execute(
                "SELECT chapter_num, title FROM chapters WHERE book_id = ? AND progress_pct_start <= ? ORDER BY chapter_num ASC",
                (book_id, current_pct),
            ).fetchall()
            content_chs = [int(p["chapter_num"]) for p in packs if not _is_front_matter_title(p["title"])]
            fallback_rows = conn.execute(
                """
                SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
                FROM chunks
                WHERE book_id = ? AND progress_pct_end <= ? AND has_code = 0 AND LENGTH(text) >= 60
                ORDER BY progress_pct_end ASC
                """,
                (book_id, current_pct),
            ).fetchall()
            for r in fallback_rows:
                ch_num = int(r["chapter_num"])
                if content_chs and ch_num not in content_chs:
                    continue
                if ch_num not in seen_ch or len(content_chs) == 1:
                    distinct.append(dict(r))
                    seen_ch.add(ch_num)
                if len(distinct) == 2:
                    break
        if distinct:
            fts_matches = sorted(distinct, key=lambda c: float(c["progress_pct_end"]))

    return _build_retrieval_result(conn, book_id, current_pct, intent, keywords, fts_matches)


def _build_retrieval_result(
    conn: sqlite3.Connection,
    book_id: int,
    current_pct: float,
    intent: str,
    keywords: list[str],
    chunks: list[dict[str, Any]],
    *,
    target_chapter: int | None = None,
    forced_missing: list[str] | None = None,
    prior_only: bool = False,
) -> dict[str, Any]:
    """Evaluate boundary coverage confidence and package Static Chapter-Packs + bounded revision notes."""
    packs = []
    for r in conn.execute(
        """
        SELECT chapter_num, title, progress_pct_start, progress_pct_end, static_summary, revision_notes_json
        FROM chapters
        WHERE book_id = ? AND progress_pct_start <= ?
        ORDER BY chapter_num ASC
        """,
        (book_id, current_pct),
    ).fetchall():
        d = dict(r)
        d["revision_notes"] = parse_and_filter_notes(d.pop("revision_notes_json", "[]"), current_pct)
        packs.append(d)

    # Check if key query terms were actually hit in bounded chunks; distinguish missing vs future-only topics.
    joined_text = " ".join(c["text"].lower() for c in chunks)
    distinctive_terms = [t for t in keywords if t in {"raft", "2pc", "saga", "quorum", "quorums", "consensus", "merkle"}]
    matched_terms = [t for t in keywords if t in joined_text]
    unmet_distinctive = forced_missing or [t for t in distinctive_terms if t not in joined_text]

    insufficient = False
    if forced_missing:
        insufficient = True
    elif intent == "catchup_break_delta":
        insufficient = len(chunks) == 0 and len(packs) == 0
    elif intent in {"code_walkthrough", "ambiguous_shorthand"}:
        if not chunks:
            insufficient = True
        elif unmet_distinctive:
            insufficient = True
    else:
        if not chunks:
            insufficient = True
        elif unmet_distinctive:
            insufficient = True
        elif keywords and not matched_terms:
            insufficient = True

    max_chunk_pct = max((float(c["progress_pct_end"]) for c in chunks), default=0.0)
    assert max_chunk_pct <= current_pct, "Boundary violation detected in SQL retrieval!"

    return {
        "intent": intent,
        "target_chapter": target_chapter,
        "prior_only": prior_only,
        "chunks": chunks,
        "chapter_packs": packs,
        "insufficient_within_boundary": insufficient,
        "missing_terms": unmet_distinctive,
        "max_chunk_pct": max_chunk_pct,
    }


def update_progress(
    conn: sqlite3.Connection,
    book_id: int,
    current_pct: float | None = None,
    input_mode: str = "slider",
    page_num: int | None = None,
    chunk_id: int | None = None,
) -> dict[str, Any]:
    """Persist locked reading boundary + exact page/chunk bookmark for instant resume."""
    book = conn.execute("SELECT book_hash, total_pages FROM books WHERE id = ?", (book_id,)).fetchone()
    prev = conn.execute(
        "SELECT current_pct, current_chapter, last_chunk_id, last_page_num FROM progress_state WHERE book_id = ?",
        (book_id,),
    ).fetchone()
    prev_pct = float(prev["current_pct"]) if prev else 0.0
    total_pages = int(book["total_pages"] or 0)

    resolved_chunk_id: int | None = prev["last_chunk_id"] if prev else None
    resolved_page: int = int(prev["last_page_num"] or 1) if prev else 1

    if chunk_id is not None:
        c_row = conn.execute(
            "SELECT id, chapter_num, page_num, progress_pct_end FROM chunks WHERE id = ? AND book_id = ?",
            (int(chunk_id), book_id),
        ).fetchone()
        if not c_row:
            raise ValueError(f"Chunk {chunk_id} not found for book {book_id}.")
        pct = round(float(c_row["progress_pct_end"]), 1)
        ch_num = int(c_row["chapter_num"])
        resolved_chunk_id = int(c_row["id"])
        resolved_page = int(c_row["page_num"] or resolved_page)
    elif page_num is not None:
        max_p = max(total_pages, 1)
        resolved_page = max(1, min(max_p, int(page_num)))
        p_chunk = conn.execute(
            "SELECT id, chapter_num, progress_pct_end FROM chunks WHERE book_id = ? AND page_num <= ? ORDER BY page_num DESC, seq_idx DESC LIMIT 1",
            (book_id, resolved_page),
        ).fetchone()
        if p_chunk:
            pct = round(float(p_chunk["progress_pct_end"]), 1)
            ch_num = int(p_chunk["chapter_num"])
            resolved_chunk_id = int(p_chunk["id"])
        else:
            pct = round((resolved_page / max_p) * 100.0, 1)
            ch_row = conn.execute(
                "SELECT chapter_num FROM chapters WHERE book_id = ? AND progress_pct_start <= ? ORDER BY chapter_num DESC LIMIT 1",
                (book_id, pct),
            ).fetchone()
            ch_num = int(ch_row["chapter_num"]) if ch_row else 1
    else:
        pct = max(0.0, min(100.0, round(float(current_pct or 0.0), 1)))
        ch_row = conn.execute(
            "SELECT chapter_num FROM chapters WHERE book_id = ? AND progress_pct_start <= ? ORDER BY chapter_num DESC LIMIT 1",
            (book_id, pct),
        ).fetchone()
        ch_num = int(ch_row["chapter_num"]) if ch_row else 1
        c_row = conn.execute(
            "SELECT id, page_num FROM chunks WHERE book_id = ? AND progress_pct_end <= ? ORDER BY progress_pct_end DESC LIMIT 1",
            (book_id, pct),
        ).fetchone()
        if c_row:
            resolved_chunk_id = int(c_row["id"])
            resolved_page = int(c_row["page_num"] or (max(1, round((pct / 100.0) * total_pages)) if total_pages else 1))
        elif total_pages:
            resolved_page = max(1, round((pct / 100.0) * total_pages))

    now = utc_now_iso()
    conn.execute(
        """
        UPDATE progress_state
        SET current_chapter = ?, current_pct = ?, last_chunk_id = ?, last_page_num = ?, last_session_at = ?, updated_at = ?
        WHERE book_id = ?
        """,
        (ch_num, pct, resolved_chunk_id, resolved_page, now, now, book_id),
    )
    log_event(
        conn,
        "progress_locked",
        {
            "book_hash": book["book_hash"],
            "prev_pct": prev_pct,
            "new_pct": pct,
            "chapter_num": ch_num,
            "last_chunk_id": resolved_chunk_id,
            "last_page_num": resolved_page,
            "input_mode": input_mode,
            "hrs_since_last": 60,
        },
    )
    conn.commit()
    return {
        "book_id": book_id,
        "current_chapter": ch_num,
        "current_pct": pct,
        "last_chunk_id": resolved_chunk_id,
        "last_page_num": resolved_page,
    }


def get_book_reader_payload(conn: sqlite3.Connection, book_id: int) -> dict[str, Any]:
    """Return ordered chapters, chunks, and saved stopping bookmark so reader resumes cleanly."""
    book = conn.execute(
        "SELECT id, title, author, category, format, total_chunks, total_pages, file_path FROM books WHERE id = ?",
        (book_id,),
    ).fetchone()
    if not book:
        raise ValueError(f"Book {book_id} not found.")
    prog = conn.execute("SELECT * FROM progress_state WHERE book_id = ?", (book_id,)).fetchone()
    current_pct = float(prog["current_pct"]) if prog else 0.0
    chapters = []
    for c in conn.execute(
        "SELECT chapter_num, title, progress_pct_start, progress_pct_end, revision_notes_json FROM chapters WHERE book_id = ? ORDER BY chapter_num ASC",
        (book_id,),
    ).fetchall():
        d = dict(c)
        notes = parse_and_filter_notes(d.pop("revision_notes_json", "[]"), current_pct)
        d["revision_notes"] = notes if float(d["progress_pct_start"]) <= current_pct else []
        d["locked"] = float(d["progress_pct_start"]) > current_pct
        chapters.append(d)
    chunks = conn.execute(
        """
        SELECT id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code
        FROM chunks
        WHERE book_id = ?
        ORDER BY chapter_num ASC, seq_idx ASC
        """,
        (book_id,),
    ).fetchall()
    return {
        "book": {
            "id": int(book["id"]),
            "title": book["title"],
            "author": book["author"],
            "category": book["category"] or "General",
            "format": book["format"],
            "total_chunks": int(book["total_chunks"]),
            "total_pages": int(book["total_pages"] or 0),
            "has_file": bool(book["file_path"] and Path(book["file_path"]).exists()),
        },
        "progress": dict(prog) if prog else {"current_chapter": 1, "current_pct": 0.0, "last_chunk_id": None, "last_page_num": 1},
        "chapters": [dict(c) for c in chapters],
        "chunks": [dict(c) for c in chunks],
    }


def update_toc_boundary(conn: sqlite3.Connection, book_id: int, chapter_num: int, new_pct_end: float) -> dict[str, Any]:
    """Adjust a chapter boundary, audit in toc_edit_log, and rescale chunk percentages."""
    clamped_end = max(1.0, min(100.0, round(float(new_pct_end), 1)))
    ch = conn.execute(
        "SELECT progress_pct_start, progress_pct_end FROM chapters WHERE book_id = ? AND chapter_num = ?",
        (book_id, chapter_num),
    ).fetchone()
    if not ch:
        raise ValueError(f"Chapter {chapter_num} not found for book {book_id}.")

    old_end = float(ch["progress_pct_end"])
    p_start = float(ch["progress_pct_start"])
    if clamped_end <= p_start:
        raise ValueError(f"new_pct_end ({clamped_end}) must exceed chapter start ({p_start}).")

    now = utc_now_iso()
    conn.execute(
        "UPDATE chapters SET progress_pct_end = ? WHERE book_id = ? AND chapter_num = ?",
        (clamped_end, book_id, chapter_num),
    )
    chunk_rows = conn.execute(
        "SELECT id FROM chunks WHERE book_id = ? AND chapter_num = ? ORDER BY seq_idx ASC",
        (book_id, chapter_num),
    ).fetchall()
    span = (clamped_end - p_start) / max(len(chunk_rows), 1)
    for idx, row in enumerate(chunk_rows):
        c_start = round(p_start + idx * span, 2)
        c_end = round(p_start + (idx + 1) * span, 2)
        conn.execute(
            "UPDATE chunks SET progress_pct_start = ?, progress_pct_end = ? WHERE id = ?",
            (c_start, c_end, int(row["id"])),
        )

    conn.execute(
        """
        INSERT INTO toc_edit_log (book_id, chapter_num, old_pct_end, new_pct_end, edited_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (book_id, chapter_num, old_end, clamped_end, now),
    )
    book_hash = conn.execute("SELECT book_hash FROM books WHERE id = ?", (book_id,)).fetchone()["book_hash"]
    log_event(
        conn,
        "toc_edited",
        {
            "book_hash": book_hash,
            "chapter_num": chapter_num,
            "old_pct": old_end,
            "new_pct": clamped_end,
        },
    )
    conn.commit()
    return {"chapter_num": chapter_num, "old_pct_end": old_end, "new_pct_end": clamped_end}


def build_book_suggestions(conn: sqlite3.Connection, book_id: int) -> dict[str, str]:
    """Generate 3 book-grounded quick queries constrained to the reader's bookmark."""
    prog = conn.execute(
        "SELECT current_chapter, current_pct FROM progress_state WHERE book_id = ?",
        (book_id,),
    ).fetchone()
    if not prog:
        return {
            "recap": "Recap prior chapter",
            "concept": "Find an earlier concept",
            "code": "Explain code example",
        }
    current_pct = float(prog["current_pct"])
    current_ch = int(prog["current_chapter"])

    packs = conn.execute(
        """
        SELECT chapter_num, title, static_summary
        FROM chapters
        WHERE book_id = ? AND progress_pct_start <= ?
        ORDER BY chapter_num ASC
        """,
        (book_id, current_pct),
    ).fetchall()
    content_packs = [p for p in packs if not _is_front_matter_title(p["title"])]
    if len(content_packs) >= 2:
        recap_q = "Recap all prior chapters before I keep reading."
    elif content_packs:
        recap_q = f"Recap {content_packs[0]['title']} before I keep reading."
    else:
        recap_q = f"Catch me up through Chapter {current_ch}."

    # Pick an earlier concept query grounded in the book's read content.
    has_locks = conn.execute(
        """
        SELECT 1 FROM chunks
        WHERE book_id = ? AND progress_pct_end <= ?
          AND (LOWER(text) LIKE '%two-phase locking%' OR LOWER(text) LIKE '%mvcc%')
        LIMIT 1
        """,
        (book_id, current_pct),
    ).fetchone()
    if has_locks:
        concept_q = "What's that lock thing from earlier?"
    elif content_packs:
        first_ch = content_packs[0]
        concept_q = f"Find an earlier concept from {first_ch['title']}"
    else:
        concept_q = "Find an earlier concept from what I've read"

    # Pick latest bounded code example up to current_pct.
    code_row = conn.execute(
        """
        SELECT chapter_num, text
        FROM chunks
        WHERE book_id = ? AND progress_pct_end <= ? AND has_code = 1
        ORDER BY progress_pct_end DESC
        LIMIT 1
        """,
        (book_id, current_pct),
    ).fetchone()
    if code_row:
        ch_match = next((p["title"] for p in packs if int(p["chapter_num"]) == int(code_row["chapter_num"])), f"Ch. {code_row['chapter_num']}")
        def_match = re.search(r"def\s+([a-zA-Z_]\w*)|from\s+[\w.]+\s+import\s+([a-zA-Z_]\w*)", code_row["text"])
        symbol = next((g for g in def_match.groups() if g), None) if def_match else None
        if symbol:
            code_q = f"Explain the {symbol} code example in {ch_match}"
        else:
            code_q = f"Explain the code example from {ch_match}"
    else:
        code_q = "Explain an earlier code example"

    return {"recap": recap_q, "concept": concept_q, "code": code_q}
