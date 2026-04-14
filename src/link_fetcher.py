"""X 書籤工具 — 連結抓取引擎（階段 2）"""
from __future__ import annotations

import json
import re
import time
from typing import Callable, List, Optional
from urllib.parse import urlparse

import httpx

from src import db
from src.logger import get_logger
from src.constants import (
    FETCH_BATCH_DELAY,
    FETCH_MAX_CONTENT_LENGTH,
    FETCH_RETRY_BASE_DELAY,
    FETCH_RETRY_MAX,
    FETCH_TIMEOUT,
)

# 共用 User-Agent，避免被伺服器拒絕無 UA 的請求
_USER_AGENT = "Mozilla/5.0 (compatible; XBookmarkBot/1.0)"


def extract_urls_from_text(text: str) -> List[str]:
    """從推文中提取所有 URL"""
    urls = re.findall(r'https?://\S+', text)
    cleaned = []
    for u in urls:
        u = u.rstrip('.,;:!?)"\'\u3002\uff0c\uff1b\uff01\uff1f')
        if u:
            cleaned.append(u)
    return cleaned


def expand_tco_url(short_url: str) -> str:
    """展開 t.co 短連結，回傳實際 URL。含多層重導支援。"""
    headers = {"User-Agent": _USER_AGENT}

    # 策略 1：HEAD 取 Location（加 User-Agent）
    try:
        with httpx.Client(follow_redirects=False, timeout=FETCH_TIMEOUT) as client:
            resp = client.head(short_url, headers=headers)
            if resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("location", "")
                if location:
                    return location
    except Exception:
        pass

    # 策略 2：GET follow redirects（跟到底）
    try:
        with httpx.Client(
            follow_redirects=True,
            max_redirects=10,
            timeout=FETCH_TIMEOUT,
        ) as client:
            resp = client.get(short_url, headers=headers)
            return str(resp.url)
    except Exception:
        pass

    # 策略 3：用較長 timeout 再試一次 GET
    try:
        with httpx.Client(
            follow_redirects=True,
            max_redirects=10,
            timeout=FETCH_TIMEOUT * 2,
        ) as client:
            resp = client.get(short_url, headers=headers)
            return str(resp.url)
    except Exception:
        return short_url


def should_fetch_url(url: str) -> bool:
    """判斷 URL 是否值得抓取全文"""
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        path = parsed.path.lower()
    except Exception:
        return False

    # 跳過圖片/影片資源
    if any(d in domain for d in ("pbs.twimg.com", "video.twimg.com", "pic.twitter.com")):
        return False

    # X/Twitter 連結：允許 article，跳過 photo/video/一般 status
    if "x.com" in domain or "twitter.com" in domain:
        if "/article/" in path:
            return True
        return False

    # 其他外部連結：允許
    return True


def _jina_fetch_raw(url: str) -> str:
    """呼叫 r.jina.ai 抓取任意 URL，回傳 Markdown 文字。含重試機制。

    私有函式：不做 URL 篩選，由呼叫端自行決定是否要過濾。
    失敗或內容太短（< 50 字）時回傳空字串。
    """
    reader_url = f"https://r.jina.ai/{url}"

    for attempt in range(FETCH_RETRY_MAX):
        try:
            with httpx.Client(follow_redirects=True, timeout=FETCH_TIMEOUT * 2) as client:
                resp = client.get(reader_url, headers={
                    "Accept": "text/markdown",
                    "User-Agent": _USER_AGENT,
                })
                if resp.status_code == 200:
                    content = resp.text.strip()
                    if len(content) < 50:
                        return ""  # 太短，jina.ai 未取到有效內容
                    # X 登入牆 / 註冊頁：jina 抓到的是錯誤頁面，視為失敗
                    if "Don't miss what" in content and (
                        "This page is not supported" in content
                        or "Sign up now" in content
                        or "personalized timeline" in content
                    ):
                        return ""
                    return content[:FETCH_MAX_CONTENT_LENGTH]
                # 非 200 繼續重試
        except Exception:
            pass

        if attempt < FETCH_RETRY_MAX - 1:
            delay = FETCH_RETRY_BASE_DELAY * (2 ** attempt)
            time.sleep(delay)

    return ""


