#!/usr/bin/env python3
"""Publish Tehran Air's shared AQI snapshot for TEHRAN AIR and TEHRAN SCHOOL."""
from __future__ import annotations

import json
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "air-quality.json"
URL = (
    "https://air-quality-api.open-meteo.com/v1/air-quality"
    "?latitude=35.6892&longitude=51.3890"
    "&current=us_aqi,european_aqi,pm2_5,pm10"
    "&timezone=Asia%2FTehran"
)

def fetch() -> dict:
    request = Request(URL, headers={"User-Agent": "TEHRAN-AIR-MANSOURI-GAME/1.0"})
    last_error = None
    for attempt in range(3):
        try:
            with urlopen(request, timeout=15) as response:
                if response.status != 200:
                    raise RuntimeError(f"Open-Meteo HTTP {response.status}")
                payload = json.loads(response.read().decode("utf-8"))
            current = payload.get("current") or {}
            for field in ("us_aqi", "pm2_5", "pm10"):
                value = current.get(field)
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ValueError(f"Missing or invalid current.{field}")
            if not current.get("time"):
                raise ValueError("Missing current.time timestamp")
            return payload
        except (HTTPError, URLError, TimeoutError, ValueError, RuntimeError) as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Could not retrieve Tehran air-quality data: {last_error}")

def main() -> None:
    payload = fetch()
    now = datetime.now(timezone.utc)
    local = now.astimezone(ZoneInfo("Asia/Tehran"))
    document = {
        "source": "Open-Meteo Air Quality API via TEHRAN AIR",
        "status": "ok",
        "city": "Tehran",
        "timezone": "Asia/Tehran",
        "fetchedAt": now.isoformat(),
        "fetchedAtTehran": local.isoformat(),
        "data": payload,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=OUTPUT.parent, delete=False) as handle:
        json.dump(document, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temp_path = Path(handle.name)
    temp_path.replace(OUTPUT)
    print(
        "Published Tehran AQI snapshot:",
        f"US AQI={payload['current']['us_aqi']}",
        f"PM2.5={payload['current']['pm2_5']}",
        f"PM10={payload['current']['pm10']}",
        f"fetchedAt={now.isoformat()}",
    )

if __name__ == "__main__":
    main()
