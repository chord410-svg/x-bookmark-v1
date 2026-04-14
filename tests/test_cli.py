"""cli.py 命令列 smoke 測試"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src import db
from src.cli import build_parser, cmd_status, cmd_export


class TestBuildParser:
    """CLI parser 建構"""

    def test_parser_has_subcommands(self):
        parser = build_parser()
        # 驗證 parser 可以解析各子指令
        for cmd in ["import", "fetch", "summarize", "run", "sync", "export", "status"]:
            args = parser.parse_args([cmd])
            assert args.command == cmd

    def test_export_format_options(self):
        parser = build_parser()
        for fmt in ["json", "csv", "md"]:
            args = parser.parse_args(["export", "--format", fmt])
            assert args.format == fmt

    def test_export_default_format(self):
        parser = build_parser()
        args = parser.parse_args(["export"])
        assert args.format == "json"

    def test_import_curl_option(self):
        parser = build_parser()
        args = parser.parse_args(["import", "--curl", "test.txt"])
        assert args.curl == "test.txt"

    def test_no_command_shows_help(self):
        parser = build_parser()
        args = parser.parse_args([])
        assert args.command is None


class TestCmdStatus:
    """status 指令"""

    def test_status_runs(self, memory_db, capsys):
        """status 在空 DB 上可正常執行"""
        args = MagicMock()
        # 跳過 init_db（memory_db fixture 已初始化）
        with patch("src.cli.db.init_db"):
            cmd_status(args)
        output = capsys.readouterr().out
        assert "書籤總數" in output
        assert "0" in output

    def test_status_with_data(self, memory_db, sample_bookmark_data, capsys):
        """有資料時顯示正確統計"""
        db.insert_bookmark(sample_bookmark_data)
        db.add_tag_to_bookmark(1, "AI")

        args = MagicMock()
        with patch("src.cli.db.init_db"):
            cmd_status(args)
        output = capsys.readouterr().out
        assert "1" in output
        assert "AI" in output


class TestCmdExport:
    """export 指令"""

    def test_export_json(self, memory_db, sample_bookmark_data, tmp_path):
        db.insert_bookmark(sample_bookmark_data)
        out = str(tmp_path / "test.json")

        args = MagicMock()
        args.format = "json"
        args.output = out
        with patch("src.cli.db.init_db"):
            cmd_export(args)

        import json
        from pathlib import Path
        data = json.loads(Path(out).read_text(encoding="utf-8"))
        assert len(data["bookmarks"]) == 1

    def test_export_csv(self, memory_db, sample_bookmark_data, tmp_path):
        db.insert_bookmark(sample_bookmark_data)
        out = str(tmp_path / "test.csv")

        args = MagicMock()
        args.format = "csv"
        args.output = out
        with patch("src.cli.db.init_db"):
            cmd_export(args)

        from pathlib import Path
        content = Path(out).read_text(encoding="utf-8")
        assert "test_user" in content
