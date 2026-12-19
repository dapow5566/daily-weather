"""Kindle Paperwhite 2 橫向（1024x758）台股每日收盤看板產圖引擎。"""

from __future__ import annotations

import argparse
from datetime import datetime
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from renderer.icons import BLACK, DARK, LIGHT, MID, WHITE
from renderer.render_dashboard import (
    BORDER_GRAY,
    ROOT_DIR,
    SOFT_BG,
    FontBook,
    draw_centered_text,
    fit_text,
    load_config,
    rotate_for_kindle,
    text_width,
)
from renderer.stock_api import (
    TAIPEI_TZ,
    StockBoardData,
    StockQuote,
    build_mock_stock_board,
    fetch_stock_board,
)
from renderer.weather_api import WEEKDAY_ZH


def _format_price(value: float | None) -> str:
    if value is None:
        return "--"
    return f"{value:,.2f}"


def _format_change_text(quote: StockQuote) -> tuple[str, int]:
    """回傳 (顯示文字, 漲跌方向 1=漲 / -1=跌 / 0=平盤或無資料)。"""
    if quote.change is None:
        return "無資料", 0
    chg = quote.change
    pct = quote.change_pct

    if chg > 1e-6:
        arrow = "▲"
        sign = "+"
        direction = 1
    elif chg < -1e-6:
        arrow = "▼"
        sign = "-"
        direction = -1
    else:
        arrow = "─"
        sign = ""
        direction = 0

    abs_chg = abs(chg)
    if pct is not None:
        pct_sign = "+" if pct > 1e-6 else ("-" if pct < -1e-6 else "")
        text = f"{arrow} {sign}{abs_chg:,.2f}  ({pct_sign}{abs(pct):.2f}%)"
    else:
        text = f"{arrow} {sign}{abs_chg:,.2f}"
    return text, direction


def _draw_change_pill(
    draw: ImageDraw.ImageDraw,
    fb: FontBook,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    quote: StockQuote,
    font_size: int = 19,
) -> None:
    """以黑白電子紙高對比樣式繪製漲跌徽章：實心黑底=上漲、白底粗黑框=下跌、灰底=平盤。"""
    text, direction = _format_change_text(quote)
    font = fb.get(font_size, bold=True)

    if direction > 0:
        fill = BLACK
        outline = BLACK
        text_fill = WHITE
        outline_w = 2
    elif direction < 0:
        fill = WHITE
        outline = BLACK
        text_fill = BLACK
        outline_w = 2
    else:
        fill = SOFT_BG
        outline = BORDER_GRAY
        text_fill = DARK
        outline_w = 1

    draw.rounded_rectangle(
        (x1, y1, x2, y2),
        radius=7,
        fill=fill,
        outline=outline,
        width=outline_w,
    )
    fitted = fit_text(draw, text, font, (x2 - x1) - 14)
    bbox = draw.textbbox((0, 0), fitted, font=font)
    th = bbox[3] - bbox[1]
    ty = y1 + ((y2 - y1) - th) / 2.0 - bbox[1]
    draw_centered_text(draw, (x1 + x2) / 2.0, ty, fitted, font, fill=text_fill)


def _format_trade_date_with_weekday(trade_date: str) -> str:
    try:
        dt = datetime.strptime(trade_date, "%Y/%m/%d")
        return f"{trade_date} (週{WEEKDAY_ZH[dt.weekday()]})"
    except ValueError:
        return trade_date


