"""X 書籤工具 — SQLite 資料庫操作層"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from typing import Dict, List, Optional

from src.constants import TAG_COLORS
from src.models import Bookmark, SyncState, Tag

# 預設 DB 路徑（可由外部覆蓋，測試用記憶體 DB）
DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
DB_PATH = os.path.join(DB_DIR, "bookmarks.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS bookmarks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    tweet_id        TEXT UNIQUE NOT NULL,
    conversation_id TEXT DEFAULT '',
    author_handle   TEXT DEFAULT '',
    author_name     TEXT DEFAULT '',
    full_text       TEXT NOT NULL,
    summary         TEXT DEFAULT '',
    created_at      TEXT DEFAULT '',
    lang            TEXT DEFAULT '',
    favorite_count  INTEGER DEFAULT 0,
    retweet_count   INTEGER DEFAULT 0,
    reply_count     INTEGER DEFAULT 0,
    quote_count     INTEGER DEFAULT 0,
    bookmark_count  INTEGER DEFAULT 0,
    view_count      INTEGER DEFAULT 0,
    source          TEXT DEFAULT '',
    canonical_url   TEXT DEFAULT '',
    media_urls      TEXT DEFAULT '[]',
    raw_json        TEXT DEFAULT '',
    linked_urls     TEXT DEFAULT '[]',
    linked_content  TEXT DEFAULT '',
    imported_at     TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS tags (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT UNIQUE NOT NULL,
    color TEXT DEFAULT '#4a90d9'
);

CREATE TABLE IF NOT EXISTS bookmark_tags (
    bookmark_id INTEGER NOT NULL REFERENCES bookmarks(id) ON DELETE CASCADE,
    tag_id      INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (bookmark_id, tag_id)
);

CREATE TABLE IF NOT EXISTS sync_state (
    id             INTEGER PRIMARY KEY CHECK (id = 1),
    last_cursor    TEXT DEFAULT '',
    last_sync_at   TEXT DEFAULT '',
    total_imported INTEGER DEFAULT 0,
    saved_request  TEXT DEFAULT ''
);
"""


def _connect(db_path: Optional[str] = None) -> sqlite3.Connection:
    """建立 DB 連線。db_path=':memory:' 可用於測試。"""
    path = db_path or DB_PATH
    if path != ":memory:":
        os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    return conn


# 全局連線快取（記憶體 DB 必須重複使用同一連線）
_db_path: Optional[str] = None
_cached_conn: Optional[sqlite3.Connection] = None


def _get_conn() -> sqlite3.Connection:
    global _cached_conn
    if _cached_conn is not None:
        return _cached_conn
    conn = _connect(_db_path)
    # 快取所有連線（記憶體 DB 必須快取，檔案 DB 也快取以避免重複建連線）
    _cached_conn = conn
    return conn


def init_db(db_path: Optional[str] = None):
    """初始化 DB schema。傳入 ':memory:' 可用於測試。"""
    global _db_path, _cached_conn
    # 重設快取
    if _cached_conn is not None:
        try:
            _cached_conn.close()
        except Exception:
            pass
        _cached_conn = None
    if db_path:
        _db_path = db_path
    conn = _get_conn()
    conn.executescript(SCHEMA)
    conn.execute(
        "INSERT OR IGNORE INTO sync_state (id, last_cursor, last_sync_at, total_imported) "
        "VALUES (1, '', '', 0)"
    )
    conn.commit()


# ── 統一工廠方法 ──

def _bookmark_from_row(row: sqlite3.Row) -> Bookmark:
    """從 DB row 建構 Bookmark（唯一入口，消滅重複建構）"""
    return Bookmark(
        id=row["id"],
        tweet_id=row["tweet_id"],
        conversation_id=row["conversation_id"] or "",
        author_handle=row["author_handle"] or "",
        author_name=row["author_name"] or "",
        full_text=row["full_text"],
        summary=row["summary"] or "",
        created_at=row["created_at"] or "",
        lang=row["lang"] or "",
        favorite_count=row["favorite_count"] or 0,
        retweet_count=row["retweet_count"] or 0,
        reply_count=row["reply_count"] or 0,
        quote_count=row["quote_count"] or 0,
        bookmark_count=row["bookmark_count"] or 0,
        view_count=row["view_count"] or 0,
        source=row["source"] or "",
        canonical_url=row["canonical_url"] or "",
        media_urls=row["media_urls"] or "[]",
        raw_json=row["raw_json"] or "",
        linked_urls=row["linked_urls"] or "[]",
        linked_content=row["linked_content"] or "",
        imported_at=row["imported_at"] or "",
        updated_at=row["updated_at"] or "",
    )


