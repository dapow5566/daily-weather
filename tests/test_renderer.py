"""Kindle PW2 橫向電子紙天氣看板產圖與各模組單元測試。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image

from renderer.advisor import generate_advice
from renderer.alerts import parse_cap_xml
from renderer.calendar_ical import parse_ics_events
from renderer.lunar import get_lunar_info, get_solar_term
from renderer.render_dashboard import build_and_save, rotate_for_kindle
from renderer.weather_api import build_mock_weather

TAIPEI_TZ = timezone(timedelta(hours=8))


def test_lunar_and_solar_term() -> None:
    # 2026-12-22 為冬至（或 12-21/12-22 跨界）
    dt = datetime(2026, 12, 18, 6, 30, tzinfo=TAIPEI_TZ)
    info = get_lunar_info(dt)
    assert info.lunar_text.startswith("農曆")
    assert info.solar_term == "大雪"
    assert 0.0 <= info.moon_phase < 1.0
    assert 0 <= info.moon_illumination <= 100
    assert info.moon_name != ""

    # 驗證冬至日期偵測
    terms_around_solstice = [
        get_solar_term(datetime(2026, 12, d, tzinfo=TAIPEI_TZ).date())
        for d in (21, 22)
    ]
    assert any(name == "冬至" and is_exact for name, is_exact in terms_around_solstice)


def test_advisor_rules() -> None:
    w = build_mock_weather()
    w.today_min = 14.0
    w.today_max = 24.0
    w.today_precip_prob = 70
    advice = generate_advice(w)
    assert len(advice) == 2
    assert "溫差" in advice[0]
    assert "雨具" in advice[1]

    # 測試空品不佳提醒
    w.today_precip_prob = 10
    w.us_aqi = 125
    w.pm2_5 = 45.0
    advice_aqi = generate_advice(w)
    assert "口罩" in advice_aqi[1]


def test_ncdr_cap_xml_filtering() -> None:
    now = datetime(2026, 12, 18, 10, 0, tzinfo=TAIPEI_TZ)
    sample_cap = """<?xml version="1.0" encoding="utf-8"?>
    <alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
      <info>
        <event>大雨特報</event>
        <severity>Moderate</severity>
        <expires>2026-12-18T18:00:00+08:00</expires>
        <headline>大雨特報</headline>
        <description>鋒面影響，臺中市山區及平地有局部大雨發生的機率。</description>
        <area>
          <areaDesc>臺中市南屯區、西屯區</areaDesc>
        </area>
      </info>
    </alert>
    """
    hit = parse_cap_xml(sample_cap, keywords=["臺中市", "台中市", "南屯區"], now_dt=now)
    assert hit is not None
    assert "大雨特報" in hit.title

    # 不相關縣市不應命中
    miss_city = parse_cap_xml(sample_cap, keywords=["花蓮縣", "台東縣"], now_dt=now)
    assert miss_city is None

    # 已過期警報不應命中
    expired_time = datetime(2026, 12, 18, 20, 0, tzinfo=TAIPEI_TZ)
    miss_expired = parse_cap_xml(sample_cap, keywords=["臺中市"], now_dt=expired_time)
    assert miss_expired is None


def test_calendar_ics_parsing() -> None:
    now = datetime(2026, 12, 18, 6, 15, tzinfo=TAIPEI_TZ)
    ics_text = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//Test//EN
BEGIN:VEVENT
UID:ev-1
DTSTART;TZID=Asia/Taipei:20261218T093000
DTEND;TZID=Asia/Taipei:20261218T103000
SUMMARY:團隊早會
END:VEVENT
BEGIN:VEVENT
UID:ev-2
DTSTART;VALUE=DATE:20261219
DTEND;VALUE=DATE:20261220
SUMMARY:繳費截止
END:VEVENT
BEGIN:VEVENT
UID:ev-3
DTSTART;TZID=Asia/Taipei:20261225T120000
DTEND;TZID=Asia/Taipei:20261225T130000
SUMMARY:下週聖誕午餐
END:VEVENT
END:VCALENDAR
"""
    events = parse_ics_events(ics_text, now_dt=now, max_events=4)
    assert len(events) == 2
    assert events[0].day_label == "今"
    assert events[0].time_label == "09:30"
    assert events[0].summary == "團隊早會"
    assert events[1].day_label == "明"
    assert events[1].time_label == "全天"
    assert events[1].summary == "繳費截止"


def test_render_mock_dashboards_and_kindle_format(tmp_path: Path) -> None:
    # 情境 A：無警報、無行程（標準緊湊擴展排版）
    out_basic = tmp_path / "basic"
    p_prev, p_kindle = build_and_save(output_dir=out_basic, use_mock=True, mock_full=False)
    assert p_prev.is_file()
    assert p_kindle.is_file()
    assert (out_basic / "index.html").is_file()

    with Image.open(p_prev) as img_prev:
        assert img_prev.size == (1024, 758)
        assert img_prev.mode == "L"

    with Image.open(p_kindle) as img_k:
        assert img_k.size == (758, 1024)
        assert img_k.mode == "L"
        extrema = img_k.getextrema()
        assert extrema[0] < 30 and extrema[1] > 230

    # 情境 B：有警特報 + 有行程（完整排版）
    out_full = tmp_path / "full"
    p_prev_full, p_kindle_full = build_and_save(output_dir=out_full, use_mock=True, mock_full=True)
    with Image.open(p_prev_full) as img_full:
        assert img_full.size == (1024, 758)
        assert img_full.mode == "L"

    # 驗證順時針與逆時針旋轉皆輸出 758x1024 灰階
    with Image.open(p_prev_full) as src:
        cw = rotate_for_kindle(src, "cw")
        ccw = rotate_for_kindle(src, "ccw")
        assert cw.size == (758, 1024) and cw.mode == "L"
        assert ccw.size == (758, 1024) and ccw.mode == "L"
        assert list(cw.getdata())[:200] != list(ccw.getdata())[:200]
