#!/bin/bash
# 確保 watcher 在跑，沒跑就重啟
set -euo pipefail

TEAM_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SHARED="$TEAM_DIR/shared"

if "$TEAM_DIR/bin/watcher-status.sh" > /dev/null 2>&1; then
  "$TEAM_DIR/bin/watcher-status.sh"
  exit 0
fi

# 死了或不在，先清殘局再啟動
echo "watcher not healthy → restarting..."
rm -f "$SHARED/watcher.pid"
pkill -f "v3.1/shared/watcher.sh" 2>/dev/null || true
sleep 0.5

nohup "$SHARED/watcher.sh" > /dev/null 2>&1 &
new_pid=$!
disown || true

# 等最多 5 秒看它站起來
for i in 1 2 3 4 5; do
  sleep 1
  if "$TEAM_DIR/bin/watcher-status.sh" > /dev/null 2>&1; then
    "$TEAM_DIR/bin/watcher-status.sh"
    echo "restarted OK (launched pid=$new_pid)"
    exit 0
  fi
done

echo "RESTART FAILED — 請人工檢查 shared/watcher.log"
exit 1
