"""X 書籤工具 — 資料結構定義"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Bookmark:
    """書籤主體"""
    id: Optional[int] = None
    tweet_id: str = ""
    conversation_id: str = ""
    author_handle: str = ""
    author_name: str = ""
    full_text: str = ""
    summary: str = ""
    created_at: str = ""
    lang: str = ""
    favorite_count: int = 0
    retweet_count: int = 0
    reply_count: int = 0
    quote_count: int = 0
    bookmark_count: int = 0
    view_count: int = 0
    source: str = ""
    canonical_url: str = ""
    media_urls: str = "[]"       # JSON 陣列字串
    raw_json: str = ""
    linked_urls: str = "[]"      # JSON 陣列字串
    linked_content: str = ""
    imported_at: str = ""
    updated_at: str = ""
    # 運行時載入，不存 DB
    tags: List[str] = field(default_factory=list)


@dataclass
class Tag:
    """標籤"""
    id: int = 0
    name: str = ""
    color: str = "#4a90d9"


@dataclass
class SyncState:
    """同步狀態"""
    last_cursor: str = ""
    last_sync_at: str = ""
    total_imported: int = 0
