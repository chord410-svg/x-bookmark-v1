#!/bin/bash
# 停止 v3.1 watcher
pkill -f "v3.1/shared/watcher.sh" 2>/dev/null && echo "watcher 已停止" || echo "找不到 watcher"
