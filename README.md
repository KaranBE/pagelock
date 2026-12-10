---
title: PageLock
emoji: 📖
colorFrom: yellow
colorTo: gray
sdk: docker
app_port: 7860
short_description: Spoiler-free technical ebook companion
---

# Kindle Technical Ebook Companion (Prototype — Module 3 Deliverable)

Local-first, zero-spoiler reading sidecar for **DRM-free technical ebooks** (O'Reilly, Manning, Pragmatic Programmers, Leanpub, searchable PDFs) read via Kindle for Mac.

> **Core Invariant:** Every retrieval query and AI catch-up is strictly gated at the SQL data layer by `progress_pct_end <= current_pct`, ensuring chapters beyond the reader's `[I'm at Ch. X / Y%]` bookmark are never retrieved or leaked.

---

## 1. Tech Stack & Phase-Wise Implementation Plan

| Layer | Prototype Choice | Rationale |
| :--- | :--- | :--- |
| **Frontend (`Epic 5`)** | Motion Light HTML + Tailwind + Iconify UI (`Sidecar + 3-Layer Citations`, from SuperDesign share) | `Archivo`/`Manrope` warm parchment (`#F8F7F5`) workspace + compact `380px` charcoal Kindle Sidecar synced live to SQLite. |
| **Backend (`Epic 1–4`)** | Python `3.14` HTTP/REST Server (`app/server.py`) | Zero external framework bloat; exposes clean JSON `/api/v1/*` endpoints alongside HTML views. |
| **Database (`Epic 1, 3`)** | SQLite + FTS5 (`instance/companion.db`) | Local-first privacy for paid/work books (`0` cloud indexing) + deterministic SQL `progress_pct_end <= current_pct` pre-filter. |
| **Parsing (`Epic 1`)** | Python stdlib `zipfile`/`xml` (EPUB) + `pypdf` (PDF) | Preserves `<pre>`/`<code>` blocks atomically, rejects DRM-encrypted archives & scanned image PDFs explicitly. |
| **AI Gateway (`Epic 4`)** | `app/services/llm.py` (`FAKE_LLM=1` default + optional Gemini/OpenAI/Anthropic) | Deterministic offline testing & CI smoke checks without an API key; flip env vars for live synthesis. |

### Phase-Wise Implementation Plan
- **Phase 1 (Iteration 1 — Thin End-to-End Slice, Built Here):** SQLite schema + seed book (*DDIA-style Storage Internals*), DRM-free EPUB/PDF ingestor, `[I'm at Ch. X / Y%]` progress lock, SQL-bounded FTS5 retrieval, `<60w` Catch-Up / Concept X-Ray (`FAKE_LLM=1`), Layer 1–3 citation drawer, telemetry inspector, smoke tests.
- **Phase 2 (Beta Hardening):** Dense vector hybrid RRF embeddings (`Epic 3`), Gemini/Claude structured JSON synthesis (`Epic 4`), and 25-case automated LLMAJ eval CI gate (`eval_spec`).
- **Phase 3 (Post-MVP Expansion):** Multi-page PDF raster diagram OCR (`OPP-2`), Kindle Notebook HTML cross-reference overlay, and USD 5/mo billing gate.

---

## 2. Quickstart (Deploy & Run Locally)

```bash
cd /Users/karanbhansali/.gemini/antigravity/scratch/kindle-companion

# 1. Initialize database + seed DRM-free sample book
python3 run.py init-db

# 2. Run automated guardrail & smoke tests
python3 -m unittest discover -s tests -v

# 3. Start local web app + REST API on http://127.0.0.1:8765 (FAKE_LLM=1 offline mode)
FAKE_LLM=1 python3 run.py serve
```

Optional live LLM synthesis (zero-retention usage):
```bash
export GEMINI_API_KEY="your-key"   # or OPENAI_API_KEY
FAKE_LLM=0 python3 run.py serve
```

---

## 3. Prompt 1 — Basic Prototype (Vibe-Coding Blueprint)

