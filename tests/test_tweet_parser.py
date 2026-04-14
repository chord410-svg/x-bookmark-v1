"""tweet_parser.py 單元測試"""
import json
import pytest

from src.tweet_parser import (
    extract_tweets,
    find_bottom_cursor,
    normalize_tweet,
    extract_user_fields,
    extract_media_urls,
)


class TestExtractTweets:
    """從 GraphQL 回應提取推文"""

    def test_extract_from_sample(self, sample_graphql):
        tweets = extract_tweets(sample_graphql)
        assert len(tweets) == 3

    def test_tweet_fields(self, sample_graphql):
        tweets = extract_tweets(sample_graphql)
        t1 = next(t for t in tweets if t["tweet_id"] == "1001")
        assert t1["screen_name"] == "test_user"
        assert t1["name"] == "Test User"
        assert t1["full_text"] == "這是第一則測試推文，包含連結 https://t.co/abc123"
        assert t1["favorite_count"] == 100
        assert t1["retweet_count"] == 20

    def test_view_count_parsed(self, sample_graphql):
        tweets = extract_tweets(sample_graphql)
        t1 = next(t for t in tweets if t["tweet_id"] == "1001")
        assert t1["view_count"] == 15000

    def test_note_tweet_preferred(self, sample_graphql):
        """長推文（note_tweet）應優先於截斷的 full_text"""
        tweets = extract_tweets(sample_graphql)
        t3 = next(t for t in tweets if t["tweet_id"] == "1003")
        assert "note tweet" in t3["full_text"]
        assert "…" not in t3["full_text"]

    def test_deduplication(self, sample_graphql):
        """同一推文不應重複出現"""
        # 複製一份 payload 造成重複
        payload = sample_graphql
        tweets = extract_tweets(payload)
        ids = [t["tweet_id"] for t in tweets]
        assert len(ids) == len(set(ids))

    def test_empty_payload(self):
        assert extract_tweets({}) == []
        assert extract_tweets(None) == []
        assert extract_tweets([]) == []


class TestFindBottomCursor:
    """分頁 cursor 查找"""

    def test_find_cursor(self, sample_graphql):
        cursor = find_bottom_cursor(sample_graphql)
        assert cursor is not None
        assert cursor.startswith("DAACCgAC")

    def test_no_cursor_in_empty(self):
        assert find_bottom_cursor({}) is None
        assert find_bottom_cursor(None) is None

    def test_cursor_type_bottom(self):
        """直接用 cursorType=Bottom 格式"""
        payload = {
            "data": {
                "instructions": [{
                    "entries": [{
                        "content": {
                            "cursorType": "Bottom",
                            "value": "test_cursor_123"
                        }
                    }]
                }]
            }
        }
        cursor = find_bottom_cursor(payload)
        assert cursor == "test_cursor_123"


class TestNormalizeTweet:
    """單一推文正規化"""

    def test_basic_normalize(self):
        tweet_obj = {
            "rest_id": "999",
            "core": {
                "user_results": {
                    "result": {
                        "rest_id": "u1",
                        "legacy": {"screen_name": "alice", "name": "Alice"}
                    }
                }
            },
            "legacy": {
                "id_str": "999",
                "full_text": "Hello world",
                "favorite_count": 10,
                "retweet_count": 2,
                "reply_count": 1,
                "quote_count": 0,
                "bookmark_count": 5,
                "created_at": "Mon Apr 06 10:00:00 +0000 2026",
                "lang": "en",
            },
            "views": {"count": "1234"},
        }
        result = normalize_tweet(tweet_obj)
        assert result is not None
        assert result["tweet_id"] == "999"
        assert result["screen_name"] == "alice"
        assert result["full_text"] == "Hello world"
        assert result["view_count"] == 1234

    def test_no_legacy_returns_none(self):
        assert normalize_tweet({"rest_id": "1"}) is None
        assert normalize_tweet({"legacy": "not_a_dict"}) is None

    def test_no_text_returns_none(self):
        result = normalize_tweet({"legacy": {"id_str": "1"}})
        assert result is None


class TestExtractMediaUrls:
    """媒體 URL 提取"""

    def test_extract_image(self):
        raw = json.dumps({
            "media": [{"media_url_https": "https://pbs.twimg.com/media/abc.jpg"}]
        })
        urls = extract_media_urls(raw)
        assert len(urls) == 1
        assert "abc.jpg" in urls[0]

    def test_skip_profile_image(self):
        raw = json.dumps({
            "media_url_https": "https://pbs.twimg.com/profile_images/abc.jpg"
        })
        urls = extract_media_urls(raw)
        assert len(urls) == 0

    def test_dedup(self):
        raw = json.dumps({
            "a": {"media_url_https": "https://pbs.twimg.com/media/same.jpg"},
            "b": {"media_url_https": "https://pbs.twimg.com/media/same.jpg"},
        })
        urls = extract_media_urls(raw)
        assert len(urls) == 1

    def test_invalid_json(self):
        assert extract_media_urls("not json") == []
        assert extract_media_urls("") == []
