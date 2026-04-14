"""X 書籤工具 — GUI 主應用程式"""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox
from typing import List, Optional, Set

from src import db
from src.gui.card_area import CardArea
from src.gui.detail_dialog import DetailDialog
from src.gui.sidebar import Sidebar
from src.gui.styles import (
    BG_MAIN, BG_SIDEBAR, FG_PRIMARY, FG_SECONDARY,
    FONT_BODY, FONT_SMALL, FONT_STATS,
    SIDEBAR_WIDTH, WINDOW_MIN_W, WINDOW_MIN_H,
)
from src.models import Bookmark


class App(tk.Tk):
    """X 書籤工具主視窗"""

    def __init__(self):
        super().__init__()
        self.title("X 書籤工具")
        self.geometry("1200x800")
        self.minsize(WINDOW_MIN_W, WINDOW_MIN_H)
        self.configure(bg=BG_MAIN)

        # macOS Retina 支援（Tk 8.5 上 scaling 2.0 會破壞 Entry 文字渲染，停用）
        # try:
        #     self.tk.call("tk", "scaling", 2.0)
        # except tk.TclError:
        #     pass

        # 狀態
        self._all_bookmarks: List[Bookmark] = []
        self._highlight_ids: Optional[Set[int]] = None
        self._selected_tags: List[str] = []
        self._search_keyword: str = ""
        self._sort_key: str = "time"
        self._running_task: bool = False

        # 初始化 DB
        db.init_db()

        # 建立介面
        self._build_ui()
        self._refresh_data()

        # macOS 全域右鍵支援
        self.bind_all("<Button-2>", lambda e: None)

        # DEBUG：按 Ctrl+D / Cmd+D / F5 顯示 scroll 資訊
        self.bind_all("<Control-d>", self._debug_scroll)
        self.bind_all("<Command-d>", self._debug_scroll)
        self.bind_all("<Mod1-d>", self._debug_scroll)
        self.bind_all("<F5>", self._debug_scroll)

    def _build_ui(self):
        """建立主介面佈局"""
        # 左側邊欄
        self.sidebar = Sidebar(
            self,
            on_search=self._on_search,
            on_tag_filter=self._on_tag_filter,
            on_sort=self._on_sort,
            on_action=self._on_action,
            on_url_add=self._on_url_add,
        )
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y)

        # 右側主區域（卡片 + 狀態列）
        right_frame = tk.Frame(self, bg=BG_MAIN)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # 卡片區
        self.card_area = CardArea(
            right_frame,
            on_card_click=self._on_card_click,
            on_card_action=self._on_card_action,
        )
        self.card_area.pack(fill=tk.BOTH, expand=True)

        # 底部狀態列
        self.status_bar = tk.Frame(right_frame, bg=BG_SIDEBAR, height=32)
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        self.status_bar.pack_propagate(False)

        self.status_label = tk.Label(
            self.status_bar, text="就緒",
            bg=BG_SIDEBAR, fg=FG_SECONDARY,
            font=FONT_STATS, anchor="w", padx=12,
        )
        self.status_label.pack(fill=tk.X, expand=True)

    def _debug_scroll(self, _event=None):
        """DEBUG：scroll 診斷 → 寫入檔案"""
        import os
        ca = self.card_area
        ca._inner.update_idletasks()
        sr = ca._canvas.cget("scrollregion")
        req_h = ca._inner.winfo_reqheight()
        actual_h = ca._inner.winfo_height()
        canvas_h = ca._canvas.winfo_height()
        canvas_w = ca._canvas.winfo_width()
        yview = ca._canvas.yview()
        cards = len(ca._card_widgets)
        bbox = ca._canvas.bbox("all")
        info = (f"cards={cards} canvas_w={canvas_w} canvas_h={canvas_h}\n"
                f"inner_req_h={req_h} inner_actual_h={actual_h}\n"
                f"scrollregion={sr}\n"
                f"bbox={bbox}\n"
                f"yview={yview[0]:.4f}-{yview[1]:.4f}\n")
        path = os.path.join(os.path.dirname(__file__), "..", "..", "data", "scroll_debug.txt")
        with open(path, "a") as f:
            f.write(f"--- {self._scroll_debug_count if hasattr(self, '_scroll_debug_count') else 0} ---\n")
            f.write(info + "\n")
        if not hasattr(self, '_scroll_debug_count'):
            self._scroll_debug_count = 0
        self._scroll_debug_count += 1
        self.status_label.config(text=f"DEBUG 已寫入 ({self._scroll_debug_count})")

    # ── 資料操作 ──

    def _refresh_data(self):
        """重新從 DB 載入全部資料"""
        self._all_bookmarks = db.get_all_bookmarks()
        tags = db.get_all_tags()
        self.sidebar.update_tags([(t.name, t.color) for t in tags])

        pending_links = len(db.get_bookmarks_without_links())
        pending_summary = len(db.get_bookmarks_without_summary())
        self.sidebar.update_stats(len(self._all_bookmarks), pending_links, pending_summary)

        self._apply_filter_and_display()

    def _apply_filter_and_display(self):
        """套用搜尋、標籤、排序，更新卡片顯示"""
        bookmarks = self._sort_bookmarks(self._all_bookmarks)

        # 計算哪些書籤符合篩選
        if not self._search_keyword and not self._selected_tags:
            # 無篩選：全部亮
            self._highlight_ids = None
        else:
            self._highlight_ids = set()
            for bk in bookmarks:
                if self._matches_filter(bk):
                    self._highlight_ids.add(bk.id)

        self.card_area.display_bookmarks(bookmarks, self._highlight_ids)
        self._update_status()

    def _matches_filter(self, bk: Bookmark) -> bool:
        """判斷書籤是否符合篩選條件"""
        # 標籤篩選
        if self._selected_tags:
            if not any(t in bk.tags for t in self._selected_tags):
                return False

        # 搜尋篩選
        if self._search_keyword:
            kw = self._search_keyword.lower()
            searchable = (
                (bk.full_text or "").lower()
                + " " + (bk.author_handle or "").lower()
                + " " + (bk.author_name or "").lower()
                + " " + (bk.summary or "").lower()
            )
            if kw not in searchable:
                return False

        return True

    def _sort_bookmarks(self, bookmarks: List[Bookmark]) -> List[Bookmark]:
        """排序書籤"""
        key_map = {
            "time": lambda b: b.created_at or "",
            "favorites": lambda b: b.favorite_count or 0,
            "views": lambda b: b.view_count or 0,
            "retweets": lambda b: b.retweet_count or 0,
        }
        key_fn = key_map.get(self._sort_key, key_map["time"])
        return sorted(bookmarks, key=key_fn, reverse=True)

    def _update_status(self):
        """更新底部狀態列"""
        total = len(self._all_bookmarks)
        if self._highlight_ids is not None:
            matched = len(self._highlight_ids)
            self.status_label.config(text=f"共 {total} 筆書籤 | 篩選命中 {matched} 筆")
        else:
            self.status_label.config(text=f"共 {total} 筆書籤")

    # ── 回呼：側邊欄 ──

    def _on_search(self, keyword: str):
        """搜尋框輸入"""
        self._search_keyword = keyword.strip()
        self._apply_filter_and_display()

    def _on_tag_filter(self, tags: List[str]):
        """標籤篩選變更"""
        self._selected_tags = tags
        self._apply_filter_and_display()

    def _on_sort(self, sort_key: str):
        """排序方式變更"""
        self._sort_key = sort_key
        self._apply_filter_and_display()

    def _on_action(self, action: str):
        """操作按鈕"""
        if self._running_task:
            messagebox.showwarning("進行中", "有任務正在執行，請等待完成")
            return

        action_map = {
            "import": ("匯入書籤", self._task_import),
            "fetch": ("抓取連結", self._task_fetch),
            "summarize": ("AI 摘要", self._task_summarize),
            "run_all": ("全流程", self._task_run_all),
        }

        if action not in action_map:
            return

        name, task_fn = action_map[action]
        self._running_task = True
        self.status_label.config(text=f"{name}執行中...")

        # 背景執行
        thread = threading.Thread(target=self._run_task, args=(task_fn, name), daemon=True)
        thread.start()

    def _run_task(self, task_fn, name: str):
        """在背景執行任務。task_fn 可回傳字串作為完成訊息。"""
        done_msg = f"{name}完成"
        try:
            result = task_fn()
            if isinstance(result, str):
                done_msg = result
        except Exception as e:
            self.after(0, lambda: messagebox.showerror("錯誤", f"{name}失敗：{e}"))
        finally:
            self._running_task = False
            self.after(0, self._refresh_data)
            self.after(0, lambda m=done_msg: self.status_label.config(text=m))

    def _task_import(self):
        from src.pipeline import Pipeline
        p = Pipeline(
            log_fn=lambda msg: self.after(0, lambda m=msg: self.status_label.config(text=m)),
        )
        new_count = p.stage1_import("auto")
        # 匯入完成後自動執行 AI 摘要（問題5）
        p.stage3_summarize()
        return f"匯入完成：新增 {new_count} 筆，AI 摘要已更新"

    def _task_fetch(self):
        from src.pipeline import Pipeline
        p = Pipeline(
            log_fn=lambda msg: self.after(0, lambda m=msg: self.status_label.config(text=m)),
        )
        p.stage2_fetch_links()

    def _task_summarize(self):
        from src.pipeline import Pipeline
        p = Pipeline(
            log_fn=lambda msg: self.after(0, lambda m=msg: self.status_label.config(text=m)),
        )
        p.stage3_summarize()

    def _task_run_all(self):
        from src.pipeline import Pipeline
        p = Pipeline(
            log_fn=lambda msg: self.after(0, lambda m=msg: self.status_label.config(text=m)),
        )
        p.run_all("auto")

    def _on_url_add(self, url: str):
        """側欄 URL 輸入欄回呼：存 DB → 背景抓取全文 + AI 摘要 → 刷新卡片。"""
        import hashlib
        from src.link_fetcher import process_single_tweet_content

        def _log(msg: str):
            self.after(0, lambda m=msg: (
                self.sidebar.set_url_status(m),
                self.status_label.config(text=m),
            ))

        # 去重：相同 URL → 相同 tweet_id
        tweet_id = f"manual_{hashlib.md5(url.encode()).hexdigest()[:16]}"
        row_id = db.insert_bookmark({
            "tweet_id": tweet_id,
            "canonical_url": url,
            "full_text": url,
            "source": "manual",
        })

        if row_id is None:
            self.after(0, lambda: self.sidebar.set_url_status("此 URL 已存在"))
            self.after(0, lambda: self.sidebar.set_url_input_enabled(True))
            return

        self._refresh_data()

        def _process():
            try:
                process_single_tweet_content(row_id, url, log_fn=_log)
                from src.pipeline import Pipeline
                Pipeline(log_fn=_log).stage3_summarize()
            except Exception:
                pass
            finally:
                self.after(0, self._refresh_data)
                self.after(0, lambda: self.sidebar.set_url_status(f"已新增：{url[:45]}"))
                self.after(0, lambda: self.sidebar.set_url_input_enabled(True))
                self.after(0, lambda: self.status_label.config(text=f"已新增書籤：{url[:60]}"))

        threading.Thread(target=_process, daemon=True).start()

    # ── 回呼：卡片 ──

    def _on_card_click(self, bookmark_id: int):
        """點擊卡片 → 開啟詳情"""
        bk = db.get_bookmark_by_id(bookmark_id)
        if not bk:
            return

        DetailDialog(
            self, bk,
            on_tag_add=self._on_tag_add,
            on_tag_remove=self._on_tag_remove,
            on_summary_edit=self._on_summary_edit,
            on_fetch_content=self._on_fetch_content,
        )

    def _on_card_action(self, bookmark_id: int, action: str):
        """卡片右鍵選單動作"""
        if action == "copy":
            bk = db.get_bookmark_by_id(bookmark_id)
            if bk:
                self.clipboard_clear()
                self.clipboard_append(bk.full_text)

        elif action == "open_url":
            bk = db.get_bookmark_by_id(bookmark_id)
            if bk and bk.canonical_url:
                import webbrowser
                webbrowser.open(bk.canonical_url)

        elif action == "edit_tags":
            self._on_card_click(bookmark_id)

        elif action == "delete":
            if messagebox.askyesno("確認刪除", "確定要刪除這筆書籤嗎？"):
                db.delete_bookmark(bookmark_id)
                self._refresh_data()

    # ── 回呼：詳情對話框 ──

    def _on_tag_add(self, bookmark_id: int, tag_name: str):
        """新增標籤"""
        db.add_tag_to_bookmark(bookmark_id, tag_name)
        self._refresh_data()

    def _on_tag_remove(self, bookmark_id: int, tag_name: str):
        """移除標籤"""
        db.remove_tag_from_bookmark(bookmark_id, tag_name)
        self._refresh_data()

    def _on_fetch_content(self, bookmark_id: int, canonical_url: str):
        """抓取全文 → AI 摘要 + 標籤，一次到位"""
        from src.link_fetcher import _jina_fetch_raw, _extract_text_from_jina
        from src.ai_helper import batch_summarize
        import json

        content = _jina_fetch_raw(canonical_url)
        if content:
            db.update_linked_content(
                bookmark_id,
                json.dumps([canonical_url], ensure_ascii=False),
                content,
            )
            extracted = _extract_text_from_jina(content, max_len=5000)
            if extracted:
                db.update_full_text(bookmark_id, extracted)

            # 跑 AI 摘要 + 標籤
            bk = db.get_bookmark_by_id(bookmark_id)
            if bk:
                results = batch_summarize([{
                    "full_text": bk.full_text,
                    "author_handle": bk.author_handle,
                    "linked_content": bk.linked_content,
                }])
                if results:
                    ai = results[0]
                    if ai.get("summary"):
                        db.update_bookmark_summary(bookmark_id, ai["summary"])
                    for tag_name in ai.get("tags", []):
                        db.add_tag_to_bookmark(bookmark_id, tag_name)

        self.after(0, self._refresh_data)

    def _on_summary_edit(self, bookmark_id: int, new_summary: str):
        """編輯摘要"""
        db.update_bookmark_summary(bookmark_id, new_summary)
        self._refresh_data()


def run():
    """啟動 GUI 應用程式"""
    app = App()
    app.mainloop()
