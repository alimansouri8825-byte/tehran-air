#!/usr/bin/env python3
"""Publish Tehran's live AQI snapshot from IQAir's public Tehran city page."""
from __future__ import annotations

import json
import re
import tempfile
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "air-quality.json"
SOURCE_URL = "https://www.iqair.com/eu/air-quality/iran/tehran/tehran"
PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        cleaned = " ".join(data.split())
        if cleaned:
            self.parts.append(cleaned)

def fetch_page() -> str:
    last_error = None
    for attempt in range(3):
        try:
            request = Request(SOURCE_URL, headers={
                "User-Agent": "Mozilla/5.0 (compatible; TEHRAN-AIR/1.0; +https://alimansouri8825-byte.github.io/tehran-air/)",
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "en-US,en;q=0.9",
            })
            with urlopen(request, timeout=25) as response:
                if response.status != 200:
                    raise RuntimeError(f"IQAir HTTP {response.status}")
                raw = response.read()
            return raw.decode("utf-8", errors="replace")
        except (HTTPError, URLError, TimeoutError, RuntimeError) as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Could not retrieve IQAir Tehran page: {last_error}")

def parse_page(html: str) -> dict:
    parser = TextExtractor()
    parser.feed(html)
    text = " ".join(parser.parts).translate(PERSIAN_DIGITS)

    aqi_match = re.search(r"\b(\d{1,3})\s*US\s*AQI", text, re.I)
    if not aqi_match:
        raise ValueError("IQAir page did not contain a current US AQI value")
    aqi = int(aqi_match.group(1))
    if not 0 <= aqi <= 500:
        raise ValueError(f"IQAir returned an invalid AQI value: {aqi}")

    pm25_match = re.search(r"PM2\.5.*?(\d+(?:\.\d+)?)\s*µg/m³", text, re.I)
    pm10_match = re.search(r"PM10.*?(\d+(?:\.\d+)?)\s*µg/m³", text, re.I)
    stations_match = re.search(r"(\d+)\s+stations?\s+from\s+(\d+)\s+contributors?", text, re.I)

    return {
        "us_aqi": aqi,
        "pm2_5": round(float(pm25_match.group(1)), 1) if pm25_match else None,
        "pm10": round(float(pm10_match.group(1)), 1) if pm10_match else None,
        "stations": int(stations_match.group(1)) if stations_match else None,
        "contributors": int(stations_match.group(2)) if stations_match else None,
    }

def main() -> None:
    html = fetch_page()
    values = parse_page(html)
    now = datetime.now(timezone.utc)
    local = now.astimezone(ZoneInfo("Asia/Tehran"))
    current = {
        "time": local.isoformat(),
        "us_aqi": values["us_aqi"],
        "pm2_5": values["pm2_5"],
        "pm10": values["pm10"],
    }
    document = {
        "source": "IQAir Tehran live city report",
        "sourceUrl": SOURCE_URL,
        "status": "ok",
        "city": "Tehran",
        "timezone": "Asia/Tehran",
        "fetchedAt": now.isoformat(),
        "fetchedAtTehran": local.isoformat(),
        "data": {"current": current},
        "details": {
            "stations": values["stations"],
            "contributors": values["contributors"],
        },
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=OUTPUT.parent, delete=False) as handle:
        json.dump(document, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temp_path = Path(handle.name)
    temp_path.replace(OUTPUT)
    print(
        "Published IQAir Tehran snapshot:",
        f"US AQI={current['us_aqi']}",
        f"PM2.5={current['pm2_5']}",
        f"PM10={current['pm10']}",
        f"stations={values['stations']}",
        f"contributors={values['contributors']}",
        f"fetchedAt={now.isoformat()}",
    )

if __name__ == "__main__":
    main()