```text
Build a working prototype of a **Kindle Technical Ebook Companion** web app using **Python 3**, **SQLite + FTS5**, and **HTML + Bootstrap 5** UI tailored to a 380px Kindle-for-Mac sidecar, exposing **REST APIs** alongside the HTML view. The goal is a thin but genuinely end-to-end slice — every core feature works locally, nothing stubbed behind a "coming soon" page.

**Project setup**
- Clean modular layout: `app/db.py`, `app/services/{ingest.py,retrieval.py,llm.py,telemetry.py}`, `app/server.py`, `run.py`, `README.md`.
- SQLite + FTS5 at `instance/companion.db`, initialized via `python3 run.py init-db`.
- Sidecar-friendly Bootstrap 5 single-page console with Book Library, Locked Progress Bar (`[I'm at Ch. X / Y%]`), Query/Catch-Up Panel, Layer 2–3 Citation Drawer, TOC Editor, and Telemetry Feed.

**Data model (minimum)**
- `books(id, title, author, format, book_hash, total_chunks, created_at)`
- `chapters(id, book_id, chapter_num, title, progress_pct_start, progress_pct_end, static_summary)`
- `chunks(id, book_id, chapter_num, seq_idx, progress_pct_start, progress_pct_end, text, has_code)`
- `chunks_fts(chunks)` FTS5 virtual table
- `progress_state(book_id, current_chapter, current_pct, last_session_at, updated_at)`
- `queries(id, book_id, current_pct, query_text, intent_type, answer_text, citations_json, fallback_used, created_at)`
- `telemetry_events(id, event_name, payload_json, created_at)`

**Features to implement**
1. **Book Ingestion** — Upload DRM-free `.epub` or `.pdf` (or load seeded book), extract chapters + text preserving `<pre><code>` blocks, stamp cumulative `progress_pct`, reject encrypted/DRM files and scanned image-only PDFs clearly, and pre-compute Static Chapter-Packs.
2. **Progress Lock & 48h Delta** — Instant 1-click `[I'm at Ch. X / Y%]` chapter pills + `%` slider persisting `progress_state` and surfacing a `"1-Click Break Catch-Up"` CTA.
3. **Progress-Gated Retrieval** — Query `chunks_fts` strictly joined with `WHERE c.progress_pct_end <= current_pct` in SQL; detect thin/future-only queries (`insufficient_within_boundary`).
4. **Grounded Synthesis (`<= 60w`)** — Generate concise `<60`-word answers with `[Ch. X]` citations backed by `chunk_id`, return top-2 candidates on ambiguous shorthand prompts, or issue a scripted zero-spoiler refusal when context before `current_pct` is insufficient.
5. **Progressive Evidence Drawer & Feedback** — Click any `[Ch. X]` badge to inspect verbatim source chunks (`Layer 2/3`), edit chapter boundaries in TOC, flag `[Report Spoiler]` / `[Not what I meant]`, or `[Delete Book & Index]`.
6. **Telemetry Inspector** — Log `book_imported`, `progress_locked`, `query_synthesized` (10 AI fields), `citation_expanded`, `toc_edited`, and `output_flagged`.

**REST APIs (JSON, under `/api/v1`)**:
- `GET /books`, `POST /books`, `DELETE /books/<id>`
- `POST /books/<id>/progress`, `PATCH /books/<id>/toc`
- `POST /books/<id>/query`
- `POST /queries/<id>/citation`, `POST /queries/<id>/feedback`
- `GET /telemetry`

**Constraints**
- Route all LLM calls through `app/services/llm.py` with `FAKE_LLM=1` deterministic canned responses so app and tests run with zero API key.
- Validate uploads cleanly (reject `.azw`/`.kfx`/DRM EPUBs and low-text scanned PDFs).
- Include 1 pre-seeded 9-chapter DRM-free technical sample book + smoke test walking boundary isolation (`32%` refusal vs `92%` unlock).
```

---

## 4. Prompt 2 — Progress-Gated RAG & Guardrails (Detailed Epic Spec)

```text
Implement the **Progress-Gated RAG & Grounded Synthesis (`Epic 3 + Epic 4`)** engine to production depth. The defining constraint: **reading progress (`current_pct`) is a hard data-layer security boundary — no downstream synthesis step may ever receive chunks from `progress_pct_end > current_pct`.**

**Scope decisions (fixed)**
- DRM-free EPUB/PDF and user-exported Kindle Notebook HTML only; never bypass Amazon DRM.
- Pre-filter in SQL *before* semantic/BM25 ranking, never post-filter LLM outputs.
- Default Layer 1 outputs <= 60 words with explicit `[Ch. X]` citations bound to retrieved `chunk_id`s.

**Data-layer enforcement**
- Expose `get_bounded_chunks(conn, book_id, current_pct, query)` as the single gateway function for synthesis; raise or clamp cleanly on invalid progress ranges (`<0` or `>100`).
- Log `max_chunk_pct` on every `query_synthesized` telemetry record and assert `max_chunk_pct <= current_pct`.
- Audit every TOC boundary edit in `toc_edit_log(id, book_id, chapter_num, old_pct, new_pct, edited_at)` and recompute affected chunk bounds atomically.

**Tests**
- Boundary isolation test: future-chapter topics (`Raft`, `2PC vs Saga`) blocked at `32%` and answered strictly after advancing to `92%`.
- Ambiguous prompt test: shorthand returns top-2 bounded candidates (`2PL` + `MVCC`).
- Invalid/DRM upload rejection test + TOC audit trail verification.
```
