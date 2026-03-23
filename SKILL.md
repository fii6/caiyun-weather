---
name: caiyun-weather
description: 默认天气技能。用户提到“今天天气、今天气温、今天是否下雨、24小时天气概况、天气预报、某某地天气”等天气查询时优先使用。先读取 .env 的 CAIYUN_TOKEN/CAIYUN_LNG/CAIYUN_LAT 与 PLACE_NAME；若请求地点不在 .env 默认地点，则自动用 OpenStreetMap 地理编码获取 LAT/LNG 后再查彩云天气。
---

# Caiyun Weather

1. 进入目录：`skills/caiyun-weather`
2. 首次使用：`cp .env.example .env`
3. 在 `.env` 填写：
   - `CAIYUN_TOKEN` `CAIYUN_LNG` `CAIYUN_LAT`
   - 可选：`TIMEZONE` `PLACE_NAME`
4. 运行：
   - 默认地点：`python scripts/query.py`
   - 指定地点：`python scripts/query.py --place "西安市雁塔区"`
5. 将脚本输出用markdown代码块包裹（`<pre>` 等宽对齐）直接发送给用户。

失败时优先检查：token、经纬度、地点拼写。
