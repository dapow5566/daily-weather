#!/bin/sh
# Kindle Paperwhite 2 天氣看板省電長駐腳本
# 用法：
#   sh /mnt/us/weather/weather_daemon.sh                  # 正式每日排程模式
#   sh /mnt/us/weather/weather_daemon.sh --test-sleep 60  # 60 秒深度休眠喚醒測試（執行 2 輪後退出）

SCRIPT_DIR="/mnt/us/weather"
# shellcheck disable=SC1091
. "$SCRIPT_DIR/weather_common.sh"

TEST_SLEEP_SEC=0
MAX_LOOPS=0

if [ "$1" = "--test-sleep" ] && [ -n "$2" ]; then
    TEST_SLEEP_SEC="$2"
    MAX_LOOPS=2
fi

trim_log
if ! load_config; then
    exit 1
fi

# 防止重複啟動多個實例
if [ -f "$PID_FILE" ]; then
    OLD_PID="$(cat "$PID_FILE" 2>/dev/null)"
    if [ -n "$OLD_PID" ] && kill -0 "$OLD_PID" 2>/dev/null; then
        log "WARN: 已有看板行程運作中 (PID=$OLD_PID)，略過重複啟動"
        exit 0
    fi
fi

rm -f "$STOP_FILE"
echo $$ > "$PID_FILE"

cleanup() {
    log "收到結束訊號，正在安全恢復原生介面..."
    rm -f "$PID_FILE"
    wifi_off
    restore_kindle_ui
    exit 0
}
trap cleanup INT TERM

log "=== 啟動 Kindle 天氣看板主迴圈 (PID=$$, test_sleep=$TEST_SLEEP_SEC) ==="
stop_kindle_ui

LOOP_COUNT=0
while true; do
    if [ -f "$STOP_FILE" ]; then
        log "偵測到 STOP 檔，退出看板模式"
        rm -f "$STOP_FILE"
        cleanup
    fi

    trim_log
    LOOP_COUNT=$((LOOP_COUNT + 1))
    log "--- 第 ${LOOP_COUNT} 輪更新開始 ---"

    if wifi_on; then
        sync_time_if_possible
        if download_image; then
            render_to_screen
        else
            log "WARN: 本輪下載失敗，保留上一張畫面"
        fi
    else
        log "WARN: 本輪 Wi-Fi 連線失敗，保留上一張畫面"
    fi

    wifi_off
    turn_off_frontlight

    if [ "$MAX_LOOPS" -gt 0 ] && [ "$LOOP_COUNT" -ge "$MAX_LOOPS" ]; then
        log "=== 休眠喚醒測試完成（共 ${LOOP_COUNT} 輪），恢復原生介面 ==="
        cleanup
    fi

    if [ -f "$STOP_FILE" ]; then
        log "休眠前偵測到 STOP 檔，退出看板模式"
        rm -f "$STOP_FILE"
        cleanup
    fi

    if [ "$TEST_SLEEP_SEC" -gt 0 ]; then
        NEXT_SLEEP="$TEST_SLEEP_SEC"
    else
        NEXT_SLEEP="$(calc_seconds_to_next_wake)"
        # 低電量保護：若低於門檻，至少休眠 24 小時避免電池過放
        BAT="$(get_battery_pct)"
        if [ "$BAT" -ge 0 ] && [ "$BAT" -le "$LOW_BATTERY_PCT" ] && [ "$NEXT_SLEEP" -lt 86400 ]; then
            log "WARN: 電量過低 (${BAT}%)，延長休眠至 24 小時"
            NEXT_SLEEP=86400
        fi
    fi

    suspend_for_seconds "$NEXT_SLEEP"
done
