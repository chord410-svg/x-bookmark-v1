#!/bin/bash
# X 書籤工具 — GUI 啟動
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_DIR"

# 使用 Homebrew Python 3.11（含 Tk 8.6，支援深色主題）
PYTHON="/opt/homebrew/bin/python3.11"

if [ ! -f "$PYTHON" ]; then
    echo "找不到 Python 3.11，嘗試系統 Python..."
    PYTHON="python3"
fi

export TK_SILENCE_DEPRECATION=1
exec "$PYTHON" -m src.gui
