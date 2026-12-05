"""HTTP server and clean testable REST JSON router (/api/v1/*)."""

from __future__ import annotations

import base64
import json
import re
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from app.db import get_connection, init_db, utc_now_iso
from app.services.ingest import IngestionError, ingest_uploaded_book
from app.services.llm import synthesize_answer
from app.services.notes import parse_and_filter_notes
from app.services.retrieval import (
    build_book_suggestions,
    get_book_reader_payload,
    get_bounded_chunks,
    update_progress,
    update_toc_boundary,
)
from app.services.telemetry import list_events, log_event
from app.ui import HTML_PAGE


def handle_api(
    conn: sqlite3.Connection,
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Route REST /api/v1 requests cleanly; returns (http_status, json_payload)."""
    payload = body or {}

    if method == "GET" and path == "/api/v1/books":
        books_rows = conn.execute("SELECT * FROM books ORDER BY id ASC").fetchall()
        books = []
        for b in books_rows:
            bid = int(b["id"])
            prog = conn.execute("SELECT * FROM progress_state WHERE book_id = ?", (bid,)).fetchone()
            cur_pct = float(prog["current_pct"]) if prog else 0.0
            chapters = []
            for c in conn.execute(
                "SELECT chapter_num, title, progress_pct_start, progress_pct_end, static_summary, revision_notes_json FROM chapters WHERE book_id = ? ORDER BY chapter_num ASC",
                (bid,),
            ).fetchall():
                d = dict(c)
                unlocked = float(d["progress_pct_start"]) <= cur_pct
                notes = parse_and_filter_notes(d.pop("revision_notes_json", "[]"), cur_pct) if unlocked else []
                d["revision_notes"] = notes
                d["locked"] = not unlocked
                chapters.append(d)
            books.append(
                {
                    **dict(b),
                    "progress": dict(prog) if prog else {"current_chapter": 1, "current_pct": 0.0},
                    "chapters": chapters,
                    "suggestions": build_book_suggestions(conn, bid),
                }
            )
        return 200, {"books": books}

    if method == "POST" and path == "/api/v1/books":
        filename = str(payload.get("filename", "")).strip()
        b64 = str(payload.get("content_base64", "")).strip()
        if not filename or not b64:
            return 400, {"error": "Both filename and content_base64 are required."}
        try:
            raw = base64.b64decode(b64, validate=True)
            result = ingest_uploaded_book(conn, filename, raw)
            return 201, result
        except (IngestionError, ValueError) as exc:
            return 400, {"error": str(exc)}

    m = re.fullmatch(r"/api/v1/books/(\d+)", path)
    if method == "DELETE" and m:
        book_id = int(m.group(1))
        row = conn.execute("SELECT file_path FROM books WHERE id = ?", (book_id,)).fetchone()
        if not row:
            return 404, {"error": f"Book {book_id} not found."}
        if row["file_path"]:
            p = Path(row["file_path"])
            if p.exists():
                p.unlink()
        conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
        conn.commit()
        return 200, {"deleted": book_id}

    m = re.fullmatch(r"/api/v1/books/(\d+)/read", path)
    if method == "GET" and m:
        book_id = int(m.group(1))
        try:
            return 200, get_book_reader_payload(conn, book_id)
        except ValueError as exc:
            return 404, {"error": str(exc)}

    m = re.fullmatch(r"/api/v1/books/(\d+)/progress", path)
    if method == "POST" and m:
        book_id = int(m.group(1))
        if not conn.execute("SELECT id FROM books WHERE id = ?", (book_id,)).fetchone():
            return 404, {"error": f"Book {book_id} not found."}
        try:
            res = update_progress(
                conn,
                book_id,
                current_pct=payload.get("current_pct"),
                input_mode=str(payload.get("input_mode", "slider")),
                page_num=payload.get("page_num"),
                chunk_id=payload.get("chunk_id"),
            )
            return 200, res
        except ValueError as exc:
            return 400, {"error": str(exc)}

    m = re.fullmatch(r"/api/v1/books/(\d+)/toc", path)
    if method == "PATCH" and m:
        book_id = int(m.group(1))
        try:
            res = update_toc_boundary(
                conn,
                book_id,
                int(payload["chapter_num"]),
                float(payload["new_pct_end"]),
            )
            return 200, res
        except (KeyError, ValueError) as exc:
            return 400, {"error": str(exc)}

    m = re.fullmatch(r"/api/v1/books/(\d+)/query", path)
    if method == "POST" and m:
        book_id = int(m.group(1))
        query_text = str(payload.get("query", "")).strip()
        if not query_text:
            return 400, {"error": "Query text cannot be empty."}
        book = conn.execute("SELECT title, book_hash FROM books WHERE id = ?", (book_id,)).fetchone()
        prog = conn.execute("SELECT current_chapter, current_pct FROM progress_state WHERE book_id = ?", (book_id,)).fetchone()
        if not book or not prog:
            return 404, {"error": f"Book {book_id} not found."}

        current_pct = float(prog["current_pct"])
        current_ch = int(prog["current_chapter"])

        t0 = time.monotonic()
        retrieval = get_bounded_chunks(conn, book_id, current_pct, query_text)
        retrieval_ms = int((time.monotonic() - t0) * 1000)

        recap_style = str(payload.get("recap_style", "takeaways")).strip() or "takeaways"
        synth = synthesize_answer(book["title"], query_text, current_ch, current_pct, retrieval, recap_style=recap_style)
        now = utc_now_iso()
        q_cur = conn.execute(
            """
            INSERT INTO queries (book_id, current_pct, query_text, intent_type, answer_text, citations_json, fallback_used, model_used, latency_ms, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                book_id,
                current_pct,
                query_text,
                retrieval["intent"],
                synth["answer_text"],
                json.dumps(synth["citations"]),
                1 if synth["fallback_used"] else 0,
                synth["model_used"],
                synth["latency_ms"],
                now,
            ),
        )
        query_id = int(q_cur.lastrowid)
        log_event(
            conn,
            "query_synthesized",
            {
                "book_hash": book["book_hash"],
                "current_pct": current_pct,
                "intent_type": retrieval["intent"],
                "model": synth["model_used"],
                "prompt_v": "v2.1-proto",
                "retrieval_ms": retrieval_ms,
                "llm_ms": synth["latency_ms"],
                "cost_usd": synth["cost_usd"],
                "chunks_returned": len(retrieval["chunks"]),
                "max_chunk_pct": retrieval["max_chunk_pct"],
                "fallback_used": synth["fallback_used"],
                "action": "displayed",
                "quality_signal": None,
            },
        )
        conn.commit()
        res_body = {
            "query_id": query_id,
            "book_id": book_id,
            "current_chapter": current_ch,
            "current_pct": current_pct,
            "intent_type": retrieval["intent"],
            "insufficient_within_boundary": retrieval["insufficient_within_boundary"],
            "max_chunk_pct": retrieval["max_chunk_pct"],
            "answer_text": synth["answer_text"],
            "answer_links": synth.get("answer_links", []),
            "citations": synth["citations"],
            "model_used": synth["model_used"],
            "fallback_used": synth["fallback_used"],
            "latency_ms": synth["latency_ms"],
        }
        if "recap_variations" in synth:
            res_body["recap_variations"] = synth["recap_variations"]
        if "recap_variation_links" in synth:
            res_body["recap_variation_links"] = synth["recap_variation_links"]
        if "revision_notes" in synth:
            res_body["revision_notes"] = synth["revision_notes"]
        return 200, res_body

    m = re.fullmatch(r"/api/v1/queries/(\d+)/citation", path)
    if method == "POST" and m:
        qid = int(m.group(1))
        log_event(conn, "citation_expanded", {"query_id": qid, "layer_opened": "layer2_3_drawer"})
        conn.commit()
        return 200, {"logged": True}

    m = re.fullmatch(r"/api/v1/queries/(\d+)/feedback", path)
    if method == "POST" and m:
        qid = int(m.group(1))
        flag_type = str(payload.get("flag_type", "unspecified"))
        log_event(conn, "output_flagged", {"query_id": qid, "flag_type": flag_type})
        conn.commit()
        return 200, {"flagged": flag_type}

    if method == "GET" and path == "/api/v1/telemetry":
        return 200, {"events": list_events(conn, limit=30)}

    return 404, {"error": f"Unknown route: {method} {path}"}


