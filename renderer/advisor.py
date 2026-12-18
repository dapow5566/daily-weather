"""智慧穿搭、帶傘、防曬與空氣品質生活建議引擎。"""

from __future__ import annotations

from renderer.weather_api import WeatherData


def generate_advice(weather: WeatherData) -> list[str]:
    """依當日氣溫、溫差、降雨機率、紫外線與空氣品質產生 2 條精簡中文生活建議。"""
    lines: list[str] = []

    temp_diff = weather.today_max - weather.today_min
    tmax = weather.today_max
    tmin = weather.today_min

    # 第 1 條：氣溫與穿搭建議
    if tmin <= 13:
        lines.append(f"早晚偏冷({tmin:.0f}°)，外出請穿厚外套防風保暖")
    elif tmax >= 32:
        lines.append(f"白天炎熱({tmax:.0f}°)，穿著透氣並注意補水防曬")
    elif temp_diff >= 7.5:
        lines.append(f"日夜溫差 {temp_diff:.0f}°C，建議採洋蔥式穿搭")
    elif tmin <= 17:
        lines.append("晨昏微涼，出門建議多帶一件薄外套")
    else:
        lines.append("今日氣溫舒適宜人，適合輕便穿搭")

    # 第 2 條：降雨 / 空品 / 紫外線（依實用優先度排序）
    rain_prob = weather.today_precip_prob
    aqi = weather.us_aqi or 0
    pm25 = weather.pm2_5 or 0.0
    uv = weather.uv_index_max

    if rain_prob >= 60:
        lines.append(f"降雨機率 {rain_prob}%，出門務必攜帶雨具")
    elif rain_prob >= 35:
        lines.append(f"有局部陣雨機率({rain_prob}%)，建議隨身備折疊傘")
    elif aqi >= 101 or pm25 >= 35.5:
        lines.append(f"空氣品質偏弱(PM2.5 {pm25:.0f})，外出建議戴口罩")
    elif uv >= 8:
        lines.append(f"紫外線過量(UV {uv:.0f})，正午外出請做好防曬")
    elif aqi <= 50 and rain_prob < 30:
        lines.append("天氣穩定且空氣良好，適合戶外散步活動")
    else:
        lines.append(f"降雨機率偏低({rain_prob}%)，空氣品質{weather.aqi_level}")

    return lines[:2]
