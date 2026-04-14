"""X 書籤工具 — GUI 樣式定義"""
from __future__ import annotations

# ── 字型 ──
FONT_TITLE = ("Helvetica", 18, "bold")
FONT_HEADING = ("Helvetica", 16, "bold")
FONT_BODY = ("Helvetica", 14)
FONT_BODY_BOLD = ("Helvetica", 14, "bold")
FONT_SMALL = ("Helvetica", 12)
FONT_TAG = ("Helvetica", 11, "bold")
FONT_STATS = ("Helvetica", 11)
FONT_MONO = ("Menlo", 13)

# ── 顏色 ──
BG_MAIN = "#1a1a2e"
BG_SIDEBAR = "#16213e"
BG_CARD = "#0f3460"
BG_CARD_DIM = "#162447"
BG_CARD_HOVER = "#1a4a7a"
BG_DETAIL = "#1a1a2e"
BG_ENTRY = "#0f3460"
BG_BUTTON = "#e94560"
BG_BUTTON_HOVER = "#ff6b6b"
BG_BUTTON_ACTION = "#533483"
BG_BUTTON_ACTION_HOVER = "#6a42a0"

FG_PRIMARY = "#ffffff"
FG_SECONDARY = "#a0a0c0"
FG_DIM = "#505070"
FG_ACCENT = "#e94560"
FG_LINK = "#4fc3f7"
FG_TAG = "#ffffff"
FG_STATS = "#80cbc4"
FG_ENTRY = "#e0e0e0"
FG_PLACEHOLDER = "#606080"

BORDER_COLOR = "#2a2a4a"
BORDER_ACTIVE = "#e94560"

# ── 標籤顏色（同 constants.py 保持一致）──
TAG_COLORS = [
    "#e94560", "#533483", "#4fc3f7", "#66bb6a", "#ffa726",
    "#ab47bc", "#26c6da", "#ef5350", "#7e57c2", "#42a5f5",
    "#26a69a", "#d4e157", "#ec407a", "#5c6bc0", "#29b6f6",
]

# ── 尺寸 ──
SIDEBAR_WIDTH = 260
CARD_WIDTH = 340
CARD_MIN_HEIGHT = 160
CARD_PAD_X = 10
CARD_PAD_Y = 8
WINDOW_MIN_W = 1100
WINDOW_MIN_H = 700
DETAIL_W = 750
DETAIL_H = 650

# ── 卡片亮暗透明度模擬 ──
CARD_BRIGHT_ALPHA = 1.0
CARD_DIM_ALPHA = 0.35
