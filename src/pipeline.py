"""X 書籤工具 — 三階段 Pipeline 協調器"""
from __future__ import annotations

from typing import Callable, Optional

from src import db
from src.importer import auto_grab, parse_curl_command, run_import
from src.link_fetcher import batch_fetch_links
from src.ai_helper import batch_summarize
from src.logger import get_logger


class Pipeline:
    """三階段協調器：匯入 → 連結抓取 → AI 摘要"""

    def __init__(
        self,
        log_fn: Optional[Callable[[str], None]] = None,
        progress_fn: Optional[Callable[[str], None]] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ):
        self.log_fn = log_fn or print
        self.progress_fn = progress_fn or (lambda msg: None)
        self.stop_check = stop_check or (lambda: False)
        self._logger = get_logger(__name__)
        self._logger.info("Pipeline 初始化")

    def run_all(self, auth_method: str = "auto", curl_text: str = ""):
        """一鍵全流程"""
        self.log_fn("══ 開始全流程 ══\n")

        # 階段 1
        new_count = self.stage1_import(auth_method, curl_text)
        if new_count == 0:
            self.log_fn("沒有新書籤，但繼續檢查舊書籤是否需要處理")

        if self.stop_check():
            return

        # 階段 2
        self.stage2_fetch_links()

        if self.stop_check():
            return

        # 階段 3
        self.stage3_summarize()

        self.log_fn("\n══ 全流程完成 ══")

    def stage1_import(self, auth_method: str = "auto", curl_text: str = "") -> int:
        """階段 1：匯入書籤"""
        self.log_fn("══ 階段 1：匯入書籤 ══")

        if auth_method == "auto":
            self.log_fn("使用自動認證（讀取 Chrome cookies）...")
            request_spec = auto_grab()
        elif auth_method == "curl":
            self.log_fn("使用手動 cURL...")
            request_spec = parse_curl_command(curl_text)
        elif auth_method == "sync":
            saved = db.get_saved_request()
            if not saved:
                self.log_fn("沒有儲存的認證，請先用其他方式匯入一次")
                return 0
            import json
            request_spec = json.loads(saved)
            self.log_fn("使用上次儲存的認證...")
        else:
            raise ValueError(f"不支援的認證方式：{auth_method}")

        return run_import(
            request_spec,
            log_fn=self.log_fn,
            progress_fn=self.progress_fn,
            stop_check=self.stop_check,
        )

    def stage2_fetch_links(self) -> int:
        """階段 2：抓取連結文章"""
        self.log_fn("\n══ 階段 2：抓取連結文章 ══")
        return batch_fetch_links(
            log_fn=self.log_fn,
            progress_fn=self.progress_fn,
            stop_check=self.stop_check,
        )

    def stage3_summarize(self) -> int:
        """階段 3：AI 摘要 + 標籤"""
        self.log_fn("\n══ 階段 3：AI 摘要 ══")

        pending = db.get_bookmarks_without_summary()
        if not pending:
            self.log_fn("所有書籤都已有摘要，跳過")
            return 0

        self.log_fn(f"共 {len(pending)} 筆需要摘要...")

        # 組裝批次資料
        batch_data = [
            {
                "full_text": bk.full_text,
                "author_handle": bk.author_handle,
                "linked_content": bk.linked_content,
            }
            for bk in pending
        ]

        results = batch_summarize(batch_data)
        done = 0

        for bk, ai_data in zip(pending, results):
            if self.stop_check():
                self.log_fn("AI 摘要被停止")
                break

            summary = ai_data.get("summary", "")
            tags = ai_data.get("tags", [])

            if summary:
                db.update_bookmark_summary(bk.id, summary)
            for tag_name in tags:
                db.add_tag_to_bookmark(bk.id, tag_name)

            done += 1
            self.log_fn(f"  [{done}/{len(pending)}] @{bk.author_handle}: {summary[:40]}")
            self.progress_fn(f"AI 摘要中... {done}/{len(pending)}")

        self.log_fn(f"AI 摘要完成，共處理 {done} 筆")
        return done
