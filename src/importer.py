"""X 書籤工具 — 匯入引擎（階段 1）"""
from __future__ import annotations

import json
import random
import shlex
import time
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import parse_qs, quote, urlencode, urlparse, urlunparse

import httpx

from src import db
from src.logger import get_logger
from src.constants import (
    IMPORT_CONSECUTIVE_DUP_LIMIT,
    IMPORT_MAX_RETRIES,
    IMPORT_PAGE_DELAY_MAX,
    IMPORT_PAGE_DELAY_MIN,
    IMPORT_RATE_LIMIT_WAIT,
    X_BEARER_TOKEN,
    X_BOOKMARKS_FEATURES,
)
from src.tweet_parser import extract_media_urls, extract_tweets, find_bottom_cursor


# ── cURL 解析 ──

def parse_curl_command(curl_text: str) -> Dict[str, Any]:
    """增強版 cURL 解析器，支援 Chrome 的 -b (cookie) 和 --compressed 等參數"""
    # 把多行的 \ 接起來
    curl_text = curl_text.replace("\\\n", " ").replace("\\\r\n", " ")

    try:
        tokens = shlex.split(curl_text, posix=True)
    except ValueError as e:
        raise ValueError(f"cURL 指令格式錯誤：{e}")

    if not tokens or tokens[0] != "curl":
        raise ValueError("輸入必須以 curl 開頭")

    method = "GET"
    url = None
    data_parts: List[str] = []
    headers: Dict[str, str] = {}

    i = 1
    while i < len(tokens):
        token = tokens[i]

        if token in ("-X", "--request"):
            i += 1
            if i < len(tokens):
                method = tokens[i].upper()
        elif token in ("-H", "--header"):
            i += 1
            if i < len(tokens):
                raw = tokens[i]
                if ":" in raw:
                    key, value = raw.split(":", 1)
                    headers[key.strip()] = value.strip()
        elif token in ("-b", "--cookie"):
            i += 1
            if i < len(tokens):
                headers["cookie"] = tokens[i]
        elif token in ("--data", "--data-raw", "--data-binary", "--data-ascii", "-d"):
            i += 1
            if i < len(tokens):
                data_parts.append(tokens[i])
                if method == "GET":
                    method = "POST"
        elif token in ("--compressed", "--insecure", "-k", "-s", "--silent", "-L", "--location"):
            pass
        elif token.startswith("http://") or token.startswith("https://"):
            url = token
        elif not token.startswith("-") and url is None:
            if "://" in token:
                url = token
        i += 1

    if not url:
        raise ValueError("找不到請求 URL")

    body = "&".join(data_parts) if data_parts else None
    return {"method": method, "url": url, "headers": headers, "body": body}


# ── 自動認證 ──

def auto_grab() -> Dict[str, Any]:
    """從 Chrome 讀取 cookies，自動組裝 X Bookmarks API 請求"""
    try:
        from pycookiecheat import chrome_cookies
    except ImportError:
        raise ImportError("缺少 pycookiecheat 套件，請執行：pip install pycookiecheat")

    cookies = chrome_cookies("https://x.com")
    auth_token = cookies.get("auth_token", "")
    ct0 = cookies.get("ct0", "")

    if not auth_token or not ct0:
        raise ValueError("Chrome 中找不到 X 的登入 cookie，請確認已在 Chrome 登入 x.com")

    cookie_str = "; ".join(f"{k}={v}" for k, v in cookies.items())

    variables = json.dumps({"count": 20, "includePromotedContent": True}, separators=(",", ":"))
    features = json.dumps(X_BOOKMARKS_FEATURES, separators=(",", ":"))
    url = (
        f"https://x.com/i/api/graphql/YCrjINs3IPbkSl5FQf_tpA/Bookmarks"
        f"?variables={quote(variables)}&features={quote(features)}"
    )

    return {
        "method": "GET",
        "url": url,
        "headers": {
            "accept": "*/*",
            "authorization": f"Bearer {X_BEARER_TOKEN}",
            "content-type": "application/json",
            "cookie": cookie_str,
            "referer": "https://x.com/i/bookmarks",
            "user-agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36"
            ),
            "x-csrf-token": ct0,
            "x-twitter-active-user": "yes",
            "x-twitter-auth-type": "OAuth2Session",
            "x-twitter-client-language": "en",
        },
        "body": None,
    }


# ── cursor 注入 ──

def _inject_cursor(url: str, cursor: str) -> str:
    """將 cursor 注入到 URL 的 variables 參數中"""
    parsed = urlparse(url)
    params = parse_qs(parsed.query, keep_blank_values=True)
    if "variables" in params:
        try:
            variables = json.loads(params["variables"][0])
            variables["cursor"] = cursor
            params["variables"] = [json.dumps(variables, separators=(",", ":"))]
        except (json.JSONDecodeError, IndexError):
            pass
    new_query = urlencode(params, doseq=True)
    return urlunparse(parsed._replace(query=new_query))


# ── 匯入主流程 ──

