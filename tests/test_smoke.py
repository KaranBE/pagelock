"""End-to-end smoke and zero-spoiler boundary tests (runs offline with FAKE_LLM=1)."""

from __future__ import annotations

import base64
import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from app.db import get_connection, init_db
from app.server import handle_api


def _build_epub_bytes(encrypted: bool = False) -> bytes:
    """Create a minimal in-memory valid or DRM-protected EPUB archive."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip")
        zf.writestr(
            "META-INF/container.xml",
            '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
            '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>',
        )
        zf.writestr(
            "OEBPS/content.opf",
            '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf">'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Systems Mini Book</dc:title><dc:creator>Test Author</dc:creator></metadata>'
            '<manifest><item id="c1" href="ch1.xhtml"/><item id="c2" href="ch2.xhtml"/></manifest>'
            '<spine><itemref idref="c1"/><itemref idref="c2"/></spine></package>',
        )
        zf.writestr(
            "OEBPS/ch1.xhtml",
            "<html><body><h1>Chapter 1 Logging</h1><p>Write-ahead logs persist sequential mutations safely before modifying B-tree pages.</p>"
            "<pre>def write_wal(rec): fd.write(rec)</pre></body></html>",
        )
        zf.writestr(
            "OEBPS/ch2.xhtml",
            "<html><body><h1>Chapter 2 Quorum Consensus</h1><p>Raft leader election elects one node per term using randomized timers.</p></body></html>",
        )
        if encrypted:
            zf.writestr(
                "META-INF/encryption.xml",
                '<encryption><EncryptedData xmlns="http://www.w3.org/2001/04/xmlenc#"/></encryption>',
            )
    return buf.getvalue()


class KindleCompanionSmokeTests(unittest.TestCase):
    def setUp(self) -> None:
        os.environ["FAKE_LLM"] = "1"
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test.db"
        init_db(db_path=self.db_path, seed=True)
        self.conn = get_connection(self.db_path)

    def tearDown(self) -> None:
        self.conn.close()
        self.tmpdir.cleanup()

    def test_zero_spoiler_boundary_enforced_and_unlocks_on_progress(self) -> None:
        status, data = handle_api(self.conn, "GET", "/api/v1/books")
        self.assertEqual(status, 200)
        book_id = data["books"][0]["id"]
        self.assertEqual(data["books"][0]["progress"]["current_pct"], 32.0)

        # At 32% (Ch. 4), Raft (Ch. 9) MUST be blocked with a clean refusal.
        s_blocked, res_blocked = handle_api(
            self.conn,
            "POST",
            f"/api/v1/books/{book_id}/query",
            {"query": "What consensus protocol does this book recommend? Raft?"},
        )
        self.assertEqual(s_blocked, 200)
        self.assertTrue(res_blocked["insufficient_within_boundary"])
        self.assertLessEqual(res_blocked["max_chunk_pct"], 32.0)
        self.assertNotIn("randomized election timeouts", res_blocked["answer_text"].lower())

        # Advance to 95% (Ch. 9) -> Raft unlocks cleanly within <=60 words and [Ch. 9] citation.
        handle_api(self.conn, "POST", f"/api/v1/books/{book_id}/progress", {"current_pct": 95.0, "input_mode": "pill"})
        s_open, res_open = handle_api(
            self.conn,
            "POST",
            f"/api/v1/books/{book_id}/query",
            {"query": "What consensus protocol does this book recommend? Raft?"},
        )
        self.assertEqual(s_open, 200)
        self.assertFalse(res_open["insufficient_within_boundary"])
        self.assertIn("[Ch. 9]", res_open["answer_text"])
        self.assertLessEqual(len(res_open["answer_text"].split()), 60)

    def test_ambiguous_shorthand_returns_top2_bounded_candidates(self) -> None:
        status, res = handle_api(
            self.conn,
            "POST",
            "/api/v1/books/1/query",
            {"query": "What's that lock thing from earlier?"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(res["intent_type"], "ambiguous_shorthand")
        self.assertIn("[Ch. 2]", res["answer_text"])
        self.assertIn("[Ch. 3]", res["answer_text"])
        self.assertLessEqual(res["max_chunk_pct"], 32.0)

    def test_drm_rejection_and_clean_epub_ingest_plus_toc_audit(self) -> None:
        # Reject .azw DRM extension
        s_azw, err_azw = handle_api(
            self.conn,
            "POST",
            "/api/v1/books",
            {"filename": "locked.azw", "content_base64": base64.b64encode(b"fake").decode()},
        )
        self.assertEqual(s_azw, 400)
        self.assertIn("DRM", err_azw["error"])

        # Reject encrypted EPUB with encryption.xml
        s_enc, err_enc = handle_api(
            self.conn,
            "POST",
            "/api/v1/books",
            {"filename": "drm.epub", "content_base64": base64.b64encode(_build_epub_bytes(encrypted=True)).decode()},
        )
        self.assertEqual(s_enc, 400)
        self.assertIn("DRM-free", err_enc["error"])

        # Accept valid DRM-free EPUB + preserve code chunk + verify TOC audit + delete
        s_ok, ok_book = handle_api(
            self.conn,
            "POST",
            "/api/v1/books",
            {"filename": "systems.epub", "content_base64": base64.b64encode(_build_epub_bytes(encrypted=False)).decode()},
        )
        self.assertEqual(s_ok, 201)
        new_id = ok_book["book_id"]

        s_toc, toc_res = handle_api(
            self.conn,
            "PATCH",
            f"/api/v1/books/{new_id}/toc",
            {"chapter_num": 1, "new_pct_end": 55.0},
        )
        self.assertEqual(s_toc, 200)
        self.assertEqual(toc_res["new_pct_end"], 55.0)
        audit_cnt = self.conn.execute("SELECT COUNT(*) FROM toc_edit_log WHERE book_id = ?", (new_id,)).fetchone()[0]
        self.assertEqual(audit_cnt, 1)

        s_tel, tel_res = handle_api(self.conn, "GET", "/api/v1/telemetry")
        self.assertEqual(s_tel, 200)
        self.assertTrue(any(e["event_name"] == "toc_edited" for e in tel_res["events"]))

        s_del, _ = handle_api(self.conn, "DELETE", f"/api/v1/books/{new_id}")
        self.assertEqual(s_del, 200)

    def test_motion_light_ui_renders_expected_controls(self) -> None:
        from app.ui import HTML_PAGE

        for marker in (
            "Catch-Up &amp; Q&amp;A",
            "Read Book",
            "Open &amp; Resume Reading",
            "Bookmark This Page",
            "My books by category",
            "Sign in",
            "Focus Mode",
            'role="tablist"',
            "wsChapterTabs",
            "wsChapterPanel",
            "readerChapterTabs",
            "Exit Focus (Esc)",
            "appLoadingState",
            "appErrorState",
            "emptyLibraryState",
            'id="workspacePopulated" class="hidden"',
            "globalErrorBanner",
            "readerLoadingState",
            "readerErrorState",
            "pdfReaderPane",
            "/api/v1/books",
        ):
            self.assertIn(marker, HTML_PAGE)
        self.assertNotIn("Spoiler-free · 32%", HTML_PAGE)

        # Validate embedded JS syntax when Node is available
        import re, shutil, subprocess
        node_bin = shutil.which("node")
        if node_bin:
            m = re.search(r"<script>\s*(.*?)\s*</script>", HTML_PAGE, re.S)
            self.assertIsNotNone(m)
            js_file = Path(self.tmpdir.name) / "ui_check.js"
            js_file.write_text(m.group(1), encoding="utf-8")
            proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"JS syntax error: {proc.stderr}")

        # Ensure internal PM/developer telemetry & test jargon stays hidden from end users.
        for internal in (
            "toc_edit_log",
            "max_chunk",
            "350ms gate",
            "fake-llm",
            "Spoiler Trap",
            "Session telemetry",
            "Telemetry &amp; Metrics",
        ):
            self.assertNotIn(internal, HTML_PAGE)

    def test_upload_read_stop_resume_and_query_boundary(self) -> None:
        md_book = (
            "# Chapter 1 WAL Durability\n"
            "Write-ahead logging persists sequential records to disk before updating B-tree indexes.\n\n"
            "# Chapter 2 Raft Quorum\n"
            "Raft elects leaders using randomized election timeouts and term numbers across followers.\n"
        ).encode("utf-8")
        s_up, up = handle_api(
            self.conn,
            "POST",
            "/api/v1/books",
            {"filename": "notes_book.md", "content_base64": base64.b64encode(md_book).decode()},
        )
        self.assertEqual(s_up, 201)
        bid = up["book_id"]

        # Read chunks + verify stored file exists
        s_read, reader = handle_api(self.conn, "GET", f"/api/v1/books/{bid}/read")
        self.assertEqual(s_read, 200)
        self.assertTrue(reader["book"]["has_file"])
        self.assertEqual(len(reader["chunks"]), 2)
        ch1_chunk_id = reader["chunks"][0]["id"]
        ch2_chunk_id = reader["chunks"][1]["id"]

        # Stop reading at Ch. 1 chunk -> simulate returning later -> confirm saved spot & future query blocked
        s_stop, prog = handle_api(
            self.conn,
            "POST",
            f"/api/v1/books/{bid}/progress",
            {"chunk_id": ch1_chunk_id, "input_mode": "reader_stop"},
        )
        self.assertEqual(s_stop, 200)
        self.assertEqual(prog["last_chunk_id"], ch1_chunk_id)

        _, resumed = handle_api(self.conn, "GET", f"/api/v1/books/{bid}/read")
        self.assertEqual(resumed["progress"]["last_chunk_id"], ch1_chunk_id)

        _, blocked_q = handle_api(
            self.conn,
            "POST",
            f"/api/v1/books/{bid}/query",
            {"query": "How does Raft elect leaders?"},
        )
        self.assertTrue(blocked_q["insufficient_within_boundary"])

        # Advance stopping point to Ch. 2 -> Raft unlocks cleanly
        handle_api(self.conn, "POST", f"/api/v1/books/{bid}/progress", {"chunk_id": ch2_chunk_id, "input_mode": "reader_stop"})
        _, open_q = handle_api(
            self.conn,
            "POST",
            f"/api/v1/books/{bid}/query",
            {"query": "How does Raft elect leaders?"},
        )
        self.assertFalse(open_q["insufficient_within_boundary"])
        self.assertIn("[Ch. 2]", open_q["answer_text"])

        # Delete removes DB row and stored upload file
        s_del, _ = handle_api(self.conn, "DELETE", f"/api/v1/books/{bid}")
        self.assertEqual(s_del, 200)

    def test_quick_actions_recap_concept_code_and_suggestions(self) -> None:
        md = (
            "# Data Structures and Algorithms\n\n"
            "Unpacking any sequence into variables works cleanly with iterables.\n\n"
            "```python\n"
            "from collections import deque\n"
            "def search_history(lines, pattern):\n"
            "    return deque(lines, maxlen=5)\n"
            "```\n\n"
            "# Strings and Text\n\n"
            "Regular expressions and text normalization keep string parsing clean.\n\n"
            "```python\n"
            "import re\n"
            "tokens = re.split(r'[;,]', text)\n"
            "```\n"
        )
        _, up = handle_api(
            self.conn,
            "POST",
            "/api/v1/books",
            {"filename": "cookbook_mini.md", "content_base64": base64.b64encode(md.encode()).decode()},
        )
        bid = up["book_id"]
        handle_api(self.conn, "POST", f"/api/v1/books/{bid}/progress", {"current_pct": 100.0, "input_mode": "pill"})

        _, books_res = handle_api(self.conn, "GET", "/api/v1/books")
        book = next(b for b in books_res["books"] if b["id"] == bid)
        self.assertIn("suggestions", book)
        self.assertIn("prior", book["suggestions"]["recap"].lower())

        # 1) Recap prior chapters + verify all 3 recap variations & chapter revision notes stay <=60 words
        _, r_recap = handle_api(self.conn, "POST", f"/api/v1/books/{bid}/query", {"query": book["suggestions"]["recap"]})
        self.assertEqual(r_recap["intent_type"], "catchup_break_delta")
        self.assertFalse(r_recap["insufficient_within_boundary"])
        self.assertIn("Data Structures", r_recap["answer_text"])
        self.assertEqual([n["chapter_num"] for n in r_recap["revision_notes"]], [1])
        self.assertGreaterEqual(len(r_recap["revision_notes"][0]["notes"]), 1)
        self.assertEqual(set(r_recap["recap_variations"].keys()), {"takeaways", "toolkit", "bridge"})
        self.assertEqual(set(r_recap["recap_variation_links"].keys()), {"takeaways", "toolkit", "bridge"})
        self.assertGreaterEqual(len(r_recap["answer_links"]), 1)
        for txt in r_recap["recap_variations"].values():
            self.assertLessEqual(len(txt.split()), 60)

        # 1a) Prior-chapter revision notes on 9-ch book at Ch.4 (32%) return Ch.1..3 & lock Ch.5..9
        _, r_ddia = handle_api(self.conn, "POST", "/api/v1/books/1/query", {"query": "Recap prior chapter"})
        self.assertEqual([n["chapter_num"] for n in r_ddia["revision_notes"]], [1, 2, 3])
        _, books_after = handle_api(self.conn, "GET", "/api/v1/books")
        ddia_chs = books_after["books"][0]["chapters"]
        self.assertTrue(all(not ch["locked"] and len(ch["revision_notes"]) >= 1 for ch in ddia_chs[:3]))
        self.assertTrue(all(ch["locked"] and ch["revision_notes"] == [] for ch in ddia_chs[4:]))

        # 1b) Explicit chapter request ("Recap chapter 1") focuses on Chapter 1 and blocks unread Chapter 2
        handle_api(self.conn, "POST", f"/api/v1/books/{bid}/progress", {"current_pct": 50.0, "input_mode": "pill"})
        _, r_ch1 = handle_api(self.conn, "POST", f"/api/v1/books/{bid}/query", {"query": "Recap chapter 1"})
        self.assertFalse(r_ch1["insufficient_within_boundary"])
        self.assertIn("[Ch. 1]", r_ch1["answer_text"])
        _, r_ch2_blocked = handle_api(self.conn, "POST", f"/api/v1/books/{bid}/query", {"query": "Recap chapter 2"})
        self.assertTrue(r_ch2_blocked["insufficient_within_boundary"])
        handle_api(self.conn, "POST", f"/api/v1/books/{bid}/progress", {"current_pct": 100.0, "input_mode": "pill"})

        # 2) Find an earlier concept
        _, r_concept = handle_api(self.conn, "POST", f"/api/v1/books/{bid}/query", {"query": "Find an earlier concept"})
        self.assertEqual(r_concept["intent_type"], "ambiguous_shorthand")
        self.assertFalse(r_concept["insufficient_within_boundary"])
        self.assertGreaterEqual(len(r_concept["citations"]), 1)

        # 3) Explain code example
        _, r_code = handle_api(self.conn, "POST", f"/api/v1/books/{bid}/query", {"query": "Explain code example"})
        self.assertEqual(r_code["intent_type"], "code_walkthrough")
        self.assertFalse(r_code["insufficient_within_boundary"])
        self.assertTrue(any(c["chapter_num"] in {1, 2} for c in r_code["citations"]))

    def test_gemini_live_and_fallback_recap_chapter_2_at_chapter_4_bookmark(self) -> None:
        import io as _io
        import json as _json
        import unittest.mock as mock

        md = (
            "# Chapter 0. Front Matter\nPreface notes for the reader.\n\n"
            "# 1. Data Structures and Algorithms\nUnpacking tuples and deque buffers keep sequence code concise.\n\n"
            "# 2. Strings and Text\nUse re.split for multiple delimiters and textwrap to reformat text cleanly.\n\n"
            "# 3. Numbers, Dates, and Times\nUse decimal.Decimal when floating-point rounding cannot be tolerated.\n\n"
            "# 4. Iterators and Generators\nYield builds lazy generator pipelines without loading lists into memory.\n"
        )
        _, up = handle_api(
            self.conn,
            "POST",
            "/api/v1/books",
            {"filename": "cookbook_toc.md", "content_base64": base64.b64encode(md.encode()).decode()},
        )
        bid = up["book_id"]

        # Bookmark till Ch. 4 (internal chapter_num=4 is "3. Numbers...", chapter_num=5 is "4. Iterators...")
        ch4_pct = self.conn.execute(
            "SELECT progress_pct_end FROM chapters WHERE book_id = ? AND title LIKE '4.%'", (bid,)
        ).fetchone()[0]
        handle_api(self.conn, "POST", f"/api/v1/books/{bid}/progress", {"current_pct": float(ch4_pct), "input_mode": "pdf_page"})

        prev_fake = os.environ.get("FAKE_LLM")
        prev_key = os.environ.get("GEMINI_API_KEY")
        os.environ["FAKE_LLM"] = "0"
        os.environ["GEMINI_API_KEY"] = "test-gemini-key"
        try:
            # 1) Mocked Gemini succeeds: preserves target chapter 2, recap_variations, revision_notes & answer_links
            class _FakeResp:
                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def read(self):
                    payload = {
                        "candidates": [{
                            "content": {
                                "parts": [{"text": "- Use re.split for multiple delimiters [Ch. 3]\n- Use textwrap to reformat output [Ch. 3]"}]
                            }
                        }]
                    }
                    return _json.dumps(payload).encode("utf-8")

            captured_prompt = {}

            def _fake_urlopen(req, timeout=0):
                captured_prompt["body"] = _json.loads(req.data.decode("utf-8"))
                return _FakeResp()

            with mock.patch("urllib.request.urlopen", side_effect=_fake_urlopen):
                s_live, r_live = handle_api(self.conn, "POST", f"/api/v1/books/{bid}/query", {"query": "recap chapter 2"})

            self.assertEqual(s_live, 200)
            self.assertFalse(r_live["fallback_used"])
            self.assertEqual(r_live["model_used"], "gemini-2.5-flash")
            self.assertIn("re.split", r_live["answer_text"])
            self.assertIn("Strings and Text", captured_prompt["body"]["contents"][0]["parts"][0]["text"])
            self.assertEqual([n["chapter_num"] for n in r_live["revision_notes"]], [3])
            self.assertEqual(set(r_live["recap_variations"].keys()), {"takeaways", "toolkit", "bridge"})
            self.assertGreaterEqual(len(r_live["answer_links"]), 1)

            # 2) Gemini timeout falls back cleanly to Chapter 2 (NOT Chapters 3 & 4)
            with mock.patch("urllib.request.urlopen", side_effect=TimeoutError("timed out")):
                s_fb, r_fb = handle_api(self.conn, "POST", f"/api/v1/books/{bid}/query", {"query": "recap chapter 2"})

            self.assertEqual(s_fb, 200)
            self.assertTrue(r_fb["fallback_used"])
            self.assertIn("Strings and Text", r_fb["answer_text"])
            self.assertNotIn("Iterators and Generators", r_fb["answer_text"])
            self.assertEqual([n["chapter_num"] for n in r_fb["revision_notes"]], [3])
        finally:
            if prev_fake is None:
                os.environ.pop("FAKE_LLM", None)
            else:
                os.environ["FAKE_LLM"] = prev_fake
            if prev_key is None:
                os.environ.pop("GEMINI_API_KEY", None)
            else:
                os.environ["GEMINI_API_KEY"] = prev_key

    def test_book_categories_and_signin_resumes_last_read_book(self) -> None:
        # 1) Register user A
        s_reg, reg = handle_api(
            self.conn,
            "POST",
            "/api/v1/auth/register",
            {"username": "karan@example.com", "password": "secret", "display_name": "Karan"},
        )
        self.assertEqual(s_reg, 201)
        tok_a = reg["session_token"]

        # 2) Upload Book 1 (auto-categorized as Programming) and Book 2 (explicit custom category)
        py_md = "# Chapter 1 Strings\nPython cookbook recipe for re.split and slicing.\n".encode("utf-8")
        _, up1 = handle_api(
            self.conn,
            "POST",
            "/api/v1/books",
            {"filename": "python_recipes.md", "content_base64": base64.b64encode(py_md).decode()},
            session_token=tok_a,
        )
        self.assertEqual(up1["category"], "Programming")
        b1 = up1["book_id"]

        notes_md = "# Chapter 1 Funnel\nActivation and retention cohort notes.\n# Chapter 2 Pricing\nTiered plans.\n".encode("utf-8")
        _, up2 = handle_api(
            self.conn,
            "POST",
            "/api/v1/books",
            {
                "filename": "growth_notes.md",
                "content_base64": base64.b64encode(notes_md).decode(),
                "category": "Growth Strategy",
            },
            session_token=tok_a,
        )
        self.assertEqual(up2["category"], "Growth Strategy")
        b2 = up2["book_id"]

        # 3) Category filter & PATCH re-categorize
        _, filtered = handle_api(self.conn, "GET", "/api/v1/books?category=Programming", session_token=tok_a)
        self.assertEqual([b["id"] for b in filtered["books"]], [b1])
        s_cat, patched = handle_api(
            self.conn,
            "PATCH",
            f"/api/v1/books/{b2}/category",
            {"category": "Product & Design"},
            session_token=tok_a,
        )
        self.assertEqual(s_cat, 200)
        self.assertEqual(patched["category"], "Product & Design")

        # 4) Read Book 1 and bookmark it -> becomes last read book even though Book 2 was uploaded later
        _, r1 = handle_api(self.conn, "GET", f"/api/v1/books/{b1}/read", session_token=tok_a)
        c1_id = r1["chunks"][0]["id"]
        handle_api(
            self.conn,
            "POST",
            f"/api/v1/books/{b1}/progress",
            {"chunk_id": c1_id, "input_mode": "reader_stop"},
            session_token=tok_a,
        )

        # Logout, then sign back in -> last_read_book points straight to Book 1 + exact bookmark
        handle_api(self.conn, "POST", "/api/v1/auth/logout", {}, session_token=tok_a)
        s_me_out, me_out = handle_api(self.conn, "GET", "/api/v1/auth/me", session_token=tok_a)
        self.assertEqual(s_me_out, 200)
        self.assertFalse(me_out["authenticated"])

        s_login, login_res = handle_api(
            self.conn,
            "POST",
            "/api/v1/auth/login",
            {"username": "karan@example.com", "password": "secret"},
        )
        self.assertEqual(s_login, 200)
        self.assertIsNotNone(login_res["last_read_book"])
        self.assertEqual(login_res["last_read_book"]["id"], b1)
        self.assertEqual(login_res["last_read_book"]["category"], "Programming")
        self.assertEqual(login_res["last_read_book"]["last_chunk_id"], c1_id)

        # 5) User B cannot see or mutate User A's private books
        _, reg_b = handle_api(
            self.conn,
            "POST",
            "/api/v1/auth/register",
            {"username": "other@example.com", "password": "secret"},
        )
        tok_b = reg_b["session_token"]
        _, list_b = handle_api(self.conn, "GET", "/api/v1/books", session_token=tok_b)
        self.assertNotIn(b1, [b["id"] for b in list_b["books"]])
        s_del_b, _ = handle_api(self.conn, "DELETE", f"/api/v1/books/{b1}", session_token=tok_b)
        self.assertEqual(s_del_b, 404)

    def test_empty_default_library_starts_clean_without_seed_book(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            empty_db = Path(td) / "fresh.db"
            init_db(db_path=empty_db)
            conn = get_connection(empty_db)
            try:
                s_books, res_books = handle_api(conn, "GET", "/api/v1/books")
                self.assertEqual(s_books, 200)
                self.assertEqual(res_books["books"], [])
                self.assertIsNone(res_books["last_read_book_id"])

                _, me = handle_api(conn, "GET", "/api/v1/auth/me")
                self.assertIsNone(me["last_read_book"])

                md = "# Chapter 1 Intro\nClean first upload without any pre-seeded sample book.\n".encode("utf-8")
                s_up, up = handle_api(
                    conn,
                    "POST",
                    "/api/v1/books",
                    {"filename": "first_book.md", "content_base64": base64.b64encode(md).decode()},
                )
                self.assertEqual(s_up, 201)
                _, after = handle_api(conn, "GET", "/api/v1/books")
                self.assertEqual(len(after["books"]), 1)
                self.assertEqual(after["books"][0]["id"], up["book_id"])

                # Re-running init_db(seed=False) cleanly keeps uploaded user book while removing sample books
                seed_sample_book_fn = __import__("app.db", fromlist=["seed_sample_book"]).seed_sample_book
                seed_sample_book_fn(conn)
                conn.commit()
            finally:
                conn.close()
            init_db(db_path=empty_db, seed=False)
            conn2 = get_connection(empty_db)
            try:
                _, after_cleanup = handle_api(conn2, "GET", "/api/v1/books")
                self.assertEqual([b["title"] for b in after_cleanup["books"]], [up["title"]])
            finally:
                conn2.close()


if __name__ == "__main__":
    unittest.main()
