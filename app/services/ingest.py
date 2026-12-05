"""DRM-free EPUB, searchable PDF, and Markdown/text ingestion with code preservation."""

from __future__ import annotations

import hashlib
import io
import re
import sqlite3
import time
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from pypdf import PdfReader

from app.db import utc_now_iso
from app.services.telemetry import log_event

SUPPORTED_EXTENSIONS = {".epub", ".pdf", ".md", ".txt"}
DRM_EXTENSIONS = {".azw", ".azw3", ".kfx", ".acsm"}
MAX_UPLOAD_BYTES = 50 * 1024 * 1024


class IngestionError(ValueError):
    """Raised when an uploaded book violates DRM, format, or OCR-text gates."""


class _XHTMLChunkExtractor(HTMLParser):
    """Extract clean prose and atomic <pre><code> blocks from XHTML files."""

    def __init__(self) -> None:
        super().__init__()
        self._in_ignored = False
        self._in_pre = False
        self._heading_level = 0
        self._buf: list[str] = []
        self.title: str | None = None
        self.segments: list[tuple[str, bool]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in {"script", "style"}:
            self._in_ignored = True
        elif t == "pre":
            self._flush_prose()
            self._in_pre = True
        elif t in {"h1", "h2"} and not self._in_pre:
            self._flush_prose()
            self._heading_level = 1
        elif t in {"p", "li", "div", "br"} and not self._in_pre:
            self._buf.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in {"script", "style"}:
            self._in_ignored = False
        elif t == "pre" and self._in_pre:
            code_text = "".join(self._buf).strip()
            self._buf.clear()
            self._in_pre = False
            if code_text:
                self.segments.append((f"```\n{code_text}\n```", True))
        elif t in {"h1", "h2"} and self._heading_level:
            heading = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            self._buf.clear()
            self._heading_level = 0
            if heading and not self.title:
                self.title = heading
            if heading:
                self.segments.append((heading, False))
        elif t in {"p", "li"} and not self._in_pre:
            self._flush_prose()

    def handle_data(self, data: str) -> None:
        if not self._in_ignored:
            self._buf.append(data)

    def close(self) -> None:
        super().close()
        if self._in_pre:
            code_text = "".join(self._buf).strip()
            self._buf.clear()
            if code_text:
                self.segments.append((f"```\n{code_text}\n```", True))
        else:
            self._flush_prose()

    def _flush_prose(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
        self._buf.clear()
        if len(text) >= 25:
            self.segments.append((text, False))


def _chunk_segments(segments: list[tuple[str, bool]], target_chars: int = 750) -> list[tuple[str, bool]]:
    """Group prose up to target_chars while keeping code blocks strictly atomic."""
    chunks: list[tuple[str, bool]] = []
    prose_buf: list[str] = []
    prose_len = 0

    def flush_prose() -> None:
        nonlocal prose_len
        if prose_buf:
            chunks.append((" ".join(prose_buf), False))
            prose_buf.clear()
            prose_len = 0

    for text, has_code in segments:
        if has_code:
            flush_prose()
            chunks.append((text, True))
        elif prose_len + len(text) > target_chars and prose_buf:
            flush_prose()
            prose_buf.append(text)
            prose_len = len(text)
        else:
            prose_buf.append(text)
            prose_len += len(text)
    flush_prose()
    return chunks


def _parse_epub_bytes(raw_bytes: bytes, fallback_title: str) -> tuple[str, str, list[dict[str, Any]]]:
    """Validate DRM-free EPUB zip archive and extract ordered chapters + chunks."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile as exc:
        raise IngestionError("Corrupted EPUB archive: unable to open ZIP container.") from exc

    with zf:
        names = zf.namelist()
        if "META-INF/encryption.xml" in names:
            enc_xml = zf.read("META-INF/encryption.xml").decode("utf-8", errors="ignore")
            if "EncryptedData" in enc_xml and "http://www.w3.org/2001/04/xmlenc" in enc_xml:
                raise IngestionError(
                    "DRM-protected EPUB rejected: only DRM-free EPUBs are supported."
                )

        title = fallback_title
        author = "Technical Author"
        spine_files: list[str] = []

        if "META-INF/container.xml" in names:
            c_root = ET.fromstring(zf.read("META-INF/container.xml"))
            rootfile = c_root.find(".//{*}rootfile")
            if rootfile is not None and rootfile.attrib.get("full-path"):
                opf_path = rootfile.attrib["full-path"]
                opf_dir = str(Path(opf_path).parent)
                opf_root = ET.fromstring(zf.read(opf_path))
                t_el = opf_root.find(".//{*}title")
                a_el = opf_root.find(".//{*}creator")
                if t_el is not None and t_el.text:
                    title = t_el.text.strip()
                if a_el is not None and a_el.text:
                    author = a_el.text.strip()
                manifest = {
                    el.attrib["id"]: el.attrib["href"]
                    for el in opf_root.findall(".//{*}item")
                    if "id" in el.attrib and "href" in el.attrib
                }
                for itemref in opf_root.findall(".//{*}itemref"):
                    idref = itemref.attrib.get("idref")
                    if idref and idref in manifest:
                        rel = manifest[idref]
                        full = f"{opf_dir}/{rel}" if opf_dir not in {"", "."} else rel
                        if full in names:
                            spine_files.append(full)

        if not spine_files:
            spine_files = sorted(n for n in names if n.lower().endswith((".xhtml", ".html", ".htm")))

        chapters: list[dict[str, Any]] = []
        for fname in spine_files:
            html_str = zf.read(fname).decode("utf-8", errors="ignore")
            parser = _XHTMLChunkExtractor()
            parser.feed(html_str)
            parser.close()
            chunks = _chunk_segments(parser.segments)
            if chunks:
                ch_num = len(chapters) + 1
                chapters.append(
                    {
                        "chapter_num": ch_num,
                        "title": parser.title or f"Chapter {ch_num}",
                        "chunks": chunks,
                    }
                )

        if not chapters:
            raise IngestionError("No readable HTML chapters found inside EPUB.")
        return title, author, chapters


def _parse_pdf_bytes(raw_bytes: bytes, fallback_title: str) -> tuple[str, str, list[dict[str, Any]], int]:
    """Extract searchable PDF pages with per-chunk page numbers and reject scanned PDFs."""
    try:
        reader = PdfReader(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise IngestionError("Unable to parse PDF file: invalid or encrypted stream.") from exc

    if getattr(reader, "is_encrypted", False):
        raise IngestionError("Encrypted/DRM PDF rejected: only unlocked searchable PDFs are supported.")

    page_texts: list[str] = []
    for page in reader.pages:
        page_texts.append((page.extract_text() or "").strip())

    total_pages = len(page_texts)
    total_chars = sum(len(p) for p in page_texts)
    avg_chars = total_chars / max(total_pages, 1)
    if avg_chars < 50:
        raise IngestionError(
            "Scanned or image-only PDF detected (<50 extractable chars/page). Run OCR first or upload DRM-free EPUB."
        )

    chapters: list[dict[str, Any]] = []
    pages_per_section = 1 if total_pages <= 5 else 5
    for start in range(0, total_pages, pages_per_section):
        end = min(start + pages_per_section, total_pages)
        section_chunks: list[tuple[str, bool, int]] = []
        for p_idx in range(start, end):
            txt = page_texts[p_idx]
            if not txt:
                continue
            paras = [
                (p.strip(), "def " in p or "{" in p)
                for p in re.split(r"\n{2,}", txt)
                if len(p.strip()) >= 25
            ]
            for c_text, has_code in _chunk_segments(paras or [(txt, False)]):
                section_chunks.append((c_text, has_code, p_idx + 1))
        if section_chunks:
            ch_num = len(chapters) + 1
            page_label = f"p. {start + 1}" if start + 1 == end else f"pp. {start + 1}–{end}"
            chapters.append(
                {
                    "chapter_num": ch_num,
                    "title": f"Section {ch_num} ({page_label})",
                    "chunks": section_chunks,
                }
            )
    return fallback_title, "PDF Author", chapters, total_pages


def _parse_text_bytes(raw_bytes: bytes, fallback_title: str) -> tuple[str, str, list[dict[str, Any]]]:
    """Parse plain UTF-8 Markdown or text notes split on level-1/2 headings."""
    content = raw_bytes.decode("utf-8", errors="replace").strip()
    if len(content) < 40:
        raise IngestionError("Uploaded text/Markdown file is empty or too short (<40 chars).")

    sections = re.split(r"(?m)(?=^#{1,2}\s+)", content)
    chapters: list[dict[str, Any]] = []
    for sec in sections:
        sec = sec.strip()
        if len(sec) < 30:
            continue
        lines = sec.splitlines()
        heading = lines[0].lstrip("# ").strip() if lines[0].startswith("#") else f"Section {len(chapters) + 1}"
        body = "\n".join(lines[1:] if lines[0].startswith("#") else lines).strip()
        chunks = _chunk_segments([(p.strip(), "```" in p) for p in re.split(r"\n{2,}", body) if p.strip()])
        if chunks:
            chapters.append({"chapter_num": len(chapters) + 1, "title": heading, "chunks": chunks})
    if not chapters:
        chapters.append({"chapter_num": 1, "title": "Section 1", "chunks": [(content, False)]})
    return fallback_title, "Local Notes", chapters


def ingest_uploaded_book(conn: sqlite3.Connection, filename: str, raw_bytes: bytes) -> dict[str, Any]:
    """Validate, parse, chunk, progress-stamp, and persist a DRM-free book."""
    t0 = time.monotonic()
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise IngestionError("File exceeds 50 MB prototype limit.")
    ext = Path(filename).suffix.lower()
    if ext in DRM_EXTENSIONS:
        raise IngestionError(
            f"Unsupported DRM format ({ext}). Only DRM-free EPUB/PDF/Markdown files are allowed."
        )
    if ext not in SUPPORTED_EXTENSIONS:
        raise IngestionError(f"Unsupported format ({ext}). Upload .epub, .pdf, .md, or .txt.")

    stem = Path(filename).stem.replace("_", " ").strip() or "Untitled Book"
    total_pages = 0
    if ext == ".epub":
        title, author, chapters = _parse_epub_bytes(raw_bytes, stem)
    elif ext == ".pdf":
        title, author, chapters, total_pages = _parse_pdf_bytes(raw_bytes, stem)
    else:
        title, author, chapters = _parse_text_bytes(raw_bytes, stem)

    book_hash = hashlib.sha256(raw_bytes).hexdigest()[:16]
    existing = conn.execute("SELECT id, title FROM books WHERE book_hash = ?", (book_hash,)).fetchone()
    if existing:
        return {"book_id": int(existing["id"]), "title": existing["title"], "duplicate": True}

    def _unpack(item: tuple[Any, ...]) -> tuple[str, bool, int | None]:
        return (item[0], bool(item[1]), int(item[2]) if len(item) > 2 else None)

    total_chars = sum(len(_unpack(c)[0]) for ch in chapters for c in ch["chunks"]) or 1
    total_chunks = sum(len(ch["chunks"]) for ch in chapters)
    code_chunks = sum(1 for ch in chapters for c in ch["chunks"] if _unpack(c)[1])
    now = utc_now_iso()

    # Persist original DRM-free file next to DB for native PDF reading / resumption.
    db_file = conn.execute("PRAGMA database_list").fetchone()["file"]
    saved_file_path: str | None = None
    if db_file:
        uploads_dir = Path(db_file).parent / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        target_file = uploads_dir / f"{book_hash}{ext}"
        target_file.write_bytes(raw_bytes)
        saved_file_path = str(target_file)

    cur = conn.execute(
        """
        INSERT INTO books (title, author, format, book_hash, total_chunks, total_pages, file_path, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (title, author, ext.lstrip("."), book_hash, total_chunks, total_pages, saved_file_path, now),
    )
    book_id = int(cur.lastrowid)

    running_chars = 0
    first_chunk_id: int | None = None
    first_chunk_end = 10.0
    for ch in chapters:
        ch_num = ch["chapter_num"]
        ch_start = round((running_chars / total_chars) * 100.0, 2)
        first_chunk = _unpack(ch["chunks"][0])[0].replace("```", "").strip().split(".")[0]
        summary = f"Ch. {ch_num} ({ch['title']}): {first_chunk[:180]}."
        ch_end = ch_start
        for idx, item in enumerate(ch["chunks"]):
            text, has_code, page_num = _unpack(item)
            c_start = round((running_chars / total_chars) * 100.0, 2)
            running_chars += len(text)
            c_end = round((running_chars / total_chars) * 100.0, 2)
            ch_end = c_end
            c_cur = conn.execute(
                """
                INSERT INTO chunks (book_id, chapter_num, seq_idx, page_num, progress_pct_start, progress_pct_end, text, has_code)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (book_id, ch_num, idx, page_num, c_start, c_end, text, 1 if has_code else 0),
            )
            cid = int(c_cur.lastrowid)
            if first_chunk_id is None:
                first_chunk_id = cid
                first_chunk_end = round(max(1.0, c_end), 1)
            conn.execute("INSERT INTO chunks_fts (rowid, text) VALUES (?, ?)", (cid, text))
        conn.execute(
            """
            INSERT INTO chapters (book_id, chapter_num, title, progress_pct_start, progress_pct_end, static_summary)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (book_id, ch_num, ch["title"], ch_start, ch_end, summary),
        )

    conn.execute(
        """
        INSERT INTO progress_state (book_id, current_chapter, current_pct, last_chunk_id, last_page_num, last_session_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (book_id, 1, first_chunk_end, first_chunk_id, 1, now, now),
    )
    ingest_ms = int((time.monotonic() - t0) * 1000)
    log_event(
        conn,
        "book_imported",
        {
            "book_hash": book_hash,
            "file_type": ext.lstrip("."),
            "ingest_ms": ingest_ms,
            "chunk_count": total_chunks,
            "total_pages": total_pages,
            "code_block_pct": round((code_chunks / max(total_chunks, 1)) * 100.0, 1),
            "drm_blocked": False,
        },
    )
    conn.commit()
    return {
        "book_id": book_id,
        "title": title,
        "format": ext.lstrip("."),
        "chapters": len(chapters),
        "total_chunks": total_chunks,
        "total_pages": total_pages,
        "duplicate": False,
    }
