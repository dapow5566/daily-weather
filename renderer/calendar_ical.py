"""Google Calendar 私密 .ics 行程解析模組（支援重複事件，透過環境變數安全載入）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import os
from zoneinfo import ZoneInfo

import requests

try:
    import icalendar
    import recurring_ical_events
except ImportError:  # pragma: no cover
    icalendar = None  # type: ignore[assignment]
    recurring_ical_events = None  # type: ignore[assignment]

try:
    TAIPEI_TZ = ZoneInfo("Asia/Taipei")
except Exception:  # pragma: no cover
    TAIPEI_TZ = timezone(timedelta(hours=8))


@dataclass
class CalendarEvent:
    day_label: str   # "今" 或 "明"
    time_label: str  # "09:30" 或 "全天"
    summary: str
    sort_key: tuple[int, int, int, str]


def parse_ics_events(
    ics_content: bytes | str,
    now_dt: datetime | None = None,
    max_events: int = 4,
) -> list[CalendarEvent]:
    """解析 ICS 內容並回傳今天與明天的行程清單。"""
    if icalendar is None or recurring_ical_events is None:
        return []

    now = now_dt or datetime.now(TAIPEI_TZ)
    local_now = now.astimezone(TAIPEI_TZ) if now.tzinfo else now.replace(tzinfo=TAIPEI_TZ)
    today = local_now.date()
    tomorrow = today + timedelta(days=1)

    window_start = datetime(today.year, today.month, today.day, 0, 0, tzinfo=TAIPEI_TZ)
    window_end = datetime(tomorrow.year, tomorrow.month, tomorrow.day, 23, 59, 59, tzinfo=TAIPEI_TZ)

    try:
        cal = icalendar.Calendar.from_ical(ics_content)
        raw_events = recurring_ical_events.of(cal).between(window_start, window_end)
    except Exception:
        return []

    results: list[CalendarEvent] = []
    seen: set[tuple[str, str, str]] = set()

    for component in raw_events:
        dtstart_prop = component.get("DTSTART")
        if dtstart_prop is None:
            continue
        dt_val = dtstart_prop.dt
        summary = str(component.get("SUMMARY", "（無標題行程）")).strip()
        summary = " ".join(summary.split())
        if not summary:
            continue

        if isinstance(dt_val, datetime):
            if dt_val.tzinfo is None:
                start_local = dt_val.replace(tzinfo=TAIPEI_TZ)
            else:
                start_local = dt_val.astimezone(TAIPEI_TZ)
            ev_date = start_local.date()
            time_label = start_local.strftime("%H:%M")
            is_all_day = 1
            minutes_key = start_local.hour * 60 + start_local.minute
        elif isinstance(dt_val, date):
            ev_date = dt_val
            time_label = "全天"
            is_all_day = 0
            minutes_key = 0
        else:
            continue

        if ev_date == today:
            day_idx = 0
            day_label = "今"
        elif ev_date == tomorrow:
            day_idx = 1
            day_label = "明"
        else:
            continue

        dedup_key = (day_label, time_label, summary)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        results.append(
            CalendarEvent(
                day_label=day_label,
                time_label=time_label,
                summary=summary,
                sort_key=(day_idx, is_all_day, minutes_key, summary),
            )
        )

    results.sort(key=lambda e: e.sort_key)
    return results[:max_events]


def fetch_calendar_events(
    ics_url: str | None = None,
    now_dt: datetime | None = None,
    max_events: int = 4,
) -> list[CalendarEvent]:
    """從環境變數 GCAL_ICS_URL 或傳入 URL 抓取並解析今日／明日行程。"""
    url = (ics_url if ics_url is not None else os.environ.get("GCAL_ICS_URL", "")).strip()
    if not url:
        return []
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": "KindlePW2WeatherDashboard/1.0"},
            timeout=15,
        )
        resp.raise_for_status()
        return parse_ics_events(resp.content, now_dt=now_dt, max_events=max_events)
    except Exception:
        return []
