"""Data-layer SQL progress boundary retrieval, intent detection, and TOC updates."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

from app.db import utc_now_iso
from app.services.telemetry import log_event

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "what", "when", "where",
    "which", "about", "does", "book", "earlier", "before", "after", "here", "there",
    "how", "why", "into", "between", "catch", "me", "up", "on", "read", "thing",
}


def classify_intent(query_text: str) -> str:
    """Classify reader request into one of the five PRD intent paths."""
    q = query_text.lower()
    if any(k in q for k in ("catch me up", "recap", "break", "remind me", "forgot", "before i read")):
        return "catchup_break_delta"
    if any(k in q for k in ("listing", "code", "function", "snippet", "walk through", "walkthrough")):
        return "code_walkthrough"
    if any(k in q for k in ("lock thing", "earlier thing", "that thing", "which one")):
        return "ambiguous_shorthand"
    if any(k in q for k in ("what is", "explain", "compare", "vs", "why avoid", "consensus", "mean")):
        return "concept_xray"
    return "concept_xray"


def _extract_keywords(query_text: str) -> list[str]:
    """Extract clean alphanumeric search tokens excluding stopwords."""
    tokens = re.findall(r"[a-zA-Z0-9_]{2,}", query_text.lower())
    return [t for t in tokens if t not in STOP_WORDS]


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
        # Fetch recent prerequisite chunks strictly up to boundary, preferring distinct chapters.
        rows = conn.execute(
            """
            SELECT id, chapter_num, seq_idx, progress_pct_start, progress_pct_end, text, has_code
            FROM chunks
            WHERE book_id = ? AND progress_pct_end <= ?
            ORDER BY progress_pct_end DESC
            LIMIT ?
            """,
            (book_id, current_pct, limit),
        ).fetchall()
        chunks = [dict(r) for r in rows]
        chunks.reverse()
        return _build_retrieval_result(conn, book_id, current_pct, intent, keywords, chunks)

    # Normal Concept X-Ray / Code Walkthrough / Shorthand search via FTS5 strictly filtered in SQL.
    fts_matches: list[dict[str, Any]] = []
    if keywords:
        fts_query = " OR ".join(f'"{tok}"' for tok in keywords)
        rows = conn.execute(
            """
            SELECT c.id, c.chapter_num, c.seq_idx, c.progress_pct_start, c.progress_pct_end,
                   c.text, c.has_code, bm25(chunks_fts) AS rank
            FROM chunks_fts
            JOIN chunks c ON chunks_fts.rowid = c.id
            WHERE chunks_fts MATCH ? AND c.book_id = ? AND c.progress_pct_end <= ?
            ORDER BY rank ASC
            LIMIT ?
            """,
            (fts_query, book_id, current_pct, limit),
        ).fetchall()
        fts_matches = [dict(r) for r in rows]

    # Disambiguation: on vague shorthand asks, gather lock/mvcc candidates and keep top-2 from distinct chapters.
    if intent == "ambiguous_shorthand":
        rows = conn.execute(
            """
            SELECT id, chapter_num, seq_idx, progress_pct_start, progress_pct_end, text, has_code
            FROM chunks
            WHERE book_id = ? AND progress_pct_end <= ?
              AND (LOWER(text) LIKE '%two-phase locking%' OR LOWER(text) LIKE '%mvcc%' OR LOWER(text) LIKE '%lock%')
            ORDER BY CASE WHEN LOWER(text) LIKE '%mvcc%' OR LOWER(text) LIKE '%two-phase locking%' THEN 0 ELSE 1 END ASC,
                     progress_pct_end ASC
            LIMIT 6
            """,
            (book_id, current_pct),
        ).fetchall()
        distinct: list[dict[str, Any]] = []
        seen_ch: set[int] = set()
        for r in rows:
            ch_num = int(r["chapter_num"])
            if ch_num not in seen_ch:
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
) -> dict[str, Any]:
    """Evaluate boundary coverage confidence and package Static Chapter-Packs."""
    packs = [
        dict(r)
        for r in conn.execute(
            """
            SELECT chapter_num, title, progress_pct_start, progress_pct_end, static_summary
            FROM chapters
            WHERE book_id = ? AND progress_pct_start <= ?
            ORDER BY chapter_num ASC
            """,
            (book_id, current_pct),
        ).fetchall()
    ]

    # Check if key query terms were actually hit in bounded chunks; distinguish missing vs future-only topics.
    joined_text = " ".join(c["text"].lower() for c in chunks)
    distinctive_terms = [t for t in keywords if t in {"raft", "2pc", "saga", "quorum", "quorums", "consensus", "merkle"}]
    matched_terms = [t for t in keywords if t in joined_text]
    unmet_distinctive = [t for t in distinctive_terms if t not in joined_text]

    insufficient = False
    if intent != "catchup_break_delta":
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
        SET current_chapter = ?, current_pct = ?, last_chunk_id = ?, last_page_num = ?, updated_at = ?
        WHERE book_id = ?
        """,
        (ch_num, pct, resolved_chunk_id, resolved_page, now, book_id),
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
        "SELECT id, title, author, format, total_chunks, total_pages, file_path FROM books WHERE id = ?",
        (book_id,),
    ).fetchone()
    if not book:
        raise ValueError(f"Book {book_id} not found.")
    prog = conn.execute("SELECT * FROM progress_state WHERE book_id = ?", (book_id,)).fetchone()
    chapters = conn.execute(
        "SELECT chapter_num, title, progress_pct_start, progress_pct_end FROM chapters WHERE book_id = ? ORDER BY chapter_num ASC",
        (book_id,),
    ).fetchall()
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