# ── Bookmarks CRUD ──

def insert_bookmark(tweet: Dict) -> Optional[int]:
    """新增書籤。回傳 row id，重複則回傳 None。"""
    sql = """
    INSERT OR IGNORE INTO bookmarks
        (tweet_id, conversation_id, author_handle, author_name, full_text,
         summary, created_at, lang, favorite_count, retweet_count,
         reply_count, quote_count, bookmark_count, view_count,
         source, canonical_url, media_urls, raw_json)
    VALUES
        (:tweet_id, :conversation_id, :author_handle, :author_name, :full_text,
         :summary, :created_at, :lang, :favorite_count, :retweet_count,
         :reply_count, :quote_count, :bookmark_count, :view_count,
         :source, :canonical_url, :media_urls, :raw_json)
    """
    defaults = {
        "tweet_id": "", "conversation_id": "", "author_handle": "",
        "author_name": "", "full_text": "", "summary": "",
        "created_at": "", "lang": "", "favorite_count": 0,
        "retweet_count": 0, "reply_count": 0, "quote_count": 0,
        "bookmark_count": 0, "view_count": 0, "source": "",
        "canonical_url": "", "media_urls": "[]", "raw_json": "",
    }
    params = {**defaults, **tweet}
    with _get_conn() as conn:
        cur = conn.execute(sql, params)
        return cur.lastrowid if cur.rowcount > 0 else None


def bookmark_exists(tweet_id: str) -> bool:
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM bookmarks WHERE tweet_id = ?", (tweet_id,)
        ).fetchone()
        return row is not None


def get_all_bookmarks() -> List[Bookmark]:
    """取得全部書籤（含標籤，單一查詢避免 N+1）"""
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM bookmarks ORDER BY imported_at DESC"
        ).fetchall()
        # 一次取全部標籤映射
        all_tags = conn.execute("""
            SELECT bt.bookmark_id, t.name FROM tags t
            JOIN bookmark_tags bt ON t.id = bt.tag_id
        """).fetchall()

    tag_map: Dict[int, List[str]] = {}
    for tr in all_tags:
        tag_map.setdefault(tr["bookmark_id"], []).append(tr["name"])

    results = []
    for r in rows:
        bk = _bookmark_from_row(r)
        bk.tags = tag_map.get(bk.id, [])
        results.append(bk)
    return results


def get_bookmark_by_id(bookmark_id: int) -> Optional[Bookmark]:
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM bookmarks WHERE id = ?", (bookmark_id,)
        ).fetchone()
        if not row:
            return None
        bk = _bookmark_from_row(row)
        tag_rows = conn.execute("""
            SELECT t.name FROM tags t
            JOIN bookmark_tags bt ON t.id = bt.tag_id
            WHERE bt.bookmark_id = ?
        """, (bk.id,)).fetchall()
        bk.tags = [tr["name"] for tr in tag_rows]
    return bk


def delete_bookmark(bookmark_id: int):
    with _get_conn() as conn:
        conn.execute("DELETE FROM bookmarks WHERE id = ?", (bookmark_id,))


def search_bookmarks(query: str) -> List[Bookmark]:
    pattern = f"%{query}%"
    with _get_conn() as conn:
        rows = conn.execute("""
            SELECT * FROM bookmarks
            WHERE full_text LIKE ? OR author_handle LIKE ?
                  OR author_name LIKE ? OR summary LIKE ?
            ORDER BY imported_at DESC
        """, (pattern, pattern, pattern, pattern)).fetchall()
    return [_bookmark_from_row(r) for r in rows]


def update_bookmark_summary(bookmark_id: int, summary: str):
    with _get_conn() as conn:
        conn.execute(
            "UPDATE bookmarks SET summary = ?, updated_at = datetime('now','localtime') WHERE id = ?",
            (summary, bookmark_id),
        )


