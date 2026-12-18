#!/bin/sh
# Kindle Paperwhite 2 天氣看板共用函式庫（相容 BusyBox /bin/sh）

BASE_DIR="/mnt/us/weather"
CONFIG_FILE="$BASE_DIR/config.env"
LOG_FILE="$BASE_DIR/weather.log"
PID_FILE="/tmp/weather_daemon.pid"
STOP_FILE="$BASE_DIR/STOP"
IMG_TMP="/tmp/dashboard_kindle.new.png"
IMG_CUR="/tmp/dashboard_kindle.png"
HDR_TMP="/tmp/weather_headers.txt"
CURL_BIN="$BASE_DIR/bin/curl"
CACERT_FILE="$BASE_DIR/cacert.pem"

# 預設設定值（可由 config.env 覆寫）
IMAGE_URL=""
WAKE_TIMES="06:30 18:30"
TZ_OFFSET_HOURS=8
WIFI_TIMEOUT=45
DOWNLOAD_RETRIES=3
LOW_BATTERY_PCT=12
FALLBACK_SLEEP_SECONDS=43200
SHOW_BATTERY_TEXT=1
RTC_DEVICE=""

log() {
    TS="$(date '+%Y-%m-%d %H:%M:%S' 2>/dev/null || echo 'unknown-time')"
    echo "[$TS] $*" >> "$LOG_FILE"
}

trim_log() {
    if [ -f "$LOG_FILE" ]; then
        LINES="$(wc -l < "$LOG_FILE" 2>/dev/null || echo 0)"
        if [ "$LINES" -gt 400 ]; then
            tail -n 200 "$LOG_FILE" > "${LOG_FILE}.tmp" && mv "${LOG_FILE}.tmp" "$LOG_FILE"
        fi
    fi
}

load_config() {
    if [ ! -f "$CONFIG_FILE" ]; then
        log "ERROR: 找不到設定檔 $CONFIG_FILE"
        eips -c 2>/dev/null || true
        eips 2 10 "Weather Dashboard Error:" 2>/dev/null || true
        eips 2 12 "Missing /mnt/us/weather/config.env" 2>/dev/null || true
        return 1
    fi
    # shellcheck disable=SC1090
    . "$CONFIG_FILE"
    if [ -z "$IMAGE_URL" ] || echo "$IMAGE_URL" | grep -q "YOUR_GITHUB_USER"; then
        log "ERROR: 請先在 config.env 設定正確的 IMAGE_URL"
        eips -c 2>/dev/null || true
        eips 2 10 "Weather Dashboard Error:" 2>/dev/null || true
        eips 2 12 "Please set IMAGE_URL in config.env" 2>/dev/null || true
        return 1
    fi
    return 0
}

get_battery_pct() {
    PCT=""
    if command -v gasgauge-info >/dev/null 2>&1; then
        PCT="$(gasgauge-info -s 2>/dev/null | tr -dc '0-9')"
    fi
    if [ -z "$PCT" ] && [ -r /sys/devices/system/yoshi_battery/yoshi_battery0/battery_capacity ]; then
        PCT="$(cat /sys/devices/system/yoshi_battery/yoshi_battery0/battery_capacity 2>/dev/null | tr -dc '0-9')"
    fi
    if [ -z "$PCT" ] && [ -r /sys/class/power_supply/max77696-battery/capacity ]; then
        PCT="$(cat /sys/class/power_supply/max77696-battery/capacity 2>/dev/null | tr -dc '0-9')"
    fi
    if [ -z "$PCT" ]; then
        echo "-1"
    else
        echo "$PCT"
    fi
}

turn_off_frontlight() {
    if command -v lipc-set-prop >/dev/null 2>&1; then
        lipc-set-prop com.lab126.powerd flIntensity 0 >/dev/null 2>&1 || true
    fi
    if [ -w /sys/devices/system/fl_tps6116x/fl_tps6116x0/fl_intensity ]; then
        echo 0 > /sys/devices/system/fl_tps6116x/fl_tps6116x0/fl_intensity 2>/dev/null || true
    fi
}

