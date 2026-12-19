"""Kindle Paperwhite 2 橫向（1024x758）電子紙天氣看板主產圖引擎。"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from renderer.advisor import generate_advice
from renderer.alerts import WeatherAlert, fetch_ncdr_alerts
from renderer.calendar_ical import CalendarEvent, fetch_calendar_events
from renderer.icons import (
    BLACK,
    DARK,
    LIGHT,
    MID,
    WHITE,
    draw_alert_triangle,
    draw_droplet,
    draw_moon_phase,
    draw_weather_icon,
)
from renderer.lunar import LunarInfo, get_lunar_info
from renderer.weather_api import (
    TAIPEI_TZ,
    WEEKDAY_ZH,
    WeatherData,
    build_mock_weather,
    classify_uv,
    fetch_weather,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
SOFT_BG = 242
BORDER_GRAY = 175


class FontBook:
    """跨平台（Linux / Windows）繁體中文字體載入與快取。"""

    def __init__(self, project_root: Path = ROOT_DIR) -> None:
        self.regular_path = self._find_font(
            [
                project_root / "fonts" / "NotoSansTC-Regular.ttf",
                project_root / "fonts" / "NotoSansTC-Regular.otf",
                project_root / "fonts" / "NotoSansCJKtc-Regular.otf",
                Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
                Path("/usr/share/fonts/truetype/noto/NotoSansTC-Regular.ttf"),
                Path("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"),
                Path("C:/Windows/Fonts/msjh.ttc"),
                Path("C:/Windows/Fonts/mingliu.ttc"),
            ]
        )
        self.bold_path = self._find_font(
            [
                project_root / "fonts" / "NotoSansTC-Bold.ttf",
                project_root / "fonts" / "NotoSansTC-Bold.otf",
                project_root / "fonts" / "NotoSansCJKtc-Bold.otf",
                Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
                Path("/usr/share/fonts/truetype/noto/NotoSansTC-Bold.ttf"),
                Path("/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc"),
                Path("C:/Windows/Fonts/msjhbd.ttc"),
                Path("C:/Windows/Fonts/msjh.ttc"),
            ]
        ) or self.regular_path
        self._cache: dict[tuple[bool, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}

    @staticmethod
    def _find_font(candidates: list[Path]) -> Path | None:
        for path in candidates:
            if path.is_file():
                return path
        return None

    def get(self, size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        key = (bold, size)
        if key not in self._cache:
            target = self.bold_path if bold else self.regular_path
            if target is not None:
                try:
                    self._cache[key] = ImageFont.truetype(str(target), size=size)
                except OSError:
                    self._cache[key] = ImageFont.load_default()
            else:
                self._cache[key] = ImageFont.load_default()
        return self._cache[key]


def text_width(draw: ImageDraw.ImageDraw, text: str, font: Any) -> float:
    bbox = draw.textbbox((0, 0), text, font=font)
    return float(bbox[2] - bbox[0])


def fit_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: float) -> str:
    """若文字超過指定寬度則加上省略號截斷，避免電子紙版面爆版重疊。"""
    if text_width(draw, text, font) <= max_width:
        return text
    ellipsis = "…"
    lo, hi = 0, len(text)
    best = ellipsis
    while lo <= hi:
        mid = (lo + hi) // 2
        candidate = text[:mid].rstrip() + ellipsis
        if text_width(draw, candidate, font) <= max_width:
            best = candidate
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    cx: float,
    y: float,
    text: str,
    font: Any,
    fill: int = BLACK,
) -> None:
    w = text_width(draw, text, font)
    draw.text((cx - w / 2.0, y), text, font=font, fill=fill)


def render_dashboard_image(
    weather: WeatherData,
    lunar: LunarInfo,
    advice_lines: list[str],
    alerts: list[WeatherAlert],
    calendar_events: list[CalendarEvent],
    display_cfg: dict[str, Any],
    fonts: FontBook | None = None,
) -> Image.Image:
    """繪製 1024x758 橫向高對比 8-bit 灰階電子紙看板影像。"""
    width = int(display_cfg.get("width", 1024))
    height = int(display_cfg.get("height", 758))
    show_lunar = bool(display_cfg.get("show_lunar", True))
    show_moon = bool(display_cfg.get("show_moon_phase", True))
    show_aqi = bool(display_cfg.get("show_aqi", True))
    show_uv = bool(display_cfg.get("show_uv", True))
    show_advice = bool(display_cfg.get("show_advice", True))
    show_alerts = bool(display_cfg.get("show_alerts", True))
    show_calendar = bool(display_cfg.get("show_calendar", True))

    fb = fonts or FontBook()
    img = Image.new("L", (width, height), WHITE)
    draw = ImageDraw.Draw(img)

    now = weather.fetched_at
    weekday_str = f"週{WEEKDAY_ZH[now.weekday()]}"
    date_str = f"{now.year}/{now.month:02d}/{now.day:02d} ({weekday_str})"

    # =========================================================================
    # 1. 頂部標題列 (y: 0..64)
    # =========================================================================
    f_loc = fb.get(30, bold=True)
    f_date = fb.get(20, bold=False)
    f_lunar = fb.get(19, bold=False)
    f_upd = fb.get(16, bold=False)

    draw.text((24, 15), weather.location_name, font=f_loc, fill=BLACK)
    loc_w = text_width(draw, weather.location_name, f_loc)

    date_x = 24 + loc_w + 22
    draw.text((date_x, 22), date_str, font=f_date, fill=DARK)

    if show_lunar and (lunar.lunar_text or lunar.solar_term):
        lunar_x = date_x + text_width(draw, date_str, f_date) + 18
        if lunar.is_exact_term:
            term_badge = f"【{lunar.solar_term}】"
            lunar_label = f"{lunar.lunar_text} {term_badge}".strip()
        else:
            parts = [p for p in (lunar.lunar_text, lunar.solar_term) if p]
            lunar_label = "・".join(parts)
        draw.text((lunar_x, 23), lunar_label, font=f_lunar, fill=DARK)

    upd_text = f"更新 {now.strftime('%H:%M')}"
    upd_w = text_width(draw, upd_text, f_upd)
    draw.text((width - 24 - upd_w, 25), upd_text, font=f_upd, fill=MID)

    draw.line((24, 62, width - 24, 62), fill=BLACK, width=2)

    # =========================================================================
    # 2. 動態 NCDR 警特報橫幅（有警報才佔空間）
    # =========================================================================
    active_alerts = alerts if show_alerts else []
    content_top = 74
    if active_alerts:
        banner_y1, banner_y2 = 70, 108
        draw.rounded_rectangle(
            (24, banner_y1, width - 24, banner_y2),
            radius=6,
            fill=BLACK,
        )
        draw_alert_triangle(draw, 46, (banner_y1 + banner_y2) / 2, 22)

        top_alert = active_alerts[0]
        extra_cnt = f"（另有 {len(active_alerts) - 1} 則）" if len(active_alerts) > 1 else ""
        exp_part = f"｜效期至 {top_alert.expires}" if top_alert.expires else ""
        alert_str = f"氣象警特報：{top_alert.title}{exp_part}{extra_cnt}"
        f_alert = fb.get(18, bold=True)
        fitted_alert = fit_text(draw, alert_str, f_alert, width - 104)
        draw.text((68, banner_y1 + 8), fitted_alert, font=f_alert, fill=WHITE)
        content_top = 118

    content_bottom = 716

    # =========================================================================
    # 3. 左欄：今日焦點 + 環境指標 + 日月天文 + 生活建議 (x: 24..406)
    # =========================================================================
    left_x1, left_x2 = 24, 406
    left_w = left_x2 - left_x1

    # 3a. 氣象主圖示與超大氣溫
    hero_y = content_top + 6
    draw_weather_icon(draw, weather.icon, left_x1 + 76, hero_y + 68, 124)

    f_big_temp = fb.get(84, bold=True)
    f_deg = fb.get(32, bold=True)
    temp_str = f"{weather.current_temp:.0f}"
    temp_x = left_x1 + 160
    draw.text((temp_x, hero_y + 2), temp_str, font=f_big_temp, fill=BLACK)
    tw = text_width(draw, temp_str, f_big_temp)
    draw.text((temp_x + tw + 4, hero_y + 14), "°C", font=f_deg, fill=BLACK)

    f_desc = fb.get(26, bold=True)
    f_sub = fb.get(18, bold=False)
    draw.text((temp_x + 2, hero_y + 98), weather.description, font=f_desc, fill=BLACK)

    feels_str = f"體感 {weather.apparent_temp:.0f}°C　今日 {weather.today_min:.0f}° ～ {weather.today_max:.0f}°"
    draw.text((left_x1 + 6, hero_y + 144), feels_str, font=f_sub, fill=DARK)

    # 3b. 關鍵指標 2x2 方格
    grid_top = hero_y + 184
    cell_gap = 10
    cell_w = (left_w - cell_gap) // 2
    cell_h = 74

    uv_label = f"{weather.uv_index_max:.1f} {classify_uv(weather.uv_index_max)}" if show_uv else "--"
    if show_aqi:
        if weather.pm2_5 is not None:
            aqi_main = f"PM2.5 {weather.pm2_5:.0f}"
            aqi_sub = f"AQI {weather.us_aqi}・{weather.aqi_level}" if weather.us_aqi is not None else weather.aqi_level
        else:
            aqi_main = weather.aqi_level
            aqi_sub = ""
    else:
        aqi_main, aqi_sub = "--", ""

    metrics = [
        ("降雨機率", f"{weather.today_precip_prob}%", f"濕度 {weather.humidity}%"),
        ("風速", f"{weather.wind_speed:.1f} m/s", "地面風速"),
        ("紫外線 UVI", uv_label, "今日最高"),
        ("空氣品質", aqi_main, aqi_sub),
    ]

    f_mlabel = fb.get(14, bold=False)
    f_mval = fb.get(23, bold=True)
    f_msub = fb.get(14, bold=False)

    for idx, (label, val, sub) in enumerate(metrics):
        col = idx % 2
        row = idx // 2
        cx1 = left_x1 + col * (cell_w + cell_gap)
        cy1 = grid_top + row * (cell_h + cell_gap)
        draw.rounded_rectangle(
            (cx1, cy1, cx1 + cell_w, cy1 + cell_h),
            radius=8,
            fill=SOFT_BG,
            outline=BORDER_GRAY,
            width=1,
        )
        draw.text((cx1 + 12, cy1 + 7), label, font=f_mlabel, fill=MID)
        draw.text((cx1 + 12, cy1 + 25), fit_text(draw, val, f_mval, cell_w - 22), font=f_mval, fill=BLACK)
        if sub:
            draw.text((cx1 + 12, cy1 + 52), fit_text(draw, sub, f_msub, cell_w - 22), font=f_msub, fill=DARK)

    # 3c. 日出／日落與月相區塊
    astro_top = grid_top + 2 * cell_h + cell_gap + 14
    astro_h = 68
    draw.rounded_rectangle(
        (left_x1, astro_top, left_x2, astro_top + astro_h),
        radius=8,
        fill=WHITE,
        outline=BORDER_GRAY,
        width=1,
    )
    f_astro_lbl = fb.get(14, bold=False)
    f_astro_val = fb.get(20, bold=True)

    draw.text((left_x1 + 14, astro_top + 9), "日出", font=f_astro_lbl, fill=MID)
    draw.text((left_x1 + 14, astro_top + 30), weather.sunrise, font=f_astro_val, fill=BLACK)

    draw.text((left_x1 + 112, astro_top + 9), "日落", font=f_astro_lbl, fill=MID)
    draw.text((left_x1 + 112, astro_top + 30), weather.sunset, font=f_astro_val, fill=BLACK)

    if show_moon:
        draw.line((left_x1 + 206, astro_top + 12, left_x1 + 206, astro_top + astro_h - 12), fill=BORDER_GRAY, width=1)
        draw_moon_phase(draw, left_x1 + 242, astro_top + astro_h // 2, 19, lunar.moon_phase)
        draw.text((left_x1 + 274, astro_top + 10), lunar.moon_name, font=fb.get(18, bold=True), fill=BLACK)
        draw.text((left_x1 + 274, astro_top + 37), f"亮面 {lunar.moon_illumination}%", font=f_astro_lbl, fill=DARK)

    # 3d. 智慧生活建議卡（貼齊左側底部）
    if show_advice and advice_lines:
        adv_top = astro_top + astro_h + 14
        adv_bot = content_bottom
        if adv_bot - adv_top >= 78:
            draw.rounded_rectangle(
                (left_x1, adv_top, left_x2, adv_bot),
                radius=8,
                fill=SOFT_BG,
                outline=DARK,
                width=2,
            )
            draw.text((left_x1 + 14, adv_top + 10), "今日生活建議", font=fb.get(16, bold=True), fill=BLACK)
            f_adv = fb.get(17, bold=False)
            y_cursor = adv_top + 36
            for line in advice_lines[:2]:
                fitted = fit_text(draw, f"• {line}", f_adv, left_w - 28)
                draw.text((left_x1 + 14, y_cursor), fitted, font=f_adv, fill=BLACK)
                y_cursor += 28

    # 左右欄分隔線
    draw.line((422, content_top + 4, 422, content_bottom), fill=BORDER_GRAY, width=1)

    # =========================================================================
    # 4. 右欄：24 小時趨勢圖 + 未來 5 日預報 + 今日／明日行程 (x: 438..1000)
    # =========================================================================
    right_x1, right_x2 = 438, width - 24
    right_w = right_x2 - right_x1
    active_events = calendar_events if show_calendar else []
    has_cal = len(active_events) > 0

    total_h = content_bottom - content_top
    if has_cal:
        chart_h = int(total_h * 0.41)
        daily_h = int(total_h * 0.32)
        cal_top = content_top + chart_h + 12 + daily_h + 12
    else:
        chart_h = int(total_h * 0.54)
        daily_h = total_h - chart_h - 14
        cal_top = 0

    chart_y1 = content_top
    chart_y2 = chart_y1 + chart_h
    _draw_hourly_chart(draw, fb, weather, right_x1, chart_y1, right_x2, chart_y2)

    daily_y1 = chart_y2 + 12
    daily_y2 = daily_y1 + daily_h
    _draw_daily_forecast(
        draw,
        fb,
        weather,
        right_x1,
        daily_y1,
        right_x2,
        daily_y2,
        show_desc=not has_cal,
    )

    if has_cal:
        _draw_calendar_panel(draw, fb, active_events, right_x1, cal_top, right_x2, content_bottom)

    # =========================================================================
    # 5. 底部狀態列（右下角保留乾淨空白給 Kindle eips 疊印本機電量）
    # =========================================================================
    draw.line((24, 725, width - 24, 725), fill=BORDER_GRAY, width=1)
    f_foot = fb.get(13, bold=False)
    foot_note = "資料來源：Open-Meteo 氣象與空品・NCDR 民生示警"
    draw.text((24, 732), foot_note, font=f_foot, fill=MID)

    return img


def _draw_hourly_chart(
    draw: ImageDraw.ImageDraw,
    fb: FontBook,
    weather: WeatherData,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
) -> None:
    """繪製未來 24 小時氣溫折線圖與降雨機率長條圖。"""
    draw.text((x1, y1 + 2), "未來 24 小時氣溫與降雨趨勢", font=fb.get(19, bold=True), fill=BLACK)
    f_leg = fb.get(13, bold=False)
    leg_text = "— 氣溫 (°C)　■ 降雨機率 (%)"
    draw.text((x2 - text_width(draw, leg_text, f_leg), y1 + 6), leg_text, font=f_leg, fill=MID)

    box_y1 = y1 + 30
    box_y2 = y2
    draw.rounded_rectangle((x1, box_y1, x2, box_y2), radius=8, fill=WHITE, outline=BORDER_GRAY, width=1)

    pts = weather.hourly
    if not pts:
        return

    pad_l, pad_r = 34, 34
    plot_x1 = x1 + pad_l
    plot_x2 = x2 - pad_r
    plot_top = box_y1 + 32
    plot_bot = box_y2 - 44

    # 底部降雨機率長條區
    bar_max_h = max(24, int((plot_bot - plot_top) * 0.36))
    temps = [p.temp for p in pts]
    tmin = min(temps) - 1.5
    tmax = max(temps) + 1.5
    trange = max(4.0, tmax - tmin)

    n = len(pts)
    xs = [
        plot_x1 + (plot_x2 - plot_x1) * (i / max(1, n - 1))
        for i in range(n)
    ]

    # 水平參考虛線
    for frac in (0.25, 0.5, 0.75):
        gy = plot_top + (plot_bot - plot_top) * frac
        for gx in range(int(plot_x1), int(plot_x2), 10):
            draw.line((gx, gy, min(gx + 4, plot_x2), gy), fill=LIGHT, width=1)

    # 繪製降雨機率長條
    bar_w = max(14, int((plot_x2 - plot_x1) / max(1, n) * 0.36))
    f_small = fb.get(13, bold=False)
    for i, pt in enumerate(pts):
        cx = xs[i]
        bh = int(bar_max_h * (max(0, min(100, pt.precip_prob)) / 100.0))
        if bh >= 2:
            draw.rectangle(
                (cx - bar_w / 2, plot_bot - bh, cx + bar_w / 2, plot_bot),
                fill=LIGHT,
                outline=MID,
                width=1,
            )
        if pt.precip_prob > 0:
            draw_centered_text(draw, cx, plot_bot + 3, f"{pt.precip_prob}%", f_small, fill=MID)
        else:
            draw_centered_text(draw, cx, plot_bot + 3, "0%", f_small, fill=MID)
        draw_centered_text(draw, cx, plot_bot + 21, pt.time_label, fb.get(14, bold=True), fill=DARK)

    # 計算氣溫折線座標（保留上方 24px 標記文字，下方留給長條不重疊）
    temp_bot = plot_bot - int(bar_max_h * 0.45)
    coords: list[tuple[float, float]] = []
    for i, pt in enumerate(pts):
        norm = (pt.temp - tmin) / trange
        py = temp_bot - norm * (temp_bot - plot_top)
        coords.append((xs[i], py))

    if len(coords) >= 2:
        draw.line(coords, fill=BLACK, width=3)

    f_tval = fb.get(16, bold=True)
    for i, (cx, cy) in enumerate(coords):
        draw.ellipse((cx - 4.5, cy - 4.5, cx + 4.5, cy + 4.5), fill=WHITE, outline=BLACK, width=3)
        draw_centered_text(draw, cx, cy - 24, f"{pts[i].temp:.0f}°", f_tval, fill=BLACK)


def _draw_daily_forecast(
    draw: ImageDraw.ImageDraw,
    fb: FontBook,
    weather: WeatherData,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    show_desc: bool = False,
) -> None:
    """繪製未來 5 日預報卡片列。"""
    draw.text((x1, y1 + 2), "未來 5 日預報", font=fb.get(19, bold=True), fill=BLACK)
    cards_y1 = y1 + 28
    cards_y2 = y2
    days = weather.daily[:5]
    if not days:
        return

    gap = 8
    card_w = (x2 - x1 - gap * (len(days) - 1)) / len(days)
    card_h = cards_y2 - cards_y1

    f_wd = fb.get(17, bold=True)
    f_dt = fb.get(13, bold=False)
    f_tmp = fb.get(17, bold=True)
    f_pr = fb.get(14, bold=False)
    icon_size = min(56, max(38, int(card_h * 0.30)))

    for idx, day in enumerate(days):
        cx1 = x1 + idx * (card_w + gap)
        cx2 = cx1 + card_w
        ccx = (cx1 + cx2) / 2.0

        draw.rounded_rectangle(
            (cx1, cards_y1, cx2, cards_y2),
            radius=8,
            fill=SOFT_BG if idx == 0 else WHITE,
            outline=BORDER_GRAY,
            width=1,
        )
        draw_centered_text(draw, ccx, cards_y1 + 7, day.weekday_label, f_wd, fill=BLACK)
        draw_centered_text(draw, ccx, cards_y1 + 27, day.date_str, f_dt, fill=MID)

        icon_cy = cards_y1 + card_h * (0.48 if show_desc else 0.52)
        draw_weather_icon(draw, day.icon, ccx, icon_cy, icon_size)

        if show_desc:
            desc_y = cards_y1 + card_h * 0.67
            draw_centered_text(
                draw,
                ccx,
                desc_y,
                fit_text(draw, day.description, f_dt, card_w - 8),
                f_dt,
                fill=DARK,
            )

        temp_y = cards_y2 - 44
        draw_centered_text(
            draw,
            ccx,
            temp_y,
            f"{day.temp_max:.0f}° / {day.temp_min:.0f}°",
            f_tmp,
            fill=BLACK,
        )

        # 降雨機率（小水滴 + 百分比）
        pr_str = f"{day.precip_prob}%"
        pr_w = text_width(draw, pr_str, f_pr)
        pr_y = cards_y2 - 22
        draw_droplet(draw, ccx - pr_w / 2.0 - 7, pr_y + 8, 12)
        draw.text((ccx - pr_w / 2.0 + 1, pr_y), pr_str, font=f_pr, fill=DARK)


def _draw_calendar_panel(
    draw: ImageDraw.ImageDraw,
    fb: FontBook,
    events: list[CalendarEvent],
    x1: int,
    y1: int,
    x2: int,
    y2: int,
) -> None:
    """繪製今日／明日個人行程卡片（兩欄式緊湊排版，最多顯示 4 筆）。"""
    draw.text((x1, y1 + 1), "今日／明日行程", font=fb.get(18, bold=True), fill=BLACK)
    box_y1 = y1 + 26
    box_y2 = y2
    draw.rounded_rectangle((x1, box_y1, x2, box_y2), radius=8, fill=SOFT_BG, outline=BORDER_GRAY, width=1)

    if not events:
        return

    inner_w = (x2 - x1) - 24
    cols = 2 if len(events) > 2 else 1
    col_w = (inner_w - (14 if cols == 2 else 0)) / cols
    row_h = max(32, (box_y2 - box_y1 - 16) // 2)

    f_badge = fb.get(13, bold=True)
    f_time = fb.get(15, bold=True)
    f_title = fb.get(16, bold=False)

    for idx, ev in enumerate(events[:4]):
        col = idx // 2 if cols == 2 else 0
        row = idx % 2 if cols == 2 else idx
        ex = x1 + 12 + col * (col_w + 14)
        ey = box_y1 + 10 + row * row_h

        # 「今」黑底白字、「明」白底黑框，視覺一眼區分
        is_today = ev.day_label == "今"
        draw.rounded_rectangle(
            (ex, ey + 2, ex + 26, ey + 24),
            radius=4,
            fill=BLACK if is_today else WHITE,
            outline=BLACK,
            width=1,
        )
        draw_centered_text(
            draw,
            ex + 13,
            ey + 4,
            ev.day_label,
            f_badge,
            fill=WHITE if is_today else BLACK,
        )

        draw.text((ex + 32, ey + 3), ev.time_label, font=f_time, fill=BLACK)
        time_w = text_width(draw, ev.time_label, f_time)
        title_x = ex + 32 + time_w + 8
        avail_w = (ex + col_w) - title_x - 4
        if avail_w > 24:
            draw.text(
                (title_x, ey + 2),
                fit_text(draw, ev.summary, f_title, avail_w),
                font=f_title,
                fill=DARK,
            )


def rotate_for_kindle(img: Image.Image, direction: str = "ccw") -> Image.Image:
    """將 1024x758 橫向圖旋轉為 758x1024 Kindle 原生直向影格緩衝格式。"""
    angle = -90 if direction.lower() == "cw" else 90
    rotated = img.rotate(angle, expand=True)
    return rotated.convert("L")


def write_preview_html(output_dir: Path, location_name: str, updated_at: datetime) -> None:
    html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{location_name} Kindle 電子紙天氣看板</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Noto Sans TC", sans-serif;
      background: #f4f4f4;
      color: #222;
      max-width: 1080px;
      margin: 24px auto;
      padding: 0 16px;
      text-align: center;
    }}
    .nav {{
      margin-bottom: 16px;
      font-size: 15px;
    }}
    .nav a {{
      margin: 0 10px;
      color: #111;
      text-decoration: none;
      padding: 6px 14px;
      border: 1px solid #333;
      border-radius: 6px;
      background: #fff;
    }}
    .nav a.active {{
      background: #111;
      color: #fff;
    }}
    .card {{
      background: #fff;
      padding: 16px;
      border-radius: 10px;
      box-shadow: 0 2px 12px rgba(0,0,0,0.08);
      display: inline-block;
    }}
    img {{
      max-width: 100%;
      height: auto;
      border: 2px solid #222;
      display: block;
    }}
    .meta {{
      margin-top: 12px;
      font-size: 14px;
      color: #555;
    }}
    a {{ color: #111; }}
  </style>
</head>
<body>
  <div class="nav">
    <a href="index.html" class="active">天氣看板</a>
    <a href="stock.html">台股收盤看板</a>
  </div>
  <h2>{location_name} — Kindle PW2 電子紙天氣看板預覽</h2>
  <div class="card">
    <img src="dashboard_preview.png" alt="Kindle Weather Dashboard Preview" />
  </div>
  <p class="meta">
    最後更新：{updated_at.strftime("%Y-%m-%d %H:%M")} (UTC+8) ｜
    <a href="dashboard_kindle.png">下載 Kindle 專用 758×1024 灰階圖 (dashboard_kindle.png)</a>
  </p>
</body>
</html>
"""
    (output_dir / "index.html").write_text(html, encoding="utf-8")


