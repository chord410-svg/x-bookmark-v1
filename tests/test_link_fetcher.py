"""link_fetcher.py 單元測試"""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from src import db
from src.link_fetcher import (
    extract_urls_from_text,
    expand_tco_url,
    should_fetch_url,
    fetch_article_via_jina,
    fetch_single_tweet,
    process_bookmark_links,
    process_single_tweet_content,
    _extract_text_from_jina,
)


class TestExtractUrls:
    """URL 提取"""

    def test_basic(self):
        urls = extract_urls_from_text("看看這個 https://t.co/abc123 很有趣")
        assert urls == ["https://t.co/abc123"]

    def test_multiple(self):
        text = "https://t.co/a https://t.co/b https://example.com"
        urls = extract_urls_from_text(text)
        assert len(urls) == 3

    def test_clean_trailing_punctuation(self):
        urls = extract_urls_from_text("連結：https://t.co/abc。")
        assert urls == ["https://t.co/abc"]

    def test_no_urls(self):
        assert extract_urls_from_text("沒有連結") == []


class TestShouldFetchUrl:
    """URL 過濾"""

    def test_external_url(self):
        assert should_fetch_url("https://example.com/article") is True

    def test_skip_image(self):
        assert should_fetch_url("https://pbs.twimg.com/media/abc.jpg") is False

    def test_skip_video(self):
        assert should_fetch_url("https://video.twimg.com/ext/abc.mp4") is False

    def test_skip_x_status(self):
        assert should_fetch_url("https://x.com/user/status/123") is False

    def test_allow_x_article(self):
        assert should_fetch_url("https://x.com/user/article/123") is True

    def test_skip_twitter_photo(self):
        assert should_fetch_url("https://twitter.com/user/photo/1") is False


class TestExpandTco:
    """t.co 展開"""

    def test_expand_with_head(self):
        mock_response = MagicMock()
        mock_response.status_code = 301
        mock_response.headers = {"location": "https://example.com/real"}

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.head.return_value = mock_response

        with patch("src.link_fetcher.httpx.Client", return_value=mock_client):
            result = expand_tco_url("https://t.co/abc123")
        assert result == "https://example.com/real"

    def test_fallback_to_original(self):
        """所有策略都失敗時回傳原始 URL"""
        with patch("src.link_fetcher.httpx.Client") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(side_effect=Exception("fail"))
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)
            result = expand_tco_url("https://t.co/fail")
        assert result == "https://t.co/fail"