def fetch_article_via_jina(url: str) -> str:
    """用 r.jina.ai 讀取網頁內容，回傳 Markdown 文字。含重試機制。"""
    if not should_fetch_url(url):
        return ""
    return _jina_fetch_raw(url)


def process_bookmark_links(
    bookmark_id: int,
    full_text: str,
    log_fn: Optional[Callable[[str], None]] = None,
    canonical_url: str = "",
) -> bool:
    """處理單筆書籤的連結：展開 + 抓取文章。回傳是否有抓到內容。"""
    urls = extract_urls_from_text(full_text)
    if not urls:
        return False

    expanded_urls = []
    articles = []

    for url in urls:
        if "t.co/" in url:
            real_url = expand_tco_url(url)
            if log_fn:
                log_fn(f"    {url} → {real_url[:60]}...")
        else:
            real_url = url

        expanded_urls.append(real_url)

        content = fetch_article_via_jina(real_url)
        if content:
            articles.append(f"--- {real_url} ---\n{content}")
            if log_fn:
                log_fn(f"    已抓取文章（{len(content)} 字）")

    # 若外部連結沒抓到內容，且有推文 canonical_url，嘗試抓推文本身
    if not articles and canonical_url:
        if log_fn:
            log_fn(f"    外部連結無內容，改抓推文頁面...")
        content = _jina_fetch_raw(canonical_url)
        if content:
            articles.append(f"--- {canonical_url} ---\n{content}")
            expanded_urls.append(canonical_url)
            if log_fn:
                log_fn(f"    已抓取推文內容（{len(content)} 字）")

    linked_content = "\n\n".join(articles)
    # 若無文章內容，寫入標記 "[no_external_content]" 以區分「已處理」與「尚未處理」
    if not linked_content:
        linked_content = "[no_external_content]"
    db.update_linked_content(
        bookmark_id,
        json.dumps(expanded_urls, ensure_ascii=False),
        linked_content,
    )

    # 若 full_text 無意義（純 URL 或歷史錯誤資料），從抓到的內容提取文字回寫
    has_content = linked_content != "[no_external_content]"
    if has_content and _should_update_full_text(full_text):
        extracted = _extract_text_from_jina(linked_content)
        if extracted:
            db.update_full_text(bookmark_id, extracted)
            if log_fn:
                log_fn(f"    full_text 已更新（原為純 URL）")

    return has_content


def _should_update_full_text(full_text: str) -> bool:
    """判斷 full_text 是否需要從抓取內容中更新。

    True 的情況：
    - full_text 只是一個 URL（推文原文只有連結）
    - full_text 是先前錯誤寫入的 X 登入牆頁面文字
    - full_text 為空
    """
    text = full_text.strip()
    if not text:
        return True
    if re.match(r'^https?://\S+$', text):
        return True
    if "Don't miss what" in text:
        return True
    if "not yet fully loaded" in text and "Sign up" in text:
        return True
    return False


