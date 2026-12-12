"""SQLite + FTS5 storage layer and deterministic sample book seed."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.services.notes import build_chapter_revision_notes

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "instance" / "companion.db"

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    last_read_book_id INTEGER,
    last_read_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    format TEXT NOT NULL,
    book_hash TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'General',
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    total_chunks INTEGER NOT NULL DEFAULT 0,
    total_pages INTEGER NOT NULL DEFAULT 0,
    file_path TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chapters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    chapter_num INTEGER NOT NULL,
    title TEXT NOT NULL,
    progress_pct_start REAL NOT NULL,
    progress_pct_end REAL NOT NULL,
    static_summary TEXT NOT NULL,
    revision_notes_json TEXT NOT NULL DEFAULT '[]',
    UNIQUE(book_id, chapter_num)
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    chapter_num INTEGER NOT NULL,
    seq_idx INTEGER NOT NULL,
    page_num INTEGER,
    progress_pct_start REAL NOT NULL,
    progress_pct_end REAL NOT NULL,
    text TEXT NOT NULL,
    has_code INTEGER NOT NULL DEFAULT 0
);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    text,
    content='chunks',
    content_rowid='id'
);

CREATE TABLE IF NOT EXISTS progress_state (
    book_id INTEGER PRIMARY KEY REFERENCES books(id) ON DELETE CASCADE,
    current_chapter INTEGER NOT NULL DEFAULT 1,
    current_pct REAL NOT NULL DEFAULT 0.0,
    last_chunk_id INTEGER,
    last_page_num INTEGER NOT NULL DEFAULT 1,
    last_session_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS toc_edit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    chapter_num INTEGER NOT NULL,
    old_pct_end REAL NOT NULL,
    new_pct_end REAL NOT NULL,
    edited_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS queries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    current_pct REAL NOT NULL,
    query_text TEXT NOT NULL,
    intent_type TEXT NOT NULL,
    answer_text TEXT NOT NULL,
    citations_json TEXT NOT NULL,
    fallback_used INTEGER NOT NULL DEFAULT 0,
    model_used TEXT NOT NULL,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS telemetry_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_name TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

SEED_CHAPTERS = [
    {
        "chapter_num": 1,
        "title": "Reliable Storage Foundations",
        "progress_pct_start": 0.0,
        "progress_pct_end": 10.0,
        "chunks": [
            (
                "Systems prioritize three properties: reliability under hardware faults, scalability under load growth, and maintainability for future engineers. Tail latency percentiles like p95 and p99 govern user experience more accurately than averages.",
                False,
            ),
        ],
    },
    {
        "chapter_num": 2,
        "title": "Transactions & Two-Phase Locking",
        "progress_pct_start": 10.0,
        "progress_pct_end": 20.0,
        "chunks": [
            (
                "Single-node ACID transactions update multiple keys atomically using local locks and recovery logs. Strict serializability prevents write skew and dirty writes when concurrent requests read overlapping keys.",
                False,
            ),
            (
                "Two-phase locking (2PL) uses shared read locks and exclusive write locks held until commit, preventing dirty writes and write skew at the cost of lock contention and deadlocks.",
                False,
            ),
        ],
    },
    {
        "chapter_num": 3,
        "title": "Write-Ahead Logging & MVCC Snapshots",
        "progress_pct_start": 20.0,
        "progress_pct_end": 31.0,
        "chunks": [
            (
                "Every storage engine mutation first appends a sequential log record to the on-disk write-ahead log (WAL) before modifying in-memory B-tree pages or memtables. Sequential appends avoid random disk seeks and guarantee crash durability once fsync() flushes the buffer.",
                False,
            ),
            (
                "On restart after a crash, recovery replays WAL entries from the latest valid checkpoint LSN to restore uncommitted or un-flushed index state before serving reads.",
                False,
            ),
            (
                "Multi-version concurrency control (MVCC) avoids read-write locks altogether by keeping timestamped row snapshots so readers never block writers.",
                False,
            ),
        ],
    },
    {
        "chapter_num": 4,
        "title": "Group Commit & Log Flush Amortization",
        "progress_pct_start": 31.0,
        "progress_pct_end": 41.0,
        "chunks": [
            (
                "To amortize expensive disk flushes under high write throughput, group commit collects concurrent transactions into a single fsync() batch every commit window rather than calling fsync() per write.",
                False,
            ),
            (
                "```python\n# Listing 4-1: Group commit batch flush loop\ndef flush_batch(pending_wal_records, fd):\n    fd.write(b''.join(pending_wal_records))\n    fd.flush()\n    os.fsync(fd.fileno())  # Amortize durability cost per batch\n```",
                True,
            ),
        ],
    },
    {
        "chapter_num": 5,
        "title": "Single-Leader Replication & Retries",
        "progress_pct_start": 41.0,
        "progress_pct_end": 53.0,
        "chunks": [
            (
                "Single-leader replication routes writes through one designated leader and streams log changes to followers asynchronously or synchronously. Failover introduces split-brain risks when two nodes believe they are leader, which motivates studying formal consensus algorithms later in Part III.",
                False,
            ),
            (
                "```python\n# Listing 5-2: Bounded exponential backoff retry\ndef retry_write(op, max_attempts=3):\n    for attempt in range(max_attempts):\n        try:\n            return op()\n        except TimeoutError:\n            time.sleep(0.1 * (2 ** attempt))\n    raise\n```",
                True,
            ),
        ],
    },
    {
        "chapter_num": 6,
        "title": "Partitioning & Secondary Indexes",
        "progress_pct_start": 53.0,
        "progress_pct_end": 65.0,
        "chunks": [
            (
                "Term-partitioned (global) secondary indexes split index entries by indexed field rather than keeping each partition self-contained. A single document write touches multiple index partitions, forcing async stale reads or higher distributed write tail latency.",
                False,
            ),
        ],
    },
    {
        "chapter_num": 7,
        "title": "Quorums & Read Repair",
        "progress_pct_start": 65.0,
        "progress_pct_end": 76.0,
        "chunks": [
            (
                "Leaderless Dynamo-style quorums ensure overlap whenever W + R > N across N replicas, using read repair and anti-entropy Merkle trees to heal stale replicas.",
                False,
            ),
        ],
    },
    {
        "chapter_num": 8,
        "title": "Distributed Transactions: 2PC vs. Saga",
        "progress_pct_start": 76.0,
        "progress_pct_end": 88.0,
        "chunks": [
            (
                "Two-phase commit (2PC) uses prepare and commit phases across shards via a central coordinator; if the coordinator crashes after prepare, participants hold locks in doubt until recovery. By contrast, Saga chains local transactions with explicit compensating actions to preserve availability across microservices.",
                False,
            ),
        ],
    },
    {
        "chapter_num": 9,
        "title": "Raft Consensus & Linearizability",
        "progress_pct_start": 88.0,
        "progress_pct_end": 100.0,
        "chunks": [
            (
                "For formal consensus and leader election without split-brain, Raft uses monotonically increasing term numbers, randomized election timeouts, and majority commit quorums over replicated state-machine logs.",
                False,
            ),
            (
                "Once a Raft majority commits a log entry in the current term, linearizable reads can verify quorum leadership via read-index checks.",
                False,
            ),
        ],
    },
]


def utc_now_iso(offset_hours: int = 0) -> str:
    """Return ISO-8601 UTC timestamp string."""
    dt = datetime.now(timezone.utc) + timedelta(hours=offset_hours)
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with row factory and foreign keys enabled."""
    target = Path(db_path) if db_path else Path(os.environ.get("COMPANION_DB_PATH", DEFAULT_DB_PATH))
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _ensure_columns(conn: sqlite3.Connection) -> None:
    """Idempotently add new reader-resume, category, and user columns to existing databases."""
    migrations = [
        ("books", "category", "TEXT NOT NULL DEFAULT 'General'"),
        ("books", "user_id", "INTEGER"),
        ("books", "total_pages", "INTEGER NOT NULL DEFAULT 0"),
        ("books", "file_path", "TEXT"),
        ("chapters", "revision_notes_json", "TEXT NOT NULL DEFAULT '[]'"),
        ("chunks", "page_num", "INTEGER"),
        ("progress_state", "last_chunk_id", "INTEGER"),
        ("progress_state", "last_page_num", "INTEGER NOT NULL DEFAULT 1"),
    ]
    for table, col, ddl in migrations:
        existing = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if col not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_books_user_hash ON books(book_hash, COALESCE(user_id, 0))")


