"""農曆日期、二十四節氣與月相計算模組（純 Python、無外部 API 依賴）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import math

try:
    from lunardate import LunarDate
except ImportError:  # pragma: no cover
    LunarDate = None  # type: ignore[assignment]

TAIPEI_TZ = timezone(timedelta(hours=8))

LUNAR_MONTH_NAMES = [
    "",
    "正",
    "二",
    "三",
    "四",
    "五",
    "六",
    "七",
    "八",
    "九",
    "十",
    "冬",
    "臘",
]

LUNAR_DAY_NAMES = [
    "",
    "初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
    "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
    "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十",
]

# 黃經 0° 起每 15° 對應二十四節氣（0° = 春分）
SOLAR_TERMS = [
    "春分", "清明", "穀雨", "立夏", "小滿", "芒種",
    "夏至", "小暑", "大暑", "立秋", "處暑", "白露",
    "秋分", "寒露", "霜降", "立冬", "小雪", "大雪",
    "冬至", "小寒", "大寒", "立春", "雨水", "驚蟄",
]

# 參考朔日：2000-01-06 18:14 UTC
SYNODIC_MONTH = 29.53058867
REF_NEW_MOON_UTC = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)


@dataclass
class LunarInfo:
    lunar_text: str        # 例如「農曆十一月初十」
    solar_term: str        # 當日或當季所處節氣，例如「大雪」或「冬至」
    is_exact_term: bool    # 今天是否正好是節氣當天
    moon_phase: float      # 0.0~1.0 (0=朔月, 0.25=上弦, 0.5=滿月, 0.75=下弦)
    moon_name: str         # 例如「盈凸月」
    moon_illumination: int # 0~100 (%)


def _julian_day(dt_utc: datetime) -> float:
    """將 UTC datetime 轉為儒略日 (JD)。"""
    y = dt_utc.year
    m = dt_utc.month
    d = (
        dt_utc.day
        + (dt_utc.hour + (dt_utc.minute + dt_utc.second / 60.0) / 60.0) / 24.0
    )
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + (a // 4)
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def solar_apparent_longitude(dt_utc: datetime) -> float:
    """以 Meeus 演算法計算太陽視黃經（0~360 度），精度優於 0.01 度。"""
    jd = _julian_day(dt_utc)
    t = (jd - 2451545.0) / 36525.0
    l0 = (280.46646 + 36000.76983 * t + 0.0003032 * t * t) % 360.0
    m = math.radians((357.52911 + 35999.05029 * t - 0.0001537 * t * t) % 360.0)
    c = (
        (1.914602 - 0.004817 * t - 0.000014 * t * t) * math.sin(m)
        + (0.019993 - 0.000101 * t) * math.sin(2 * m)
        + 0.000289 * math.sin(3 * m)
    )
    true_long = l0 + c
    omega = math.radians(125.04 - 1934.136 * t)
    apparent = true_long - 0.00569 - 0.00478 * math.sin(omega)
    return apparent % 360.0


def get_solar_term(target_date: date) -> tuple[str, bool]:
    """回傳指定台北日期的節氣名稱與是否正好為節氣當日。"""
    start_taipei = datetime(
        target_date.year, target_date.month, target_date.day, 0, 0, tzinfo=TAIPEI_TZ
    )
    end_taipei = start_taipei + timedelta(days=1)

    lon_start = solar_apparent_longitude(start_taipei.astimezone(timezone.utc))
    lon_end = solar_apparent_longitude(end_taipei.astimezone(timezone.utc))

    idx_start = int(lon_start // 15.0) % 24
    idx_end = int(lon_end // 15.0) % 24

    if idx_start != idx_end:
        return SOLAR_TERMS[idx_end], True
    return SOLAR_TERMS[idx_start], False


def get_moon_phase(dt: datetime) -> tuple[float, str, int]:
    """計算月相比例 (0~1)、月相名稱與照明百分比。"""
    dt_utc = dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=TAIPEI_TZ).astimezone(timezone.utc)
    days_since = (dt_utc - REF_NEW_MOON_UTC).total_seconds() / 86400.0
    phase = (days_since % SYNODIC_MONTH) / SYNODIC_MONTH
    illumination = int(round((1.0 - math.cos(2.0 * math.pi * phase)) * 50.0))

    if phase < 0.03 or phase >= 0.97:
        name = "朔月"
    elif phase < 0.22:
        name = "眉月"
    elif phase < 0.28:
        name = "上弦月"
    elif phase < 0.47:
        name = "盈凸月"
    elif phase < 0.53:
        name = "滿月"
    elif phase < 0.72:
        name = "虧凸月"
    elif phase < 0.78:
        name = "下弦月"
    else:
        name = "殘月"

    return phase, name, illumination


def format_lunar_date(target_date: date) -> str:
    """格式化農曆日期字串，例如「農曆十一月初十」。"""
    if LunarDate is None:
        return ""
    try:
        ld = LunarDate.fromSolarDate(target_date.year, target_date.month, target_date.day)
        leap = "閏" if ld.isLeapMonth else ""
        month_name = LUNAR_MONTH_NAMES[ld.month]
        day_name = LUNAR_DAY_NAMES[ld.day]
        return f"農曆{leap}{month_name}月{day_name}"
    except Exception:
        return ""


def get_lunar_info(dt: datetime) -> LunarInfo:
    """一次取得農曆日期、節氣與月相資訊。"""
    local_dt = dt.astimezone(TAIPEI_TZ) if dt.tzinfo else dt.replace(tzinfo=TAIPEI_TZ)
    solar_term, is_exact = get_solar_term(local_dt.date())
    phase, moon_name, illum = get_moon_phase(local_dt)
    lunar_text = format_lunar_date(local_dt.date())
    return LunarInfo(
        lunar_text=lunar_text,
        solar_term=solar_term,
        is_exact_term=is_exact,
        moon_phase=phase,
        moon_name=moon_name,
        moon_illumination=illum,
    )
