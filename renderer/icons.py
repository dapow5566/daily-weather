"""專為 16 灰階電子紙（212 DPI）設計的高對比向量風格圖示繪製模組。"""

from __future__ import annotations

import math
from PIL import ImageDraw

BLACK = 0
DARK = 48
MID = 115
LIGHT = 215
WHITE = 255


def _draw_sun(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, stroke: int = 3) -> None:
    core_r = r * 0.48
    ray_in = r * 0.66
    ray_out = r * 0.96
    draw.ellipse(
        (cx - core_r, cy - core_r, cx + core_r, cy + core_r),
        fill=WHITE,
        outline=BLACK,
        width=stroke,
    )
    for deg in range(0, 360, 45):
        rad = math.radians(deg)
        x1 = cx + math.cos(rad) * ray_in
        y1 = cy + math.sin(rad) * ray_in
        x2 = cx + math.cos(rad) * ray_out
        y2 = cy + math.sin(rad) * ray_out
        draw.line((x1, y1, x2, y2), fill=BLACK, width=stroke)


def _draw_crescent(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, stroke: int = 3) -> None:
    outer = r * 0.72
    draw.ellipse(
        (cx - outer, cy - outer, cx + outer, cy + outer),
        fill=BLACK,
        outline=BLACK,
        width=1,
    )
    cut_cx = cx + outer * 0.44
    cut_cy = cy - outer * 0.16
    cut_r = outer * 0.82
    draw.ellipse(
        (cut_cx - cut_r, cut_cy - cut_r, cut_cx + cut_r, cut_cy + cut_r),
        fill=WHITE,
        outline=WHITE,
    )
    # 小星點點綴
    s = max(2, int(r * 0.08))
    sx, sy = cx + outer * 0.62, cy - outer * 0.48
    draw.line((sx - s * 2, sy, sx + s * 2, sy), fill=BLACK, width=max(1, stroke - 1))
    draw.line((sx, sy - s * 2, sx, sy + s * 2), fill=BLACK, width=max(1, stroke - 1))


def _draw_cloud(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    w: float,
    h: float,
    fill: int = WHITE,
    outline: int = BLACK,
    stroke: int = 3,
) -> None:
    # 以多個圓形加上底圓角矩形組合成俐落雲朵，先畫外框再填內色避免內部接縫線
    left_r = h * 0.36
    mid_r = h * 0.48
    right_r = h * 0.32

    base_y = cy + h * 0.28
    left_cx = cx - w * 0.24
    left_cy = base_y - left_r
    mid_cx = cx - w * 0.02
    mid_cy = base_y - h * 0.42
    right_cx = cx + w * 0.25
    right_cy = base_y - right_r

    circles = [
        (left_cx, left_cy, left_r),
        (mid_cx, mid_cy, mid_r),
        (right_cx, right_cy, right_r),
    ]

    # 外層輪廓
    for x, y, r in circles:
        draw.ellipse(
            (x - r - stroke, y - r - stroke, x + r + stroke, y + r + stroke),
            fill=outline,
        )
    draw.rectangle(
        (left_cx, base_y - left_r, right_cx, base_y + stroke),
        fill=outline,
    )

    # 內層填色
    for x, y, r in circles:
        draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)
    draw.rectangle(
        (left_cx, base_y - left_r * 1.1, right_cx, base_y),
        fill=fill,
    )