wifi_on() {
    log "開啟 Wi-Fi..."
    if command -v lipc-set-prop >/dev/null 2>&1; then
        lipc-set-prop com.lab126.cmd wirelessEnable 1 >/dev/null 2>&1 || true
        lipc-set-prop com.lab126.wifid enable 1 >/dev/null 2>&1 || true
    fi

    WAITED=0
    while [ "$WAITED" -lt "$WIFI_TIMEOUT" ]; do
        # 檢查 wlan0 是否已取得 IPv4 位址
        if ifconfig wlan0 2>/dev/null | grep -q "inet addr:"; then
            # 確保路由表已建立
            if route -n 2>/dev/null | grep -q "^0\.0\.0\.0"; then
                log "Wi-Fi 已連線（耗時 ${WAITED}s）"
                sleep 2
                return 0
            fi
        fi
        sleep 2
        WAITED=$((WAITED + 2))
    done

    log "WARN: Wi-Fi 等待逾時（${WIFI_TIMEOUT}s）"
    return 1
}

wifi_off() {
    log "關閉 Wi-Fi 以節省電力"
    if command -v lipc-set-prop >/dev/null 2>&1; then
        lipc-set-prop com.lab126.cmd wirelessEnable 0 >/dev/null 2>&1 || true
        lipc-set-prop com.lab126.wifid enable 0 >/dev/null 2>&1 || true
    fi
}

sync_time_if_possible() {
    # 優先使用系統 ntpdate（若有），避免未註冊 Kindle 長期校時漂移
    if command -v ntpdate >/dev/null 2>&1; then
        ntpdate -u -t 5 time.google.com >/dev/null 2>&1 || ntpdate -u -t 5 pool.ntp.org >/dev/null 2>&1 || true
    fi
}

download_image() {
    rm -f "$IMG_TMP" "$HDR_TMP"
    USE_CURL=""

    if [ -x "$CURL_BIN" ]; then
        USE_CURL="$CURL_BIN"
    elif [ -f "$CURL_BIN" ]; then
        # /mnt/us 為 FAT32 時可能缺少 +x，複製到 /tmp 賦予執行權限
        if [ ! -x /tmp/weather_curl ]; then
            cp "$CURL_BIN" /tmp/weather_curl 2>/dev/null && chmod 755 /tmp/weather_curl 2>/dev/null || true
        fi
        if [ -x /tmp/weather_curl ]; then
            USE_CURL="/tmp/weather_curl"
        fi
    fi

    if [ -z "$USE_CURL" ] && command -v curl >/dev/null 2>&1; then
        USE_CURL="$(command -v curl)"
        log "WARN: 未找到靜態 curl ($CURL_BIN)，退回使用系統 $USE_CURL（可能無法支援 TLS 1.2+）"
    fi

    if [ -z "$USE_CURL" ]; then
        log "ERROR: 找不到任何可用的 curl 執行檔"
        return 1
    fi

    CERT_ARGS=""
    if [ -f "$CACERT_FILE" ]; then
        CERT_ARGS="--cacert $CACERT_FILE"
    fi

    ATTEMPT=1
    while [ "$ATTEMPT" -le "$DOWNLOAD_RETRIES" ]; do
        log "下載圖片（第 ${ATTEMPT}/${DOWNLOAD_RETRIES} 次）：$IMAGE_URL"
        # shellcheck disable=SC2086
        if "$USE_CURL" -f -s -S -L --connect-timeout 15 --max-time 35 $CERT_ARGS -D "$HDR_TMP" -o "$IMG_TMP" "$IMAGE_URL" >> "$LOG_FILE" 2>&1; then
            # 驗證 PNG 檔頭與合理檔案大小（避免下載到錯誤 HTML 頁）
            SIZE="$(wc -c < "$IMG_TMP" 2>/dev/null || echo 0)"
            if [ "$SIZE" -gt 5000 ] && head -c 4 "$IMG_TMP" 2>/dev/null | grep -q "PNG"; then
                mv "$IMG_TMP" "$IMG_CUR"
                log "圖片下載並驗證成功（${SIZE} bytes）"
                return 0
            else
                log "WARN: 下載檔案非有效 PNG（size=${SIZE}）"
            fi
        else
            log "WARN: curl 下載失敗（第 ${ATTEMPT} 次）"
        fi
        ATTEMPT=$((ATTEMPT + 1))
        sleep 3
    done

    return 1
}

render_to_screen() {
    if [ ! -f "$IMG_CUR" ]; then
        log "ERROR: 沒有可顯示的圖片檔 $IMG_CUR"
        return 1
    fi

    turn_off_frontlight
    # 全畫面清除防殘影再繪製 758x1024 灰階 PNG
    eips -c >/dev/null 2>&1 || true
    sleep 1
    eips -g "$IMG_CUR" >/dev/null 2>&1

    BAT="$(get_battery_pct)"
    if [ "$BAT" -ge 0 ] 2>/dev/null; then
        log "目前電量：${BAT}%"
        if [ "$BAT" -le "$LOW_BATTERY_PCT" ]; then
            eips 1 1 "LOW BATTERY: ${BAT}% - PLEASE CHARGE" >/dev/null 2>&1 || true
        elif [ "$SHOW_BATTERY_TEXT" = "1" ]; then
            eips 1 1 "BAT ${BAT}%" >/dev/null 2>&1 || true
        fi
    fi
    return 0
}

