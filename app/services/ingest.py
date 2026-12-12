"""DRM-free EPUB, searchable PDF, and Markdown/text ingestion with code preservation."""

from __future__ import annotations

import hashlib
import io
import json
import math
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
from app.services.auth import touch_last_read_book
from app.services.notes import build_chapter_revision_notes
from app.services.telemetry import log_event

SUPPORTED_EXTENSIONS = {".epub", ".pdf", ".md", ".txt"}
DRM_EXTENSIONS = {".azw", ".azw3", ".kfx", ".acsm"}
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
BOOK_CATEGORIES = [
    "Programming",
    "Systems & Data",
    "AI & ML",
    "Product & Design",
    "Science & Math",
    "Fiction & Literature",
    "General",
]


def normalize_category(raw: str | None) -> str:
    """Clean custom or preset category labels to <=40 chars, defaulting to General."""
    val = re.sub(r"\s+", " ", (raw or "")).strip()
    if not val or val.lower() == "auto":
        return "General"
    for preset in BOOK_CATEGORIES:
        if val.lower() == preset.lower():
            return preset
    return val[:40]


def infer_book_category(title: str, chapters: list[dict[str, Any]]) -> str:
    """Heuristically assign a sensible shelf category from title + opening text."""
    excerpt = " ".join(
        str(ch["chunks"][0][0]) for ch in chapters[:3] if ch.get("chunks")
    )[:1500]
    blob = f"{title} {excerpt}".lower()
    rules = [
        ("AI & ML", ("machine learning", "deep learning", "neural", "llm", "transformer", "generative ai", "artificial intelligence", "nlp")),
        ("Systems & Data", ("distributed", "database", "storage", "raft", "quorum", "wal", "kernel", "operating system", "architecture", "microservice", "kubernetes")),
        ("Programming", ("python", "javascript", "typescript", "rust", "golang", "java ", "c++", "cookbook", "algorithm", "data structure", "function", "def ", "class ")),
        ("Product & Design", ("product management", "user experience", "design", "usability", "roadmap", "figma", "wireframe")),
        ("Science & Math", ("calculus", "linear algebra", "probability", "statistics", "physics", "biology", "theorem")),
        ("Fiction & Literature", ("novel", "chapter one", "story", "mystery", "fantasy", "fiction")),
    ]
    for cat, kws in rules:
        if any(kw in blob for kw in kws):
            return cat
    return "General"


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


_PDF_CODE_LINE_RE = re.compile(
    r"^(?:>>>|\.\.\.\s|def\s+\w+|class\s+\w+|import\s+\w+|from\s+\S+\s+import\s+|"
    r"if\s+__name__|return\b|yield\b|raise\b|try:|except\b|finally:|with\s+.+\s+as\s+|"
    r"@\w+|#\s|Traceback\s*\(|  File \"<)"
)
_PDF_HEADING_LINE_RE = re.compile(
    r"^(?:Chapter\s+\d+\b.*|CHAPTER\s+\d+\b.*|\d+\.\d+\.?\s+[A-Z].*|Problem|Solution|Discussion|See Also)$"
)
_PDF_PROSE_START_RE = re.compile(r"^[A-Z][a-z]")


def _clean_pdf_title(raw_title: str) -> str:
    """Normalize whitespace and non-breaking spaces in PDF outline titles."""
    return re.sub(r"\s+", " ", str(raw_title or "")).strip()


def _is_pdf_code_line(line: str, in_repl: bool = False) -> bool:
    """Identify code / REPL lines extracted from technical PDFs."""
    s = line.strip()
    if not s:
        return False
    if _PDF_HEADING_LINE_RE.match(s):
        return False
    if _PDF_CODE_LINE_RE.match(s):
        return True
    if line.startswith("    ") and len(s) >= 2:
        return True
    if s.startswith(("{", "}", "];", ");")) or s.endswith((";", "{")):
        return True
    if re.match(r"^[a-zA-Z_][a-zA-Z0-9_,\s*\[\]]{0,32}\s*=\s*[^=]", s) and len(s) < 90:
        return True
    if in_repl:
        # Short REPL outputs (e.g. 'ACME', 2012, [10, 7, 4], deque([...])) stay inside the code block.
        if len(s) < 42 and not (_PDF_PROSE_START_RE.match(s) and s.endswith((".", ":", "?", "‐", "-"))):
            return True
    return False


