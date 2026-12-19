"""台股每日收盤資料解析與 1024x758 / 758x1024 產圖單元測試。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from renderer.render_stocks import build_and_save_stocks
from renderer.stock_api import (
    parse_roc_date,
    parse_twse_fmtqik,
    parse_twse_mi_index,
    parse_twse_stock_day_all,
    parse_yahoo_chart,
)


def test_parse_roc_date() -> None:
    assert parse_roc_date("1151218") == "2026/12/18"
    assert parse_roc_date("115/12/18") == "2026/12/18"
    assert parse_roc_date("20261218") == "2026/12/18"


def test_parse_twse_stock_day_all() -> None:
    rows = [
        {
            "Date": "1151218",
            "Code": "2330",
            "Name": "台積電",
            "ClosingPrice": "1085.00",
            "Change": "15.0000",
        },
        {
            "Date": "1151218",
            "Code": "009826",
            "Name": "貝萊德世界股票",
            "ClosingPrice": "16.42",
            "Change": "-0.1800",
        },
    ]
    parsed = parse_twse_stock_day_all(rows)
    assert "2330" in parsed and "009826" in parsed
    assert parsed["2330"].close == 1085.0
    assert parsed["2330"].change == 15.0
    assert parsed["2330"].change_pct == 1.4
    assert parsed["009826"].name == "貝萊德世界股票"
    assert parsed["009826"].change == -0.18
    assert parsed["009826"].trade_date == "2026/12/18"


def test_parse_twse_index_sources() -> None:
    mi_rows = [
        {
            "日期": "1151218",
            "指數": "發行量加權股價指數",
            "收盤指數": "23,186.42",
            "漲跌": "-",
            "漲跌點數": "120.30",
            "漲跌百分比": "0.52",
        }
    ]
    idx = parse_twse_mi_index(mi_rows)
    assert idx is not None
    assert idx.close == 23186.42
    assert idx.change == -120.30
    assert idx.change_pct == -0.52

    fmt_rows = [
        {"Date": "1151217", "TAIEX": "23001.67", "Change": "-50.10"},
        {"Date": "1151218", "TAIEX": "23186.42", "Change": "184.75"},
    ]
    idx2 = parse_twse_fmtqik(fmt_rows)
    assert idx2 is not None
    assert idx2.close == 23186.42
    assert idx2.change == 184.75
    assert idx2.trade_date == "2026/12/18"


def test_parse_yahoo_chart() -> None:
    payload = {
        "chart": {
            "result": [
                {
                    "meta": {"regularMarketPrice": 196.80, "chartPreviousClose": 194.95},
                    "timestamp": [1797469200, 1797555600],
                    "indicators": {"quote": [{"close": [194.95, 196.80]}]},
                }
            ]
        }
    }
    q = parse_yahoo_chart(payload, code="0050", fallback_name="元大台灣50")
    assert q is not None
    assert q.name == "元大台灣50"
    assert q.close == 196.80
    assert q.change == 1.85
    assert q.change_pct == 0.95


def test_render_mock_stock_dashboard(tmp_path: Path) -> None:
    p_prev, p_kindle = build_and_save_stocks(output_dir=tmp_path, use_mock=True)
    assert p_prev.is_file()
    assert p_kindle.is_file()
    assert (tmp_path / "stock.html").is_file()

    with Image.open(p_prev) as img_prev:
        assert img_prev.size == (1024, 758)
        assert img_prev.mode == "L"

    with Image.open(p_kindle) as img_k:
        assert img_k.size == (758, 1024)
        assert img_k.mode == "L"
        extrema = img_k.getextrema()
        assert extrema[0] < 30 and extrema[1] > 230
