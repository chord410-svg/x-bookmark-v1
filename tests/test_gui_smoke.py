"""GUI 冒煙測試 — headless 環境自動 skip"""
from __future__ import annotations

import pytest

# 若 tkinter 本身就不可 import（某些最小化 Python 環境），整個模組 skip
tkinter = pytest.importorskip("tkinter")


def _tk_available() -> bool:
    """確認當前環境是否有可用的 Tk display。"""
    try:
        root = tkinter.Tk()
        root.destroy()
        return True
    except tkinter.TclError:
        return False


_HAS_DISPLAY = _tk_available()
skip_no_display = pytest.mark.skipif(
    not _HAS_DISPLAY,
    reason="No Tk display available (headless environment)",
)


# ---------------------------------------------------------------------------
# 測試 1：App 類別可 import
# ---------------------------------------------------------------------------

def test_app_importable():
    """App 類別必須可以 import，不依賴 display。"""
    from src.gui import app as app_module  # noqa: F401
    assert hasattr(app_module, "App")


# ---------------------------------------------------------------------------
# 測試 2：App 可實例化，sidebar 與 card_area 屬性存在
# ---------------------------------------------------------------------------

@skip_no_display
def test_app_instantiate_and_attributes():
    """在有 display 的環境中，App 可以建立且含必要屬性。"""
    from unittest.mock import patch
    from src.gui.app import App

    # patch db.init_db 避免需要真實 DB 檔案
    with patch("src.db.init_db"), patch.object(App, "_refresh_data", return_value=None):
        app = App()
        try:
            app.withdraw()  # 隱藏視窗，不顯示在螢幕上
            assert hasattr(app, "sidebar"), "App 缺少 sidebar 屬性"
            assert hasattr(app, "card_area"), "App 缺少 card_area 屬性"
        finally:
            app.destroy()
