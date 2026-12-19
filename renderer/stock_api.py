"""台灣股市每日收盤行情擷取模組（TWSE OpenAPI 優先，TPEx / Yahoo Finance 自動備援，免 API Key）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

TAIPEI_TZ = timezone(timedelta(hours=8))

TWSE_STOCK_DAY_ALL_URL = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
TWSE_MI_INDEX_URL = "https://openapi.twse.com.tw/v1/exchangeReport/MI_INDEX"
TWSE_FMTQIK_URL = "https://openapi.twse.com.tw/v1/exchangeReport/FMTQIK"
TPEX_DAILY_CLOSE_URL = "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes"
YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}


@dataclass
class StockQuote:
    code: str
    name: str
    close: float | None
    change: float | None
    change_pct: float | None
    trade_date: str = ""
    is_index: bool = False


@dataclass
class StockBoardData:
    title: str
    fetched_at: datetime
    trade_date: str
    source_label: str
    index_quote: StockQuote
    quotes: list[StockQuote]


def _to_float(raw: Any) -> float | None:
    if raw is None:
        return None
    text = str(raw).strip().replace(",", "").replace("+", "").replace("%", "")
    if not text or text in ("--", "---", "N/A", "X", "除息", "除權"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_roc_date(raw: str | None) -> str:
    """將民國日期（如 '1151218' 或 '115/12/18'）轉為西元 'YYYY/MM/DD'。"""
    if not raw:
        return ""
    s = str(raw).strip()
    if "/" in s:
        parts = s.split("/")
        if len(parts) == 3 and parts[0].isdigit():
            y = int(parts[0])
            if y < 1911:
                y += 1911
            return f"{y:04d}/{int(parts[1]):02d}/{int(parts[2]):02d}"
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) == 7:
        y = int(digits[:3]) + 1911
        m = int(digits[3:5])
        d = int(digits[5:7])
        return f"{y:04d}/{m:02d}/{d:02d}"
    if len(digits) == 8:
        return f"{digits[:4]}/{digits[4:6]}/{digits[6:8]}"
    return s


def _calc_pct(close: float | None, change: float | None) -> float | None:
    if close is None or change is None:
        return None
    prev = close - change
    if abs(prev) < 1e-9:
        return None
    return round((change / prev) * 100.0, 2)


def parse_twse_stock_day_all(rows: list[dict[str, Any]]) -> dict[str, StockQuote]:
    """解析 TWSE OpenAPI STOCK_DAY_ALL 回傳清單。"""
    out: dict[str, StockQuote] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        code = str(row.get("Code", "")).strip()
        if not code:
            continue
        name = str(row.get("Name", "")).strip() or code
        close = _to_float(row.get("ClosingPrice"))
        change = _to_float(row.get("Change"))
        trade_date = parse_roc_date(row.get("Date"))
        out[code] = StockQuote(
            code=code,
            name=name,
            close=close,
            change=change,
            change_pct=_calc_pct(close, change),
            trade_date=trade_date,
        )
    return out


def parse_tpex_daily_close(rows: list[dict[str, Any]]) -> dict[str, StockQuote]:
    """解析 TPEx 上櫃每日收盤行情 OpenAPI 清單。"""
    out: dict[str, StockQuote] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        code = str(row.get("SecuritiesCompanyCode", "")).strip()
        if not code:
            continue
        name = str(row.get("CompanyName", "")).strip() or code
        close = _to_float(row.get("Close"))
        change = _to_float(row.get("Change"))
        trade_date = parse_roc_date(row.get("Date"))
        out[code] = StockQuote(
            code=code,
            name=name,
            close=close,
            change=change,
            change_pct=_calc_pct(close, change),
            trade_date=trade_date,
        )
    return out


def parse_twse_mi_index(
    rows: list[dict[str, Any]],
    index_code: str = "TAIEX",
    index_name: str = "台灣加權指數",
) -> StockQuote | None:
    """從 TWSE OpenAPI MI_INDEX 陣列取出發行量加權股價指數。"""
    for row in rows:
        if not isinstance(row, dict):
            continue
        idx_label = str(row.get("指數", "")).strip()
        if "發行量加權股價指數" not in idx_label:
            continue
        close = _to_float(row.get("收盤指數"))
        pts = _to_float(row.get("漲跌點數"))
        sign = str(row.get("漲跌", "")).strip()
        if pts is not None and "-" in sign and pts > 0:
            pts = -pts
        pct = _to_float(row.get("漲跌百分比"))
        if pct is not None and "-" in sign and pct > 0:
            pct = -pct
        if pct is None:
            pct = _calc_pct(close, pts)
        trade_date = parse_roc_date(row.get("日期") or row.get("Date"))
        return StockQuote(
            code=index_code,
            name=index_name,
            close=close,
            change=pts,
            change_pct=pct,
            trade_date=trade_date,
            is_index=True,
        )
    return None


def parse_twse_fmtqik(
    rows: list[dict[str, Any]],
    index_code: str = "TAIEX",
    index_name: str = "台灣加權指數",
) -> StockQuote | None:
    """從 TWSE OpenAPI FMTQIK 取出最新一筆發行量加權股價指數。"""
    valid = [r for r in rows if isinstance(r, dict) and _to_float(r.get("TAIEX")) is not None]
    if not valid:
        return None
    latest = valid[-1]
    close = _to_float(latest.get("TAIEX"))
    change = _to_float(latest.get("Change"))
    trade_date = parse_roc_date(latest.get("Date"))
    return StockQuote(
        code=index_code,
        name=index_name,
        close=close,
        change=change,
        change_pct=_calc_pct(close, change),
        trade_date=trade_date,
        is_index=True,
    )


def parse_yahoo_chart(
    payload: dict[str, Any],
    code: str,
    fallback_name: str,
    is_index: bool = False,
) -> StockQuote | None:
    """解析 Yahoo Finance v8 chart JSON 取得最新收盤價與單日漲跌。"""
    try:
        result = payload["chart"]["result"][0]
    except (KeyError, IndexError, TypeError):
        return None

    meta = result.get("meta", {})
    timestamps = result.get("timestamp") or []
    quote_list = (result.get("indicators", {}).get("quote") or [{}])[0]
    raw_closes = quote_list.get("close") or []

    # 過濾掉 None，保留對應的 (timestamp, close)
    pairs: list[tuple[int, float]] = []
    for ts, val in zip(timestamps, raw_closes):
        if val is not None:
            pairs.append((int(ts), float(val)))

    close: float | None = None
    prev_close: float | None = None
    trade_date = ""

    if pairs:
        last_ts, close = pairs[-1]
        trade_date = datetime.fromtimestamp(last_ts, tz=TAIPEI_TZ).strftime("%Y/%m/%d")
        if len(pairs) >= 2:
            prev_close = pairs[-2][1]

    if close is None:
        close = _to_float(meta.get("regularMarketPrice"))
        mkt_ts = meta.get("regularMarketTime")
        if mkt_ts:
            trade_date = datetime.fromtimestamp(int(mkt_ts), tz=TAIPEI_TZ).strftime("%Y/%m/%d")

    if prev_close is None:
        prev_close = _to_float(meta.get("chartPreviousClose")) or _to_float(meta.get("previousClose"))

    if close is None:
        return None

    change = round(close - prev_close, 4) if prev_close is not None else None
    change_pct = _calc_pct(close, change)
    return StockQuote(
        code=code,
        name=fallback_name,
        close=round(close, 2),
        change=round(change, 2) if change is not None else None,
        change_pct=change_pct,
        trade_date=trade_date,
        is_index=is_index,
    )


def _safe_get_json(url: str, timeout: int = 15) -> Any | None:
    for _ in range(2):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except Exception:
            continue
    return None


def _fetch_yahoo_quote(
    code: str,
    fallback_name: str,
    yahoo_symbol: str | None = None,
    is_index: bool = False,
) -> StockQuote | None:
    candidates = [yahoo_symbol] if yahoo_symbol else [f"{code}.TW", f"{code}.TWO"]
    for sym in candidates:
        if not sym:
            continue
        url = YAHOO_CHART_URL.format(symbol=requests.utils.quote(sym, safe=""))
        data = _safe_get_json(f"{url}?range=5d&interval=1d", timeout=12)
        if isinstance(data, dict):
            q = parse_yahoo_chart(data, code=code, fallback_name=fallback_name, is_index=is_index)
            if q and q.close is not None:
                return q
    return None


def fetch_stock_board(
    stocks_cfg: dict[str, Any],
    now_dt: datetime | None = None,
) -> StockBoardData:
    """抓取大盤指數與觀察清單之當日收盤資訊（TWSE 為主、TPEx 與 Yahoo Finance 自動備援）。"""
    now = now_dt or datetime.now(TAIPEI_TZ)
    title = str(stocks_cfg.get("title", "台股每日收盤看板"))
    idx_cfg = stocks_cfg.get("index", {})
    idx_code = str(idx_cfg.get("code", "TAIEX"))
    idx_name = str(idx_cfg.get("name", "台灣加權指數"))
    idx_yahoo = str(idx_cfg.get("yahoo_symbol", "^TWII"))
    watchlist: list[dict[str, Any]] = list(stocks_cfg.get("watchlist", []))

    used_sources: list[str] = []

    # 1. 抓 TWSE 上市全市場收盤（含全部上市 ETF 與個股）
    twse_map: dict[str, StockQuote] = {}
    twse_rows = _safe_get_json(TWSE_STOCK_DAY_ALL_URL, timeout=18)
    if isinstance(twse_rows, list) and twse_rows:
        twse_map = parse_twse_stock_day_all(twse_rows)
        if twse_map:
            used_sources.append("TWSE 臺灣證券交易所")

    # 2. 抓大盤加權指數（優先 TWSE MI_INDEX -> FMTQIK -> Yahoo ^TWII）
    index_quote: StockQuote | None = None
    mi_rows = _safe_get_json(TWSE_MI_INDEX_URL, timeout=15)
    if isinstance(mi_rows, list):
        index_quote = parse_twse_mi_index(mi_rows, index_code=idx_code, index_name=idx_name)
    if index_quote is None or index_quote.close is None:
        fmt_rows = _safe_get_json(TWSE_FMTQIK_URL, timeout=15)
        if isinstance(fmt_rows, list):
            index_quote = parse_twse_fmtqik(fmt_rows, index_code=idx_code, index_name=idx_name)
    if index_quote is None or index_quote.close is None:
        index_quote = _fetch_yahoo_quote(
            code=idx_code,
            fallback_name=idx_name,
            yahoo_symbol=idx_yahoo,
            is_index=True,
        )
        if index_quote is not None and "Yahoo Finance" not in used_sources:
            used_sources.append("Yahoo Finance")
    if index_quote is None:
        index_quote = StockQuote(
            code=idx_code,
            name=idx_name,
            close=None,
            change=None,
            change_pct=None,
            is_index=True,
        )

    # 3. 如有清單代號不在 TWSE（例如上櫃股），再查 TPEx
    missing_codes = [
        str(item["code"]).strip()
        for item in watchlist
        if str(item["code"]).strip() not in twse_map
    ]
    tpex_map: dict[str, StockQuote] = {}
    if missing_codes:
        tpex_rows = _safe_get_json(TPEX_DAILY_CLOSE_URL, timeout=15)
        if isinstance(tpex_rows, list) and tpex_rows:
            tpex_map = parse_tpex_daily_close(tpex_rows)
            if any(c in tpex_map for c in missing_codes):
                used_sources.append("TPEx 櫃買中心")

    # 4. 逐檔組裝結果，單檔缺失或收盤為 None 時自動以 Yahoo Finance 補齊
    quotes: list[StockQuote] = []
    for item in watchlist:
        code = str(item["code"]).strip()
        cfg_name = str(item.get("name", code)).strip() or code
        yahoo_sym = item.get("yahoo_symbol")

        q = twse_map.get(code) or tpex_map.get(code)
        if q is None or q.close is None:
            yq = _fetch_yahoo_quote(code=code, fallback_name=cfg_name, yahoo_symbol=yahoo_sym)
            if yq is not None:
                q = yq
                if "Yahoo Finance" not in used_sources:
                    used_sources.append("Yahoo Finance")

        if q is None:
            q = StockQuote(code=code, name=cfg_name, close=None, change=None, change_pct=None)
        elif not q.name or q.name == code:
            q.name = cfg_name

        quotes.append(q)

    # 決定顯示用的交易日期（取各檔中最常見／最新的非空日期）
    trade_date = index_quote.trade_date
    if not trade_date:
        for q in quotes:
            if q.trade_date:
                trade_date = q.trade_date
                break
    if not trade_date:
        trade_date = now.strftime("%Y/%m/%d")

    source_label = "・".join(used_sources) if used_sources else "TWSE 臺灣證券交易所・Yahoo Finance"
    return StockBoardData(
        title=title,
        fetched_at=now,
        trade_date=trade_date,
        source_label=source_label,
        index_quote=index_quote,
        quotes=quotes,
    )


def build_mock_stock_board(
    stocks_cfg: dict[str, Any] | None = None,
    now_dt: datetime | None = None,
) -> StockBoardData:
    """建立離線單元測試與版面預覽用之逼真台股收盤範例資料。"""
    now = now_dt or datetime(2026, 12, 18, 14, 30, tzinfo=TAIPEI_TZ)
    title = str((stocks_cfg or {}).get("title", "台股每日收盤看板"))

    index_quote = StockQuote(
        code="TAIEX",
        name="台灣加權指數",
        close=23186.42,
        change=184.75,
        change_pct=0.80,
        trade_date="2026/12/18",
        is_index=True,
    )
    sample_quotes = [
        StockQuote("0050", "元大台灣50", 196.80, 1.85, 0.95, "2026/12/18"),
        StockQuote("0056", "元大高股息", 37.45, -0.20, -0.53, "2026/12/18"),
        StockQuote("00878", "國泰永續高股息", 22.68, 0.12, 0.53, "2026/12/18"),
        StockQuote("00919", "群益台灣精選高息", 23.95, -0.15, -0.62, "2026/12/18"),
        StockQuote("2330", "台積電", 1085.00, 15.00, 1.40, "2026/12/18"),
        StockQuote("009826", "貝萊德世界股票", 16.42, 0.18, 1.11, "2026/12/18"),
        StockQuote("2881", "富邦金", 91.60, 0.80, 0.88, "2026/12/18"),
        StockQuote("2883", "凱基金", 17.55, 0.00, 0.00, "2026/12/18"),
        StockQuote("2886", "兆豐金", 39.85, -0.35, -0.87, "2026/12/18"),
    ]
    return StockBoardData(
        title=title,
        fetched_at=now,
        trade_date="2026/12/18",
        source_label="TWSE 臺灣證券交易所（模擬預覽）",
        index_quote=index_quote,
        quotes=sample_quotes,
    )