def _segment_pdf_page(text: str) -> list[tuple[str, bool]]:
    """Split a PDF page's raw lines into clean prose paragraphs and atomic code blocks."""
    lines = text.splitlines()
    segments: list[tuple[str, bool]] = []
    prose_lines: list[str] = []
    code_lines: list[str] = []
    in_repl = False

    def flush_prose() -> None:
        if prose_lines:
            joined = " ".join(prose_lines).strip()
            prose_lines.clear()
            if len(joined) >= 20:
                segments.append((joined, False))

    def flush_code() -> None:
        nonlocal in_repl
        if code_lines:
            block = "\n".join(code_lines).strip()
            code_lines.clear()
            if block:
                segments.append((f"```\n{block}\n```", True))
        in_repl = False

    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            continue
        if _PDF_HEADING_LINE_RE.match(stripped):
            flush_code()
            flush_prose()
            segments.append((stripped, False))
            continue

        if _is_pdf_code_line(line, in_repl=in_repl):
            flush_prose()
            code_lines.append(line)
            if stripped.startswith((">>>", "... ")):
                in_repl = True
            continue

        flush_code()
        if prose_lines and prose_lines[-1].endswith(("‐", "-")) and stripped[0].islower():
            prose_lines[-1] = prose_lines[-1][:-1] + stripped
        else:
            prose_lines.append(stripped)
            if sum(len(x) for x in prose_lines) >= 500 and stripped.endswith((".", "!", "?")):
                flush_prose()

    flush_code()
    flush_prose()
    return segments


def _collect_outline_chapters(reader: PdfReader, total_pages: int) -> list[tuple[str, list[int], list[str]]]:
    """Build (title, page_indices_0idx, subtopics) from PDF bookmarks or headings, excluding TOC/Index."""
    outline = getattr(reader, "outline", None) or []
    entries: list[tuple[str, int, list[str]]] = []

    for idx, item in enumerate(outline):
        if isinstance(item, list):
            continue
        title = _clean_pdf_title(getattr(item, "title", ""))
        if not title:
            continue
        try:
            page_0 = int(reader.get_destination_page_number(item))
        except Exception:
            continue
        subtopics: list[str] = []
        if idx + 1 < len(outline) and isinstance(outline[idx + 1], list):
            for child in outline[idx + 1]:
                if not isinstance(child, list):
                    ct = _clean_pdf_title(getattr(child, "title", ""))
                    if ct:
                        subtopics.append(ct)
        entries.append((title, max(0, min(page_0, total_pages - 1)), subtopics))

    if len(entries) >= 2:
        entries.sort(key=lambda e: e[1])
        raw_ranges: list[tuple[str, list[int], list[str]]] = []
        for i, (title, start_p, subs) in enumerate(entries):
            end_p = entries[i + 1][1] if i + 1 < len(entries) else total_pages
            low = title.lower()
            if end_p <= start_p or "table of contents" in low or low == "index":
                continue
            raw_ranges.append((title, list(range(start_p, end_p)), subs))

        first_real_idx = next(
            (i for i, (t, _, _) in enumerate(raw_ranges) if re.match(r"^(?:chapter|part|\d+\.)", t, re.I)),
            0,
        )
        if first_real_idx >= 2:
            front_subs = [r[0] for r in raw_ranges[:first_real_idx]]
            front_pages = [p for r in raw_ranges[:first_real_idx] for p in r[1]]
            ranges = [("Front Matter & Preface", front_pages, front_subs)] + raw_ranges[first_real_idx:]
        else:
            ranges = raw_ranges
        if ranges:
            return ranges

    # Fallback 1: scan page beginnings for "Chapter N" markers.
    heading_starts: list[tuple[str, int]] = []
    for p_idx, page in enumerate(reader.pages):
        txt = (page.extract_text() or "").strip()
        first_line = _clean_pdf_title(txt.splitlines()[0]) if txt else ""
        if re.match(r"^(?:Chapter|CHAPTER)\s+\d+\b", first_line):
            heading_starts.append((first_line[:90], p_idx))
    if len(heading_starts) >= 2:
        if heading_starts[0][1] > 0:
            heading_starts.insert(0, ("Front Matter", 0))
        return [
            (
                t,
                list(range(sp, heading_starts[i + 1][1] if i + 1 < len(heading_starts) else total_pages)),
                [],
            )
            for i, (t, sp) in enumerate(heading_starts)
            if (heading_starts[i + 1][1] if i + 1 < len(heading_starts) else total_pages) > sp
        ]

    # Fallback 2: balanced page sections (~12 max for huge un-bookmarked PDFs).
    pages_per_section = 1 if total_pages <= 5 else max(5, math.ceil(total_pages / 12))
    out: list[tuple[str, list[int], list[str]]] = []
    for start in range(0, total_pages, pages_per_section):
        end = min(start + pages_per_section, total_pages)
        num = len(out) + 1
        label = f"p. {start + 1}" if start + 1 == end else f"pp. {start + 1}–{end}"
        out.append((f"Section {num} ({label})", list(range(start, end)), []))
    return out