def render_stock_image(
    board: StockBoardData,
    display_cfg: dict[str, Any],
    fonts: FontBook | None = None,
) -> Image.Image:
    """繪製 1024x758 橫向高對比 8-bit 灰階台股每日收盤看板。"""
    width = int(display_cfg.get("width", 1024))
    height = int(display_cfg.get("height", 758))

    fb = fonts or FontBook()
    img = Image.new("L", (width, height), WHITE)
    draw = ImageDraw.Draw(img)

    # =========================================================================
    # 1. 頂部標題列 (y: 0..62)
    # =========================================================================
    f_title = fb.get(30, bold=True)
    f_date = fb.get(20, bold=False)
    f_upd = fb.get(16, bold=False)

    draw.text((24, 15), board.title, font=f_title, fill=BLACK)
    title_w = text_width(draw, board.title, f_title)

    trade_label = f"收盤日 {_format_trade_date_with_weekday(board.trade_date)}"
    draw.text((24 + title_w + 24, 22), trade_label, font=f_date, fill=DARK)

    upd_text = f"更新 {board.fetched_at.strftime('%H:%M')}"
    upd_w = text_width(draw, upd_text, f_upd)
    draw.text((width - 24 - upd_w, 25), upd_text, font=f_upd, fill=MID)

    draw.line((24, 62, width - 24, 62), fill=BLACK, width=2)

    # =========================================================================
    # 2. 台灣加權指數大盤焦點橫條 (y: 72..148)
    # =========================================================================
    idx = board.index_quote
    hero_x1, hero_y1, hero_x2, hero_y2 = 24, 72, width - 24, 148
    draw.rounded_rectangle(
        (hero_x1, hero_y1, hero_x2, hero_y2),
        radius=10,
        fill=SOFT_BG,
        outline=BLACK,
        width=2,
    )

    f_idx_name = fb.get(26, bold=True)
    f_idx_code = fb.get(15, bold=True)
    draw.text((hero_x1 + 20, hero_y1 + 21), idx.name, font=f_idx_name, fill=BLACK)
    idx_name_w = text_width(draw, idx.name, f_idx_name)

    pill_x1 = hero_x1 + 20 + idx_name_w + 12
    pill_w = max(68, text_width(draw, idx.code, f_idx_code) + 20)
    draw.rounded_rectangle(
        (pill_x1, hero_y1 + 24, pill_x1 + pill_w, hero_y1 + 52),
        radius=6,
        fill=WHITE,
        outline=DARK,
        width=1,
    )
    draw_centered_text(draw, pill_x1 + pill_w / 2.0, hero_y1 + 28, idx.code, f_idx_code, fill=DARK)

    # 中央超大加權指數收盤點數
    f_idx_price = fb.get(46, bold=True)
    idx_price_str = _format_price(idx.close)
    draw_centered_text(draw, width * 0.50, hero_y1 + 11, idx_price_str, f_idx_price, fill=BLACK)

    # 右側大盤漲跌徽章
    _draw_change_pill(
        draw,
        fb,
        hero_x2 - 282,
        hero_y1 + 15,
        hero_x2 - 18,
        hero_y2 - 15,
        idx,
        font_size=21,
    )

    # =========================================================================
    # 3. 3x3 個股／ETF 收盤卡片網格 (y: 162..714)
    # =========================================================================
    quotes = board.quotes
    grid_x1, grid_y1, grid_x2, grid_y2 = 24, 162, width - 24, 714
    cols = 3
    rows = max(1, math.ceil(len(quotes) / cols))
    gap_x = 14
    gap_y = 12

    card_w = (grid_x2 - grid_x1 - gap_x * (cols - 1)) / cols
    card_h = (grid_y2 - grid_y1 - gap_y * (rows - 1)) / rows

    f_name = fb.get(22, bold=True)
    f_code = fb.get(15, bold=True)
    f_price = fb.get(44, bold=True)
    f_unit = fb.get(14, bold=False)

    for i, quote in enumerate(quotes):
        col = i % cols
        row = i // cols
        cx1 = grid_x1 + col * (card_w + gap_x)
        cy1 = grid_y1 + row * (card_h + gap_y)
        cx2 = cx1 + card_w
        cy2 = cy1 + card_h

        draw.rounded_rectangle(
            (cx1, cy1, cx2, cy2),
            radius=10,
            fill=WHITE,
            outline=BORDER_GRAY,
            width=2,
        )

        # 右上角股票代號膠囊
        code_w = max(62, text_width(draw, quote.code, f_code) + 18)
        code_x1 = cx2 - 14 - code_w
        code_y1 = cy1 + 13
        code_y2 = code_y1 + 27
        draw.rounded_rectangle(
            (code_x1, code_y1, cx2 - 14, code_y2),
            radius=6,
            fill=SOFT_BG,
            outline=BORDER_GRAY,
            width=1,
        )
        draw_centered_text(draw, (code_x1 + cx2 - 14) / 2.0, code_y1 + 4, quote.code, f_code, fill=DARK)

        # 左上角股票名稱（自動防溢出）
        name_max_w = (code_x1 - (cx1 + 16)) - 8
        draw.text(
            (cx1 + 16, cy1 + 12),
            fit_text(draw, quote.name, f_name, name_max_w),
            font=f_name,
            fill=BLACK,
        )

        # 分隔細線
        draw.line((cx1 + 14, cy1 + 48, cx2 - 14, cy1 + 48), fill=LIGHT, width=1)

        # 中央收盤價
        price_str = _format_price(quote.close)
        price_y = cy1 + 54
        draw.text((cx1 + 18, price_y), price_str, font=f_price, fill=BLACK)
        pw = text_width(draw, price_str, f_price)
        if quote.close is not None and (cx1 + 18 + pw + 34) < cx2:
            draw.text((cx1 + 18 + pw + 6, price_y + 28), "元", font=f_unit, fill=MID)

        # 底部高對比漲跌徽章
        pill_h = min(40, max(32, int(card_h * 0.23)))
        _draw_change_pill(
            draw,
            fb,
            cx1 + 14,
            cy2 - 14 - pill_h,
            cx2 - 14,
            cy2 - 14,
            quote,
            font_size=19,
        )

    # =========================================================================
    # 4. 底部狀態列（右下角預留乾淨空白給 Kindle 低電量小徽章）
    # =========================================================================
    draw.line((24, 725, width - 24, 725), fill=BORDER_GRAY, width=1)
    f_foot = fb.get(13, bold=False)
    foot_note = f"資料來源：{board.source_label}　｜　■ 黑底＝上漲　□ 框線＝下跌"
    draw.text((24, 732), fit_text(draw, foot_note, f_foot, 770), font=f_foot, fill=MID)

    return img


