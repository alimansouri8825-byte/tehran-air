#!/usr/bin/env python3
"""Publish Tehran Air's AQI from Tehran's official air-quality monitoring portal."""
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
SOURCES = (
    "https://airnow.tehran.ir/home/onlineaqi.aspx",
    "https://airnow.tehran.ir/home/AQITable.aspx",
)
PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

class TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self.table: list[list[str]] | None = None
        self.row: list[str] | None = None
        self.cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag == "table":
            if self.table is None:
                self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, data: str) -> None:
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(" ".join(" ".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None and self.table is not None:
            if self.row:
                self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None
            self.row = None
            self.cell = None

def clean(value: str) -> str:
    value = value.translate(PERSIAN_DIGITS).lower()
    value = value.replace("₂", "2").replace("₅", "5").replace("₁", "1")
    return re.sub(r"\s+", "", value).replace(",", "").replace("،", "")

def number(value: str) -> float | None:
    value = value.translate(PERSIAN_DIGITS).replace(",", "").replace("،", "")
    match = re.search(r"-?\d+(?:\.\d+)?", value)
    if not match:
        return None
    try:
        result = float(match.group())
        return result if 0 <= result <= 10000 else None
    except ValueError:
        return None

def header_kind(value: str) -> str | None:
    key = clean(value)
    if "pm2.5" in key or "pm25" in key or "ذراتمعلق2.5" in key:
        return "pm2_5"
    if "pm10" in key or "ذراتمعلق10" in key:
        return "pm10"
    if "aqi" in key or ("شاخص" in key and ("کیفیت" in key or "آلودگی" in key)):
        return "aqi"
    if "نامایستگاه" in key or "ایستگاه" in key or key in ("station", "name"):
        return "station"
    return None

def aqi_from_concentration(value: float, pollutant: str) -> int:
    if pollutant == "pm2_5":
        breaks = [(0.0,12.0,0,50),(12.1,35.4,51,100),(35.5,55.4,101,150),
                  (55.5,150.4,151,200),(150.5,250.4,201,300),(250.5,350.4,301,400),
                  (350.5,500.4,401,500)]
        value = round(value, 1)
    else:
        breaks = [(0,54,0,50),(55,154,51,100),(155,254,101,150),
                  (255,354,151,200),(355,424,201,300),(425,504,301,400),
                  (505,604,401,500)]
        value = round(value)
    for low, high, aqi_low, aqi_high in breaks:
        if low <= value <= high:
            return round((aqi_high-aqi_low)/(high-low)*(value-low)+aqi_low)
    return 500 if value > breaks[-1][1] else 0

def parse_tables(html: str) -> dict:
    parser = TableParser()
    parser.feed(html)
    candidates = []
    for table in parser.tables:
        for header_index, row in enumerate(table):
            mapping = {}
            for index, cell in enumerate(row):
                kind = header_kind(cell)
                if kind and kind not in mapping:
                    mapping[kind] = index
            if "aqi" not in mapping and not ({"pm2_5", "pm10"} & mapping.keys()):
                continue
            records = []
            for data_row in table[header_index + 1:]:
                values = {}
                for kind, index in mapping.items():
                    if index < len(data_row):
                        values[kind] = data_row[index]
                if any(number(values.get(k, "")) is not None for k in ("aqi", "pm2_5", "pm10")):
                    values["station"] = values.get("station", "")
                    records.append(values)
            if records:
                candidates.append((len(mapping) + min(len(records), 50) / 100, mapping, records))
    if not candidates:
        raise ValueError("No readable AQI/PM table found on Tehran official portal")
    _, mapping, rows = max(candidates, key=lambda item: item[0])

    # Prefer a city-wide/average row when the portal provides one; otherwise
    # average the valid monitoring-station rows rather than one arbitrary station.
    city_rows = [r for r in rows if any(term in clean(r.get("station", "")) for term in
                 ("تهران", "میانگین", "کلشهر", "average", "citywide"))]
    selected = city_rows or rows

    def mean_for(key: str) -> float | None:
        vals = [number(r.get(key, "")) for r in selected]
        vals = [v for v in vals if v is not None]
        return sum(vals) / len(vals) if vals else None

    pm25 = mean_for("pm2_5")
    pm10 = mean_for("pm10")
    official_aqi = mean_for("aqi")
    if official_aqi is None:
        indices = []
        if pm25 is not None:
            indices.append(aqi_from_concentration(pm25, "pm2_5"))
        if pm10 is not None:
            indices.append(aqi_from_concentration(pm10, "pm10"))
        if not indices:
            raise ValueError("Official portal returned no usable AQI or particulate values")
        official_aqi = max(indices)
    return {
        "us_aqi": round(official_aqi),
        "pm2_5": round(pm25, 1) if pm25 is not None else None,
        "pm10": round(pm10, 1) if pm10 is not None else None,
        "station_rows_used": len(selected),
    }

def fetch() -> tuple[dict, str]:
    last_error = None
    for url in SOURCES:
        for attempt in range(2):
            try:
                request = Request(url, headers={
                    "User-Agent": "Mozilla/5.0 (compatible; TEHRAN-AIR/1.0)",
                    "Accept": "text/html,application/xhtml+xml",
                    "Accept-Language": "fa,en;q=0.8",
                })
                with urlopen(request, timeout=20) as response:
                    raw = response.read()
                try:
                    html = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    html = raw.decode("cp1256", errors="replace")
                parsed = parse_tables(html)
                return parsed, url
            except (HTTPError, URLError, TimeoutError, ValueError) as exc:
                last_error = exc
                if attempt == 0:
                    time.sleep(2)
    raise RuntimeError(f"Could not retrieve official Tehran AQI data: {last_error}")

def main() -> None:
    values, source_url = fetch()
    now = datetime.now(timezone.utc)
    local = now.astimezone(ZoneInfo("Asia/Tehran"))
    current = {
        "time": local.isoformat(),
        "us_aqi": values["us_aqi"],
        "pm2_5": values["pm2_5"],
        "pm10": values["pm10"],
    }
    document = {
        "source": "Tehran Air Quality Control Company (official monitoring portal)",
        "sourceUrl": source_url,
        "status": "ok",
        "city": "Tehran",
        "timezone": "Asia/Tehran",
        "fetchedAt": now.isoformat(),
        "fetchedAtTehran": local.isoformat(),
        "data": {"current": current},
        "details": {"stationRowsUsed": values["station_rows_used"]},
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=OUTPUT.parent, delete=False) as handle:
        json.dump(document, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temp_path = Path(handle.name)
    temp_path.replace(OUTPUT)
    print(
        "Published official Tehran AQI snapshot:",
        f"US AQI={current['us_aqi']}",
        f"PM2.5={current['pm2_5']}",
        f"PM10={current['pm10']}",
        f"stations={values['station_rows_used']}",
        f"source={source_url}",
        f"fetchedAt={now.isoformat()}",
    )

if __name__ == "__main__":
    main()
