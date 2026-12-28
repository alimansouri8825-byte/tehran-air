#!/usr/bin/env python3
"""Publish Tehran's live AQI from the World Air Quality Index (WAQI) API."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "air-quality.json"
API_URL = "https://api.waqi.info/feed/tehran/?token="
TOKEN = os.environ.get("WAQI_TOKEN", "").strip()

def fetch() -> dict:
    if not TOKEN:
        raise RuntimeError("Missing WAQI_TOKEN GitHub Actions secret")
    request = Request(
        API_URL + quote(TOKEN, safe=""),
        headers={"User-Agent": "TEHRAN-AIR-MANSOURI-GAME/1.0", "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=20) as response:
            if response.status != 200:
                raise RuntimeError(f"WAQI HTTP {response.status}")
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError(f"Could not retrieve Tehran AQI from WAQI: {exc}") from exc

    if payload.get("status") != "ok":
        raise RuntimeError(f"WAQI API error: {payload.get('data', 'unknown error')}")
    data = payload.get("data") or {}
    aqi = data.get("aqi")
    if isinstance(aqi, bool) or not isinstance(aqi, (int, float)) or not 0 <= aqi <= 500:
        raise RuntimeError("WAQI returned no valid AQI for Tehran")
    city = data.get("city") or {}
    city_name = str(city.get("name") or "")
    if "tehran" not in city_name.lower() and "تهران" not in city_name:
        raise RuntimeError(f"WAQI returned a non-Tehran station: {city_name or 'unknown'}")
    iaqi = data.get("iaqi") or {}
    def pollutant(name: str):
        value = (iaqi.get(name) or {}).get("v")
        return round(float(value), 1) if isinstance(value, (int, float)) else None

    stamp = (data.get("time") or {}).get("iso") or (data.get("time") or {}).get("s")
    return {
        "aqi": round(aqi),
        "pm2_5": pollutant("pm25"),
        "pm10": pollutant("pm10"),
        "station": city_name,
        "observed_at": stamp,
        "attribution": (data.get("attributions") or []),
    }

def main() -> None:
    values = fetch()
    now = datetime.now(timezone.utc)
    local = now.astimezone(ZoneInfo("Asia/Tehran"))
    observed = values["observed_at"]
    if observed and "T" not in observed and "+" not in observed:
        observed = observed.replace(" ", "T") + "+03:30"
    current = {
        "time": observed or local.isoformat(),
        "us_aqi": values["aqi"],
        "pm2_5": values["pm2_5"],
        "pm10": values["pm10"],
    }
    document = {
        "source": "World Air Quality Index (WAQI)",
        "sourceUrl": "https://aqicn.org/city/tehran/",
        "status": "ok",
        "city": "Tehran",
        "timezone": "Asia/Tehran",
        "fetchedAt": now.isoformat(),
        "fetchedAtTehran": local.isoformat(),
        "data": {"current": current},
        "details": {
            "station": values["station"],
            "attributions": values["attribution"],
        },
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=OUTPUT.parent, delete=False) as handle:
        json.dump(document, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temp_path = Path(handle.name)
    temp_path.replace(OUTPUT)
    print(
        "Published WAQI Tehran snapshot:",
        f"US AQI={current['us_aqi']}",
        f"PM2.5={current['pm2_5']}",
        f"PM10={current['pm10']}",
        f"station={values['station']}",
        f"observedAt={current['time']}",
    )

if __name__ == "__main__":
    main()