def write_stock_preview_html(output_dir: Path, title: str, updated_at: datetime) -> None:
    html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title} — Kindle 電子紙看板</title>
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
    <a href="index.html">天氣看板</a>
    <a href="stock.html" class="active">台股收盤看板</a>
  </div>
  <h2>{title} — Kindle PW2 電子紙預覽</h2>
  <div class="card">
    <img src="stock_preview.png" alt="Kindle Stock Dashboard Preview" />
  </div>
  <p class="meta">
    最後更新：{updated_at.strftime("%Y-%m-%d %H:%M")} (UTC+8) ｜
    <a href="stock_kindle.png">下載 Kindle 專用 758×1024 灰階圖 (stock_kindle.png)</a>
  </p>
</body>
</html>
"""
    (output_dir / "stock.html").write_text(html, encoding="utf-8")


def build_and_save_stocks(
    config_path: Path = ROOT_DIR / "config.json",
    output_dir: Path = ROOT_DIR / "dist",
    use_mock: bool = False,
) -> tuple[Path, Path]:
    """完整執行台股抓取、繪圖與輸出。"""
    cfg = load_config(config_path)
    disp = cfg["display"]
    stocks_cfg = cfg["stocks"]
    now = datetime.now(TAIPEI_TZ)

    if use_mock:
        board = build_mock_stock_board(stocks_cfg=stocks_cfg, now_dt=now)
    else:
        board = fetch_stock_board(stocks_cfg=stocks_cfg, now_dt=now)

    preview_img = render_stock_image(board=board, display_cfg=disp)
    kindle_img = rotate_for_kindle(preview_img, direction=str(disp.get("rotate_for_kindle", "ccw")))

    output_dir.mkdir(parents=True, exist_ok=True)
    preview_path = output_dir / "stock_preview.png"
    kindle_path = output_dir / "stock_kindle.png"

    preview_img.save(preview_path, format="PNG", optimize=True)
    kindle_img.save(kindle_path, format="PNG", optimize=True)
    write_stock_preview_html(output_dir, board.title, board.fetched_at)

    return preview_path, kindle_path


def main() -> None:
    parser = argparse.ArgumentParser(description="產出 Kindle Paperwhite 2 橫向電子紙台股收盤看板 PNG")
    parser.add_argument("--config", type=Path, default=ROOT_DIR / "config.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT_DIR / "dist")
    parser.add_argument("--mock", action="store_true", help="使用離線範例資料產圖")
    args = parser.parse_args()

    preview_path, kindle_path = build_and_save_stocks(
        config_path=args.config,
        output_dir=args.output_dir,
        use_mock=args.mock,
    )
    print(f"已產生台股預覽圖：{preview_path}")
    print(f"已產生 Kindle 專用台股圖：{kindle_path}")


if __name__ == "__main__":
    main()