def make_handler(db_path: Path | None = None):
    """Build a request handler bound to db_path."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            clean_path = self.path.split("?")[0]
            if clean_path == "/":
                self._send_html(200, HTML_PAGE)
                return
            m_file = re.fullmatch(r"/api/v1/books/(\d+)/file", clean_path)
            if m_file:
                self._serve_book_file(int(m_file.group(1)))
                return
            self._dispatch("GET")

        def _serve_book_file(self, book_id: int) -> None:
            conn = get_connection(db_path)
            try:
                row = conn.execute("SELECT format, file_path FROM books WHERE id = ?", (book_id,)).fetchone()
            finally:
                conn.close()
            if not row or not row["file_path"] or not Path(row["file_path"]).exists():
                self._send_json(404, {"error": "Original binary file not available for this book."})
                return
            raw = Path(row["file_path"]).read_bytes()
            total = len(raw)
            mime_map = {"pdf": "application/pdf", "epub": "application/epub+zip", "md": "text/markdown", "txt": "text/plain"}
            ctype = mime_map.get(str(row["format"]).lower(), "application/octet-stream")
            range_hdr = self.headers.get("Range", "").strip()
            if range_hdr.startswith("bytes=") and total > 0:
                spec = range_hdr[6:].split(",")[0].strip()
                start_s, _, end_s = spec.partition("-")
                start = int(start_s) if start_s else 0
                end = int(end_s) if end_s else total - 1
                start = max(0, min(start, total - 1))
                end = max(start, min(end, total - 1))
                chunk = raw[start : end + 1]
                self.send_response(206)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
                self.send_header("Content-Length", str(len(chunk)))
                self.send_header("Cache-Control", "private, max-age=3600")
                self.end_headers()
                self.wfile.write(chunk)
                return

            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Disposition", "inline")
            self.send_header("Content-Length", str(total))
            self.send_header("Cache-Control", "private, max-age=3600")
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self) -> None:
            clean_path = self.path.split("?")[0]
            if clean_path == "/api/v1/books/raw":
                self._handle_raw_upload()
                return
            self._dispatch("POST")

        def _handle_raw_upload(self) -> None:
            from urllib.parse import unquote

            length = int(self.headers.get("Content-Length", "0") or 0)
            raw_body = self.rfile.read(length) if length > 0 else b""
            filename = unquote(self.headers.get("X-Filename", "")).strip()
            if not filename or not raw_body:
                self._send_json(400, {"error": "Both X-Filename header and file body are required."})
                return
            conn = get_connection(db_path)
            try:
                res = ingest_uploaded_book(conn, filename, raw_body)
                self._send_json(201, res)
            except (IngestionError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})
            finally:
                conn.close()

        def do_PATCH(self) -> None:
            self._dispatch("PATCH")

        def do_DELETE(self) -> None:
            self._dispatch("DELETE")

        def _dispatch(self, method: str) -> None:
            length = int(self.headers.get("Content-Length", "0") or 0)
            raw_body = self.rfile.read(length) if length > 0 else b""
            body = json.loads(raw_body.decode("utf-8")) if raw_body else {}
            conn = get_connection(db_path)
            try:
                status, payload = handle_api(conn, method, self.path.split("?")[0], body)
            finally:
                conn.close()
            self._send_json(status, payload)

        def _send_html(self, status: int, html: str) -> None:
            data = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format: str, *args: Any) -> None:
            return

    return Handler


def run_server(host: str = "127.0.0.1", port: int = 8765, db_path: Path | None = None, seed: bool = False) -> None:
    """Initialize DB if needed and start local HTTP server."""
    target = init_db(db_path=db_path, seed=seed)
    server = ThreadingHTTPServer((host, port), make_handler(target))
    print(f"Kindle Companion prototype running at http://{host}:{port} (DB: {target})")
    server.serve_forever()