def draw_weather_icon(
    draw: ImageDraw.ImageDraw,
    icon_key: str,
    cx: float,
    cy: float,
    size: int,
) -> None:
    """在 (cx, cy) 繪製大小為 size x size 的高對比電子紙天氣圖示。"""
    s = float(size)
    stroke = max(2, int(round(s / 30.0)))

    if icon_key == "clear":
        _draw_sun(draw, cx, cy, s * 0.46, stroke=stroke)
        return

    if icon_key == "clear_night":
        _draw_crescent(draw, cx, cy, s * 0.48, stroke=stroke)
        return

    if icon_key in ("mostly_clear", "partly_cloudy"):
        _draw_sun(draw, cx - s * 0.16, cy - s * 0.14, s * 0.30, stroke=max(2, stroke - 1))
        _draw_cloud(draw, cx + s * 0.08, cy + s * 0.12, s * 0.72, s * 0.48, fill=WHITE, stroke=stroke)
        return

    if icon_key == "partly_cloudy_night":
        _draw_crescent(draw, cx - s * 0.16, cy - s * 0.16, s * 0.30, stroke=max(2, stroke - 1))
        _draw_cloud(draw, cx + s * 0.08, cy + s * 0.12, s * 0.72, s * 0.48, fill=WHITE, stroke=stroke)
        return

    if icon_key == "cloudy":
        _draw_cloud(draw, cx - s * 0.10, cy - s * 0.08, s * 0.64, s * 0.42, fill=LIGHT, outline=DARK, stroke=max(2, stroke - 1))
        _draw_cloud(draw, cx + s * 0.06, cy + s * 0.10, s * 0.74, s * 0.48, fill=WHITE, outline=BLACK, stroke=stroke)
        return

    if icon_key == "fog":
        _draw_cloud(draw, cx, cy - s * 0.12, s * 0.74, s * 0.44, fill=LIGHT, outline=BLACK, stroke=stroke)
        for idx, frac in enumerate((0.18, 0.30, 0.42)):
            y = cy + s * frac
            inset = s * (0.04 if idx % 2 else 0.12)
            draw.line((cx - s * 0.36 + inset, y, cx + s * 0.36 - inset * 0.4, y), fill=BLACK, width=stroke)
        return

    if icon_key in ("drizzle", "rain", "heavy_rain"):
        cloud_fill = LIGHT if icon_key == "heavy_rain" else WHITE
        _draw_cloud(draw, cx, cy - s * 0.14, s * 0.78, s * 0.48, fill=cloud_fill, outline=BLACK, stroke=stroke)
        drops = (-0.18, 0.04, 0.24) if icon_key != "heavy_rain" else (-0.26, -0.10, 0.06, 0.22)
        if icon_key == "drizzle":
            drops = (-0.12, 0.12)
        for dx in drops:
            x1 = cx + s * dx
            y1 = cy + s * 0.18
            x2 = x1 - s * 0.08
            y2 = y1 + s * (0.22 if icon_key == "heavy_rain" else 0.18)
            draw.line((x1, y1, x2, y2), fill=BLACK, width=stroke)
        return

    if icon_key == "thunder":
        _draw_cloud(draw, cx, cy - s * 0.16, s * 0.80, s * 0.48, fill=LIGHT, outline=BLACK, stroke=stroke)
        # 閃電多邊形
        bolt = [
            (cx + s * 0.02, cy + s * 0.08),
            (cx - s * 0.12, cy + s * 0.28),
            (cx - s * 0.01, cy + s * 0.28),
            (cx - s * 0.10, cy + s * 0.47),
            (cx + s * 0.14, cy + s * 0.22),
            (cx + s * 0.03, cy + s * 0.22),
        ]
        draw.polygon(bolt, fill=BLACK)
        # 旁側雨絲
        draw.line((cx - s * 0.24, cy + s * 0.18, cx - s * 0.30, cy + s * 0.34), fill=BLACK, width=max(2, stroke - 1))
        draw.line((cx + s * 0.24, cy + s * 0.18, cx + s * 0.18, cy + s * 0.34), fill=BLACK, width=max(2, stroke - 1))
        return

    if icon_key == "snow":
        _draw_cloud(draw, cx, cy - s * 0.14, s * 0.76, s * 0.46, fill=WHITE, outline=BLACK, stroke=stroke)
        r_f = s * 0.06
        for dx in (-0.20, 0.0, 0.20):
            fx = cx + s * dx
            fy = cy + s * 0.28
            draw.line((fx - r_f, fy, fx + r_f, fy), fill=BLACK, width=max(1, stroke - 1))
            draw.line((fx, fy - r_f, fx, fy + r_f), fill=BLACK, width=max(1, stroke - 1))
            draw.line((fx - r_f * 0.7, fy - r_f * 0.7, fx + r_f * 0.7, fy + r_f * 0.7), fill=BLACK, width=1)
            draw.line((fx - r_f * 0.7, fy + r_f * 0.7, fx + r_f * 0.7, fy - r_f * 0.7), fill=BLACK, width=1)
        return

    # 預設 fallback：多雲
    _draw_cloud(draw, cx, cy, s * 0.74, s * 0.48, fill=WHITE, outline=BLACK, stroke=stroke)


def draw_moon_phase(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    radius: int,
    phase: float,
) -> None:
    """依天文月相比例 (0~1, 北半球視角) 繪製高對比黑白月相圓盤。"""
    p = phase % 1.0
    r = int(radius)
    cos_val = math.cos(2.0 * math.pi * p)

    # 先填滿陰影色（深灰黑），再逐掃描線繪出受光面（純白）
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=DARK)

    for dy in range(-r, r + 1):
        half_w = math.sqrt(max(0.0, r * r - dy * dy))
        if p < 0.5:
            # 漸盈（新月 -> 滿月）：右側受光
            x_left = cx + cos_val * half_w
            x_right = cx + half_w
        else:
            # 漸虧（滿月 -> 新月）：左側受光
            x_left = cx - half_w
            x_right = cx - cos_val * half_w

        if x_right > x_left:
            draw.line((x_left, cy + dy, x_right, cy + dy), fill=WHITE, width=1)

    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=BLACK, width=2)


def draw_droplet(draw: ImageDraw.ImageDraw, cx: float, cy: float, size: float) -> None:
    """繪製小水滴圖示（用於降雨機率旁）。"""
    r = size * 0.34
    top_y = cy - size * 0.52
    bot_cy = cy + size * 0.14
    draw.polygon(
        [(cx, top_y), (cx - r * 1.02, bot_cy), (cx + r * 1.02, bot_cy)],
        fill=DARK,
    )
    draw.ellipse((cx - r, bot_cy - r, cx + r, bot_cy + r), fill=DARK)


def draw_alert_triangle(draw: ImageDraw.ImageDraw, cx: float, cy: float, size: float) -> None:
    """繪製反白警示三角形（用於黑底警特報橫幅）。"""
    h = size * 0.48
    w = size * 0.54
    pts = [(cx, cy - h), (cx - w, cy + h), (cx + w, cy + h)]
    draw.polygon(pts, fill=WHITE)
    # 內部黑色驚嘆號
    draw.line((cx, cy - h * 0.35, cx, cy + h * 0.35), fill=BLACK, width=max(2, int(size / 10)))
    dot_r = max(1.5, size / 14)
    draw.ellipse((cx - dot_r, cy + h * 0.52, cx + dot_r, cy + h * 0.52 + dot_r * 2), fill=BLACK)