def load_config(config_path: Path) -> dict[str, Any]:
    return json.loads(config_path.read_text(encoding="utf-8"))


def build_and_save(
    config_path: Path = ROOT_DIR / "config.json",
    output_dir: Path = ROOT_DIR / "dist",
    use_mock: bool = False,
    mock_full: bool = False,
) -> tuple[Path, Path]:
    """完整執行抓取、計算、繪圖與輸出。"""
    cfg = load_config(config_path)
    loc = cfg["location"]
    disp = cfg["display"]
    now = datetime.now(TAIPEI_TZ)

    if use_mock:
        weather = build_mock_weather(location_name=loc["name"], now_dt=now)
        alerts = (
            [
                WeatherAlert(
                    title="臺中市大雨特報：午後對流旺盛，局部地區有短延時強降雨",
                    event="大雨特報",
                    severity="Moderate",
                    area="臺中市南屯區",
                    expires=now.strftime("%m/%d 18:00"),
                )
            ]
            if mock_full
            else []
        )
        events = (
            [
                CalendarEvent("今", "09:30", "產品設計週會", (0, 1, 570, "產品設計週會")),
                CalendarEvent("今", "14:00", "牙醫定期檢查（南屯）", (0, 1, 840, "牙醫定期檢查")),
                CalendarEvent("明", "全天", "水電費自動扣繳", (1, 0, 0, "水電費自動扣繳")),
                CalendarEvent("明", "19:00", "家人聚餐", (1, 1, 1140, "家人聚餐")),
            ]
            if mock_full
            else []
        )
    else:
        weather = fetch_weather(
            location_name=loc["name"],
            latitude=float(loc["latitude"]),
            longitude=float(loc["longitude"]),
            tz_name=str(loc.get("timezone", "Asia/Taipei")),
            now_dt=now,
        )
        alerts = (
            fetch_ncdr_alerts(
                keywords=list(loc.get("alert_keywords", [loc["name"]])),
                now_dt=now,
            )
            if disp.get("show_alerts", True)
            else []
        )
        events = (
            fetch_calendar_events(
                now_dt=now,
                max_events=int(disp.get("max_calendar_events", 4)),
            )
            if disp.get("show_calendar", True)
            else []
        )

    lunar = get_lunar_info(weather.fetched_at)
    advice = generate_advice(weather) if disp.get("show_advice", True) else []

    preview_img = render_dashboard_image(
        weather=weather,
        lunar=lunar,
        advice_lines=advice,
        alerts=alerts,
        calendar_events=events,
        display_cfg=disp,
    )
    kindle_img = rotate_for_kindle(preview_img, direction=str(disp.get("rotate_for_kindle", "ccw")))

    output_dir.mkdir(parents=True, exist_ok=True)
    preview_path = output_dir / "dashboard_preview.png"
    kindle_path = output_dir / "dashboard_kindle.png"

    preview_img.save(preview_path, format="PNG", optimize=True)
    kindle_img.save(kindle_path, format="PNG", optimize=True)
    write_preview_html(output_dir, loc["name"], weather.fetched_at)

    return preview_path, kindle_path


def main() -> None:
    parser = argparse.ArgumentParser(description="產出 Kindle Paperwhite 2 橫向電子紙天氣看板 PNG")
    parser.add_argument("--config", type=Path, default=ROOT_DIR / "config.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT_DIR / "dist")
    parser.add_argument("--mock", action="store_true", help="使用離線範例資料產圖")
    parser.add_argument("--mock-full", action="store_true", help="搭配 --mock 同時展示警特報與行程")
    args = parser.parse_args()

    preview_path, kindle_path = build_and_save(
        config_path=args.config,
        output_dir=args.output_dir,
        use_mock=args.mock,
        mock_full=args.mock_full,
    )
    print(f"已產生預覽圖：{preview_path}")
    print(f"已產生 Kindle 專用圖：{kindle_path}")


if __name__ == "__main__":
    main()
