#!/bin/sh
# 安全停止天氣看板並恢復 Kindle 原生介面

SCRIPT_DIR="/mnt/us/weather"
# shellcheck disable=SC1091
. "$SCRIPT_DIR/weather_common.sh"

touch "$STOP_FILE"
if [ -f "$PID_FILE" ]; then
    PID="$(cat "$PID_FILE" 2>/dev/null)"
    if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
        kill "$PID" 2>/dev/null || true
        sleep 2
    fi
    rm -f "$PID_FILE"
fi

restore_kindle_ui
log "=== 使用者已手動停止天氣看板 ==="
