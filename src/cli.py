"""X 書籤全文抓取工具 — CLI 命令列入口"""
from __future__ import annotations

import argparse
import sys

from src import db
from src.logger import get_logger

_logger = get_logger(__name__)


def cmd_import(args):
    """匯入書籤"""
    from src.pipeline import Pipeline
    db.init_db()
    p = Pipeline(log_fn=print)

    if args.curl:
        with open(args.curl, encoding="utf-8") as f:
            curl_text = f.read()
        p.stage1_import("curl", curl_text)
    else:
        p.stage1_import("auto")


def cmd_fetch(args):
    """抓取連結文章"""
    from src.pipeline import Pipeline
    db.init_db()
    p = Pipeline(log_fn=print)
    p.stage2_fetch_links()


def cmd_summarize(args):
    """AI 摘要"""
    from src.pipeline import Pipeline
    db.init_db()
    p = Pipeline(log_fn=print)
    p.stage3_summarize()


def cmd_run(args):
    """全流程"""
    from src.pipeline import Pipeline
    db.init_db()
    p = Pipeline(log_fn=print)

    if args.curl:
        with open(args.curl, encoding="utf-8") as f:
            curl_text = f.read()
        p.run_all("curl", curl_text)
    else:
        p.run_all("auto")


def cmd_sync(args):
    """快速同步"""
    from src.pipeline import Pipeline
    db.init_db()
    p = Pipeline(log_fn=print)
    p.stage1_import("sync")


def cmd_export(args):
    """匯出"""
    from src import exporter
    db.init_db()

    fmt = args.format
    out = args.output
    if not out:
        out = f"x-bookmarks-export.{fmt}"

    if fmt == "json":
        count = exporter.export_to_json(out)
    elif fmt == "csv":
        count = exporter.export_to_csv(out)
    elif fmt == "md":
        count = exporter.export_to_markdown(out)
    else:
        print(f"不支援的格式：{fmt}")
        return
    print(f"已匯出 {count} 筆書籤到 {out}")


def cmd_status(args):
    """顯示統計"""
    db.init_db()
    total = db.get_bookmark_count()
    sync = db.get_sync_state()
    tags = db.get_all_tags()
    without_summary = len(db.get_bookmarks_without_summary())
    without_links = len(db.get_bookmarks_without_links())

    print("═══ X 書籤統計 ═══")
    print(f"  書籤總數：{total}")
    print(f"  標籤總數：{len(tags)}")
    print(f"  待摘要：  {without_summary}")
    print(f"  待抓連結：{without_links}")
    print(f"  上次同步：{sync.last_sync_at or '尚未同步'}")
    if tags:
        print("\n  標籤列表：")
        for t in tags[:20]:
            print(f"    - {t.name}")
        if len(tags) > 20:
            print(f"    ... 還有 {len(tags) - 20} 個")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.cli",
        description="X 書籤全文抓取工具",
    )
    sub = parser.add_subparsers(dest="command")

    # import
    p_import = sub.add_parser("import", help="匯入 X 書籤（預設自動讀 Chrome）")
    p_import.add_argument("--curl", metavar="FILE", help="手動指定 cURL 檔案")
    p_import.set_defaults(func=cmd_import)

    # fetch
    p_fetch = sub.add_parser("fetch", help="抓取連結文章")
    p_fetch.set_defaults(func=cmd_fetch)

    # summarize
    p_sum = sub.add_parser("summarize", help="AI 摘要（使用 Claude Sonnet）")
    p_sum.set_defaults(func=cmd_summarize)

    # run
    p_run = sub.add_parser("run", help="全流程（匯入→連結→摘要）")
    p_run.add_argument("--curl", metavar="FILE", help="手動指定 cURL 檔案")
    p_run.set_defaults(func=cmd_run)

    # sync
    p_sync = sub.add_parser("sync", help="快速同步（用上次認證）")
    p_sync.set_defaults(func=cmd_sync)

    # export
    p_exp = sub.add_parser("export", help="匯出書籤")
    p_exp.add_argument("--format", choices=["json", "csv", "md"], default="json")
    p_exp.add_argument("--output", "-o", metavar="FILE", help="輸出檔路徑")
    p_exp.set_defaults(func=cmd_export)

    # status
    p_stat = sub.add_parser("status", help="統計 dashboard")
    p_stat.set_defaults(func=cmd_status)

    return parser


def main():
    _logger.info("CLI 啟動，args=%s", sys.argv[1:])
    parser = build_parser()
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(0)
    args.func(args)


if __name__ == "__main__":
    main()
