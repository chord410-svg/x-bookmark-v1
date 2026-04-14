"""X 書籤工具 — 統一 logging 模組"""
from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

_LOGS_DIR = Path(__file__).parent.parent / "logs"
_LOG_FILE = _LOGS_DIR / "x-bookmark.log"
_INITIALIZED: set[str] = set()


def get_logger(name: str) -> logging.Logger:
    """取得命名 logger，首次呼叫時自動設定 handler。

    同時輸出至 stderr（WARNING+）與 logs/x-bookmark.log（INFO+，
    RotatingFileHandler：單檔 5MB，保留 3 份）。
    """
    logger = logging.getLogger(name)

    if name in _INITIALIZED:
        return logger

    _INITIALIZED.add(name)

    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # stderr handler（WARNING+，避免污染 CLI 正常輸出）
    stderr_handler = logging.StreamHandler()
    stderr_handler.setLevel(logging.WARNING)
    stderr_handler.setFormatter(fmt)
    logger.addHandler(stderr_handler)

    # 檔案 handler（INFO+，RotatingFileHandler）
    try:
        _LOGS_DIR.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            _LOG_FILE,
            maxBytes=5 * 1024 * 1024,  # 5MB
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)
    except OSError:
        pass  # 無法寫入時靜默降級，不中斷程式

    return logger
