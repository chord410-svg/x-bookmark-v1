#!/bin/bash
# 檢查 v3.1 watcher 狀態：pid 存在 + 心跳 < 30 秒
# exit 0 = alive；exit 1 = dead。stdout 一行人類可讀摘要。
set -euo pipefail

TEAM_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SHARED="$TEAM_DIR/shared"
PID_FILE="$SHARED/watcher.pid"
HEARTBEAT="$SHARED/watcher.heartbeat"

if [ ! -f "$PID_FILE" ]; then
  echo "DEAD: no pid file"
  exit 1
fi

pid=$(cat "$PID_FILE" 2>/dev/null || echo "")
if [ -z "$pid" ] || ! kill -0 "$pid" 2>/dev/null; then
  echo "DEAD: pid $pid not running (stale pid file)"
  exit 1
fi

if [ ! -f "$HEARTBEAT" ]; then
  echo "STALE: pid $pid alive but no heartbeat file"
  exit 1
fi

now=$(date +%s)
hb=$(stat -f %m "$HEARTBEAT")
age=$((now - hb))

if [ "$age" -gt 30 ]; then
  echo "STALE: pid $pid alive but heartbeat ${age}s old (> 30s)"
  exit 1
fi

# 主 loop 活動時間（區分於心跳）— 代表 fswatch 主線還能消費事件
MAIN_TICK="$SHARED/watcher.main-tick"
if [ -f "$MAIN_TICK" ]; then
  mt=$(stat -f %m "$MAIN_TICK")
  mt_age=$((now - mt))
else
  mt_age="?"
fi

last_tick=$(date -r "$hb" "+%H:%M:%S")
echo "ALIVE: pid $pid, heartbeat ${age}s / main_tick ${mt_age}s (last $last_tick)"
exit 0
