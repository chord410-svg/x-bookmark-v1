"""pipeline.py 端到端測試"""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from src import db
from src.pipeline import Pipeline


class TestPipelineStage1:
    """階段 1 測試"""

    def test_import_with_curl(self, memory_db, sample_graphql, sample_curl):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.raise_for_status = MagicMock()

        # 第一次回正常 payload，第二次回空（結束分頁）
        mock_response.json.side_effect = [sample_graphql, {"data": {}}]

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.request.return_value = mock_response

        logs = []
        p = Pipeline(log_fn=logs.append)

        with patch("src.importer.httpx.Client", return_value=mock_client):
            count = p.stage1_import("curl", sample_curl)

        assert count == 3
        assert db.get_bookmark_count() == 3


class TestPipelineStage3:
    """階段 3 測試"""

    def test_summarize_pending(self, memory_db, sample_bookmark_data):
        # 先插入一筆無摘要的書籤
        db.insert_bookmark(sample_bookmark_data)

        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = json.dumps([
            {"summary": "測試摘要", "tags": ["AI", "測試"]}
        ])

        logs = []
        p = Pipeline(log_fn=logs.append)

        with patch("src.ai_helper.subprocess.run", return_value=mock_result):
            done = p.stage3_summarize()

        assert done == 1
        bk = db.get_all_bookmarks()[0]
        assert bk.summary == "測試摘要"
        assert set(bk.tags) == {"AI", "測試"}

    def test_skip_if_all_summarized(self, memory_db, sample_bookmark_data):
        row_id = db.insert_bookmark(sample_bookmark_data)
        db.update_bookmark_summary(row_id, "已有摘要")

        logs = []
        p = Pipeline(log_fn=logs.append)
        done = p.stage3_summarize()
        assert done == 0


class TestPipelineStage2:
    """階段 2 測試"""

    def test_fetch_links_pending(self, memory_db, sample_bookmark_data):
        """stage2 呼叫 batch_fetch_links 處理待抓取書籤"""
        db.insert_bookmark(sample_bookmark_data)

        logs = []
        p = Pipeline(log_fn=logs.append)

        with patch("src.link_fetcher.expand_tco_url", return_value="https://example.com"):
            with patch("src.link_fetcher.fetch_article_via_jina", return_value="全文" * 20):
                with patch("src.link_fetcher.time.sleep"):
                    fetched = p.stage2_fetch_links()

        assert fetched == 1

    def test_fetch_links_none_pending(self, memory_db, sample_bookmark_data):
        """沒有待處理書籤時回傳 0"""
        row_id = db.insert_bookmark(sample_bookmark_data)
        db.update_linked_content(row_id, "[]", "已有內容")

        logs = []
        p = Pipeline(log_fn=logs.append)
        fetched = p.stage2_fetch_links()
        assert fetched == 0


class TestPipelineRunAll:
    """run_all 整合測試"""

    def test_run_all_continues_stages_on_zero_new(self, memory_db, sample_bookmark_data):
        """FIX-8 驗證：new_count==0 時仍執行階段 2/3"""
        # 預先插入一筆無摘要無連結的書籤
        db.insert_bookmark(sample_bookmark_data)

        logs = []
        p = Pipeline(log_fn=logs.append)

        # stage1 模擬回傳 0（沒有新書籤）
        with patch.object(p, "stage1_import", return_value=0):
            with patch("src.link_fetcher.expand_tco_url", return_value="https://example.com"):
                with patch("src.link_fetcher.fetch_article_via_jina", return_value="全文" * 20):
                    with patch("src.link_fetcher.time.sleep"):
                        mock_result = MagicMock()
                        mock_result.returncode = 0
                        mock_result.stdout = json.dumps([
                            {"summary": "摘要", "tags": ["AI"]}
                        ])
                        with patch("src.ai_helper.subprocess.run", return_value=mock_result):
                            p.run_all()

        # 確認階段 2 和 3 有執行
        log_text = "\n".join(logs)
        assert "階段 2" in log_text
        assert "階段 3" in log_text
