"""importer.py 單元測試"""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from src import db
from src.importer import parse_curl_command, _inject_cursor, _save_tweets, run_import


class TestParseCurl:
    """cURL 解析器"""

    def test_basic_curl(self, sample_curl):
        spec = parse_curl_command(sample_curl)
        assert spec["method"] == "GET"
        assert "Bookmarks" in spec["url"]
        assert "authorization" in spec["headers"]

    def test_cookie_from_b_flag(self, sample_curl):
        spec = parse_curl_command(sample_curl)
        assert "cookie" in spec["headers"]

    def test_multiline_curl(self):
        curl = "curl 'https://example.com/api' \\\n  -H 'auth: token123'"
        spec = parse_curl_command(curl)
        assert spec["url"] == "https://example.com/api"
        assert spec["headers"]["auth"] == "token123"

    def test_post_with_data(self):
        curl = "curl 'https://example.com' --data-raw '{\"key\":\"val\"}'"
        spec = parse_curl_command(curl)
        assert spec["method"] == "POST"
        assert spec["body"] == '{"key":"val"}'

    def test_invalid_no_curl(self):
        with pytest.raises(ValueError, match="curl"):
            parse_curl_command("wget https://example.com")

    def test_invalid_no_url(self):
        with pytest.raises(ValueError, match="URL"):
            parse_curl_command("curl -H 'test: value'")


class TestInjectCursor:
    """cursor 注入"""

    def test_inject(self):
        url = "https://x.com/api?variables=%7B%22count%22%3A20%7D&features=%7B%7D"
        result = _inject_cursor(url, "test_cursor")
        assert "test_cursor" in result


class TestSaveTweets:
    """推文存入"""

    def test_save_new_tweets(self, memory_db):
        tweets = [
            {"tweet_id": "t1", "screen_name": "user1", "full_text": "Hello", "name": "User 1"},
            {"tweet_id": "t2", "screen_name": "user2", "full_text": "World", "name": "User 2"},
        ]
        log = MagicMock()
        new, dup = _save_tweets(tweets, log)
        assert new == 2
        assert dup == 0
        assert db.get_bookmark_count() == 2

    def test_skip_duplicates(self, memory_db):
        tweets = [{"tweet_id": "t1", "screen_name": "u", "full_text": "Hi", "name": ""}]
        log = MagicMock()
        _save_tweets(tweets, log)
        new, dup = _save_tweets(tweets, log)
        assert new == 0
        assert dup == 1

    def test_skip_empty_id(self, memory_db):
        tweets = [{"tweet_id": "", "screen_name": "u", "full_text": "Hi"}]
        log = MagicMock()
        new, dup = _save_tweets(tweets, log)
        assert new == 0


class TestRunImport:
    """匯入主流程（mock HTTP）"""

    def test_single_page_import(self, memory_db, sample_graphql):
        """單頁匯入"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = sample_graphql
        mock_response.raise_for_status = MagicMock()

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.request.return_value = mock_response

        request_spec = {
            "method": "GET",
            "url": "https://x.com/api/test",
            "headers": {"auth": "test"},
            "body": None,
        }

        with patch("src.importer.httpx.Client", return_value=mock_client):
            # sample_graphql 有 cursor，第二頁回空 → 停止
            empty_response = MagicMock()
            empty_response.status_code = 200
            empty_response.json.return_value = {"data": {}}
            empty_response.raise_for_status = MagicMock()

            mock_client.request.side_effect = [mock_response, empty_response]
            count = run_import(request_spec, log_fn=lambda m: None)

        assert count == 3  # sample_graphql 有 3 筆推文
        assert db.get_bookmark_count() == 3