def _extract_text_from_jina(content: str, max_len: int = 300) -> str:
    """從 jina.ai Markdown 輸出提取純文字預覽，供更新 full_text 使用。

    濾除 meta 行（Title:/URL Source: 等）、Markdown 標題符號、圖片連結行，
    拼接剩餘有意義的段落至 max_len 字為止。
    """
    text_parts = []
    current_len = 0
    for line in content.split('\n'):
        line = line.strip()
        if not line:
            continue
        # 跳過 jina.ai meta 行
        if re.match(r'^(Title|URL\s*Source|Published\s*Time|Source|Author|Date|Markdown\s*Content|Warning)\s*:', line, re.IGNORECASE):
            continue
        # Markdown 標題：去掉 # 保留文字
        if line.startswith('#'):
            line = re.sub(r'^#+\s*', '', line).strip()
        # 跳過純連結／圖片行
        if re.match(r'^(!?\[|https?://)', line):
            continue
        # 跳過分隔線（--- URL --- 格式）
        if line.startswith('---'):
            continue
        # 跳過推文 engagement 數字行（如 "123 Retweets", "4.8K Likes"）
        if re.match(r'^[\d,.]+[KMB]?\s*(Retweets?|Likes?|Replies?|Views?|Quotes?|Bookmarks?)', line, re.IGNORECASE):
            continue
        # 跳過時間戳行（如 "10:30 AM · Jan 1, 2024"）
        if re.match(r'^\d{1,2}:\d{2}\s*(AM|PM)', line):
            continue
        # 跳過推文 UI 按鈕文字
        if line in ("Post", "Reply", "Repost", "Like", "Share", "Bookmark", "More",
                     "Conversation", "Article", "Log in", "Sign up"):
            continue
        if line:
            text_parts.append(line)
            current_len += len(line)
        if current_len >= max_len:
            break
    combined = ' '.join(text_parts)
    return combined[:max_len].strip()


def fetch_single_tweet(tweet_url: str) -> str:
    """用 jina.ai 抓取單筆推文內容，回傳 Markdown 文字。

    與 fetch_article_via_jina 不同：直接抓取 X/Twitter URL，
    不經 should_fetch_url 篩選（推文 URL 預設被該函式擋掉）。
    失敗回傳空字串。
    """
    return _jina_fetch_raw(tweet_url)


def process_single_tweet_content(
    bookmark_id: int,
    tweet_url: str,
    log_fn: Optional[Callable[[str], None]] = None,
) -> bool:
    """抓取單筆推文的 jina.ai 內容並寫入 DB。回傳是否成功取得內容。

    供 GUI 手動新增書籤後呼叫，立即填充 linked_content。
    """
    if log_fn:
        log_fn(f"用 jina.ai 抓取推文：{tweet_url[:80]}")

    content = fetch_single_tweet(tweet_url)

    if content:
        db.update_linked_content(
            bookmark_id,
            json.dumps([tweet_url], ensure_ascii=False),
            content,
        )
        # 從 jina.ai 內容提取純文字，更新 full_text 供卡片預覽顯示
        extracted = _extract_text_from_jina(content)
        if extracted:
            db.update_full_text(bookmark_id, extracted)
        if log_fn:
            log_fn(f"已抓取推文內容（{len(content)} 字）")
        return True
    else:
        db.update_linked_content(
            bookmark_id,
            json.dumps([tweet_url], ensure_ascii=False),
            "[no_external_content]",
        )
        if log_fn:
            log_fn("jina.ai 無法抓取推文內容")
        return False


def batch_fetch_links(
    log_fn: Optional[Callable[[str], None]] = None,
    progress_fn: Optional[Callable[[str], None]] = None,
    stop_check: Optional[Callable[[], bool]] = None,
) -> int:
    """批次處理所有還沒抓過連結的書籤。回傳成功抓取數。"""
    get_logger(__name__).info("batch_fetch_links 開始")
    pending = db.get_bookmarks_without_links()
    total = len(pending)

    if total == 0:
        if log_fn:
            log_fn("所有書籤的連結都已處理過")
        return 0

    if log_fn:
        log_fn(f"找到 {total} 筆書籤含有連結需要抓取")

    done = 0
    fetched = 0
    for bk in pending:
        if stop_check and stop_check():
            if log_fn:
                log_fn("連結抓取被停止")
            break

        done += 1
        if progress_fn:
            progress_fn(f"抓取連結中... {done}/{total}")
        if log_fn:
            log_fn(f"  [{done}/{total}] @{bk.author_handle}")

        got = process_bookmark_links(bk.id, bk.full_text, log_fn, bk.canonical_url)
        if got:
            fetched += 1

        time.sleep(FETCH_BATCH_DELAY)

    if log_fn:
        log_fn(f"連結抓取完成：{fetched}/{done} 筆有文章內容")
    return fetched