def init_db(db_path: Path | str | None = None, seed: bool = False) -> Path:
    """Initialize schema and keep library empty unless seed=True is explicitly requested."""
    target = Path(db_path) if db_path else Path(os.environ.get("COMPANION_DB_PATH", DEFAULT_DB_PATH))
    conn = get_connection(target)
    try:
        conn.executescript(SCHEMA_SQL)
        _ensure_columns(conn)
        if seed:
            seed_sample_book(conn)
        else:
            conn.execute("DELETE FROM books WHERE format = 'epub-sample'")
        conn.commit()
    finally:
        conn.close()
    return target


def seed_sample_book(conn: sqlite3.Connection) -> int:
    """Idempotently insert the 9-chapter DRM-free sample book at 32% (Ch. 4) progress."""
    title = "Designing Data-Intensive Storage Internals (DRM-free Sample)"
    book_hash = hashlib.sha256(title.encode("utf-8")).hexdigest()[:16]
    existing = conn.execute("SELECT id FROM books WHERE book_hash = ?", (book_hash,)).fetchone()
    if existing:
        return int(existing["id"])

    now = utc_now_iso()
    stale_session = utc_now_iso(offset_hours=-60)
    total_chunks = sum(len(ch["chunks"]) for ch in SEED_CHAPTERS)
    cur = conn.execute(
        "INSERT INTO books (title, author, format, book_hash, category, total_chunks, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (title, "Sample Engineering Press", "epub-sample", book_hash, "Systems & Data", total_chunks, now),
    )
    book_id = int(cur.lastrowid)

    for ch in SEED_CHAPTERS:
        ch_num = ch["chapter_num"]
        p_start = ch["progress_pct_start"]
        p_end = ch["progress_pct_end"]
        first_sentence = ch["chunks"][0][0].split(".")[0].strip()
        summary = f"Ch. {ch_num} ({ch['title']}): {first_sentence}."
        n = len(ch["chunks"])
        span = (p_end - p_start) / max(n, 1)
        ch_records = []
        for idx, (text, has_code) in enumerate(ch["chunks"]):
            c_start = round(p_start + idx * span, 2)
            c_end = round(p_start + (idx + 1) * span, 2)
            c_cur = conn.execute(
                """
                INSERT INTO chunks (book_id, chapter_num, seq_idx, progress_pct_start, progress_pct_end, text, has_code)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (book_id, ch_num, idx, c_start, c_end, text, 1 if has_code else 0),
            )
            cid = int(c_cur.lastrowid)
            conn.execute("INSERT INTO chunks_fts (rowid, text) VALUES (?, ?)", (cid, text))
            ch_records.append(
                {
                    "id": cid,
                    "seq_idx": idx,
                    "page_num": None,
                    "progress_pct_end": c_end,
                    "text": text,
                    "has_code": has_code,
                }
            )
        notes_json = json.dumps(build_chapter_revision_notes(ch["title"], ch_records))
        conn.execute(
            """
            INSERT INTO chapters (book_id, chapter_num, title, progress_pct_start, progress_pct_end, static_summary, revision_notes_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (book_id, ch_num, ch["title"], p_start, p_end, summary, notes_json),
        )

    bookmark = conn.execute(
        "SELECT id FROM chunks WHERE book_id = ? AND progress_pct_end <= 32.0 ORDER BY progress_pct_end DESC LIMIT 1",
        (book_id,),
    ).fetchone()
    last_cid = int(bookmark["id"]) if bookmark else None
    conn.execute(
        """
        INSERT INTO progress_state (book_id, current_chapter, current_pct, last_chunk_id, last_page_num, last_session_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (book_id, 4, 32.0, last_cid, 1, stale_session, now),
    )
    return book_id
