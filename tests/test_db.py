"""db.py 單元測試"""
import pytest

from src import db


class TestInsertAndQuery:
    """書籤新增與查詢"""

    def test_insert_bookmark(self, memory_db, sample_bookmark_data):
        row_id = db.insert_bookmark(sample_bookmark_data)
        assert row_id is not None
        assert row_id > 0

    def test_insert_duplicate_returns_none(self, memory_db, sample_bookmark_data):
        db.insert_bookmark(sample_bookmark_data)
        result = db.insert_bookmark(sample_bookmark_data)
        assert result is None

    def test_bookmark_exists(self, memory_db, sample_bookmark_data):
        assert not db.bookmark_exists("test_001")
        db.insert_bookmark(sample_bookmark_data)
        assert db.bookmark_exists("test_001")

    def test_get_all_bookmarks(self, memory_db, sample_bookmark_data):
        db.insert_bookmark(sample_bookmark_data)
        bks = db.get_all_bookmarks()
        assert len(bks) == 1
        assert bks[0].tweet_id == "test_001"
        assert bks[0].author_handle == "test_user"

    def test_get_bookmark_by_id(self, memory_db, sample_bookmark_data):
        row_id = db.insert_bookmark(sample_bookmark_data)
        bk = db.get_bookmark_by_id(row_id)
        assert bk is not None
        assert bk.tweet_id == "test_001"
        assert bk.favorite_count == 42

    def test_get_bookmark_by_id_not_found(self, memory_db):
        assert db.get_bookmark_by_id(999) is None

    def test_delete_bookmark(self, memory_db, sample_bookmark_data):
        row_id = db.insert_bookmark(sample_bookmark_data)
        db.delete_bookmark(row_id)
        assert db.get_bookmark_by_id(row_id) is None

    def test_get_bookmark_count(self, memory_db, sample_bookmark_data):
        assert db.get_bookmark_count() == 0
        db.insert_bookmark(sample_bookmark_data)
        assert db.get_bookmark_count() == 1


class TestSearch:
    """搜尋功能"""

    def test_search_by_text(self, memory_db, sample_bookmark_data):
        db.insert_bookmark(sample_bookmark_data)
        results = db.search_bookmarks("測試")
        assert len(results) == 1

    def test_search_by_author(self, memory_db, sample_bookmark_data):
        db.insert_bookmark(sample_bookmark_data)
        results = db.search_bookmarks("test_user")
        assert len(results) == 1

    def test_search_no_match(self, memory_db, sample_bookmark_data):
        db.insert_bookmark(sample_bookmark_data)
        results = db.search_bookmarks("不存在的內容")
        assert len(results) == 0


class TestUpdate:
    """更新功能"""

    def test_update_summary(self, memory_db, sample_bookmark_data):
        row_id = db.insert_bookmark(sample_bookmark_data)
        db.update_bookmark_summary(row_id, "這是 AI 摘要")
        bk = db.get_bookmark_by_id(row_id)
        assert bk.summary == "這是 AI 摘要"

    def test_update_linked_content(self, memory_db, sample_bookmark_data):
        row_id = db.insert_bookmark(sample_bookmark_data)
        db.update_linked_content(row_id, '["https://example.com"]', "文章全文內容")
        bk = db.get_bookmark_by_id(row_id)
        assert bk.linked_urls == '["https://example.com"]'
        assert bk.linked_content == "文章全文內容"

    def test_get_bookmarks_without_links(self, memory_db, sample_bookmark_data):
        db.insert_bookmark(sample_bookmark_data)
        pending = db.get_bookmarks_without_links()
        assert len(pending) == 1
        assert pending[0].id > 0  # Bookmark 物件，用屬性存取

    def test_get_bookmarks_without_summary(self, memory_db, sample_bookmark_data):
        db.insert_bookmark(sample_bookmark_data)
        pending = db.get_bookmarks_without_summary()
        assert len(pending) == 1
        # 加了摘要後不再出現
        db.update_bookmark_summary(pending[0].id, "已摘要")
        pending2 = db.get_bookmarks_without_summary()
        assert len(pending2) == 0


class TestTags:
    """標籤功能"""

    def test_create_tag(self, memory_db):
        tag_id = db.get_or_create_tag("AI")
        assert tag_id > 0

    def test_get_or_create_existing(self, memory_db):
        id1 = db.get_or_create_tag("AI")
        id2 = db.get_or_create_tag("AI")
        assert id1 == id2

    def test_add_tag_to_bookmark(self, memory_db, sample_bookmark_data):
        row_id = db.insert_bookmark(sample_bookmark_data)
        db.add_tag_to_bookmark(row_id, "AI")
        db.add_tag_to_bookmark(row_id, "Python")
        bk = db.get_bookmark_by_id(row_id)
        assert set(bk.tags) == {"AI", "Python"}

    def test_remove_tag_from_bookmark(self, memory_db, sample_bookmark_data):
        row_id = db.insert_bookmark(sample_bookmark_data)
        db.add_tag_to_bookmark(row_id, "AI")
        db.remove_tag_from_bookmark(row_id, "AI")
        bk = db.get_bookmark_by_id(row_id)
        assert bk.tags == []

    def test_get_all_tags(self, memory_db):
        db.get_or_create_tag("AI")
        db.get_or_create_tag("Python")
        tags = db.get_all_tags()
        assert len(tags) == 2
        names = {t.name for t in tags}
        assert names == {"AI", "Python"}

    def test_tags_loaded_with_get_all_bookmarks(self, memory_db, sample_bookmark_data):
        """get_all_bookmarks 應一次載入標籤（避免 N+1）"""
        row_id = db.insert_bookmark(sample_bookmark_data)
        db.add_tag_to_bookmark(row_id, "AI")
        db.add_tag_to_bookmark(row_id, "工具")
        bks = db.get_all_bookmarks()
        assert set(bks[0].tags) == {"AI", "工具"}

    def test_auto_color_assignment(self, memory_db):
        """自動配色不重複"""
        id1 = db.get_or_create_tag("tag1")
        id2 = db.get_or_create_tag("tag2")
        tags = db.get_all_tags()
        colors = [t.color for t in tags]
        assert colors[0] != colors[1]


class TestSyncState:
    """同步狀態"""

    def test_default_sync_state(self, memory_db):
        state = db.get_sync_state()
        assert state.last_cursor == ""
        assert state.total_imported == 0

    def test_update_sync_state(self, memory_db):
        db.update_sync_state(cursor="abc123", total=50)
        state = db.get_sync_state()
        assert state.last_cursor == "abc123"
        assert state.total_imported == 50
        assert state.last_sync_at != ""

    def test_save_and_get_request(self, memory_db):
        db.save_request_spec('{"url": "test"}')
        saved = db.get_saved_request()
        assert saved == '{"url": "test"}'
