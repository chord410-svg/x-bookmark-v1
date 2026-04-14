#!/bin/bash
# 等 Executor 對某個 dispatch 寫回 ACK
# 用法：wait-ack.sh <dispatch-id> [timeout_seconds=60]
# exit 0 = ACK 收到，exit 1 = timeout
set -uo pipefail

TEAM_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ACK_DIR="$TEAM_DIR/shared/acks"
mkdir -p "$ACK_DIR"

DISPATCH_ID="${1:?usage: wait-ack.sh <dispatch-id> [timeout]}"
TIMEOUT="${2:-60}"
ACK_FILE="$ACK_DIR/$DISPATCH_ID.ack"

elapsed=0
while [ "$elapsed" -lt "$TIMEOUT" ]; do
  if [ -f "$ACK_FILE" ]; then
    echo "ACK received for $DISPATCH_ID at $(cat "$ACK_FILE")"
    exit 0
  fi
  sleep 1
  elapsed=$((elapsed + 1))
done

echo "TIMEOUT: no ACK for $DISPATCH_ID after ${TIMEOUT}s"
exit 1
