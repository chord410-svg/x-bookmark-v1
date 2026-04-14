"""X 書籤工具 — 書籤詳情彈窗"""
from __future__ import annotations

import json
import platform
import tkinter as tk
import webbrowser
from tkinter import simpledialog
from typing import TYPE_CHECKING, Callable, Optional

from src.gui.styles import (
    BG_BUTTON,
    BG_BUTTON_ACTION,
    BG_BUTTON_ACTION_HOVER,
    BG_BUTTON_HOVER,
    BG_DETAIL,
    BG_ENTRY,
    BORDER_COLOR,
    DETAIL_H,
    DETAIL_W,
    FG_ACCENT,
    FG_DIM,
    FG_LINK,
    FG_PRIMARY,
    FG_SECONDARY,
    FG_STATS,
    FG_TAG,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_HEADING,
    FONT_MONO,
    FONT_SMALL,
    FONT_STATS,
    FONT_TAG,
    FONT_TITLE,
    TAG_COLORS,
)

if TYPE_CHECKING:
    from src.models import Bookmark


class DetailDialog(tk.Toplevel):
    """書籤詳細資訊的彈窗視窗（模態對話框）"""

    def __init__(
        self,
        parent: tk.Misc,
        bookmark: Bookmark,
        on_tag_add: Callable[[int, str], None],
        on_tag_remove: Callable[[int, str], None],
        on_summary_edit: Callable[[int, str], None],
        on_fetch_content: Optional[Callable[[int, str], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.bookmark = bookmark
        self._on_tag_add = on_tag_add
        self._on_tag_remove = on_tag_remove
        self._on_summary_edit = on_summary_edit
        self._on_fetch_content = on_fetch_content

        # ── 判斷系統修飾鍵（macOS 使用 Command，其餘使用 Ctrl）──
        self._mod = "Command" if platform.system() == "Darwin" else "Control"

        self._setup_window(parent)
        self._build_ui()
        self._bind_shortcuts()

        # 設定為模態視窗
        self.transient(parent)
        self.grab_set()
        self.focus_set()

    # ── 視窗初始化 ──

    def _setup_window(self, parent: tk.Misc) -> None:
        """設定視窗尺寸、位置與外觀"""
        self.title(f"書籤詳情 — @{self.bookmark.author_handle}")
        self.configure(bg=BG_DETAIL)
        self.geometry(f"{DETAIL_W}x{DETAIL_H}")
        self.resizable(True, True)
        self.minsize(600, 500)

        # 置中於父視窗
        self.update_idletasks()
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        x = px + (pw - DETAIL_W) // 2
        y = py + (ph - DETAIL_H) // 2
        self.geometry(f"+{x}+{y}")

    def _bind_shortcuts(self) -> None:
        """綁定快捷鍵"""
        self.bind("<Escape>", lambda _e: self.destroy())

    # ── 主佈局 ──

    def _build_ui(self) -> None:
        """建構整體 UI 佈局"""
        bm = self.bookmark

        # 外層可捲動框架
        outer = tk.Frame(self, bg=BG_DETAIL)
        outer.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(outer, bg=BG_DETAIL, highlightthickness=0)
        scrollbar = tk.Scrollbar(outer, orient=tk.VERTICAL, command=canvas.yview)
        self._scroll_frame = tk.Frame(canvas, bg=BG_DETAIL)

        self._scroll_frame.bind(
            "<Configure>",
            lambda _e: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.create_window((0, 0), window=self._scroll_frame, anchor=tk.NW)
        canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 綁定滑鼠滾輪到 Canvas
        self._bind_mousewheel(canvas)

        # 讓內部框架寬度追隨 Canvas
        canvas.bind(
            "<Configure>",
            lambda e: canvas.itemconfigure(
                canvas.find_withtag("all")[0], width=e.width
            )
            if canvas.find_withtag("all")
            else None,
        )

        self._build_ui_content()

    def _build_ui_content(self) -> None:
        """建構內容區段（可被重建以刷新資料）"""
        bm = self.bookmark
        container = self._scroll_frame
        pad_x = 20
        pad_y = 15

        # ── 作者資訊 ──
        self._build_author_section(container, bm, pad_x, pad_y)

        self._separator(container, pad_x)

        # ── AI 摘要 ──
        self._build_summary_section(container, bm, pad_x, pad_y)

        self._separator(container, pad_x)

        # ── 推文全文 ──
        self._build_text_section(
            container, "推文全文", bm.full_text, pad_x, pad_y, height=8
        )

        self._separator(container, pad_x)

        # ── 連結文章（僅在有內容時顯示）──
        if (bm.linked_content and bm.linked_content.strip()
                and bm.linked_content != "[no_external_content]"):
            self._build_text_section(
                container, "連結文章", bm.linked_content, pad_x, pad_y, height=6
            )
            self._separator(container, pad_x)

        # ── 標籤區 ──
        self._build_tags_section(container, bm, pad_x, pad_y)

        self._separator(container, pad_x)

        # ── 互動數據 ──
        self._build_stats_section(container, bm, pad_x, pad_y)

        # ── 底部按鈕 ──
        self._build_buttons(container, bm, pad_x, pad_y)

    # ── 各區段建構 ──

    def _build_author_section(
        self, parent: tk.Frame, bm: Bookmark, px: int, py: int
    ) -> None:
        """作者資訊區段"""
        frame = tk.Frame(parent, bg=BG_DETAIL)
        frame.pack(fill=tk.X, padx=px, pady=(py + 8, py))

        handle_text = f"@{bm.author_handle}"
        name_text = f"  ({bm.author_name})" if bm.author_name else ""

        # 作者名稱行
        row = tk.Frame(frame, bg=BG_DETAIL)
        row.pack(anchor=tk.W)

        handle_label = tk.Label(
            row, text=handle_text, font=FONT_TITLE,
            fg=FG_LINK, bg=BG_DETAIL, cursor="hand2",
        )
        handle_label.pack(side=tk.LEFT)
        # 點擊 handle 可開啟個人頁面
        handle_label.bind(
            "<Button-1>",
            lambda _e: webbrowser.open(
                f"https://x.com/{bm.author_handle}"
            ),
        )

        if name_text:
            tk.Label(
                row, text=name_text, font=FONT_BODY,
                fg=FG_SECONDARY, bg=BG_DETAIL,
            ).pack(side=tk.LEFT)

        # 日期行
        if bm.created_at:
            tk.Label(
                frame, text=bm.created_at, font=FONT_SMALL,
                fg=FG_DIM, bg=BG_DETAIL, anchor=tk.W,
            ).pack(anchor=tk.W, pady=(2, 0))

    def _build_summary_section(
        self, parent: tk.Frame, bm: Bookmark, px: int, py: int
    ) -> None:
        """AI 摘要區段，雙擊可編輯"""
        frame = tk.Frame(parent, bg=BG_DETAIL)
        frame.pack(fill=tk.X, padx=px, pady=py)

        tk.Label(
            frame, text="AI 摘要", font=FONT_HEADING,
            fg=FG_ACCENT, bg=BG_DETAIL, anchor=tk.W,
        ).pack(anchor=tk.W)

        summary_text = bm.summary if bm.summary else "（尚無摘要，雙擊此處新增）"

        self._summary_label = tk.Label(
            frame, text=f"> {summary_text}", font=FONT_BODY,
            fg=FG_PRIMARY if bm.summary else FG_DIM,
            bg=BG_DETAIL, anchor=tk.W, wraplength=DETAIL_W - 60,
            justify=tk.LEFT, cursor="hand2",
        )
        self._summary_label.pack(anchor=tk.W, pady=(4, 0))

        # 提示文字
        tk.Label(
            frame, text="（雙擊可編輯摘要）", font=FONT_SMALL,
            fg=FG_DIM, bg=BG_DETAIL, anchor=tk.W,
        ).pack(anchor=tk.W)

        self._summary_label.bind("<Double-Button-1>", self._on_summary_double_click)

    def _on_summary_double_click(self, _event: tk.Event) -> None:
        """雙擊摘要進入編輯模式"""
        bm = self.bookmark
        # 建立行內編輯欄位
        edit_frame = tk.Frame(self._summary_label.master, bg=BG_DETAIL)

        entry = tk.Entry(
            edit_frame, font=FONT_BODY, bg=BG_ENTRY,
            fg=FG_PRIMARY, insertbackground=FG_PRIMARY,
            relief=tk.FLAT, highlightthickness=1,
            highlightcolor=FG_ACCENT, highlightbackground=BORDER_COLOR,
        )
        entry.insert(0, bm.summary or "")
        entry.pack(fill=tk.X, expand=True, side=tk.LEFT, padx=(0, 6))
        entry.focus_set()
        entry.select_range(0, tk.END)

        def _save(_e: Optional[tk.Event] = None) -> None:
            """儲存並還原顯示"""
            new_summary = entry.get().strip()
            if new_summary and new_summary != bm.summary:
                self.bookmark.summary = new_summary
                self._on_summary_edit(bm.id, new_summary)
            # 還原 label
            display = self.bookmark.summary or "（尚無摘要，雙擊此處新增）"
            self._summary_label.configure(
                text=f"> {display}",
                fg=FG_PRIMARY if self.bookmark.summary else FG_DIM,
            )
            edit_frame.destroy()
            self._summary_label.pack(anchor=tk.W, pady=(4, 0))

        def _cancel(_e: Optional[tk.Event] = None) -> None:
            """取消編輯"""
            edit_frame.destroy()
            self._summary_label.pack(anchor=tk.W, pady=(4, 0))

        entry.bind("<Return>", _save)
        entry.bind("<Escape>", _cancel)
        entry.bind("<FocusOut>", _save)

        # 隱藏 label，顯示編輯框
        self._summary_label.pack_forget()
        edit_frame.pack(fill=tk.X, pady=(4, 0))

    def _build_text_section(
        self, parent: tk.Frame, title: str, content: str,
        px: int, py: int, height: int = 6,
    ) -> None:
        """可捲動的唯讀文字區段"""
        frame = tk.Frame(parent, bg=BG_DETAIL)
        frame.pack(fill=tk.X, padx=px, pady=py)

        tk.Label(
            frame, text=title, font=FONT_HEADING,
            fg=FG_ACCENT, bg=BG_DETAIL, anchor=tk.W,
        ).pack(anchor=tk.W)

        text_widget = tk.Text(
            frame, font=FONT_BODY, bg=BG_ENTRY, fg=FG_PRIMARY,
            relief=tk.FLAT, wrap=tk.WORD, height=height,
            insertbackground=FG_PRIMARY, selectbackground=FG_ACCENT,
            selectforeground=FG_PRIMARY, highlightthickness=1,
            highlightcolor=BORDER_COLOR, highlightbackground=BORDER_COLOR,
            padx=10, pady=8, spacing1=5, spacing2=18, spacing3=5,
        )
        text_widget.insert(tk.END, content or "")
        text_widget.configure(state=tk.DISABLED)
        text_widget.pack(fill=tk.X, pady=(4, 0))

        # Text 內獨立滾動，不影響 dialog Canvas
        def _text_scroll(event: tk.Event) -> str:
            text_widget.yview_scroll(-1 * event.delta, "units")
            return "break"
        text_widget.bind("<MouseWheel>", _text_scroll)

        # 允許選取和複製
        self._make_selectable(text_widget)
        self._attach_context_menu(text_widget)

    def _build_tags_section(
        self, parent: tk.Frame, bm: Bookmark, px: int, py: int
    ) -> None:
        """標籤區段，含新增與刪除功能"""
        frame = tk.Frame(parent, bg=BG_DETAIL)
        frame.pack(fill=tk.X, padx=px, pady=py)

        tk.Label(
            frame, text="標籤", font=FONT_HEADING,
            fg=FG_ACCENT, bg=BG_DETAIL, anchor=tk.W,
        ).pack(anchor=tk.W)

        self._tags_container = tk.Frame(frame, bg=BG_DETAIL)
        self._tags_container.pack(anchor=tk.W, pady=(4, 0))

        self._render_tags()

    def _render_tags(self) -> None:
        """渲染所有標籤（含新增按鈕）"""
        for child in self._tags_container.winfo_children():
            child.destroy()

        tags = self.bookmark.tags or []
        for i, tag_name in enumerate(tags):
            color = TAG_COLORS[i % len(TAG_COLORS)]
            self._create_tag_chip(self._tags_container, tag_name, color)

        # 新增標籤按鈕
        add_btn = tk.Label(
            self._tags_container, text=" + 新增 ", font=FONT_TAG,
            fg=FG_TAG, bg=BORDER_COLOR, padx=8, pady=3,
            cursor="hand2", relief=tk.FLAT,
        )
        add_btn.pack(side=tk.LEFT, padx=2, pady=2)
        add_btn.bind("<Button-1>", self._on_add_tag_click)

    def _create_tag_chip(
        self, parent: tk.Frame, tag_name: str, color: str
    ) -> None:
        """建立單一標籤小元件（含刪除按鈕）"""
        chip = tk.Frame(parent, bg=color, padx=1, pady=1)
        chip.pack(side=tk.LEFT, padx=2, pady=2)

        tk.Label(
            chip, text=f" {tag_name} ", font=FONT_TAG,
            fg=FG_TAG, bg=color, padx=4, pady=2,
        ).pack(side=tk.LEFT)

        # 刪除標籤按鈕
        remove_btn = tk.Label(
            chip, text="✕", font=("Helvetica", 10, "bold"),
            fg=FG_TAG, bg=color, padx=2, pady=2, cursor="hand2",
        )
        remove_btn.pack(side=tk.LEFT)
        remove_btn.bind(
            "<Button-1>",
            lambda _e, t=tag_name: self._on_remove_tag(t),
        )

    def _on_add_tag_click(self, _event: tk.Event) -> None:
        """彈出簡易輸入框新增標籤"""
        new_tag = simpledialog.askstring(
            "新增標籤", "請輸入標籤名稱：",
            parent=self,
        )
        if new_tag and new_tag.strip():
            tag = new_tag.strip()
            if tag not in (self.bookmark.tags or []):
                self.bookmark.tags.append(tag)
                self._on_tag_add(self.bookmark.id, tag)
                self._render_tags()

    def _on_remove_tag(self, tag_name: str) -> None:
        """移除標籤"""
        if tag_name in self.bookmark.tags:
            self.bookmark.tags.remove(tag_name)
            self._on_tag_remove(self.bookmark.id, tag_name)
            self._render_tags()

    def _build_stats_section(
        self, parent: tk.Frame, bm: Bookmark, px: int, py: int
    ) -> None:
        """互動數據列"""
        frame = tk.Frame(parent, bg=BG_DETAIL)
        frame.pack(fill=tk.X, padx=px, pady=py)

        stats_parts = []
        if bm.favorite_count:
            stats_parts.append(f"\u2665 {bm.favorite_count:,}")
        if bm.retweet_count:
            stats_parts.append(f"RT {bm.retweet_count:,}")
        if bm.reply_count:
            stats_parts.append(f"\U0001f4ac {bm.reply_count:,}")
        if bm.quote_count:
            stats_parts.append(f"引用 {bm.quote_count:,}")
        if bm.bookmark_count:
            stats_parts.append(f"\U0001f516 {bm.bookmark_count:,}")
        if bm.view_count:
            stats_parts.append(f"\U0001f441 {bm.view_count:,}")

        if stats_parts:
            stats_text = "  |  ".join(stats_parts)
            tk.Label(
                frame, text=stats_text, font=FONT_STATS,
                fg=FG_STATS, bg=BG_DETAIL, anchor=tk.W,
            ).pack(anchor=tk.W)

    def _build_buttons(
        self, parent: tk.Frame, bm: Bookmark, px: int, py: int
    ) -> None:
        """底部操作按鈕列"""
        frame = tk.Frame(parent, bg=BG_DETAIL)
        frame.pack(fill=tk.X, padx=px, pady=(py + 8, py + 12))

        btn_specs = []

        # 開啟原文（僅在有 URL 時顯示）
        if bm.canonical_url:
            btn_specs.append((
                "開啟原文",
                BG_BUTTON_ACTION, BG_BUTTON_ACTION_HOVER,
                lambda: webbrowser.open(bm.canonical_url),
            ))

        # 抓取全文（用 jina 重新抓取推文內容）
        if bm.canonical_url and self._on_fetch_content:
            btn_specs.append((
                "抓取全文",
                BG_BUTTON_ACTION, BG_BUTTON_ACTION_HOVER,
                self._on_fetch_click,
            ))

        # 複製全文
        btn_specs.append((
            "複製全文",
            BG_BUTTON_ACTION, BG_BUTTON_ACTION_HOVER,
            self._copy_full_text,
        ))

        # 關閉
        btn_specs.append((
            "關閉",
            BG_BUTTON, BG_BUTTON_HOVER,
            self.destroy,
        ))

        for label, bg, bg_hover, cmd in btn_specs:
            btn = tk.Label(
                frame, text=f"  {label}  ", font=FONT_BODY_BOLD,
                fg=FG_PRIMARY, bg=bg, padx=16, pady=8,
                cursor="hand2", relief=tk.FLAT,
            )
            btn.pack(side=tk.LEFT, padx=(0, 10))
            btn.bind("<Button-1>", lambda _e, c=cmd: c())
            btn.bind(
                "<Enter>",
                lambda _e, b=btn, h=bg_hover: b.configure(bg=h),
            )
            btn.bind(
                "<Leave>",
                lambda _e, b=btn, o=bg: b.configure(bg=o),
            )

    # ── 輔助方法 ──

    def _separator(self, parent: tk.Frame, px: int) -> None:
        """水平分隔線"""
        tk.Frame(
            parent, bg=BORDER_COLOR, height=1,
        ).pack(fill=tk.X, padx=px, pady=10)

    def _on_fetch_click(self) -> None:
        """點擊「抓取全文」：背景用 jina 抓取推文內容，完成後刷新"""
        import threading

        bm = self.bookmark
        if not bm.canonical_url or not self._on_fetch_content:
            return

        # 找到按鈕並顯示載入狀態
        for child in self._scroll_frame.winfo_children():
            for btn in child.winfo_children():
                if isinstance(btn, tk.Label) and btn.cget("text").strip() == "抓取全文":
                    btn.configure(text="  抓取中...  ", cursor="watch")
                    self._fetch_btn = btn
                    break

        def _do_fetch():
            try:
                self._on_fetch_content(bm.id, bm.canonical_url)
            finally:
                self.after(0, self._on_fetch_done)

        threading.Thread(target=_do_fetch, daemon=True).start()

    def _on_fetch_done(self) -> None:
        """抓取完成後刷新詳情畫面"""
        from src import db as _db
        updated = _db.get_bookmark_by_id(self.bookmark.id)
        if updated:
            self.bookmark = updated
        # 還原按鈕文字
        if hasattr(self, "_fetch_btn") and self._fetch_btn.winfo_exists():
            self._fetch_btn.configure(text="  抓取全文  ", cursor="hand2")
        # 重建 UI
        for child in self._scroll_frame.winfo_children():
            child.destroy()
        self._build_ui_content()

    def _copy_full_text(self) -> None:
        """複製推文全文到剪貼簿"""
        self.clipboard_clear()
        self.clipboard_append(self.bookmark.full_text or "")
        self.update()

    def _make_selectable(self, text_widget: tk.Text) -> None:
        """使唯讀 Text 元件支援選取和複製"""
        # 允許鍵盤選取與複製，但禁止輸入
        def _on_key(event: tk.Event) -> Optional[str]:
            # 允許 Cmd/Ctrl+C（複製）和 Cmd/Ctrl+A（全選）
            mod_pressed = (event.state & 0x8) if platform.system() == "Darwin" else (event.state & 0x4)
            if mod_pressed and event.keysym.lower() in ("c", "a"):
                if event.keysym.lower() == "a":
                    text_widget.tag_add(tk.SEL, "1.0", tk.END)
                    return "break"
                return None  # 讓預設複製處理
            # 允許方向鍵和導航鍵
            if event.keysym in (
                "Left", "Right", "Up", "Down",
                "Home", "End", "Prior", "Next",
            ):
                return None
            return "break"

        text_widget.bind("<Key>", _on_key)

    def _attach_context_menu(self, text_widget: tk.Text) -> None:
        """為 Text 元件附加右鍵選單（複製、全選）"""
        menu = tk.Menu(self, tearoff=0, bg=BG_ENTRY, fg=FG_PRIMARY, font=FONT_SMALL)
        menu.add_command(
            label="複製",
            command=lambda: self._context_copy(text_widget),
        )
        menu.add_command(
            label="全選",
            command=lambda: self._context_select_all(text_widget),
        )

        # macOS 右鍵為 <Button-2>；其他系統為 <Button-3>
        if platform.system() == "Darwin":
            text_widget.bind("<Button-2>", lambda e: menu.tk_popup(e.x_root, e.y_root))
            text_widget.bind("<Control-Button-1>", lambda e: menu.tk_popup(e.x_root, e.y_root))
        else:
            text_widget.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

    def _context_copy(self, text_widget: tk.Text) -> None:
        """右鍵選單 — 複製選取文字"""
        try:
            selected = text_widget.get(tk.SEL_FIRST, tk.SEL_LAST)
            self.clipboard_clear()
            self.clipboard_append(selected)
            self.update()
        except tk.TclError:
            # 沒有選取範圍，複製全部
            content = text_widget.get("1.0", tk.END).strip()
            if content:
                self.clipboard_clear()
                self.clipboard_append(content)
                self.update()

    def _context_select_all(self, text_widget: tk.Text) -> None:
        """右鍵選單 — 全選"""
        text_widget.tag_add(tk.SEL, "1.0", tk.END)
        text_widget.focus_set()

    def _bind_mousewheel(self, canvas: tk.Canvas) -> None:
        """綁定滑鼠滾輪至 Canvas 捲動。

        改用 Toplevel 層級局部綁定（self.bind），取代 bind_all / unbind_all。
        Tk 事件傳遞順序：widget → class → toplevel → all，子元件滾輪事件
        會自動往上傳到 Toplevel，無需 bind_all。
        Toplevel 關閉時局部綁定自動清除，不會污染 card_area 的全域綁定。
        """
        def _dialog_scroll(event: tk.Event) -> str:
            canvas.yview_scroll(-1 * event.delta, "units")
            return "break"

        if platform.system() == "Darwin":
            self.bind("<MouseWheel>", _dialog_scroll)
        else:
            self.bind("<MouseWheel>", lambda e: (canvas.yview_scroll(-1 * (e.delta // 120), "units"), "break")[-1])
            self.bind("<Button-4>", lambda _e: canvas.yview_scroll(-3, "units"))
            self.bind("<Button-5>", lambda _e: canvas.yview_scroll(3, "units"))
