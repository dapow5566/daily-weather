"""NCDR 台灣民生示警公開資料（免 API Key）天氣警特報擷取與篩選模組。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import time
import xml.etree.ElementTree as ET
from typing import Any

import requests

NCDR_JSON_FEED = "https://alerts.ncdr.nat.gov.tw/JSONAtomFeed.ashx"
TAIPEI_TZ = timezone(timedelta(hours=8))

# 只關注與日常外出／氣象相關之示警類別關鍵字
WEATHER_ALERT_TERMS = (
    "颱風",
    "降雨",
    "大雨",
    "豪雨",
    "雷雨",
    "強風",
    "低溫",
    "高溫",
    "濃霧",
    "淹水",
    "土石流",
    "地震",
    "停班",
    "停課",
    "氣象",
)

# 優先度越低數字越前面
SEVERITY_PRIORITY = {
    "Extreme": 0,
    "Severe": 1,
    "Moderate": 2,
    "Minor": 3,
    "Unknown": 4,
}


@dataclass
class WeatherAlert:
    title: str
    event: str
    severity: str
    area: str
    expires: str


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=TAIPEI_TZ)
        return dt
    except ValueError:
        return None


def _matches_keywords(text: str, keywords: list[str]) -> bool:
    if not text:
        return False
    normalized = text.replace("台", "臺")
    for kw in keywords:
        if kw.replace("台", "臺") in normalized:
            return True
    return False


def parse_cap_xml(
    xml_text: str,
    keywords: list[str],
    now_dt: datetime | None = None,
) -> WeatherAlert | None:
    """解析單筆 CAP XML，若仍在效期內且涵蓋目標區域則回傳 WeatherAlert。"""
    now = now_dt or datetime.now(TAIPEI_TZ)
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return None

    for elem in root:
        if _strip_ns(elem.tag) != "info":
            continue

        event = ""
        headline = ""
        severity = "Unknown"
        expires_raw = ""
        description = ""
        areas: list[str] = []

        for child in elem:
            name = _strip_ns(child.tag)
            text = (child.text or "").strip()
            if name == "event":
                event = text
            elif name == "headline":
                headline = text
            elif name == "severity":
                severity = text or "Unknown"
            elif name == "expires":
                expires_raw = text
            elif name == "description":
                description = text
            elif name == "area":
                for area_child in child:
                    if _strip_ns(area_child.tag) == "areaDesc" and area_child.text:
                        areas.append(area_child.text.strip())

        expires_dt = _parse_iso_dt(expires_raw)
        if expires_dt is not None and expires_dt < now:
            continue

        combined_area = "、".join(areas)
        if not (
            _matches_keywords(combined_area, keywords)
            or _matches_keywords(headline, keywords)
            or _matches_keywords(description, keywords)
        ):
            continue

        title = headline or event or "氣象警特報"
        expires_label = (
            expires_dt.astimezone(TAIPEI_TZ).strftime("%m/%d %H:%M")
            if expires_dt
            else ""
        )
        return WeatherAlert(
            title=title.strip(),
            event=event.strip() or title.strip(),
            severity=severity,
            area=combined_area,
            expires=expires_label,
        )
    return None


def _extract_cap_href(entry: dict[str, Any]) -> str:
    link = entry.get("link")
    if isinstance(link, dict):
        return str(link.get("@href", "")).strip()
    if isinstance(link, list):
        for item in link:
            if isinstance(item, dict) and item.get("@href"):
                return str(item["@href"]).strip()
    return ""


def _is_weather_related(entry: dict[str, Any]) -> bool:
    title = str(entry.get("title", ""))
    cat = entry.get("category", {})
    term = str(cat.get("@term", "")) if isinstance(cat, dict) else str(cat)
    summary = str(entry.get("summary", ""))
    haystack = f"{title} {term} {summary}"
    return any(k in haystack for k in WEATHER_ALERT_TERMS)


def fetch_ncdr_alerts(
    keywords: list[str],
    now_dt: datetime | None = None,
    max_cap_fetch: int = 8,
    request_delay: float = 0.4,
) -> list[WeatherAlert]:
    """從 NCDR JSON Atom Feed 抓取並篩選出涵蓋目標區域的有效天氣警特報。"""
    now = now_dt or datetime.now(TAIPEI_TZ)
    headers = {"User-Agent": "KindlePW2WeatherDashboard/1.0"}

    try:
        resp = requests.get(NCDR_JSON_FEED, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return []

    entries = data.get("entry", [])
    if isinstance(entries, dict):
        entries = [entries]
    if not isinstance(entries, list):
        return []

    candidates = [e for e in entries if isinstance(e, dict) and _is_weather_related(e)]

    alerts: list[WeatherAlert] = []
    seen_events: set[str] = set()
    fetched = 0

    for entry in candidates:
        if fetched >= max_cap_fetch:
            break
        cap_url = _extract_cap_href(entry)
        if not cap_url:
            continue
        if fetched > 0 and request_delay > 0:
            time.sleep(request_delay)
        fetched += 1
        try:
            cap_resp = requests.get(cap_url, headers=headers, timeout=10)
            cap_resp.raise_for_status()
            cap_resp.encoding = "utf-8"
            alert = parse_cap_xml(cap_resp.text, keywords=keywords, now_dt=now)
        except Exception:
            continue

        if alert and alert.event not in seen_events:
            seen_events.add(alert.event)
            alerts.append(alert)

    alerts.sort(key=lambda a: SEVERITY_PRIORITY.get(a.severity, 9))
    return alerts
