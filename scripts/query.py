#!/usr/bin/env python3
import argparse
import json
import os
from datetime import datetime, timezone, timedelta
from urllib.parse import urlencode
from urllib.request import Request, urlopen

try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None


SKYCON_ZH = {
    "CLEAR_DAY": "晴", "CLEAR_NIGHT": "晴",
    "PARTLY_CLOUDY_DAY": "多云", "PARTLY_CLOUDY_NIGHT": "多云",
    "CLOUDY": "阴",
    "LIGHT_HAZE": "轻度雾霾", "MODERATE_HAZE": "中度雾霾", "HEAVY_HAZE": "重度雾霾",
    "FOG": "雾", "WIND": "大风",
    "LIGHT_RAIN": "小雨", "MODERATE_RAIN": "中雨", "HEAVY_RAIN": "大雨", "STORM_RAIN": "暴雨",
    "LIGHT_SNOW": "小雪", "MODERATE_SNOW": "中雪", "HEAVY_SNOW": "大雪", "STORM_SNOW": "暴雪",
    "DUST": "浮尘", "SAND": "沙尘",
}


def load_env(env_path=".env"):
    if not os.path.exists(env_path):
        raise RuntimeError(f"未找到 {env_path}")
    with open(env_path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def resolve_tz(name):
    if ZoneInfo:
        try:
            return ZoneInfo(name)
        except Exception:
            pass
    return timezone(timedelta(hours=8))


def sky_emoji(sky):
    return {
        "CLEAR_DAY": "☀", "CLEAR_NIGHT": "🌙",
        "PARTLY_CLOUDY_DAY": "⛅", "PARTLY_CLOUDY_NIGHT": "☁",
        "CLOUDY": "☁",
        "LIGHT_HAZE": "🌫", "MODERATE_HAZE": "🌫", "HEAVY_HAZE": "🌫",
        "FOG": "🌫",
        "WIND": "💨",
        "LIGHT_RAIN": "🌧", "MODERATE_RAIN": "🌧", "HEAVY_RAIN": "🌧", "STORM_RAIN": "⛈",
        "LIGHT_SNOW": "🌨", "MODERATE_SNOW": "🌨", "HEAVY_SNOW": "🌨", "STORM_SNOW": "❄",
        "DUST": "🌪", "SAND": "🌪",
    }.get(sky or "", "☁")


def wind_dir_zh(deg):
    if deg is None:
        return "-"
    try:
        d = float(deg) % 360
    except Exception:
        return "-"

    # 严格参考彩云官方风向对照表（16 方位）
    # https://docs.caiyunapp.com/weather-api/v2/v2.6/tables/wind.html
    if d >= 348.76 or d < 11.26:
        return "北"
    if d < 33.76:
        return "北东北"
    if d < 56.26:
        return "东北"
    if d < 78.76:
        return "东东北"
    if d < 101.26:
        return "东"
    if d < 123.76:
        return "东东南"
    if d < 146.26:
        return "东南"
    if d < 168.76:
        return "南东南"
    if d < 191.26:
        return "南"
    if d < 213.76:
        return "南西南"
    if d < 236.26:
        return "西南"
    if d < 258.76:
        return "西西南"
    if d < 281.26:
        return "西"
    if d < 303.76:
        return "西西北"
    if d < 326.26:
        return "西北"
    return "北西北"


def beaufort_level_ms(ms):
    if ms is None:
        return None
    try:
        v = float(ms)
    except Exception:
        return None

    # 严格参考彩云官方风速对照表（0-17 级）
    # https://docs.caiyunapp.com/weather-api/v2/v2.6/tables/wind.html
    thresholds = [0.3, 1.6, 3.4, 5.5, 8.0, 10.8, 13.9, 17.2, 20.8, 24.5, 28.5, 32.7, 37.0, 41.5, 46.2, 51.0, 56.1]
    for i, t in enumerate(thresholds):
        if v < t:
            return i
    if v < 61.3:
        return 17
    return 17


def geocode_osm(place):
    url = f"https://nominatim.openstreetmap.org/search?{urlencode({'q': place, 'format': 'jsonv2', 'limit': 1})}"
    req = Request(url, headers={"User-Agent": "weather-script"})
    with urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode())
    if not data:
        raise RuntimeError("OSM 未找到地点")
    i = data[0]
    return i["lon"], i["lat"], i.get("display_name", place)


def caiyun_weather(token, lng, lat):
    url = f"https://api.caiyunapp.com/v2.6/{token}/{lng},{lat}/weather"
    params = {"hourlysteps": "24", "dailysteps": "3", "lang": "zh_CN", "unit": "metric"}
    req = Request(f"{url}?{urlencode(params)}", headers={"User-Agent": "weather-script"})
    with urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode())
    if data.get("status") != "ok":
        raise RuntimeError("Caiyun API 错误")
    return data