def _parse_pdf_bytes(raw_bytes: bytes, fallback_title: str) -> tuple[str, str, list[dict[str, Any]], int]:
    """Extract searchable PDF chapters (from outline/headings) and code-aware chunks."""
    try:
        reader = PdfReader(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise IngestionError("Unable to parse PDF file: invalid or encrypted stream.") from exc

    if getattr(reader, "is_encrypted", False):
        raise IngestionError("Encrypted/DRM PDF rejected: only unlocked searchable PDFs are supported.")

    meta = getattr(reader, "metadata", None) or {}
    meta_title = _clean_pdf_title(meta.get("/Title", "")) if isinstance(meta, dict) else ""
    meta_author = _clean_pdf_title(meta.get("/Author", "")) if isinstance(meta, dict) else ""
    book_title = meta_title or fallback_title
    book_author = meta_author or "PDF Author"

    page_texts: list[str] = [(page.extract_text() or "").strip() for page in reader.pages]
    total_pages = len(page_texts)
    avg_chars = sum(len(p) for p in page_texts) / max(total_pages, 1)
    if avg_chars < 50:
        raise IngestionError(
            "Scanned or image-only PDF detected (<50 extractable chars/page). Run OCR first or upload DRM-free EPUB."
        )

    chapter_ranges = _collect_outline_chapters(reader, total_pages)
    chapters: list[dict[str, Any]] = []
    for title, page_indices, subtopics in chapter_ranges:
        section_chunks: list[tuple[str, bool, int]] = []
        for p_idx in page_indices:
            txt = page_texts[p_idx]
            if not txt:
                continue
            segs = _segment_pdf_page(txt)
            for c_text, has_code in _chunk_segments(segs or [(txt, False)]):
                section_chunks.append((c_text, has_code, p_idx + 1))
        if section_chunks:
            chapters.append(
                {
                    "chapter_num": len(chapters) + 1,
                    "title": title,
                    "subtopics": subtopics,
                    "chunks": section_chunks,
                }
            )
    return book_title, book_author, chapters, total_pages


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


def _build_chapter_summary(ch: dict[str, Any]) -> str:
    """Create a concise, topic-grounded Static Chapter-Pack summary without code noise."""
    subtopics = [str(s).strip() for s in ch.get("subtopics") or [] if str(s).strip()]
    if subtopics:
        joined = "; ".join(subtopics[:4])
        if len(joined) > 190:
            joined = joined[:187].rsplit(" ", 1)[0] + "..."
        return f"Ch. {ch['chapter_num']} ({ch['title']}): {joined}"

    prose_candidates = [str(item[0]).strip() for item in ch["chunks"] if not bool(item[1]) and len(str(item[0]).strip()) >= 35]
    raw_first = prose_candidates[0] if prose_candidates else str(ch["chunks"][0][0]).replace("```", "").strip()
    clean = re.sub(r"\s+", " ", raw_first).strip()
    sent = re.split(r"(?<=[.!?])\s+", clean)[0]
    words = sent.split()[:24]
    snippet = " ".join(words).rstrip(",;:")
    return f"Ch. {ch['chapter_num']} ({ch['title']}): {snippet}"


def _persist_book_contents(
    conn: sqlite3.Connection,
    book_id: int,
    chapters: list[dict[str, Any]],
) -> tuple[int, int, int, int | None, float]:
    """Insert ordered chapters, chunks, and FTS5 entries for a book."""
    total_chars = sum(len(str(c[0])) for ch in chapters for c in ch["chunks"]) or 1
    total_chunks = sum(len(ch["chunks"]) for ch in chapters)
    code_chunks = sum(1 for ch in chapters for c in ch["chunks"] if bool(c[1]))

    running_chars = 0
    first_chunk_id: int | None = None
    first_chunk_end = 10.0
    for ch in chapters:
        ch_num = ch["chapter_num"]
        ch_start = round((running_chars / total_chars) * 100.0, 2)
        summary = _build_chapter_summary(ch)
        ch_end = ch_start
        ch_records: list[dict[str, Any]] = []
        for idx, item in enumerate(ch["chunks"]):
            text = str(item[0])
            has_code = bool(item[1])
            page_num = int(item[2]) if len(item) > 2 and item[2] is not None else None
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
            ch_records.append(
                {
                    "id": cid,
                    "seq_idx": idx,
                    "page_num": page_num,
                    "progress_pct_end": c_end,
                    "text": text,
                    "has_code": has_code,
                }
            )
        notes_json = json.dumps(build_chapter_revision_notes(ch["title"], ch_records, subtopics=ch.get("subtopics")))
        conn.execute(
            """
            INSERT INTO chapters (book_id, chapter_num, title, progress_pct_start, progress_pct_end, static_summary, revision_notes_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (book_id, ch_num, ch["title"], ch_start, ch_end, summary, notes_json),
        )
    return total_chunks, code_chunks, len(chapters), first_chunk_id, first_chunk_end


def ingest_uploaded_book(
    conn: sqlite3.Connection,
    filename: str,
    raw_bytes: bytes,
    *,
    replace_existing: bool = False,
    category: str | None = None,
    user_id: int | None = None,
) -> dict[str, Any]:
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

    raw_cat = (category or "").strip()
    resolved_category = (
        normalize_category(raw_cat)
        if raw_cat and raw_cat.lower() != "auto"
        else infer_book_category(title, chapters)
    )

    book_hash = hashlib.sha256(raw_bytes).hexdigest()[:16]
    existing = conn.execute(
        "SELECT id, title, category FROM books WHERE book_hash = ? AND COALESCE(user_id, 0) = COALESCE(?, 0)",
        (book_hash, user_id),
    ).fetchone()
    if existing and not replace_existing:
        touch_last_read_book(conn, user_id, int(existing["id"]))
        conn.commit()
        return {
            "book_id": int(existing["id"]),
            "title": existing["title"],
            "category": existing["category"] or resolved_category,
            "duplicate": True,
        }

    now = utc_now_iso()

    # Persist original DRM-free file next to DB for native PDF reading / resumption.
    db_file = conn.execute("PRAGMA database_list").fetchone()["file"]
    saved_file_path: str | None = None
    if db_file:
        uploads_dir = Path(db_file).parent / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        owner_tag = f"u{user_id}_" if user_id is not None else ""
        target_file = uploads_dir / f"{owner_tag}{book_hash}{ext}"
        target_file.write_bytes(raw_bytes)
        saved_file_path = str(target_file)

    if existing and replace_existing:
        book_id = int(existing["id"])
        conn.execute("DELETE FROM chapters WHERE book_id = ?", (book_id,))
        conn.execute("DELETE FROM chunks WHERE book_id = ?", (book_id,))
        total_chunks, code_chunks, ch_count, first_chunk_id, first_chunk_end = _persist_book_contents(
            conn, book_id, chapters
        )
        conn.execute(
            "UPDATE books SET title = ?, author = ?, category = ?, total_chunks = ?, total_pages = ?, file_path = COALESCE(?, file_path) WHERE id = ?",
            (title, author, resolved_category, total_chunks, total_pages, saved_file_path, book_id),
        )
        conn.execute(
            "UPDATE progress_state SET current_chapter = 1, current_pct = ?, last_chunk_id = ?, last_page_num = 1, last_session_at = ?, updated_at = ? WHERE book_id = ?",
            (first_chunk_end, first_chunk_id, now, now, book_id),
        )
    else:
        cur = conn.execute(
            """
            INSERT INTO books (title, author, format, book_hash, category, user_id, total_chunks, total_pages, file_path, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (title, author, ext.lstrip("."), book_hash, resolved_category, user_id, 0, total_pages, saved_file_path, now),
        )
        book_id = int(cur.lastrowid)
        total_chunks, code_chunks, ch_count, first_chunk_id, first_chunk_end = _persist_book_contents(
            conn, book_id, chapters
        )
        conn.execute("UPDATE books SET total_chunks = ? WHERE id = ?", (total_chunks, book_id))
        conn.execute(
            """
            INSERT INTO progress_state (book_id, current_chapter, current_pct, last_chunk_id, last_page_num, last_session_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (book_id, 1, first_chunk_end, first_chunk_id, 1, now, now),
        )

    touch_last_read_book(conn, user_id, book_id)
    ingest_ms = int((time.monotonic() - t0) * 1000)
    log_event(
        conn,
        "book_imported",
        {
            "book_hash": book_hash,
            "file_type": ext.lstrip("."),
            "category": resolved_category,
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
        "category": resolved_category,
        "format": ext.lstrip("."),
        "chapters": ch_count,
        "total_chunks": total_chunks,
        "total_pages": total_pages,
        "duplicate": False,
    }
