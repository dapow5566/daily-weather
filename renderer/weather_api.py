"""Open-Meteo 天氣與空氣品質 API 串接模組（免費、免 API Key）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
TAIPEI_TZ = timezone(timedelta(hours=8))

# WMO 天氣代碼 -> (繁體中文描述, 圖示類型鍵值)
WMO_WEATHER_MAP: dict[int, tuple[str, str]] = {
    0: ("晴朗", "clear"),
    1: ("大致晴朗", "mostly_clear"),
    2: ("多雲時晴", "partly_cloudy"),
    3: ("陰天", "cloudy"),
    45: ("有霧", "fog"),
    48: ("濃霧", "fog"),
    51: ("微毛毛雨", "drizzle"),
    53: ("毛毛雨", "drizzle"),
    55: ("密毛毛雨", "drizzle"),
    56: ("凍毛毛雨", "drizzle"),
    57: ("強凍毛毛雨", "drizzle"),
    61: ("小雨", "rain"),
    63: ("中雨", "rain"),
    65: ("大雨", "heavy_rain"),
    66: ("凍雨", "rain"),
    67: ("強凍雨", "heavy_rain"),
    71: ("小雪", "snow"),
    73: ("中雪", "snow"),
    75: ("大雪", "snow"),
    77: ("雪粒", "snow"),
    80: ("短暫陣雨", "rain"),
    81: ("陣雨", "rain"),
    82: ("強陣雨", "heavy_rain"),
    85: ("陣雪", "snow"),
    86: ("強陣雪", "snow"),
    95: ("雷雨", "thunder"),
    96: ("雷雨夾冰雹", "thunder"),
    99: ("強雷雨冰雹", "thunder"),
}

WEEKDAY_ZH = ["一", "二", "三", "四", "五", "六", "日"]


@dataclass
class HourlyPoint:
    time_label: str
    temp: float
    precip_prob: int
    weather_code: int
    icon: str


@dataclass
class DailyForecast:
    date_str: str
    weekday_label: str
    temp_min: float
    temp_max: float
    precip_prob: int
    weather_code: int
    icon: str
    description: str


@dataclass
class WeatherData:
    location_name: str
    fetched_at: datetime
    current_temp: float
    apparent_temp: float
    humidity: int
    wind_speed: float
    weather_code: int
    description: str
    icon: str
    is_day: bool
    today_min: float
    today_max: float
    today_precip_prob: int
    uv_index_max: float
    sunrise: str
    sunset: str
    us_aqi: int | None
    pm2_5: float | None
    pm10: float | None
    aqi_level: str
    hourly: list[HourlyPoint]
    daily: list[DailyForecast]


def decode_wmo(code: int, is_day: bool = True) -> tuple[str, str]:
    """將 WMO 天氣代碼轉換為繁體中文描述與圖示鍵值。"""
    desc, icon = WMO_WEATHER_MAP.get(int(code), ("多雲", "cloudy"))
    if icon == "clear" and not is_day:
        return desc, "clear_night"
    if icon == "mostly_clear" and not is_day:
        return desc, "partly_cloudy_night"
    return desc, icon


def classify_aqi(us_aqi: int | None, pm2_5: float | None) -> str:
    """依 US AQI（或 PM2.5 備援）回傳繁體中文空品等級。"""
    if us_aqi is not None:
        if us_aqi <= 50:
            return "良好"
        if us_aqi <= 100:
            return "普通"
        if us_aqi <= 150:
            return "敏感警示"
        if us_aqi <= 200:
            return "不健康"
        return "極不健康"
    if pm2_5 is not None:
        if pm2_5 <= 15.4:
            return "良好"
        if pm2_5 <= 35.4:
            return "普通"
        if pm2_5 <= 54.4:
            return "敏感警示"
        return "不健康"
    return "無資料"


def classify_uv(uv: float) -> str:
    """回傳紫外線等級簡稱。"""
    if uv < 3:
        return "低量"
    if uv < 6:
        return "中量"
    if uv < 8:
        return "高量"
    if uv < 11:
        return "過量"
    return "危險"


def _extract_hhmm(iso_str: str) -> str:
    if "T" in iso_str:
        return iso_str.split("T", 1)[1][:5]
    return iso_str[:5]


def _get_json(url: str, params: dict[str, Any], timeout: int = 20) -> dict[str, Any]:
    last_exc: Exception | None = None
    for _ in range(3):
        try:
            resp = requests.get(
                url,
                params=params,
                headers={"User-Agent": "KindlePW2WeatherDashboard/1.0"},
                timeout=timeout,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_exc = exc
    assert last_exc is not None
    raise last_exc


def fetch_weather(
    location_name: str,
    latitude: float,
    longitude: float,
    tz_name: str = "Asia/Taipei",
    now_dt: datetime | None = None,
) -> WeatherData:
    """向 Open-Meteo 取得即時天氣、逐時預報、每日預報與空氣品質資料。"""
    now = now_dt or datetime.now(TAIPEI_TZ)

    forecast_json = _get_json(
        FORECAST_URL,
        {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": tz_name,
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "weather_code,wind_speed_10m,is_day"
            ),
            "hourly": "temperature_2m,precipitation_probability,weather_code",
            "daily": (
                "weather_code,temperature_2m_max,temperature_2m_min,"
                "sunrise,sunset,uv_index_max,precipitation_probability_max"
            ),
            "forecast_days": 6,
            "wind_speed_unit": "ms",
        },
    )

    aqi_json: dict[str, Any] = {}
    try:
        aqi_json = _get_json(
            AIR_QUALITY_URL,
            {
                "latitude": latitude,
                "longitude": longitude,
                "timezone": tz_name,
                "current": "us_aqi,pm2_5,pm10",
            },
            timeout=15,
        )
    except Exception:
        aqi_json = {}

    return parse_open_meteo(location_name, forecast_json, aqi_json, now)


def parse_open_meteo(
    location_name: str,
    forecast_json: dict[str, Any],
    aqi_json: dict[str, Any],
    now: datetime,
) -> WeatherData:
    """將 Open-Meteo 原始 JSON 解析為結構化 WeatherData。"""
    cur = forecast_json["current"]
    daily_raw = forecast_json["daily"]
    hourly_raw = forecast_json["hourly"]

    is_day = bool(cur.get("is_day", 1))
    wmo = int(cur.get("weather_code", 0))
    desc, icon = decode_wmo(wmo, is_day=is_day)

    aqi_cur = aqi_json.get("current", {}) if isinstance(aqi_json, dict) else {}
    us_aqi = aqi_cur.get("us_aqi")
    pm2_5 = aqi_cur.get("pm2_5")
    pm10 = aqi_cur.get("pm10")
    us_aqi_int = int(round(us_aqi)) if us_aqi is not None else None
    pm2_5_val = round(float(pm2_5), 1) if pm2_5 is not None else None
    pm10_val = round(float(pm10), 1) if pm10 is not None else None

    # 挑選從現在起未來 24 小時、每 3 小時 1 個節點（共 8 個點）
    now_naive_hour = now.replace(tzinfo=None, minute=0, second=0, microsecond=0)
    h_times: list[str] = hourly_raw.get("time", [])
    h_temps: list[float] = hourly_raw.get("temperature_2m", [])
    h_probs: list[int] = hourly_raw.get("precipitation_probability", [])
    h_codes: list[int] = hourly_raw.get("weather_code", [])

    start_idx = 0
    for idx, t_str in enumerate(h_times):
        try:
            dt = datetime.fromisoformat(t_str)
            if dt >= now_naive_hour:
                start_idx = idx
                break
        except ValueError:
            continue

    hourly_points: list[HourlyPoint] = []
    for step in range(8):
        idx = start_idx + step * 3
        if idx >= len(h_times):
            break
        t_str = h_times[idx]
        hour_num = int(_extract_hhmm(t_str)[:2])
        pt_is_day = 6 <= hour_num < 18
        _, pt_icon = decode_wmo(int(h_codes[idx]), is_day=pt_is_day)
        hourly_points.append(
            HourlyPoint(
                time_label=f"{hour_num:02d}時",
                temp=float(h_temps[idx] if h_temps[idx] is not None else cur.get("temperature_2m", 0.0)),
                precip_prob=int(h_probs[idx] or 0),
                weather_code=int(h_codes[idx] or 0),
                icon=pt_icon,
            )
        )

    # 未來 5 天預報（從明天 index=1 開始取 5 天；不足則從 0 開始補齊）
    d_dates: list[str] = daily_raw.get("time", [])
    d_codes: list[int] = daily_raw.get("weather_code", [])
    d_max: list[float] = daily_raw.get("temperature_2m_max", [])
    d_min: list[float] = daily_raw.get("temperature_2m_min", [])
    d_prob: list[int] = daily_raw.get("precipitation_probability_max", [])

    daily_list: list[DailyForecast] = []
    start_day = 1 if len(d_dates) >= 6 else 0
    for i in range(start_day, min(start_day + 5, len(d_dates))):
        d_obj = datetime.fromisoformat(d_dates[i])
        wd = f"週{WEEKDAY_ZH[d_obj.weekday()]}"
        d_desc, d_icon = decode_wmo(int(d_codes[i]), is_day=True)
        daily_list.append(
            DailyForecast(
                date_str=f"{d_obj.month}/{d_obj.day}",
                weekday_label=wd,
                temp_min=float(d_min[i]),
                temp_max=float(d_max[i]),
                precip_prob=int(d_prob[i] or 0),
                weather_code=int(d_codes[i]),
                icon=d_icon,
                description=d_desc,
            )
        )

    return WeatherData(
        location_name=location_name,
        fetched_at=now,
        current_temp=float(cur["temperature_2m"]),
        apparent_temp=float(cur["apparent_temperature"]),
        humidity=int(round(float(cur["relative_humidity_2m"]))),
        wind_speed=round(float(cur["wind_speed_10m"]), 1),
        weather_code=wmo,
        description=desc,
        icon=icon,
        is_day=is_day,
        today_min=float(d_min[0]),
        today_max=float(d_max[0]),
        today_precip_prob=int(d_prob[0] or 0),
        uv_index_max=round(float(daily_raw["uv_index_max"][0] or 0.0), 1),
        sunrise=_extract_hhmm(daily_raw["sunrise"][0]),
        sunset=_extract_hhmm(daily_raw["sunset"][0]),
        us_aqi=us_aqi_int,
        pm2_5=pm2_5_val,
        pm10=pm10_val,
        aqi_level=classify_aqi(us_aqi_int, pm2_5_val),
        hourly=hourly_points,
        daily=daily_list,
    )


def build_mock_weather(
    location_name: str = "台中市南屯區",
    now_dt: datetime | None = None,
) -> WeatherData:
    """建立離線測試與版面預覽用之逼真台中南屯範例資料。"""
    now = now_dt or datetime(2026, 12, 18, 6, 15, tzinfo=TAIPEI_TZ)
    hourly_specs = [
        ("06時", 16.5, 10, 2, "partly_cloudy"),
        ("09時", 19.8, 15, 1, "mostly_clear"),
        ("12時", 23.6, 20, 0, "clear"),
        ("15時", 24.2, 45, 80, "rain"),
        ("18時", 20.4, 30, 2, "partly_cloudy"),
        ("21時", 18.1, 15, 1, "partly_cloudy_night"),
        ("00時", 16.8, 10, 0, "clear_night"),
        ("03時", 15.9, 10, 2, "partly_cloudy_night"),
    ]
    hourly = [
        HourlyPoint(t, temp, prob, code, icon)
        for t, temp, prob, code, icon in hourly_specs
    ]

    daily_specs = [
        (1, 15.0, 23.0, 15, 1, "mostly_clear", "大致晴朗"),
        (2, 14.0, 22.0, 25, 2, "partly_cloudy", "多雲時晴"),
        (3, 15.0, 21.0, 65, 80, "rain", "短暫陣雨"),
        (4, 16.0, 24.0, 20, 2, "partly_cloudy", "多雲時晴"),
        (5, 17.0, 25.0, 10, 0, "clear", "晴朗"),
    ]
    daily = []
    for offset, tmin, tmax, prob, code, icon, desc in daily_specs:
        d = now + timedelta(days=offset)
        daily.append(
            DailyForecast(
                date_str=f"{d.month}/{d.day}",
                weekday_label=f"週{WEEKDAY_ZH[d.weekday()]}",
                temp_min=tmin,
                temp_max=tmax,
                precip_prob=prob,
                weather_code=code,
                icon=icon,
                description=desc,
            )
        )

    return WeatherData(
        location_name=location_name,
        fetched_at=now,
        current_temp=18.4,
        apparent_temp=17.8,
        humidity=64,
        wind_speed=2.6,
        weather_code=2,
        description="多雲時晴",
        icon="partly_cloudy",
        is_day=True,
        today_min=15.8,
        today_max=24.2,
        today_precip_prob=45,
        uv_index_max=6.2,
        sunrise="06:34",
        sunset="17:17",
        us_aqi=68,
        pm2_5=20.4,
        pm10=38.0,
        aqi_level="普通",
        hourly=hourly,
        daily=daily,
    )