def _parse_hour(dt_raw, tz):
    try:
        return datetime.fromisoformat(dt_raw.replace("Z", "+00:00")).astimezone(tz).strftime("%H")
    except Exception:
        return "??"


def _parse_day(dt_raw, tz):
    try:
        return str(datetime.fromisoformat(dt_raw.replace("Z", "+00:00")).astimezone(tz).day)
    except Exception:
        return "??"


# ========= 核心：固定宽度单元格 =========
def _fmt_cell(hh, t, sky):
    try:
        hh = f"{int(hh):02d}"
    except Exception:
        hh = f"{hh:>2}"
    temp = f"{t:5.1f}"
    return f"{hh} {temp}℃ {sky_emoji(sky)}"


def _fmt_wind(speed, direction):
    d = wind_dir_zh(direction)
    try:
        s = float(speed)
        s_text = f"{s:.1f} m/s"
    except Exception:
        s_text = "-"
    level = beaufort_level_ms(speed)
    level_text = f"{level}级" if level is not None else "-"
    return f"{d}风 {s_text}（{level_text}）"


def _fmt_daily_cell(day, sky):
    try:
        day_text = f"{int(day):>2}"
    except Exception:
        day_text = f"{str(day):>2}"
    return f"{day_text} {sky_emoji(sky)}"
# ======================================


def build_message(payload, tz_name, place):
    tz = resolve_tz(tz_name)
    now = datetime.now(tz)
    date_str = now.strftime("%-m-%-d")

    r = payload["result"]
    rt = r["realtime"]
    daily = r["daily"]
    hourly = r["hourly"]

    temp_now = rt["temperature"]
    feels = rt["apparent_temperature"]

    wind = rt["wind"]
    wind_text = _fmt_wind(wind.get("speed"), wind.get("direction"))

    sky_key = rt.get("skycon")
    sky_text = SKYCON_ZH.get(sky_key, sky_key)

    daily_rows = []
    for item in daily.get("skycon", [])[:3]:
        day = _parse_day(item.get("date", ""), tz)
        daily_rows.append(_fmt_daily_cell(day, item.get("value")))
    daily_summary = "  ".join(daily_rows) if daily_rows else "-"

    cells = []
    for i in range(min(24, len(hourly["temperature"]))):
        hh = _parse_hour(hourly["temperature"][i]["datetime"], tz)
        t = hourly["temperature"][i]["value"]
        sky = hourly["skycon"][i]["value"]
        cells.append(_fmt_cell(hh, t, sky))

    left, right = cells[:12], cells[12:]
    CELL_WIDTH = 11

    rows = []
    for i in range(12):
        l = left[i] if i < len(left) else ""
        r = right[i] if i < len(right) else ""
        if l and r:
            rows.append(f"{l:<{CELL_WIDTH}} | {r}")
        elif l:
            rows.append(l)
        elif r:
            rows.append(f"{'':<{CELL_WIDTH}} | {r}")

    title = f"{place} | {date_str} | {sky_text}{sky_emoji(sky_key)}"
    SUMMARY_WIDTH = 22
    sep = "─" * SUMMARY_WIDTH

    body = (
        f"{title}\n"
        f"{sep}\n"
        f"现在 {temp_now:.1f}℃ 体感 {feels:.1f}℃\n"
        f"风况 {wind_text}\n"
        f"{sep}\n"
        f"📅 未来三天\n"
        f"{daily_summary}\n"
        f"{sep}\n"
        f"🕒 未来 24 小时\n"
        + "\n".join(rows)
    )
    return "```text\n" + body + "\n```"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--place", default="")
    ap.add_argument("--env", default=".env")
    args = ap.parse_args()

    try:
        load_env(args.env)

        token = os.getenv("CAIYUN_TOKEN")
        lng = os.getenv("CAIYUN_LNG")
        lat = os.getenv("CAIYUN_LAT")
        tz = os.getenv("TIMEZONE", "Asia/Shanghai")
        place_env = os.getenv("PLACE_NAME", "当前地点")

        if not token:
            raise RuntimeError("缺少 CAIYUN_TOKEN")
        if not args.place and (not lng or not lat):
            raise RuntimeError("缺少 CAIYUN_LNG/CAIYUN_LAT")

        if args.place:
            lng, lat, place = geocode_osm(args.place)
        else:
            place = place_env

        payload = caiyun_weather(token, lng, lat)
        print(build_message(payload, tz, place))
    except Exception as e:
        print(f"```text\n天气查询失败：{e}\n```")


if __name__ == "__main__":
    main()