detect_rtc() {
    if [ -n "$RTC_DEVICE" ] && [ -w "/sys/class/rtc/$RTC_DEVICE/wakealarm" ]; then
        echo "/sys/class/rtc/$RTC_DEVICE/wakealarm"
        return 0
    fi
    for dev in rtc0 rtc1; do
        if [ -w "/sys/class/rtc/$dev/wakealarm" ]; then
            echo "/sys/class/rtc/$dev/wakealarm"
            return 0
        fi
    done
    return 1
}

calc_seconds_to_next_wake() {
    NOW_UTC="$(date -u +%s 2>/dev/null || echo 0)"
    # 若系統時間早於 2024 年代表尚未校時，直接使用備援間隔
    if [ "$NOW_UTC" -lt 1704067200 ]; then
        log "WARN: 系統時間尚未校準（epoch=$NOW_UTC），使用備援休眠 ${FALLBACK_SLEEP_SECONDS}s"
        echo "$FALLBACK_SLEEP_SECONDS"
        return 0
    fi

    OFFSET_SEC=$((TZ_OFFSET_HOURS * 3600))
    LOCAL_EPOCH=$((NOW_UTC + OFFSET_SEC))
    SEC_OF_DAY=$((LOCAL_EPOCH % 86400))

    BEST_DELTA=999999
    for t in $WAKE_TIMES; do
        HH="$(echo "$t" | cut -d: -f1 | sed 's/^0*//')"
        MM="$(echo "$t" | cut -d: -f2 | sed 's/^0*//')"
        [ -z "$HH" ] && HH=0
        [ -z "$MM" ] && MM=0
        TARGET_SEC=$((HH * 3600 + MM * 60))
        DELTA=$((TARGET_SEC - SEC_OF_DAY))
        # 若距離目標時間不足 180 秒，改排下一個循環避免連續喚醒
        if [ "$DELTA" -le 180 ]; then
            DELTA=$((DELTA + 86400))
        fi
        if [ "$DELTA" -lt "$BEST_DELTA" ]; then
            BEST_DELTA="$DELTA"
        fi
    done

    if [ "$BEST_DELTA" -ge 999999 ]; then
        echo "$FALLBACK_SLEEP_SECONDS"
    else
        echo "$BEST_DELTA"
    fi
}

suspend_for_seconds() {
    SLEEP_SEC="$1"
    WAKE_ALARM="$(detect_rtc)"
    if [ -z "$WAKE_ALARM" ]; then
        log "WARN: 找不到可用的 RTC wakealarm，改用一般 sleep ${SLEEP_SEC}s"
        sleep "$SLEEP_SEC"
        return 0
    fi

    NOW_EPOCH="$(date +%s)"
    WAKE_EPOCH=$((NOW_EPOCH + SLEEP_SEC))
    log "設定硬體喚醒鬧鐘：$WAKE_ALARM -> +${SLEEP_SEC}s (epoch=$WAKE_EPOCH)"

    echo 0 > "$WAKE_ALARM" 2>/dev/null || true
    if ! echo "$WAKE_EPOCH" > "$WAKE_ALARM" 2>/dev/null; then
        # 嘗試相對秒數語法
        if ! echo "+$SLEEP_SEC" > "$WAKE_ALARM" 2>/dev/null; then
            log "WARN: 寫入 $WAKE_ALARM 失敗，退回一般 sleep"
            sleep "$SLEEP_SEC"
            return 0
        fi
    fi

    sync
    sleep 1
    log "進入 Suspend-to-RAM 深度休眠..."
    echo mem > /sys/power/state 2>> "$LOG_FILE" || sleep "$SLEEP_SEC"
    log "已從深度休眠喚醒！"
}

stop_kindle_ui() {
    log "暫停 Kindle 原生介面與電源管理..."
    stop lab126_gui >/dev/null 2>&1 || true
    stop framework >/dev/null 2>&1 || true
    stop powerd >/dev/null 2>&1 || true
    sleep 2
}

restore_kindle_ui() {
    log "恢復 Kindle 原生介面與電源管理..."
    start powerd >/dev/null 2>&1 || true
    start framework >/dev/null 2>&1 || true
    start lab126_gui >/dev/null 2>&1 || true
}
