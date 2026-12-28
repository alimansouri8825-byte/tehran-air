#!/usr/bin/env python3
"""Publish Tehran air quality from IQAir AirVisual API only."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "air-quality.json"
API_URL = "https://api.airvisual.com/v2/city"
SOURCE = "IQAir AirVisual API (Tehran city data)"
SOURCE_URL = "https://www.iqair.com/air-quality/iran/tehran/tehran"


def fetch_iqair(api_key: str) -> dict:
    query = urlencode({
        "city": "Tehran",
        "state": "Tehran",
        "country": "Iran",
        "key": api_key,
    })
    request = Request(
        f"{API_URL}?{query}",
        headers={"User-Agent": "TEHRAN-AIR-MANSOURI-GAME/3.0", "Accept": "application/json"},
    )
    with urlopen(request, timeout=25) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if payload.get("status") != "success":
        raise RuntimeError(f"IQAir API returned status: {payload.get('status', 'unknown')}")

    data = payload.get("data") or {}
    current = data.get("current") or {}
    pollution = current.get("pollution") or {}
    aqi = pollution.get("aqius")
    if isinstance(aqi, bool) or not isinstance(aqi, (int, float)) or not 0 <= aqi <= 500:
        raise RuntimeError("IQAir returned no valid US AQI for Tehran")

    def concentration(key: str):
        item = pollution.get(key) or {}
        value = item.get("conc")
        return round(float(value), 1) if isinstance(value, (int, float)) and value >= 0 else None

    return {
        "us_aqi": round(aqi),
        "pm2_5": concentration("p2"),
        "pm10": concentration("p1"),
        "observed_at": pollution.get("ts"),
        "city": data.get("city") or "Tehran",
        "state": data.get("state") or "Tehran",
        "country": data.get("country") or "Iran",
    }


def main() -> None:
    api_key = os.environ.get("IQAIR_API_KEY", "").strip()
    if not api_key:
        print("IQAIR_API_KEY is not configured. Keeping the previous snapshot; no other air-quality source will be used.")
        return

    values = fetch_iqair(api_key)
    now = datetime.now(timezone.utc)
    local = now.astimezone(ZoneInfo("Asia/Tehran"))
    observed = values.get("observed_at") or local.isoformat()

    document = {
        "source": SOURCE,
        "sourceUrl": SOURCE_URL,
        "status": "ok",
        "city": "Tehran",
        "timezone": "Asia/Tehran",
        "fetchedAt": now.isoformat(),
        "fetchedAtTehran": local.isoformat(),
        "data": {
            "current": {
                "time": observed,
                "us_aqi": values["us_aqi"],
                "pm2_5": values["pm2_5"],
                "pm10": values["pm10"],
            }
        },
        "details": {
            "station": "دادهٔ شهری IQAir؛ مقدار تجمیعی شهر، نه یک ایستگاه مشخص",
            "stationRowsUsed": 0,
            "provider": "IQAir AirVisual",
            "city": values["city"],
            "state": values["state"],
            "country": values["country"],
        },
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=OUTPUT.parent, delete=False) as handle:
        json.dump(document, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    temporary.replace(OUTPUT)
    print(
        "Published Tehran AQI from IQAir:",
        "AQI=", values["us_aqi"],
        "PM2.5=", values["pm2_5"],
        "PM10=", values["pm10"],
        "observed_at=", observed,
        "fetched_at=", now.isoformat(),
    )


if __name__ == "__main__":
    main()
