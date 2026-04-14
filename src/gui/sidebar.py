"""X 書籤工具 — 左側欄元件

包含搜尋框、標籤篩選、排序選項、操作按鈕。
透過回呼函式與主視窗溝通。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, List, Tuple

from src.gui.styles import (
    BG_BUTTON,
    BG_BUTTON_ACTION,
    BG_BUTTON_ACTION_HOVER,
    BG_BUTTON_HOVER,
    BG_CARD,
    BG_ENTRY,
    BG_SIDEBAR,
    BORDER_COLOR,
    FG_ACCENT,
    FG_DIM,
    FG_ENTRY,
    FG_PLACEHOLDER,
    FG_PRIMARY,
    FG_SECONDARY,
    FG_STATS,
    FG_TAG,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_HEADING,
    FONT_SMALL,
    FONT_STATS,
    FONT_TAG,
    SIDEBAR_WIDTH,
)


class Sidebar(tk.Frame):
    """左側欄：搜尋、標籤篩選、排序、操作按鈕"""

    def __init__(
        self,
        parent: tk.Widget,
        on_search: Callable[[str], None],
        on_tag_filter: Callable[[List[str]], None],
        on_sort: Callable[[str], None],
        on_action: Callable[[str], None],
        on_url_add: Callable[[str], None] = lambda _: None,
    ) -> None:
        super().__init__(parent, bg=BG_SIDEBAR, width=SIDEBAR_WIDTH)
        self.pack_propagate(False)  # 固定寬度

        # 儲存回呼
        self._on_search = on_search
        self._on_tag_filter = on_tag_filter
        self._on_sort = on_sort
        self._on_action = on_action
        self._on_url_add = on_url_add

        # 狀態
        self._selected_tags: list[str] = []  # 目前選取的標籤名稱
        self._tag_buttons: dict[str, tk.Frame] = {}  # 標籤名稱 → 按鈕容器
        self._tag_colors: dict[str, str] = {}  # 標籤名稱 → 顏色
        self._current_sort: str = "time"  # 預設排序

        # 建立各區塊（URL 輸入欄置頂）
        self._build_url_input_section()
        self._add_divider()
        self._build_search_section()
        self._add_divider()
        self._build_tag_section()
        self._add_divider()
        self._build_sort_section()
        self._add_divider()
        self._build_action_section()
        self._add_divider()
        self._build_stats_section()

    # ──────────────────────────────────────
    # 公開方法
    # ──────────────────────────────────────

    def update_tags(self, tags: List[Tuple[str, str]]) -> None:
        """重新整理標籤列表。

        Args:
            tags: 每項為 (標籤名稱, 顏色碼)
        """
        # 清除舊標籤按鈕
        for widget in self._tag_inner.winfo_children():
            widget.destroy()
        self._tag_buttons.clear()
        self._tag_colors.clear()
        self._selected_tags.clear()

        # 「全部」按鈕
        self._build_all_tag_button()

        # 逐一建立標籤按鈕
        for name, color in tags:
            self._tag_colors[name] = color
            self._build_tag_button(name, color)

    def update_stats(
        self, total: int, pending_links: int, pending_summary: int
    ) -> None:
        """更新側欄底部的統計數據。"""
        self._stat_total_var.set(f"書籤總數：{total}")
        self._stat_links_var.set(f"待抓取連結：{pending_links}")
        self._stat_summary_var.set(f"待摘要：{pending_summary}")

    def set_url_status(self, msg: str) -> None:
        """更新 URL 輸入欄下方的狀態文字。供 App 回呼進度。"""
        self._url_status_var.set(msg)

    def set_url_input_enabled(self, enabled: bool) -> None:
        """啟用或停用 URL 輸入欄（處理中時停用）。"""
        state = tk.NORMAL if enabled else tk.DISABLED
        self._url_entry.config(state=state)

    # ──────────────────────────────────────
    # URL 快速輸入區（頂部常駐）
    # ──────────────────────────────────────

    def _build_url_input_section(self) -> None:
        """側欄頂部常駐 URL 輸入欄：貼上網址即自動觸發處理。"""
        frame = tk.Frame(self, bg=BG_SIDEBAR)
        frame.pack(fill=tk.X, padx=12, pady=(12, 4))

        lbl = tk.Label(
            frame, text="快速新增", font=FONT_HEADING, bg=BG_SIDEBAR, fg=FG_PRIMARY
        )
        lbl.pack(anchor=tk.W)

        # 輸入列：Entry + 貼上按鈕
        input_row = tk.Frame(frame, bg=BG_SIDEBAR)
        input_row.pack(fill=tk.X, pady=(6, 2))

        self._url_var = tk.StringVar()
        self._url_entry = tk.Entry(
            input_row,
            textvariable=self._url_var,
            font=FONT_BODY,
            bg=BG_ENTRY,
            fg=FG_ENTRY,
            insertbackground=FG_PRIMARY,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightcolor=FG_ACCENT,
            highlightbackground=BORDER_COLOR,
        )
        self._url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)

        # 「📋 貼上」按鈕 — 繞過 Tk 8.5 的 Cmd+V 鍵盤問題
        self._paste_btn = tk.Label(
            input_row, text=" 📋 ", font=FONT_BODY,
            bg=BG_BUTTON, fg=FG_PRIMARY, padx=6, pady=3,
            cursor="hand2", relief=tk.FLAT,
        )
        self._paste_btn.pack(side=tk.RIGHT, padx=(4, 0))
        self._paste_btn.bind("<Button-1>", lambda _e: self._paste_and_submit())
        self._paste_btn.bind("<Enter>", lambda _e: self._paste_btn.config(bg=BG_BUTTON_HOVER))
        self._paste_btn.bind("<Leave>", lambda _e: self._paste_btn.config(bg=BG_BUTTON))

        # 預設提示文字
        self._url_placeholder_active = True
        self._url_entry.insert(0, "貼上網址，按 Enter...")
        self._url_entry.config(fg=FG_PLACEHOLDER)

        self._url_entry.bind("<FocusIn>", self._on_url_focus_in)
        self._url_entry.bind("<FocusOut>", self._on_url_focus_out)
        # Enter 鍵手動確認
        self._url_entry.bind("<Return>", lambda _e: self._submit_url())
        # macOS Cmd+V：Tk 8.5 將 Cmd 映射為 Mod1，<Command-v> 在此環境無效
        self._url_entry.bind("<Mod1-v>", self._on_cmd_v)
        self._url_entry.bind("<<Paste>>", lambda _e: self.after(30, self._submit_url))

        # 狀態文字
        self._url_status_var = tk.StringVar()
        tk.Label(
            frame,
            textvariable=self._url_status_var,
            font=FONT_SMALL,
            bg=BG_SIDEBAR,
            fg=FG_DIM,
            anchor=tk.W,
        ).pack(fill=tk.X)

    def _paste_and_submit(self) -> None:
        """按鈕貼上：讀剪貼簿內容寫入欄位，不自動提交，讓用戶確認後按 Enter。"""
        try:
            text = self.clipboard_get().strip()
        except tk.TclError:
            self._url_status_var.set("剪貼簿為空")
            return
        if not text:
            self._url_status_var.set("剪貼簿為空")
            return
        # 清除 placeholder，寫入內容
        self._url_placeholder_active = False
        self._url_entry.config(fg=FG_ENTRY, state=tk.NORMAL)
        self._url_entry.delete(0, tk.END)
        self._url_entry.insert(0, text)
        self._url_entry.focus_set()
        self._url_status_var.set("按 Enter 確認新增")

    def _on_url_focus_in(self, _event: tk.Event) -> None:
        if self._url_placeholder_active:
            self._url_entry.delete(0, tk.END)
            self._url_entry.config(fg=FG_ENTRY)
            self._url_placeholder_active = False

    def _on_url_focus_out(self, _event: tk.Event) -> None:
        if not self._url_var.get().strip():
            self._url_placeholder_active = True
            self._url_entry.delete(0, tk.END)
            self._url_entry.insert(0, "貼上網址，按 Enter...")
            self._url_entry.config(fg=FG_PLACEHOLDER)

    def _on_cmd_v(self, _event: tk.Event) -> str:
        """macOS Cmd+V：手動取剪貼簿內容放入欄位，直接觸發處理。

        return "break" 阻止 tkinter 繼續執行預設貼上動作，
        避免 <<Paste>> 再次觸發造成雙重處理。
        """
        try:
            text = self.clipboard_get().strip()
        except tk.TclError:
            return "break"
        if not text:
            return "break"
        # 清除佔位符，寫入剪貼簿內容
        if self._url_placeholder_active:
            self._url_placeholder_active = False
            self._url_entry.delete(0, tk.END)
            self._url_entry.config(fg=FG_ENTRY)
        self._url_var.set(text)
        self._submit_url()
        return "break"

    def _submit_url(self) -> None:
        """讀取輸入欄 URL，清空後呼叫回呼。"""
        if self._url_placeholder_active:
            return
        url = self._url_var.get().strip()
        if not url:
            return
        # 清空輸入欄，進入停用狀態
        self._url_var.set("")
        self._url_placeholder_active = True
        self._url_entry.insert(0, "貼上網址，按 Enter...")
        self._url_entry.config(fg=FG_PLACEHOLDER, state=tk.DISABLED)
        self._url_status_var.set("處理中...")
        self._on_url_add(url)

    # ──────────────────────────────────────
    # 搜尋區
    # ──────────────────────────────────────

    def _build_search_section(self) -> None:
        """建立搜尋框區塊"""
        frame = tk.Frame(self, bg=BG_SIDEBAR)
        frame.pack(fill=tk.X, padx=12, pady=(14, 6))

        lbl = tk.Label(
            frame, text="搜尋", font=FONT_HEADING, bg=BG_SIDEBAR, fg=FG_PRIMARY
        )
        lbl.pack(anchor=tk.W)

        # 搜尋輸入框
        self._search_var = tk.StringVar()
        self._search_entry = tk.Entry(
            frame,
            textvariable=self._search_var,
            font=FONT_BODY,
            bg=BG_ENTRY,
            fg=FG_ENTRY,
            insertbackground=FG_PRIMARY,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightcolor=FG_ACCENT,
            highlightbackground=BORDER_COLOR,
        )
        self._search_entry.pack(fill=tk.X, pady=(6, 0), ipady=4)

        # 預設提示文字
        self._placeholder_active = True
        self._search_entry.insert(0, "搜尋書籤...")
        self._search_entry.config(fg=FG_PLACEHOLDER)

        # 綁定事件
        self._search_entry.bind("<FocusIn>", self._on_search_focus_in)
        self._search_entry.bind("<FocusOut>", self._on_search_focus_out)
        self._search_var.trace_add("write", self._on_search_changed)

        # macOS 鍵盤貼上：Tk 8.5 將 Cmd 映射為 Mod1，需同時綁定兩種
        self._search_entry.bind("<Mod1-v>", self._on_search_cmd_v)
        self._search_entry.bind("<Command-v>", self._on_search_cmd_v)

        # 右鍵選單
        self._build_entry_context_menu(self._search_entry)

    def _on_search_focus_in(self, _event: tk.Event) -> None:
        """清除提示文字"""
        if self._placeholder_active:
            self._search_entry.delete(0, tk.END)
            self._search_entry.config(fg=FG_ENTRY)
            self._placeholder_active = False

    def _on_search_focus_out(self, _event: tk.Event) -> None:
        """若搜尋框空白，恢復提示文字"""
        if not self._search_var.get().strip():
            self._placeholder_active = True
            self._search_entry.delete(0, tk.END)
            self._search_entry.insert(0, "搜尋書籤...")
            self._search_entry.config(fg=FG_PLACEHOLDER)

    def _on_search_cmd_v(self, _event: tk.Event) -> str:
        """macOS Cmd+V：手動取剪貼簿內容貼入搜尋框。

        處理 placeholder 清除，並 return "break" 阻止預設貼上。
        """
        try:
            text = self.clipboard_get().strip()
        except tk.TclError:
            return "break"
        if not text:
            return "break"
        # 清除佔位符
        if self._placeholder_active:
            self._placeholder_active = False
            self._search_entry.delete(0, tk.END)
            self._search_entry.config(fg=FG_ENTRY)
        # 取代目前選取範圍或插入游標位置
        try:
            self._search_entry.delete(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            pass  # 無選取範圍
        self._search_entry.insert(tk.INSERT, text)
        return "break"

    def _on_search_changed(self, *_args) -> None:
        """每次按鍵觸發搜尋回呼"""
        if self._placeholder_active:
            return
        keyword = self._search_var.get().strip()
        self._on_search(keyword)

    # ──────────────────────────────────────
    # 標籤篩選區
    # ──────────────────────────────────────

    def _build_tag_section(self) -> None:
        """建立標籤篩選區塊"""
        header = tk.Frame(self, bg=BG_SIDEBAR)
        header.pack(fill=tk.X, padx=12, pady=(8, 4))

        lbl = tk.Label(
            header, text="標籤篩選", font=FONT_HEADING, bg=BG_SIDEBAR, fg=FG_PRIMARY
        )
        lbl.pack(anchor=tk.W)

        # 可捲動的標籤容器
        container = tk.Frame(self, bg=BG_SIDEBAR)
        container.pack(fill=tk.BOTH, expand=True, padx=12)

        canvas = tk.Canvas(
            container, bg=BG_SIDEBAR, highlightthickness=0, bd=0
        )
        scrollbar = tk.Scrollbar(
            container, orient=tk.VERTICAL, command=canvas.yview
        )
        canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._tag_inner = tk.Frame(canvas, bg=BG_SIDEBAR)
        self._tag_inner_id = canvas.create_window(
            (0, 0), window=self._tag_inner, anchor=tk.NW
        )

        # 讓 canvas 寬度跟隨容器
        def _on_canvas_configure(event: tk.Event) -> None:
            canvas.itemconfig(self._tag_inner_id, width=event.width)

        canvas.bind("<Configure>", _on_canvas_configure)

        # 標籤容器大小改變時更新捲動範圍
        def _on_inner_configure(_event: tk.Event) -> None:
            canvas.configure(scrollregion=canvas.bbox("all"))

        self._tag_inner.bind("<Configure>", _on_inner_configure)

        # 滑鼠滾輪捲動（同時綁定 canvas 和 inner frame，確保 hover 在子元件時也能捲動）
        def _on_mousewheel(event: tk.Event) -> str:
            canvas.yview_scroll(-1 * event.delta, "units")
            return "break"  # 阻止事件傳播到 card_area

        canvas.bind("<MouseWheel>", _on_mousewheel)
        self._tag_inner.bind("<MouseWheel>", _on_mousewheel)
        self._tag_scroll_fn = _on_mousewheel  # 供 _build_tag_button 使用
        self._tag_canvas = canvas

        # 預設放一個「全部」按鈕
        self._build_all_tag_button()

    def _build_all_tag_button(self) -> None:
        """建立「全部」按鈕（清除篩選）"""
        btn_frame = tk.Frame(self._tag_inner, bg=BG_SIDEBAR, cursor="hand2")
        btn_frame.pack(fill=tk.X, pady=2)

        lbl = tk.Label(
            btn_frame,
            text="✦ 全部",
            font=FONT_TAG,
            bg=BG_BUTTON,
            fg=FG_TAG,
            padx=8,
            pady=3,
        )
        lbl.pack(fill=tk.X)

        # 點擊清除所有標籤篩選；同步綁定滾輪
        lbl.bind("<Button-1>", lambda _e: self._clear_tag_filter())
        btn_frame.bind("<Button-1>", lambda _e: self._clear_tag_filter())
        if hasattr(self, "_tag_scroll_fn"):
            for widget in (btn_frame, lbl):
                widget.bind("<MouseWheel>", self._tag_scroll_fn)

    def _build_tag_button(self, name: str, color: str) -> None:
        """建立單一標籤按鈕，帶色點"""
        btn_frame = tk.Frame(self._tag_inner, bg=BG_SIDEBAR, cursor="hand2")
        btn_frame.pack(fill=tk.X, pady=1)

        # 混合色：用原色當底，稍微暗化
        dim_bg = self._dim_color(color, factor=0.25)

        inner = tk.Frame(btn_frame, bg=dim_bg)
        inner.pack(fill=tk.X, padx=0, pady=0)

        # 色點
        dot = tk.Label(
            inner, text="●", font=("Helvetica", 8), bg=dim_bg, fg=color
        )
        dot.pack(side=tk.LEFT, padx=(6, 2))

        # 標籤名
        lbl = tk.Label(
            inner,
            text=name,
            font=FONT_TAG,
            bg=dim_bg,
            fg=FG_TAG,
            anchor=tk.W,
            padx=2,
            pady=3,
        )
        lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # 儲存參照
        self._tag_buttons[name] = btn_frame

        # 點擊切換選取；同步綁定滾輪（hover 在按鈕上時也能捲動）
        for widget in (btn_frame, inner, dot, lbl):
            widget.bind("<Button-1>", lambda _e, n=name: self._toggle_tag(n))
            if hasattr(self, "_tag_scroll_fn"):
                widget.bind("<MouseWheel>", self._tag_scroll_fn)

    def _toggle_tag(self, name: str) -> None:
        """切換標籤選取狀態"""
        if name in self._selected_tags:
            self._selected_tags.remove(name)
        else:
            self._selected_tags.append(name)
        self._refresh_tag_visuals()
        self._on_tag_filter(list(self._selected_tags))

    def _clear_tag_filter(self) -> None:
        """清除所有標籤篩選"""
        self._selected_tags.clear()
        self._refresh_tag_visuals()
        self._on_tag_filter([])

    def _refresh_tag_visuals(self) -> None:
        """根據選取狀態更新標籤外觀"""
        for name, btn_frame in self._tag_buttons.items():
            color = self._tag_colors.get(name, FG_ACCENT)
            selected = name in self._selected_tags

            if selected:
                # 選取時用較亮的底色
                bg = self._dim_color(color, factor=0.55)
            else:
                bg = self._dim_color(color, factor=0.25)

            # 更新 inner frame 與子元件
            for child in btn_frame.winfo_children():
                child.config(bg=bg)
                for sub in child.winfo_children():
                    sub.config(bg=bg)

    @staticmethod
    def _dim_color(hex_color: str, factor: float = 0.25) -> str:
        """將顏色與深色背景混合，產生暗化效果。

        factor=0 → 全黑, factor=1 → 原色
        """
        try:
            r = int(hex_color[1:3], 16)
            g = int(hex_color[3:5], 16)
            b = int(hex_color[5:7], 16)
            # 與 BG_SIDEBAR (#16213e) 混合
            br, bg_, bb = 0x16, 0x21, 0x3E
            nr = int(br + (r - br) * factor)
            ng = int(bg_ + (g - bg_) * factor)
            nb = int(bb + (b - bb) * factor)
            return f"#{nr:02x}{ng:02x}{nb:02x}"
        except (ValueError, IndexError):
            return BG_CARD

    # ──────────────────────────────────────
    # 排序區
    # ──────────────────────────────────────

    def _build_sort_section(self) -> None:
        """建立排序選項區塊"""
        frame = tk.Frame(self, bg=BG_SIDEBAR)
        frame.pack(fill=tk.X, padx=12, pady=(8, 6))

        lbl = tk.Label(
            frame, text="排序", font=FONT_HEADING, bg=BG_SIDEBAR, fg=FG_PRIMARY
        )
        lbl.pack(anchor=tk.W, pady=(0, 4))

        # 排序選項定義：(顯示文字, 排序鍵)
        sort_options = [
            ("🕐 時間", "time"),
            ("❤️ 愛心", "favorites"),
            ("👁 瀏覽", "views"),
            ("🔁 RT", "retweets"),
        ]

        btn_container = tk.Frame(frame, bg=BG_SIDEBAR)
        btn_container.pack(fill=tk.X)

        # 使用兩行兩列排列
        self._sort_labels: dict[str, tk.Label] = {}
        for idx, (text, key) in enumerate(sort_options):
            row, col = divmod(idx, 2)
            btn = tk.Label(
                btn_container,
                text=text,
                font=FONT_SMALL,
                bg=BG_CARD if key == self._current_sort else BG_SIDEBAR,
                fg=FG_PRIMARY if key == self._current_sort else FG_SECONDARY,
                padx=8,
                pady=4,
                cursor="hand2",
                relief=tk.FLAT,
            )
            btn.grid(row=row, column=col, sticky=tk.EW, padx=2, pady=2)
            btn.bind("<Button-1>", lambda _e, k=key: self._set_sort(k))
            self._sort_labels[key] = btn

        # 讓兩列等寬
        btn_container.columnconfigure(0, weight=1)
        btn_container.columnconfigure(1, weight=1)

    def _set_sort(self, sort_key: str) -> None:
        """設定排序方式並更新視覺"""
        self._current_sort = sort_key
        for key, lbl in self._sort_labels.items():
            if key == sort_key:
                lbl.config(bg=BG_CARD, fg=FG_PRIMARY)
            else:
                lbl.config(bg=BG_SIDEBAR, fg=FG_SECONDARY)
        self._on_sort(sort_key)

    # ──────────────────────────────────────
    # 操作按鈕區
    # ──────────────────────────────────────

    def _build_action_section(self) -> None:
        """建立操作按鈕區塊"""
        frame = tk.Frame(self, bg=BG_SIDEBAR)
        frame.pack(fill=tk.X, padx=12, pady=(8, 6))

        lbl = tk.Label(
            frame, text="操作", font=FONT_HEADING, bg=BG_SIDEBAR, fg=FG_PRIMARY
        )
        lbl.pack(anchor=tk.W, pady=(0, 4))

        # 操作按鈕定義：(顯示文字, 動作鍵, 背景色, hover色)
        actions = [
            ("📥 匯入書籤", "import", BG_BUTTON_ACTION, BG_BUTTON_ACTION_HOVER),
            ("🔗 抓取連結", "fetch", BG_BUTTON_ACTION, BG_BUTTON_ACTION_HOVER),
            ("🤖 AI 摘要", "summarize", BG_BUTTON_ACTION, BG_BUTTON_ACTION_HOVER),
            ("🚀 全流程", "run_all", BG_BUTTON, BG_BUTTON_HOVER),
        ]

        for text, action, bg, hover_bg in actions:
            btn = tk.Label(
                frame,
                text=text,
                font=FONT_BODY_BOLD,
                bg=bg,
                fg=FG_PRIMARY,
                pady=6,
                cursor="hand2",
                relief=tk.FLAT,
            )
            btn.pack(fill=tk.X, pady=2)

            # Hover 效果
            btn.bind("<Enter>", lambda _e, b=btn, c=hover_bg: b.config(bg=c))
            btn.bind(
                "<Leave>",
                lambda _e, b=btn, c=bg: b.config(bg=c),
            )
            # 點擊
            btn.bind(
                "<Button-1>",
                lambda _e, a=action: self._on_action(a),
            )

    # ──────────────────────────────────────
    # 統計區
    # ──────────────────────────────────────

    def _build_stats_section(self) -> None:
        """建立底部統計資訊區"""
        frame = tk.Frame(self, bg=BG_SIDEBAR)
        frame.pack(fill=tk.X, padx=12, pady=(8, 12), side=tk.BOTTOM)

        self._stat_total_var = tk.StringVar(value="書籤總數：0")
        self._stat_links_var = tk.StringVar(value="待抓取連結：0")
        self._stat_summary_var = tk.StringVar(value="待摘要：0")

        for var in (
            self._stat_total_var,
            self._stat_links_var,
            self._stat_summary_var,
        ):
            lbl = tk.Label(
                frame,
                textvariable=var,
                font=FONT_STATS,
                bg=BG_SIDEBAR,
                fg=FG_STATS,
                anchor=tk.W,
            )
            lbl.pack(fill=tk.X, pady=1)

    # ──────────────────────────────────────
    # 共用工具
    # ──────────────────────────────────────

    def _add_divider(self) -> None:
        """加入水平分隔線"""
        div = tk.Frame(self, bg=BORDER_COLOR, height=1)
        div.pack(fill=tk.X, padx=12, pady=4)

    def _build_entry_context_menu(self, entry: tk.Entry) -> None:
        """為文字輸入框建立右鍵選單（複製、貼上、全選）"""
        menu = tk.Menu(entry, tearoff=0, bg=BG_CARD, fg=FG_PRIMARY, font=FONT_SMALL)
        menu.add_command(
            label="複製",
            command=lambda: entry.event_generate("<<Copy>>"),
        )
        menu.add_command(
            label="貼上",
            command=lambda: entry.event_generate("<<Paste>>"),
        )
        menu.add_separator()
        menu.add_command(
            label="全選",
            command=lambda: (
                entry.select_range(0, tk.END),
                entry.icursor(tk.END),
            ),
        )

        def _show_menu(event: tk.Event) -> None:
            menu.tk_popup(event.x_root, event.y_root)

        # macOS 用 <Button-2>，其他平台用 <Button-3>
        entry.bind("<Button-2>", _show_menu)
        entry.bind("<Button-3>", _show_menu)
