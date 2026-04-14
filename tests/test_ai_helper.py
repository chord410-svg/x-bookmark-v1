"""ai_helper.py 單元測試"""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from src.ai_helper import (
    summarize_and_classify,
    batch_summarize,
    _parse_json_response,
    _fallback,
)


class TestParseJsonResponse:
    """JSON 回應解析（各種異常格式）"""

    def test_clean_json(self):
        raw = '{"summary": "測試摘要", "tags": ["AI"]}'
        result = _parse_json_response(raw)
        assert result["summary"] == "測試摘要"

    def test_with_code_block(self):
        raw = '```json\n{"summary": "測試", "tags": ["AI"]}\n```'
        result = _parse_json_response(raw)
        assert result["summary"] == "測試"

    def test_with_trailing_comma(self):
        raw = '{"summary": "測試", "tags": ["AI",]}'
        result = _parse_json_response(raw)
        assert result is not None

    def test_with_extra_text(self):
        raw = 'Here is the result:\n{"summary": "測試", "tags": ["AI"]}\nDone!'
        result = _parse_json_response(raw)
        assert result["summary"] == "測試"

    def test_array_response(self):
        raw = '[{"summary": "a", "tags": []}, {"summary": "b", "tags": []}]'
        result = _parse_json_response(raw)
        assert isinstance(result, list)
        assert len(result) == 2

    def test_invalid(self):
        assert _parse_json_response("not json at all") is None
        assert _parse_json_response("") is None


class TestFallback:
    """fallback 行為"""

    def test_short_text(self):
        result = _fallback("短文字")
        assert result["summary"] == "短文字"
        assert result["tags"] == []

    def test_long_text(self):
        result = _fallback("A" * 200)
        assert result["summary"].endswith("...")
        assert len(result["summary"]) <= 84  # 80 + "..."


class TestSummarizeAndClassify:
    """單筆摘要"""

    def test_success(self):
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = '{"summary": "AI 摘要測試", "tags": ["AI", "測試"]}'

        with patch("src.ai_helper.subprocess.run", return_value=mock_result):
            result = summarize_and_classify("推文全文", "test_user")

        assert result["summary"] == "AI 摘要測試"
        assert "AI" in result["tags"]

    def test_with_linked_content(self):
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = '{"summary": "含文章摘要", "tags": ["教學"]}'

        with patch("src.ai_helper.subprocess.run", return_value=mock_result) as mock_run:
            result = summarize_and_classify("推文", "user", "外部文章全文")

        # 確認 prompt 包含連結文章（透過 stdin 傳入）
        call_kwargs = mock_run.call_args[1]
        prompt = call_kwargs.get("input", "")
        assert "連結文章" in prompt

    def test_fallback_on_error(self):
        with patch("src.ai_helper.subprocess.run", side_effect=FileNotFoundError):
            result = summarize_and_classify("推文全文", "user")
        assert result["tags"] == []
        assert "推文全文" in result["summary"]

    def test_fallback_on_bad_json(self):
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = "not valid json"

        with patch("src.ai_helper.subprocess.run", return_value=mock_result):
            result = summarize_and_classify("推文全文內容", "user")
        assert result["tags"] == []


class TestBatchSummarize:
    """批次摘要"""

    def test_batch_success(self):
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = json.dumps([
            {"summary": "摘要1", "tags": ["AI"]},
            {"summary": "摘要2", "tags": ["工具"]},
        ])

        with patch("src.ai_helper.subprocess.run", return_value=mock_result):
            results = batch_summarize([
                {"full_text": "推文1", "author_handle": "u1"},
                {"full_text": "推文2", "author_handle": "u2"},
            ])

        assert len(results) == 2
        assert results[0]["summary"] == "摘要1"

    def test_batch_fallback_to_single(self):
        """批次失敗時逐筆處理"""
        single_result = MagicMock()
        single_result.returncode = 0
        single_result.stdout = '{"summary": "單筆", "tags": []}'

        call_count = [0]

        def mock_run(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                # 第一次（批次呼叫）失敗
                raise Exception("batch failed")
            return single_result

        with patch("src.ai_helper.subprocess.run", side_effect=mock_run):
            results = batch_summarize([
                {"full_text": "推文1", "author_handle": "u1"},
            ])

        assert len(results) == 1

    def test_empty_input(self):
        assert batch_summarize([]) == []
