#!/bin/bash
# x-bookmark-V1 — 雙 Agent Launcher
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
TEAM_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
CLAUDE="${CLAUDE_BIN:-$(command -v claude || true)}"

if [ -z "$CLAUDE" ] && [ -x "$HOME/.local/bin/claude" ]; then
  CLAUDE="$HOME/.local/bin/claude"
fi

if [ -z "$CLAUDE" ]; then
  echo "找不到 Claude CLI。"; exit 1
fi

echo ""
echo "  ╔══════════════════════════════════════╗"
echo "  ║  x-bookmark-V1 — 雙 Agent            ║"
echo "  ║  2 Agent × 7 角色扮演                ║"
echo "  ╚══════════════════════════════════════╝"
echo ""

# 啟動信差 watcher（帶驗證）
if "$TEAM_DIR/bin/watcher-ensure.sh"; then
  echo "  📬 信差 watcher 健康"
else
  echo "  ❌ watcher 啟動失敗！請看 shared/watcher.log"
  echo "     你仍可繼續，但派工要手動 /pull"
fi
sleep 1

SUPERVISOR_PROMPT='你是 Supervisor。閱讀順序：CLAUDE.md → agents/supervisor.md → context-pack.md → shared/.pending_supervisor（若存在）→ kanban.md。讀完後用繁體中文跟人類說：「Supervisor 準備好了，目前 kanban 狀態：<摘要>。」然後等人類下需求。你不直接做事，你只開卡、派工、驗收、匯報。'

EXECUTOR_PROMPT='你是 Executor。閱讀順序：CLAUDE.md → agents/executor.md → skills/role-dialogue.md → shared/.pending_executor（若存在）。如果 .pending_executor 有派工就依卡片 role 讀 roles/<role>.md 開工；沒有就說「Executor 閒置中，等派工」。每段輸出前加【角色名】標頭。'

osascript - \
  "cd '$TEAM_DIR' && clear && echo '' && echo '  🎯 Supervisor（總監 / 監工）' && echo '  模型：Opus' && echo '  ─────────────────────────' && echo '' && $CLAUDE --model opus --name 'v1-supervisor' '$SUPERVISOR_PROMPT'" \
  "cd '$TEAM_DIR' && clear && echo '' && echo '  ⚙️  Executor（7 角色的身體）' && echo '  模型：Sonnet（需要時切 Opus）' && echo '  ─────────────────────────' && echo '' && $CLAUDE --model sonnet --name 'v1-executor' '$EXECUTOR_PROMPT'" \
<<'APPLESCRIPT'
on run argv
  set cmdS to item 1 of argv
  set cmdE to item 2 of argv
  tell application "iTerm"
    activate
    set newWindow to (create window with default profile)
    tell current session of current tab of newWindow
      set name to "🎯 Supervisor"
      write text cmdS
    end tell
    tell current window
      create tab with default profile
      tell current session of current tab
        set name to "⚙️ Executor"
        write text cmdE
      end tell
    end tell
  end tell
end run
APPLESCRIPT

echo ""
echo "  ✅ 已開 2 個分頁：Supervisor + Executor"
echo ""
