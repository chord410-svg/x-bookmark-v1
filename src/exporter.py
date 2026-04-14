"""X 書籤工具 — 匯出引擎（JSON / CSV / Markdown）"""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import List

from src import db
from src.models import Bookmark


def _safe_json_loads(value: str):
    """將 JSON 字串解析為 Python 物件，失敗時回傳原值"""
    if not value:
        return []
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return value


def _ensure_json_string(value) -> str:
    """確保值為 JSON 字串（list/dict 序列化，str 保留）"""
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return value if isinstance(value, str) else "[]"


def export_to_json(out_path: str) -> int:
    """匯出為 JSON，回傳筆數"""
    bookmarks = db.get_all_bookmarks()
    tags = db.get_all_tags()

    data = {
        "version": 2,
        "exported_at": datetime.now().isoformat(),
        "bookmarks": [
            {
                "tweet_id": bk.tweet_id,
                "conversation_id": bk.conversation_id,
                "author_handle": bk.author_handle,
                "author_name": bk.author_name,
                "full_text": bk.full_text,
                "summary": bk.summary,
                "created_at": bk.created_at,
                "lang": bk.lang,
                "favorite_count": bk.favorite_count,
                "retweet_count": bk.retweet_count,
                "reply_count": bk.reply_count,
                "quote_count": bk.quote_count,
                "bookmark_count": bk.bookmark_count,
                "view_count": bk.view_count,
                "canonical_url": bk.canonical_url,
                "media_urls": _safe_json_loads(bk.media_urls),
                "tags": bk.tags,
                "linked_urls": _safe_json_loads(bk.linked_urls),
                "linked_content": bk.linked_content,
            }
            for bk in bookmarks
        ],
        "tags": [{"name": t.name, "color": t.color} for t in tags],
    }

    Path(out_path).write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return len(bookmarks)


def export_to_csv(out_path: str) -> int:
    """匯出為 CSV，回傳筆數"""
    bookmarks = db.get_all_bookmarks()
    fields = [
        "tweet_id", "author_handle", "author_name", "full_text",
        "summary", "tags", "created_at", "favorite_count",
        "retweet_count", "view_count", "canonical_url",
    ]

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for bk in bookmarks:
            writer.writerow({
                "tweet_id": bk.tweet_id,
                "author_handle": bk.author_handle,
                "author_name": bk.author_name,
                "full_text": bk.full_text,
                "summary": bk.summary,
                "tags": ", ".join(bk.tags),
                "created_at": bk.created_at,
                "favorite_count": bk.favorite_count,
                "retweet_count": bk.retweet_count,
                "view_count": bk.view_count,
                "canonical_url": bk.canonical_url,
            })
    return len(bookmarks)


def export_to_markdown(out_path: str) -> int:
    """匯出為 Markdown，回傳筆數"""
    bookmarks = db.get_all_bookmarks()
    lines = [
        f"# X 書籤匯出\n",
        f"> 匯出時間：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n",
        f"> 共 {len(bookmarks)} 筆\n\n---\n",
    ]

    for i, bk in enumerate(bookmarks, 1):
        lines.append(f"\n## {i}. @{bk.author_handle}")
        if bk.author_name:
            lines.append(f"**{bk.author_name}**")
        if bk.created_at:
            lines.append(f"*{bk.created_at}*")
        lines.append("")

        if bk.summary:
            lines.append(f"> {bk.summary}")
            lines.append("")

        lines.append(bk.full_text)
        lines.append("")

        if bk.tags:
            tags_str = " ".join(f"`{t}`" for t in bk.tags)
            lines.append(f"標籤：{tags_str}")

        stats = []
        if bk.favorite_count:
            stats.append(f"♥ {bk.favorite_count}")
        if bk.retweet_count:
            stats.append(f"RT {bk.retweet_count}")
        if bk.view_count:
            stats.append(f"View {bk.view_count}")
        if stats:
            lines.append(" | ".join(stats))

        if bk.canonical_url:
            lines.append(f"\n[原文連結]({bk.canonical_url})")

        lines.append("\n---")

    Path(out_path).write_text("\n".join(lines), encoding="utf-8")
    return len(bookmarks)


def import_from_json(json_path: str) -> int:
    """從 JSON 匯入資料，回傳新增筆數"""
    text = Path(json_path).read_text(encoding="utf-8")
    data = json.loads(text)

    # 先匯入標籤
    for tag_data in data.get("tags", []):
        db.get_or_create_tag(tag_data["name"], tag_data.get("color", ""))

    count = 0
    for bk_data in data.get("bookmarks", []):
        tweet_id = bk_data.get("tweet_id", "")
        if not tweet_id or db.bookmark_exists(tweet_id):
            continue

        row_id = db.insert_bookmark({
            "tweet_id": tweet_id,
            "conversation_id": bk_data.get("conversation_id", ""),
            "author_handle": bk_data.get("author_handle", ""),
            "author_name": bk_data.get("author_name", ""),
            "full_text": bk_data.get("full_text", ""),
            "summary": bk_data.get("summary", ""),
            "created_at": bk_data.get("created_at", ""),
            "lang": bk_data.get("lang", ""),
            "favorite_count": bk_data.get("favorite_count", 0),
            "retweet_count": bk_data.get("retweet_count", 0),
            "reply_count": bk_data.get("reply_count", 0),
            "quote_count": bk_data.get("quote_count", 0),
            "bookmark_count": bk_data.get("bookmark_count", 0),
            "view_count": bk_data.get("view_count", 0),
            "source": bk_data.get("source", ""),
            "canonical_url": bk_data.get("canonical_url", ""),
            "media_urls": _ensure_json_string(bk_data.get("media_urls", "[]")),
            "raw_json": bk_data.get("raw_json", ""),
        })
        if row_id:
            count += 1
            for tag_name in bk_data.get("tags", []):
                db.add_tag_to_bookmark(row_id, tag_name)
    return count