def update_full_text(bookmark_id: int, full_text: str):
    with _get_conn() as conn:
        conn.execute(
            "UPDATE bookmarks SET full_text = ?, updated_at = datetime('now','localtime') WHERE id = ?",
            (full_text, bookmark_id),
        )


def update_linked_content(bookmark_id: int, linked_urls: str, linked_content: str):
    with _get_conn() as conn:
        conn.execute(
            "UPDATE bookmarks SET linked_urls=?, linked_content=?, "
            "updated_at=datetime('now','localtime') WHERE id=?",
            (linked_urls, linked_content, bookmark_id),
        )


def get_bookmarks_without_links() -> List[Bookmark]:
    """取得有 URL 但還沒抓過連結內容的書籤。
    條件：linked_content 為空字串（尚未處理）且推文含有 t.co 連結或其他 http 連結。
    已處理過的書籤（含 [no_external_content] 標記）不會再撈出。
    """
    with _get_conn() as conn:
        rows = conn.execute("""
            SELECT * FROM bookmarks
            WHERE linked_content = ''
              AND (full_text LIKE '%https://t.co/%'
                   OR full_text LIKE '%http://%'
                   OR full_text LIKE '%https://%')
            ORDER BY imported_at DESC
        """).fetchall()
    return [_bookmark_from_row(r) for r in rows]


def get_bookmarks_without_summary() -> List[Bookmark]:
    """取得尚未摘要的書籤"""
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM bookmarks WHERE summary = '' ORDER BY imported_at DESC"
        ).fetchall()
    return [_bookmark_from_row(r) for r in rows]


def get_bookmark_count() -> int:
    with _get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS c FROM bookmarks").fetchone()
        return row["c"]


# ── Tags ──

def get_or_create_tag(name: str, color: str = "") -> int:
    with _get_conn() as conn:
        row = conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()
        if row:
            return row["id"]
        if not color:
            count = conn.execute("SELECT COUNT(*) AS c FROM tags").fetchone()["c"]
            color = TAG_COLORS[count % len(TAG_COLORS)]
        cur = conn.execute("INSERT INTO tags (name, color) VALUES (?, ?)", (name, color))
        return cur.lastrowid


def add_tag_to_bookmark(bookmark_id: int, tag_name: str):
    tag_id = get_or_create_tag(tag_name)
    with _get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO bookmark_tags (bookmark_id, tag_id) VALUES (?, ?)",
            (bookmark_id, tag_id),
        )


def remove_tag_from_bookmark(bookmark_id: int, tag_name: str):
    with _get_conn() as conn:
        row = conn.execute("SELECT id FROM tags WHERE name = ?", (tag_name,)).fetchone()
        if row:
            conn.execute(
                "DELETE FROM bookmark_tags WHERE bookmark_id = ? AND tag_id = ?",
                (bookmark_id, row["id"]),
            )


def get_all_tags() -> List[Tag]:
    with _get_conn() as conn:
        rows = conn.execute("SELECT * FROM tags ORDER BY name").fetchall()
    return [Tag(id=r["id"], name=r["name"], color=r["color"]) for r in rows]


# ── Sync State ──

def get_sync_state() -> SyncState:
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM sync_state WHERE id = 1").fetchone()
        if row:
            return SyncState(
                last_cursor=row["last_cursor"] or "",
                last_sync_at=row["last_sync_at"] or "",
                total_imported=row["total_imported"] or 0,
            )
    return SyncState()


def update_sync_state(cursor: str = "", total: int = 0):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _get_conn() as conn:
        conn.execute(
            "UPDATE sync_state SET last_cursor=?, last_sync_at=?, total_imported=? WHERE id=1",
            (cursor, now, total),
        )


def save_request_spec(request_json: str):
    with _get_conn() as conn:
        conn.execute("UPDATE sync_state SET saved_request=? WHERE id=1", (request_json,))


def get_saved_request() -> str:
    with _get_conn() as conn:
        row = conn.execute("SELECT saved_request FROM sync_state WHERE id=1").fetchone()
        return (row["saved_request"] or "") if row else ""
