"""exporter.py 單元測試"""
from __future__ import annotations

import json
import os
import tempfile

import pytest

from src import db
from src.exporter import export_to_json, export_to_csv, export_to_markdown, import_from_json


class TestJsonExport:
    """JSON 匯出"""

    def test_export_empty(self, memory_db):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = f.name
        try:
            count = export_to_json(path)
            assert count == 0
            data = json.loads(open(path, encoding="utf-8").read())
            assert data["version"] == 2
            assert data["bookmarks"] == []
        finally:
            os.unlink(path)

    def test_export_with_data(self, memory_db, sample_bookmark_data):
        row_id = db.insert_bookmark(sample_bookmark_data)
        db.add_tag_to_bookmark(row_id, "AI")

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = f.name
        try:
            count = export_to_json(path)
            assert count == 1
            data = json.loads(open(path, encoding="utf-8").read())
            bk = data["bookmarks"][0]
            assert bk["tweet_id"] == "test_001"
            assert "AI" in bk["tags"]
        finally:
            os.unlink(path)


class TestJsonImport:
    """JSON 匯入"""

    def test_import(self, memory_db):
        data = {
            "version": 2,
            "bookmarks": [
                {
                    "tweet_id": "import_001",
                    "author_handle": "imported_user",
                    "full_text": "匯入的推文",
                    "tags": ["imported"],
                }
            ],
            "tags": [{"name": "imported", "color": "#ff0000"}],
        }

        with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False, encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
            path = f.name

        try:
            count = import_from_json(path)
            assert count == 1
            bk = db.get_all_bookmarks()[0]
            assert bk.tweet_id == "import_001"
            assert "imported" in bk.tags
        finally:
            os.unlink(path)

    def test_skip_existing(self, memory_db, sample_bookmark_data):
        db.insert_bookmark(sample_bookmark_data)

        data = {
            "version": 2,
            "bookmarks": [{"tweet_id": "test_001", "full_text": "重複"}],
            "tags": [],
        }

        with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False, encoding="utf-8") as f:
            json.dump(data, f)
            path = f.name

        try:
            count = import_from_json(path)
            assert count == 0  # 重複跳過
        finally:
            os.unlink(path)


class TestJsonRoundTrip:
    """JSON 匯出→匯入往返測試（FIX-12 驗證）"""

    def test_export_import_roundtrip(self, memory_db, sample_bookmark_data):
        """匯出的 JSON（含真正陣列 media_urls）能正確匯入回來"""
        row_id = db.insert_bookmark(sample_bookmark_data)
        db.add_tag_to_bookmark(row_id, "AI")
        db.update_linked_content(row_id, '["https://example.com"]', "文章全文")

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, encoding="utf-8", mode="w") as f:
            path = f.name

        try:
            export_to_json(path)

            # 確認匯出的 media_urls 是陣列不是字串
            data = json.loads(open(path, encoding="utf-8").read())
            assert isinstance(data["bookmarks"][0]["media_urls"], list)
            assert isinstance(data["bookmarks"][0]["linked_urls"], list)

            # 清空 DB 再匯入
            db._get_conn().execute("DELETE FROM bookmark_tags")
            db._get_conn().execute("DELETE FROM bookmarks")

            count = import_from_json(path)
            assert count == 1

            bk = db.get_all_bookmarks()[0]
            assert bk.tweet_id == "test_001"
            assert "AI" in bk.tags
        finally:
            os.unlink(path)

    def test_import_with_array_media_urls(self, memory_db):
        """匯入時 media_urls 為陣列格式不會 crash"""
        data = {
            "version": 2,
            "bookmarks": [
                {
                    "tweet_id": "array_001",
                    "author_handle": "user",
                    "full_text": "test",
                    "media_urls": ["https://pbs.twimg.com/media/test.jpg"],
                    "tags": [],
                }
            ],
            "tags": [],
        }

        with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False, encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
            path = f.name

        try:
            count = import_from_json(path)
            assert count == 1
            bk = db.get_all_bookmarks()[0]
            # media_urls 存在 DB 中是 JSON 字串
            assert "pbs.twimg.com" in bk.media_urls
        finally:
            os.unlink(path)


class TestCsvExport:
    """CSV 匯出"""

    def test_export(self, memory_db, sample_bookmark_data):
        db.insert_bookmark(sample_bookmark_data)

        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
            path = f.name
        try:
            count = export_to_csv(path)
            assert count == 1
            content = open(path, encoding="utf-8").read()
            assert "test_user" in content
        finally:
            os.unlink(path)


class TestMarkdownExport:
    """Markdown 匯出"""

    def test_export(self, memory_db, sample_bookmark_data):
        db.insert_bookmark(sample_bookmark_data)

        with tempfile.NamedTemporaryFile(suffix=".md", delete=False) as f:
            path = f.name
        try:
            count = export_to_markdown(path)
            assert count == 1
            content = open(path, encoding="utf-8").read()
            assert "@test_user" in content
        finally:
            os.unlink(path)
