#!/bin/sh
# 單次立即更新腳本（測試 Wi-Fi、HTTPS 下載與橫向畫面顯示，不進入深度休眠）

SCRIPT_DIR="/mnt/us/weather"
# shellcheck disable=SC1091
. "$SCRIPT_DIR/weather_common.sh"

trim_log
log "=== 開始單次更新測試 ==="

if ! load_config; then
    exit 1
fi

eips 2 38 "Updating weather dashboard..." >/dev/null 2>&1 || true

if wifi_on; then
    sync_time_if_possible
    if download_image; then
        render_to_screen
        log "=== 單次更新完成 ==="
    else
        log "ERROR: 單次更新圖片下載失敗"
        eips 2 38 "Download failed. Check weather.log" >/dev/null 2>&1 || true
    fi
else
    log "ERROR: Wi-Fi 連線失敗"
    eips 2 38 "Wi-Fi failed. Check weather.log" >/dev/null 2>&1 || true
fi
