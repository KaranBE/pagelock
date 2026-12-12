"""Lightweight PBKDF2 user auth, session tokens, and last-read book tracking."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.db import utc_now_iso

SESSION_COOKIE_NAME = "pagelock_session"
SESSION_TTL_DAYS = 30


def _hash_password(password: str, salt: str | None = None) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 and per-user salt."""
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_hex.encode("utf-8"), 120_000)
    return f"{salt_hex}:{dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    """Verify password in constant time against stored salt:hash string."""
    salt_hex, _, digest_hex = stored.partition(":")
    if not salt_hex or not digest_hex:
        return False
    candidate = _hash_password(password, salt=salt_hex).partition(":")[2]
    return hmac.compare_digest(candidate, digest_hex)


def _expires_iso(days: int = SESSION_TTL_DAYS) -> str:
    dt = datetime.now(timezone.utc) + timedelta(days=days)
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _clean_user_row(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "username": row["username"],
        "display_name": row["display_name"],
        "last_read_book_id": int(row["last_read_book_id"]) if row["last_read_book_id"] is not None else None,
        "last_read_at": row["last_read_at"],
    }


def _create_session(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = utc_now_iso()
    exp = _expires_iso()
    conn.execute(
        "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token, user_id, now, exp),
    )
    conn.commit()
    return token


def register_user(
    conn: sqlite3.Connection,
    username: str,
    password: str,
    display_name: str | None = None,
) -> tuple[dict[str, Any], str]:
    """Create a new user account cleanly and return (user_dict, session_token)."""
    clean_user = username.strip()
    if len(clean_user) < 2 or not re.fullmatch(r"[A-Za-z0-9_.\-@+]+", clean_user):
        raise ValueError("Username must be at least 2 characters (letters, numbers, email symbols).")
    if len(password) < 4:
        raise ValueError("Password must be at least 4 characters.")
    if conn.execute("SELECT id FROM users WHERE username = ?", (clean_user,)).fetchone():
        raise ValueError("An account with that username already exists. Try signing in instead.")

    name = (display_name or "").strip() or clean_user.split("@")[0]
    now = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO users (username, display_name, password_hash, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (clean_user, name[:48], _hash_password(password), now),
    )
    user_id = int(cur.lastrowid)
    conn.commit()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    token = _create_session(conn, user_id)
    return _clean_user_row(row), token


def login_user(conn: sqlite3.Connection, username: str, password: str) -> tuple[dict[str, Any], str]:
    """Authenticate an existing account and create a fresh session token."""
    clean_user = username.strip()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (clean_user,)).fetchone()
    if not row or not _verify_password(password, row["password_hash"]):
        raise ValueError("Invalid username or password.")
    token = _create_session(conn, int(row["id"]))
    return _clean_user_row(row), token


def get_session_user(conn: sqlite3.Connection, token: str | None) -> dict[str, Any] | None:
    """Resolve an active, unexpired session token to a sanitized user dict."""
    if not token:
        return None
    row = conn.execute(
        """
        SELECT u.*
        FROM sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.token = ? AND s.expires_at > ?
        """,
        (token.strip(), utc_now_iso()),
    ).fetchone()
    return _clean_user_row(row) if row else None


def logout_session(conn: sqlite3.Connection, token: str | None) -> None:
    """Revoke a session token cleanly."""
    if not token:
        return
    conn.execute("DELETE FROM sessions WHERE token = ?", (token.strip(),))
    conn.commit()


def touch_last_read_book(conn: sqlite3.Connection, user_id: int | None, book_id: int) -> None:
    """Record the last active reading book on both session history and user profile."""
    now = utc_now_iso()
    conn.execute("UPDATE progress_state SET last_session_at = ? WHERE book_id = ?", (now, book_id))
    if user_id is not None:
        conn.execute(
            "UPDATE users SET last_read_book_id = ?, last_read_at = ? WHERE id = ?",
            (book_id, now, int(user_id)),
        )


def get_last_read_book(conn: sqlite3.Connection, user_id: int | None) -> dict[str, Any] | None:
    """Return the user's most recently read accessible book + exact saved bookmark."""
    base_sql = """
        SELECT b.id, b.title, b.author, b.category, b.format, b.total_pages, b.file_path,
               p.current_chapter, p.current_pct, p.last_page_num, p.last_chunk_id,
               COALESCE(p.last_session_at, p.updated_at) AS active_at
        FROM books b
        LEFT JOIN progress_state p ON p.book_id = b.id
    """
    row: sqlite3.Row | None = None
    if user_id is not None:
        u = conn.execute("SELECT last_read_book_id FROM users WHERE id = ?", (int(user_id),)).fetchone()
        if u and u["last_read_book_id"] is not None:
            row = conn.execute(
                base_sql + " WHERE b.id = ? AND (b.user_id = ? OR b.user_id IS NULL)",
                (int(u["last_read_book_id"]), int(user_id)),
            ).fetchone()
        if not row:
            row = conn.execute(
                base_sql + " WHERE (b.user_id = ? OR b.user_id IS NULL) ORDER BY active_at DESC, b.id DESC LIMIT 1",
                (int(user_id),),
            ).fetchone()
    else:
        row = conn.execute(
            base_sql + " WHERE b.user_id IS NULL ORDER BY active_at DESC, b.id DESC LIMIT 1"
        ).fetchone()

    if not row:
        return None
    return {
        "id": int(row["id"]),
        "title": row["title"],
        "author": row["author"],
        "category": row["category"] or "General",
        "format": row["format"],
        "total_pages": int(row["total_pages"] or 0),
        "has_file": bool(row["file_path"] and Path(row["file_path"]).exists()),
        "current_chapter": int(row["current_chapter"] or 1),
        "current_pct": float(row["current_pct"] or 0.0),
        "last_page_num": int(row["last_page_num"] or 1),
        "last_chunk_id": int(row["last_chunk_id"]) if row["last_chunk_id"] is not None else None,
    }
