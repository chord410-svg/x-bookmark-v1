"""X 書籤工具 — X GraphQL 回應解析器（重寫自 replay_x_curl.py）"""
import json
from typing import Any, Dict, List, Optional, Set, Tuple


def extract_user_fields(tweet_obj: Dict[str, Any]) -> Dict[str, Any]:
    """從推文物件提取作者資訊。

    X API 新版將 screen_name/name 移到 user_results.result.core，
    舊版在 user_results.result.legacy。兩者都嘗試。
    """
    tweet_core = tweet_obj.get("core") or {}
    user_result = tweet_core.get("user_results", {}).get("result", {})
    if not isinstance(user_result, dict):
        return {"user_id": None, "screen_name": None, "name": None}

    # 新版 API：user_results.result.core.screen_name
    user_core = user_result.get("core", {})
    if isinstance(user_core, dict):
        screen_name = user_core.get("screen_name")
        name = user_core.get("name")
    else:
        screen_name = None
        name = None

    # 舊版 fallback：user_results.result.legacy.screen_name
    if not screen_name:
        legacy = user_result.get("legacy", {})
        if isinstance(legacy, dict):
            screen_name = screen_name or legacy.get("screen_name")
            name = name or legacy.get("name")

    return {
        "user_id": user_result.get("rest_id"),
        "screen_name": screen_name,
        "name": name,
    }


def normalize_tweet(tweet_obj: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """正規化單一推文物件，回傳統一格式的 dict"""
    legacy = tweet_obj.get("legacy")
    if not isinstance(legacy, dict):
        return None

    # 優先取 note_tweet（長推文），否則用 full_text
    text = legacy.get("full_text")
    note = tweet_obj.get("note_tweet", {})
    if isinstance(note, dict):
        note_result = note.get("note_tweet_results", {}).get("result", {})
        if isinstance(note_result, dict) and note_result.get("text"):
            text = note_result["text"]
    if not text:
        return None

    # view_count：直接從 views 物件取，避免 _find_first 誤命中其他 count 欄位
    views_obj = tweet_obj.get("views")
    view_count = 0
    if isinstance(views_obj, dict):
        raw_count = views_obj.get("count")
        if isinstance(raw_count, int):
            view_count = raw_count
        elif isinstance(raw_count, str):
            try:
                view_count = int(raw_count)
            except ValueError:
                view_count = 0

    normalized = {
        "tweet_id": legacy.get("id_str") or tweet_obj.get("rest_id"),
        "rest_id": tweet_obj.get("rest_id"),
        "conversation_id": legacy.get("conversation_id_str", ""),
        "created_at": legacy.get("created_at", ""),
        "full_text": text,
        "lang": legacy.get("lang", ""),
        "favorite_count": legacy.get("favorite_count", 0) or 0,
        "retweet_count": legacy.get("retweet_count", 0) or 0,
        "reply_count": legacy.get("reply_count", 0) or 0,
        "quote_count": legacy.get("quote_count", 0) or 0,
        "bookmark_count": legacy.get("bookmark_count", 0) or 0,
        "view_count": view_count or 0,
        "source": legacy.get("source", ""),
    }
    normalized.update(extract_user_fields(tweet_obj))
    return normalized


def extract_tweets(payload: Any) -> List[Dict[str, Any]]:
    """從 X GraphQL 回應中遞迴提取所有推文"""
    out: List[Dict[str, Any]] = []
    seen: Set[Tuple[Optional[str], Optional[str]]] = set()
    _walk_for_tweets(payload, seen, out)
    return out


def _walk_for_tweets(
    obj: Any,
    seen: Set[Tuple[Optional[str], Optional[str]]],
    out: List[Dict[str, Any]],
) -> None:
    """遞迴走訪 JSON 結構找推文"""
    if isinstance(obj, dict):
        normalized = normalize_tweet(obj)
        if normalized:
            key = (normalized.get("tweet_id"), normalized.get("full_text"))
            if key not in seen:
                seen.add(key)
                out.append(normalized)
        for value in obj.values():
            _walk_for_tweets(value, seen, out)
    elif isinstance(obj, list):
        for item in obj:
            _walk_for_tweets(item, seen, out)


def find_bottom_cursor(payload: Any) -> Optional[str]:
    """從 X GraphQL response 中找到分頁 cursor（多層 fallback）"""
    if not isinstance(payload, dict):
        return None

    # 策略 1：找 entries 裡的 CursorBottom
    entries = _deep_find_entries(payload)
    for entry in entries:
        content = entry.get("content", {})
        if not isinstance(content, dict):
            continue

        # 方式 A：entryType 包含 Cursor + Bottom
        entry_type = content.get("entryType", "") or content.get("__typename", "")
        if "Cursor" in entry_type and "Bottom" in entry_type:
            val = content.get("value", "")
            if val:
                return val

        # 方式 B：cursorType == "Bottom"
        if content.get("cursorType") == "Bottom":
            val = content.get("value", "")
            if val:
                return val

        # 方式 C：entryId 包含 cursor-bottom
        entry_id = entry.get("entryId", "") or entry.get("entry_id", "")
        if "cursor-bottom" in str(entry_id).lower():
            val = content.get("value", "") or _find_first(content, "value")
            if val:
                return val

    # 策略 2：直接搜尋 cursorType=Bottom 的物件
    cursor = _find_cursor_bottom_deep(payload)
    if cursor:
        return cursor

    return None


def _deep_find_entries(obj: Any) -> List[Dict]:
    """遞迴找所有 entries 陣列"""
    results = []
    if isinstance(obj, dict):
        if "entries" in obj and isinstance(obj["entries"], list):
            results.extend(obj["entries"])
        for v in obj.values():
            results.extend(_deep_find_entries(v))
    elif isinstance(obj, list):
        for item in obj:
            results.extend(_deep_find_entries(item))
    return results


def _find_first(obj: Any, key: str) -> Optional[Any]:
    """遞迴找第一個匹配的值"""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            found = _find_first(v, key)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_first(item, key)
            if found is not None:
                return found
    return None


def _find_cursor_bottom_deep(obj: Any) -> Optional[str]:
    """深度搜尋 cursorType=Bottom 的物件並取 value"""
    if isinstance(obj, dict):
        if obj.get("cursorType") == "Bottom" and obj.get("value"):
            return obj["value"]
        for v in obj.values():
            found = _find_cursor_bottom_deep(v)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_cursor_bottom_deep(item)
            if found:
                return found
    return None


def extract_media_urls(raw_json_str: str) -> List[str]:
    """從原始推文 JSON 中提取媒體 URL"""
    try:
        raw = json.loads(raw_json_str) if isinstance(raw_json_str, str) else raw_json_str
    except (json.JSONDecodeError, TypeError):
        return []

    urls = []

    def _walk(obj):
        if isinstance(obj, dict):
            url = obj.get("media_url_https", "")
            if url and "pbs.twimg.com" in url and "/profile_images/" not in url:
                urls.append(url)
            for v in obj.values():
                _walk(v)
        elif isinstance(obj, list):
            for item in obj:
                _walk(item)

    _walk(raw)
    return list(dict.fromkeys(urls))  # 去重保序
