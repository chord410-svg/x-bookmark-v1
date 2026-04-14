"""models.py 單元測試"""
from src.models import Bookmark, Tag, SyncState


def test_bookmark_defaults():
    """Bookmark 預設值正確"""
    bk = Bookmark()
    assert bk.id is None
    assert bk.tweet_id == ""
    assert bk.full_text == ""
    assert bk.tags == []
    assert bk.media_urls == "[]"
    assert bk.linked_urls == "[]"
    assert bk.favorite_count == 0


def test_bookmark_with_values():
    """Bookmark 可正常賦值"""
    bk = Bookmark(
        id=1,
        tweet_id="12345",
        author_handle="user1",
        full_text="Hello world",
        favorite_count=100,
        tags=["AI", "tech"],
    )
    assert bk.id == 1
    assert bk.tweet_id == "12345"
    assert bk.author_handle == "user1"
    assert bk.tags == ["AI", "tech"]


def test_tag_defaults():
    t = Tag()
    assert t.id == 0
    assert t.color == "#4a90d9"


def test_sync_state_defaults():
    s = SyncState()
    assert s.last_cursor == ""
    assert s.total_imported == 0
