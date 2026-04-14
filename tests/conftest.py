"""測試共用 fixtures"""
import json
import os
import pytest

from src import db


FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


@pytest.fixture
def memory_db():
    """每個測試用獨立的記憶體 DB"""
    db.init_db(":memory:")
    yield
    # 清理全局狀態，確保測試間完全隔離
    if db._cached_conn is not None:
        try:
            db._cached_conn.close()
        except Exception:
            pass
        db._cached_conn = None
    db._db_path = None


@pytest.fixture
def sample_graphql():
    """載入範例 GraphQL 回應"""
    path = os.path.join(FIXTURES_DIR, "sample_graphql.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def sample_curl():
    """載入範例 cURL 指令"""
    path = os.path.join(FIXTURES_DIR, "sample_curl.txt")
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


@pytest.fixture
def sample_bookmark_data():
    """產生測試用書籤 dict"""
    return {
        "tweet_id": "test_001",
        "conversation_id": "test_001",
        "author_handle": "test_user",
        "author_name": "Test User",
        "full_text": "這是測試推文 https://t.co/abc123",
        "summary": "",
        "created_at": "Mon Apr 06 10:00:00 +0000 2026",
        "lang": "zh",
        "favorite_count": 42,
        "retweet_count": 10,
        "reply_count": 3,
        "quote_count": 1,
        "bookmark_count": 20,
        "view_count": 5000,
        "source": "Twitter Web App",
        "canonical_url": "https://x.com/test_user/status/test_001",
        "media_urls": "[]",
        "raw_json": "{}",
    }
