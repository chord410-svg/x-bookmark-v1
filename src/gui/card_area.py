"""X 書籤工具 — 右側卡片區域（虛擬捲動）"""
from __future__ import annotations

import tkinter as tk
from tkinter import Menu
from typing import Callable, List, Optional, Set

from src.gui.styles import (
    BG_CARD,
    BG_CARD_DIM,
    BG_CARD_HOVER,
    BG_MAIN,
    BORDER_COLOR,
    CARD_PAD_X,
    CARD_PAD_Y,
    CARD_WIDTH,
    FG_DIM,
    FG_LINK,
    FG_PRIMARY,
    FG_SECONDARY,
    FG_STATS,
    FG_TAG,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_SMALL,
    FONT_STATS,
    FONT_TAG,
    TAG_COLORS,
)

# 虛擬捲動：每張卡片的初始估計高度（會在渲染第一張後自動校正）
_CARD_EST_HEIGHT = 260


class CardArea(tk.Frame):
    """右側面板：以虛擬捲動顯示書籤卡片（只渲染可見範圍）"""

    def __init__(
        self,
        parent: tk.Widget,
        on_card_click: Callable[[int], None],
        on_card_action: Callable[[int, str], None],
    ) -> None:
        super().__init__(parent, bg=BG_MAIN)

        self._on_card_click = on_card_click
        self._on_card_action = on_card_action
        self._bookmarks_data: list = []
        self._highlight_ids: Optional[Set[int]] = None
        self._cols: int = 1
        self._visible_cards: dict = {}  # row_idx → list of card widgets
        self._scroll_offset: int = 0  # 目前捲動位置（像素）
        self._row_height: int = _CARD_EST_HEIGHT  # 會在渲染後自動校正
        self._measured: bool = False

        # 可捲動區域：Canvas + Scrollbar
        self._canvas = tk.Canvas(self, bg=BG_MAIN, highlightthickness=0, bd=0)
        self._scrollbar = tk.Scrollbar(self, orient=tk.VERTICAL, command=self._on_scrollbar)
        self._canvas.configure(yscrollcommand=self._scrollbar.set)

        self._scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 內部 Frame（只放可見的卡片）
        self._inner = tk.Frame(self._canvas, bg=BG_MAIN)
        self._inner_id = self._canvas.create_window((0, 0), window=self._inner, anchor="nw")

        self._canvas.bind("<Configure>", self._on_canvas_resize)

        # 滾輪綁定
        self._canvas.bind("<MouseWheel>", self._on_mousewheel)
        self._inner.bind("<MouseWheel>", self._on_mousewheel)

    def display_bookmarks(self, bookmarks: List, highlight_ids: Optional[Set[int]]) -> None:
        """設定資料，觸發虛擬渲染"""
        self._bookmarks_data = list(bookmarks)
        self._highlight_ids = highlight_ids
        self._scroll_offset = 0
        self._visible_cards.clear()
        self._measured = False
        self._row_height = _CARD_EST_HEIGHT

        # 清除舊 widget
        for w in self._inner.winfo_children():
            w.destroy()

        if not bookmarks:
            lbl = tk.Label(
                self._inner, text="尚無書籤\n\n使用左側「匯入書籤」開始",
                font=FONT_BODY, bg=BG_MAIN, fg=FG_SECONDARY,
                justify=tk.CENTER,
            )
            lbl.pack(expand=True, pady=100)
            lbl.bind("<MouseWheel>", self._on_mousewheel)
            return

        self._calc_layout()
        self._render_visible()

    def scroll_to_top(self) -> None:
        self._scroll_offset = 0
        self._render_visible()

    # ── 虛擬捲動核心 ──

    def _calc_layout(self) -> None:
        """計算欄位數和總高度"""
        canvas_w = self._canvas.winfo_width()
        if canvas_w <= 1:
            self.after(100, self._calc_layout)
            self.after(150, self._render_visible)
            return

        col_w = CARD_WIDTH + CARD_PAD_X * 2 + 10
        self._cols = max(1, canvas_w // col_w)
        self._total_rows = (len(self._bookmarks_data) + self._cols - 1) // self._cols
        self._total_height = self._total_rows * self._row_height

        # 更新 scrollbar
        self._update_scrollbar()

    def _update_scrollbar(self) -> None:
        """更新 scrollbar 位置"""
        canvas_h = self._canvas.winfo_height()
        if self._total_height <= 0:
            self._scrollbar.set(0, 1)
            return
        top = self._scroll_offset / self._total_height
        bottom = (self._scroll_offset + canvas_h) / self._total_height
        self._scrollbar.set(max(0, top), min(1, bottom))

    def _render_visible(self) -> None:
        """只渲染可見範圍的卡片行"""
        if not self._bookmarks_data:
            return

        canvas_h = self._canvas.winfo_height()
        if canvas_h <= 1:
            self.after(100, self._render_visible)
            return

        # 確保不超出範圍
        max_offset = max(0, self._total_height - canvas_h)
        self._scroll_offset = max(0, min(self._scroll_offset, max_offset))

        # 計算可見行範圍（多渲染上下各 2 行作為緩衝）
        first_row = max(0, self._scroll_offset // self._row_height - 2)
        last_row = min(self._total_rows - 1, (self._scroll_offset + canvas_h) // self._row_height + 2)

        # 移除不在可見範圍的行
        visible_rows = set(range(first_row, last_row + 1))
        for row_idx in list(self._visible_cards.keys()):
            if row_idx not in visible_rows:
                for card in self._visible_cards[row_idx]:
                    card.destroy()
                del self._visible_cards[row_idx]

        # 渲染新進入可見範圍的行
        for row_idx in range(first_row, last_row + 1):
            if row_idx in self._visible_cards:
                continue  # 已渲染
            cards = []
            for col in range(self._cols):
                bm_idx = row_idx * self._cols + col
                if bm_idx >= len(self._bookmarks_data):
                    break
                bm = self._bookmarks_data[bm_idx]
                bm_id = bm.id if hasattr(bm, "id") else bm.get("id", 0)
                bright = self._highlight_ids is None or bm_id in self._highlight_ids
                card = self._build_card(bm, bm_id, bright)
                card.grid(row=row_idx, column=col, padx=CARD_PAD_X, pady=CARD_PAD_Y, sticky="nsew")
                cards.append(card)
            self._visible_cards[row_idx] = cards

        # 設定列寬
        for c in range(self._cols):
            self._inner.columnconfigure(c, weight=1)

        # 自動測量卡片實際高度（只做一次）
        if not self._measured and self._visible_cards:
            first_cards = next(iter(self._visible_cards.values()))
            if first_cards:
                first_cards[0].update_idletasks()
                h = first_cards[0].winfo_reqheight() + CARD_PAD_Y * 2
                if h > 50:
                    self._row_height = h
                    self._measured = True
                    self._total_height = self._total_rows * self._row_height

        # 用 Canvas window 的 y 座標偏移來模擬捲動
        self._canvas.coords(self._inner_id, 0, -(self._scroll_offset - first_row * self._row_height))

        # 更新 inner frame 寬度
        self._canvas.itemconfig(self._inner_id, width=self._canvas.winfo_width())

        self._update_scrollbar()

    # ── 事件處理 ──

    def _on_scrollbar(self, *args) -> None:
        """Scrollbar 操作"""
        if args[0] == "moveto":
            frac = float(args[1])
            self._scroll_offset = int(frac * self._total_height)
            self._render_visible()
        elif args[0] == "scroll":
            amount = int(args[1])
            unit = args[2]
            if unit == "units":
                self._scroll_offset += amount * 20
            else:  # pages
                self._scroll_offset += amount * self._canvas.winfo_height()
            self._render_visible()

    def _on_mousewheel(self, event: tk.Event) -> str:
        """滾輪事件"""
        self._scroll_offset += -event.delta * 8
        self._render_visible()
        return "break"

    def _on_canvas_resize(self, event: tk.Event) -> None:
        """Canvas 大小改變時重新計算"""
        old_cols = self._cols
        if self._bookmarks_data:
            self._calc_layout()
            if old_cols != self._cols:
                # 欄位數改變，清除所有已渲染的卡片重來
                for cards in self._visible_cards.values():
                    for card in cards:
                        card.destroy()
                self._visible_cards.clear()
            self._render_visible()

    # ── 卡片建構 ──

    def _build_card(self, bm, bm_id: int, bright: bool) -> tk.Frame:
        """建構單張卡片"""
        bg = BG_CARD if bright else BG_CARD_DIM
        fg_main = FG_PRIMARY if bright else FG_DIM
        fg_sub = FG_SECONDARY if bright else FG_DIM
        fg_stat = FG_STATS if bright else FG_DIM

        card = tk.Frame(self._inner, bg=bg, padx=CARD_PAD_X, pady=CARD_PAD_Y)

        def _f(name, default=""):
            return getattr(bm, name, default) if hasattr(bm, name) else bm.get(name, default)

        author = _f("author_handle", "unknown")
        summary = _f("summary", "")
        full_text = _f("full_text", "")
        tags = _f("tags", []) or []
        likes = _f("favorite_count", 0) or 0
        retweets = _f("retweet_count", 0) or 0
        views = _f("view_count", 0) or 0
        created = str(_f("created_at", ""))[:16]

        # 第一列：@author + 愛心數
        row1 = tk.Frame(card, bg=bg)
        row1.pack(fill=tk.X, pady=(2, 2))
        tk.Label(row1, text=f"@{author}", font=FONT_BODY_BOLD,
                 bg=bg, fg=FG_LINK if bright else FG_DIM, anchor="w").pack(side=tk.LEFT)
        tk.Label(row1, text=f"♥ {likes}", font=FONT_STATS,
                 bg=bg, fg=fg_stat, anchor="e").pack(side=tk.RIGHT)

        # 第二列：摘要標題
        if summary:
            tk.Label(card, text=summary, font=FONT_BODY_BOLD, bg=bg, fg=fg_main,
                     anchor="w", justify=tk.LEFT, wraplength=CARD_WIDTH - 40).pack(fill=tk.X, pady=(2, 2))

        # 第三列：內文預覽
        preview = ""
        if full_text:
            cleaned = full_text.strip()
            if len(cleaned) > 100:
                preview = cleaned[:100] + "…"
            else:
                preview = cleaned
        if not preview:
            preview = "（無內文）"
        tk.Label(card, text=preview, font=FONT_BODY, bg=bg, fg=fg_sub,
                 anchor="w", justify=tk.LEFT, wraplength=CARD_WIDTH - 40).pack(fill=tk.X, pady=(2, 4))

        # 第四列：標籤
        if tags:
            row_tags = tk.Frame(card, bg=bg)
            row_tags.pack(fill=tk.X, pady=(0, 4))
            for idx, tag in enumerate(tags[:5]):
                tag_bg = TAG_COLORS[idx % len(TAG_COLORS)] if bright else "#2a2a4a"
                tag_fg = FG_TAG if bright else FG_DIM
                tl = tk.Label(row_tags, text=f" {tag} ", font=FONT_TAG,
                              bg=tag_bg, fg=tag_fg, padx=4, pady=1)
                tl.pack(side=tk.LEFT, padx=(0, 4))
                self._bind_events(tl, bm_id, bg, bright)

        # 第五列：日期 + 統計
        row4 = tk.Frame(card, bg=bg)
        row4.pack(fill=tk.X, pady=(2, 2))
        tk.Label(row4, text=created, font=FONT_SMALL, bg=bg, fg=fg_sub, anchor="w").pack(side=tk.LEFT)
        tk.Label(row4, text=f"RT {retweets}  👁 {views}", font=FONT_STATS,
                 bg=bg, fg=fg_stat, anchor="e").pack(side=tk.RIGHT)

        # 綁定事件
        self._bind_events(card, bm_id, bg, bright)
        for child in card.winfo_children():
            self._bind_events(child, bm_id, bg, bright)
            for sub in child.winfo_children():
                self._bind_events(sub, bm_id, bg, bright)

        return card

    def _bind_events(self, widget: tk.Widget, bm_id: int, base_bg: str, bright: bool) -> None:
        """綁定點擊、右鍵、滾輪"""
        widget.bind("<Button-1>", lambda e, b=bm_id: self._on_card_click(b))
        widget.bind("<Button-2>", lambda e, b=bm_id: self._show_menu(e, b))
        widget.bind("<Button-3>", lambda e, b=bm_id: self._show_menu(e, b))
        widget.bind("<Control-Button-1>", lambda e, b=bm_id: self._show_menu(e, b))
        widget.bind("<MouseWheel>", self._on_mousewheel)

    def _show_menu(self, event: tk.Event, bm_id: int) -> None:
        """右鍵選單"""
        menu = Menu(self, tearoff=0, font=FONT_SMALL)
        menu.add_command(label="複製推文", command=lambda: self._on_card_action(bm_id, "copy"))
        menu.add_command(label="開啟原文", command=lambda: self._on_card_action(bm_id, "open_url"))
        menu.add_separator()
        menu.add_command(label="編輯標籤", command=lambda: self._on_card_action(bm_id, "edit_tags"))
        menu.add_separator()
        menu.add_command(label="刪除書籤", command=lambda: self._on_card_action(bm_id, "delete"))
        menu.tk_popup(event.x_root, event.y_root)