def run_import(
    request_spec: Dict[str, Any],
    log_fn: Optional[Callable[[str], None]] = None,
    progress_fn: Optional[Callable[[str], None]] = None,
    stop_check: Optional[Callable[[], bool]] = None,
) -> int:
    """
    執行匯入流程：分頁抓取 X 書籤，存入 DB。
    回傳新增筆數。
    """
    get_logger(__name__).info("run_import 開始")
    def _log(msg: str):
        if log_fn:
            log_fn(msg)

    def _progress(msg: str):
        if progress_fn:
            progress_fn(msg)

    total_new = 0
    total_dup = 0
    page = 0
    consecutive_dup_pages = 0
    current_url = request_spec["url"]

    while not (stop_check and stop_check()):
        page += 1
        _progress(f"抓取第 {page} 頁... 新增: {total_new} / 重複: {total_dup}")
        _log(f"\n── 第 {page} 頁 ──")

        # 發送請求（含重試）
        payload = _fetch_page(request_spec, current_url, _log)
        if payload is None:
            _log("無法取得回應，停止匯入")
            break

        # 第一頁成功 → 儲存認證
        if page == 1:
            db.save_request_spec(json.dumps(request_spec, ensure_ascii=False))
            _log("已儲存認證資訊，下次可快速同步")

        # 提取 tweets
        tweets = extract_tweets(payload)
        _log(f"本頁找到 {len(tweets)} 筆推文")

        if not tweets:
            _log("沒有更多推文，匯入完成")
            break

        # 去重 + 存入
        new_count, dup_count = _save_tweets(tweets, _log)
        total_new += new_count
        total_dup += dup_count

        _progress(f"已完成第 {page} 頁 | 新增: {total_new} / 重複: {total_dup}")

        # 連續全重複判定
        if new_count == 0:
            consecutive_dup_pages += 1
            _log(f"本頁全部重複（連續 {consecutive_dup_pages} 頁）")
            if consecutive_dup_pages >= IMPORT_CONSECUTIVE_DUP_LIMIT:
                _log(f"連續 {IMPORT_CONSECUTIVE_DUP_LIMIT} 頁全重複，判定已全部抓完")
                break
        else:
            consecutive_dup_pages = 0

        # 找下一頁 cursor
        cursor = find_bottom_cursor(payload)
        if not cursor:
            _log("找不到分頁 cursor，匯入完成")
            break

        _log(f"取得下一頁 cursor: {cursor[:30]}...")
        current_url = _inject_cursor(request_spec["url"], cursor)

        delay = random.uniform(IMPORT_PAGE_DELAY_MIN, IMPORT_PAGE_DELAY_MAX)
        _log(f"等待 {delay:.1f} 秒...")
        time.sleep(delay)

    # 更新同步狀態
    db.update_sync_state(total=db.get_bookmark_count())
    _log(f"\n匯入完成：新增 {total_new} 筆，重複 {total_dup} 筆")
    return total_new


def _fetch_page(
    request_spec: Dict[str, Any],
    url: str,
    log_fn: Callable[[str], None],
) -> Optional[Any]:
    """抓取單頁，含重試和 rate limit 處理"""
    for attempt in range(IMPORT_MAX_RETRIES):
        try:
            with httpx.Client(follow_redirects=True, timeout=30.0) as client:
                resp = client.request(
                    request_spec["method"],
                    url,
                    headers=request_spec["headers"],
                    content=request_spec.get("body"),
                )

            if resp.status_code == 429:
                log_fn(f"遇到 Rate Limit (429)，等待 {IMPORT_RATE_LIMIT_WAIT} 秒...")
                time.sleep(IMPORT_RATE_LIMIT_WAIT)
                continue

            if resp.status_code in (401, 403):
                log_fn(f"授權失敗 ({resp.status_code})：請重新認證")
                return None

            resp.raise_for_status()
            return resp.json()

        except httpx.HTTPStatusError as e:
            log_fn(f"HTTP 錯誤：{e.response.status_code}")
            if attempt < IMPORT_MAX_RETRIES - 1:
                time.sleep(5)
        except httpx.RequestError as e:
            log_fn(f"請求錯誤：{e}")
            if attempt < IMPORT_MAX_RETRIES - 1:
                time.sleep(5)
    return None


def _save_tweets(tweets: List[Dict], log_fn: Callable[[str], None]) -> tuple:
    """存入推文，回傳 (新增數, 重複數)"""
    new_count = 0
    dup_count = 0

    for tweet in tweets:
        tid = tweet.get("tweet_id", "")
        if not tid:
            continue

        handle = tweet.get("screen_name", "") or ""
        canonical = f"https://x.com/{handle}/status/{tid}" if handle and tid else ""
        media_urls = extract_media_urls(json.dumps(tweet))

        bookmark_data = {
            "tweet_id": tid,
            "conversation_id": tweet.get("conversation_id", ""),
            "author_handle": handle,
            "author_name": tweet.get("name", ""),
            "full_text": tweet.get("full_text", ""),
            "summary": "",
            "created_at": tweet.get("created_at", ""),
            "lang": tweet.get("lang", ""),
            "favorite_count": tweet.get("favorite_count", 0) or 0,
            "retweet_count": tweet.get("retweet_count", 0) or 0,
            "reply_count": tweet.get("reply_count", 0) or 0,
            "quote_count": tweet.get("quote_count", 0) or 0,
            "bookmark_count": tweet.get("bookmark_count", 0) or 0,
            "view_count": tweet.get("view_count", 0) or 0,
            "source": tweet.get("source", ""),
            "canonical_url": canonical,
            "media_urls": json.dumps(media_urls),
            "raw_json": json.dumps(tweet, ensure_ascii=False),
        }

        row_id = db.insert_bookmark(bookmark_data)
        if row_id:
            new_count += 1
            text_preview = tweet.get("full_text", "")[:40].replace("\n", " ")
            log_fn(f"  + @{handle}: {text_preview}...")
        else:
            dup_count += 1

    return new_count, dup_count