class TestFetchArticle:
    """jina.ai 全文抓取"""

    def test_skip_non_fetchable(self):
        assert fetch_article_via_jina("https://pbs.twimg.com/media/abc.jpg") == ""

    def test_fetch_success(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "# Article Title\n\nThis is the full article content. " * 10

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.return_value = mock_response

        with patch("src.link_fetcher.httpx.Client", return_value=mock_client):
            result = fetch_article_via_jina("https://example.com/article")
        assert "Article Title" in result

    def test_skip_short_content(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "short"

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.return_value = mock_response

        with patch("src.link_fetcher.httpx.Client", return_value=mock_client):
            result = fetch_article_via_jina("https://example.com")
        assert result == ""


class TestProcessBookmarkLinks:
    """單筆處理"""

    def test_process_with_content(self, memory_db, sample_bookmark_data):
        row_id = db.insert_bookmark(sample_bookmark_data)

        with patch("src.link_fetcher.expand_tco_url", return_value="https://example.com"):
            with patch("src.link_fetcher.fetch_article_via_jina", return_value="文章全文內容" * 20):
                got = process_bookmark_links(row_id, "看 https://t.co/abc")

        assert got is True
        bk = db.get_bookmark_by_id(row_id)
        assert "文章全文內容" in bk.linked_content

    def test_no_urls(self, memory_db, sample_bookmark_data):
        row_id = db.insert_bookmark(sample_bookmark_data)
        got = process_bookmark_links(row_id, "沒有連結")
        assert got is False


class TestFetchSingleTweet:
    """fetch_single_tweet — 直接抓推文 URL"""

    def test_success(self):
        """jina.ai 回傳 200 且內容夠長時，回傳截斷後的文字"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "# Tweet by @user\n\n這是一條推文正文，包含了豐富的內容。" * 10

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.return_value = mock_response

        with patch("src.link_fetcher.httpx.Client", return_value=mock_client):
            result = fetch_single_tweet("https://x.com/user/status/12345")

        assert "Tweet" in result
        assert result != ""

    def test_short_content_returns_empty(self):
        """jina.ai 回傳過短內容視為失敗"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "short"

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.return_value = mock_response

        with patch("src.link_fetcher.httpx.Client", return_value=mock_client):
            result = fetch_single_tweet("https://x.com/user/status/12345")

        assert result == ""

    def test_network_error_returns_empty(self):
        """所有重試皆失敗時回傳空字串"""
        with patch("src.link_fetcher.httpx.Client") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(side_effect=Exception("timeout"))
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)
            with patch("src.link_fetcher.time.sleep"):
                result = fetch_single_tweet("https://x.com/user/status/12345")

        assert result == ""

    def test_bypasses_should_fetch_url(self):
        """直接抓取 x.com/status URL，不被 should_fetch_url 攔截"""
        # x.com/status/* 在 should_fetch_url 中回傳 False，
        # 但 fetch_single_tweet 不呼叫 should_fetch_url
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "# 推文標題\n" + "正文內容" * 20

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.return_value = mock_response

        with patch("src.link_fetcher.httpx.Client", return_value=mock_client):
            with patch("src.link_fetcher.should_fetch_url") as mock_gate:
                result = fetch_single_tweet("https://x.com/user/status/99999")

        # 確認沒有呼叫 should_fetch_url
        mock_gate.assert_not_called()
        assert result != ""


class TestProcessSingleTweetContent:
    """process_single_tweet_content — 抓取並寫 DB"""

    def test_success_writes_db(self, memory_db, sample_bookmark_data):
        """成功抓取時 linked_content 寫入 DB，回傳 True"""
        row_id = db.insert_bookmark(sample_bookmark_data)
        tweet_url = "https://x.com/user/status/12345"

        with patch("src.link_fetcher.fetch_single_tweet", return_value="推文正文內容" * 20):
            result = process_single_tweet_content(row_id, tweet_url)

        assert result is True
        bk = db.get_bookmark_by_id(row_id)
        assert "推文正文內容" in bk.linked_content
        assert tweet_url in json.loads(bk.linked_urls)

    def test_failure_writes_placeholder(self, memory_db, sample_bookmark_data):
        """jina.ai 失敗時寫入 [no_external_content]，回傳 False"""
        row_id = db.insert_bookmark(sample_bookmark_data)
        tweet_url = "https://x.com/user/status/99999"

        with patch("src.link_fetcher.fetch_single_tweet", return_value=""):
            result = process_single_tweet_content(row_id, tweet_url)

        assert result is False
        bk = db.get_bookmark_by_id(row_id)
        assert bk.linked_content == "[no_external_content]"

    def test_log_fn_called(self, memory_db, sample_bookmark_data):
        """log_fn 在抓取過程中被呼叫"""
        row_id = db.insert_bookmark(sample_bookmark_data)
        logs = []

        with patch("src.link_fetcher.fetch_single_tweet", return_value="推文內容" * 20):
            process_single_tweet_content(row_id, "https://x.com/user/status/1", log_fn=logs.append)

        assert any("jina.ai" in msg for msg in logs)
        assert any("字" in msg for msg in logs)


class TestExtractTextFromJina:
    """_extract_text_from_jina — jina Markdown 轉純文字"""

    def test_skip_meta_lines(self):
        """jina.ai meta 行（Title:/URL Source:）應被濾除"""
        content = (
            "Title: 某文章標題\n"
            "URL Source: https://example.com\n"
            "\n"
            "這是正文內容第一段。\n"
            "這是正文內容第二段。\n"
            "這是正文內容第三段。\n"
        )
        result = _extract_text_from_jina(content)
        assert "Title:" not in result
        assert "URL Source:" not in result
        assert "正文內容" in result

    def test_strip_markdown_headings(self):
        """Markdown 標題的 # 符號應被去掉，文字保留"""
        content = (
            "# 這是標題\n"
            "## 子標題\n"
            "\n"
            "正文段落文字。\n"
            "繼續的正文內容。\n"
        )
        result = _extract_text_from_jina(content)
        assert not any(line.startswith('#') for line in result.split('\n'))
        assert "這是標題" in result

    def test_skip_url_lines(self):
        """純 URL 行應被跳過"""
        content = (
            "https://example.com/image.jpg\n"
            "\n"
            "這是有意義的文字段落。\n"
            "更多有用的正文文字。\n"
        )
        result = _extract_text_from_jina(content)
        assert "https://example.com/image.jpg" not in result
        assert "有意義的文字段落" in result

    def test_max_len_truncation(self):
        """輸出長度不超過 max_len"""
        lines = "\n".join(f"這是第{i}段有意義的文字內容。" for i in range(30))
        result = _extract_text_from_jina(lines, max_len=100)
        assert len(result) <= 100

    def test_empty_content_returns_empty(self):
        """空輸入回傳空字串"""
        assert _extract_text_from_jina("") == ""

    def test_only_meta_returns_empty(self):
        """全部是 meta 行時回傳空字串"""
        content = "Title: 標題\nURL Source: https://x.com\nPublished Time: 2024-01-01"
        result = _extract_text_from_jina(content)
        assert result == ""


class TestProcessSingleTweetFullTextUpdate:
    """process_single_tweet_content 成功時更新 full_text（問題2 fix）"""

    def test_updates_full_text_on_success(self, memory_db, sample_bookmark_data):
        """jina.ai 成功時，full_text 更新為擷取的純文字"""
        row_id = db.insert_bookmark(sample_bookmark_data)
        tweet_url = "https://x.com/user/status/12345"
        jina_content = "# 推文標題\n\n這是推文的正文段落，包含有意義的文字內容。" * 10

        with patch("src.link_fetcher.fetch_single_tweet", return_value=jina_content):
            process_single_tweet_content(row_id, tweet_url)

        bk = db.get_bookmark_by_id(row_id)
        assert "推文" in bk.full_text
        assert bk.full_text != tweet_url  # 不再只是 URL

    def test_no_full_text_update_on_failure(self, memory_db, sample_bookmark_data):
        """jina.ai 失敗時，full_text 維持原值"""
        original_full_text = sample_bookmark_data["full_text"]
        row_id = db.insert_bookmark(sample_bookmark_data)
        tweet_url = "https://x.com/user/status/99999"

        with patch("src.link_fetcher.fetch_single_tweet", return_value=""):
            process_single_tweet_content(row_id, tweet_url)

        bk = db.get_bookmark_by_id(row_id)
        assert bk.full_text == original_full_text


class TestBatchFetchLinks:
    """batch_fetch_links 整合測試"""

    def test_batch_fetch_processes_pending(self, memory_db, sample_bookmark_data):
        """有待處理書籤時，逐筆抓取連結"""
        db.insert_bookmark(sample_bookmark_data)

        with patch("src.link_fetcher.expand_tco_url", return_value="https://example.com"):
            with patch("src.link_fetcher.fetch_article_via_jina", return_value="文章全文" * 20):
                with patch("src.link_fetcher.time.sleep"):
                    from src.link_fetcher import batch_fetch_links
                    fetched = batch_fetch_links()

        assert fetched == 1
        bk = db.get_all_bookmarks()[0]
        assert bk.linked_content != ""

    def test_batch_fetch_skip_if_all_done(self, memory_db, sample_bookmark_data):
        """所有書籤都已處理過，回傳 0"""
        row_id = db.insert_bookmark(sample_bookmark_data)
        db.update_linked_content(row_id, "[]", "已處理")

        from src.link_fetcher import batch_fetch_links
        fetched = batch_fetch_links()
        assert fetched == 0

    def test_batch_fetch_stop_check(self, memory_db, sample_bookmark_data):
        """stop_check 觸發時中斷"""
        db.insert_bookmark(sample_bookmark_data)

        from src.link_fetcher import batch_fetch_links
        fetched = batch_fetch_links(stop_check=lambda: True)
        assert fetched == 0

    def test_batch_fetch_log_and_progress(self, memory_db, sample_bookmark_data):
        """log_fn 和 progress_fn 被正確呼叫"""
        db.insert_bookmark(sample_bookmark_data)
        logs = []
        progress = []

        with patch("src.link_fetcher.expand_tco_url", return_value="https://example.com"):
            with patch("src.link_fetcher.fetch_article_via_jina", return_value=""):
                with patch("src.link_fetcher.time.sleep"):
                    from src.link_fetcher import batch_fetch_links
                    batch_fetch_links(log_fn=logs.append, progress_fn=progress.append)

        assert len(logs) > 0
        assert len(progress) > 0
