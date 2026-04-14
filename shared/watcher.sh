#!/bin/bash
# v3.1 信差 watcher — 監聽 pending 檔，自動戳對應 iTerm 分頁
# 修正：空檔事件不炸、poke 失敗只記 log、退出原因寫 watcher.exit.log

# 注意：不用 set -e —— handle_change 會有合理的 non-zero 回傳（空檔跳過），
# 不能讓它把整個 while loop 帶死。
set -uo pipefail

TEAM_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SHARED="$TEAM_DIR/shared"
LOG="$SHARED/watcher.log"
EXIT_LOG="$SHARED/watcher.exit.log"
PID_FILE="$SHARED/watcher.pid"
HEARTBEAT="$SHARED/watcher.heartbeat"
MAIN_TICK="$SHARED/watcher.main-tick"   # 主 loop 活動時間（區分於 heartbeat）

LAST_EVENT="(none)"

if [ -f "$PID_FILE" ]; then
  old_pid=$(cat "$PID_FILE" 2>/dev/null || echo "")
  if [ -n "$old_pid" ] && kill -0 "$old_pid" 2>/dev/null; then
    echo "[$(date '+%H:%M:%S')] watcher already running (pid=$old_pid), exit" >> "$LOG"
    exit 0
  fi
fi

echo $$ > "$PID_FILE"
touch "$SHARED/.pending_executor" "$SHARED/.pending_supervisor" "$HEARTBEAT" "$MAIN_TICK"
mkdir -p "$SHARED/acks"

log_exit() {
  local code=$?
  {
    echo "=== watcher exit $(date '+%Y-%m-%d %H:%M:%S') ==="
    echo "pid=$$  exit_code=$code"
    echo "last_event=$LAST_EVENT"
    echo "BASH_COMMAND=$BASH_COMMAND"
  } >> "$EXIT_LOG"
  rm -f "$PID_FILE"
  echo "[$(date '+%H:%M:%S')] watcher stopped (pid=$$, code=$code)" >> "$LOG"
}
trap log_exit EXIT
trap 'echo "[$(date +%H:%M:%S)] ERR at $BASH_COMMAND (line $LINENO)" >> "$LOG"' ERR

echo "[$(date '+%H:%M:%S')] watcher started, pid=$$" >> "$LOG"

# 心跳（背景）— 代表 process 活著
(
  while kill -0 $$ 2>/dev/null; do
    touch "$HEARTBEAT"
    sleep 10
  done
) &
HEARTBEAT_PID=$!
trap 'kill $HEARTBEAT_PID 2>/dev/null; log_exit' EXIT INT TERM

poke_tab() {
  local tab_name="$1"
  local message="$2"
  /usr/bin/osascript >>"$LOG" 2>&1 <<EOF || echo "[$(date +%H:%M:%S)] poke_tab failed for $tab_name" >> "$LOG"
tell application "iTerm"
  repeat with w in windows
    repeat with t in tabs of w
      repeat with s in sessions of t
        if name of s contains "$tab_name" then
          tell s
            write text "$message"
          end tell
          return
        end if
      end repeat
    end repeat
  end repeat
end tell
EOF
  return 0   # 不論成敗都回 0，不把 watcher 帶死
}

handle_change() {
  local changed="$1"
  LAST_EVENT="change: $changed at $(date '+%H:%M:%S')"
  touch "$MAIN_TICK"
  local base
  base=$(basename "$changed")
  # 空檔（剛被清空）就跳過，明確回 0
  if [ ! -s "$changed" ]; then
    echo "[$(date +%H:%M:%S)] $base empty, skip" >> "$LOG"
    return 0
  fi
  case "$base" in
    .pending_executor)
      echo "[$(date '+%H:%M:%S')] pending_executor updated → poking Executor" >> "$LOG"
      poke_tab "Executor" "📬 有新派工，請讀 shared/.pending_executor 並執行"
      ;;
    .pending_supervisor)
      echo "[$(date '+%H:%M:%S')] pending_supervisor updated → poking Supervisor" >> "$LOG"
      poke_tab "Supervisor" "📬 Executor 或人類有訊息，請讀 shared/.pending_supervisor"
      ;;
  esac
  return 0
}

if command -v fswatch >/dev/null 2>&1; then
  echo "[$(date '+%H:%M:%S')] using fswatch" >> "$LOG"
  fswatch -0 "$SHARED/.pending_executor" "$SHARED/.pending_supervisor" | \
  while IFS= read -r -d '' file; do
    handle_change "$file" || echo "[$(date +%H:%M:%S)] handle_change returned $?" >> "$LOG"
    touch "$MAIN_TICK"
  done
else
  echo "[$(date '+%H:%M:%S')] fswatch not installed, fallback to polling" >> "$LOG"
  last_e=0; last_s=0
  while true; do
    for f in .pending_executor .pending_supervisor; do
      path="$SHARED/$f"
      [ -f "$path" ] || continue
      cur=$(stat -f %m "$path" 2>/dev/null || echo 0)
      if [ "$f" = ".pending_executor" ]; then
        if [ "$cur" != "$last_e" ] && [ "$last_e" != 0 ]; then handle_change "$path" || true; fi
        last_e=$cur
      else
        if [ "$cur" != "$last_s" ] && [ "$last_s" != 0 ]; then handle_change "$path" || true; fi
        last_s=$cur
      fi
    done
    touch "$MAIN_TICK"
    sleep 2
  done
fi
