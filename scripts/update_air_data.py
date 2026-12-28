#!/usr/bin/env python3
"""Publish Tehran AQI from official Tehran monitoring data, with a clearly labelled model fallback."""
from __future__ import annotations

import json
import re
import tempfile
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "air-quality.json"
OFFICIAL_SOURCES = (
    "https://airnow.tehran.ir/home/onlineaqi.aspx",
    "https://airnow.tehran.ir/home/AQITable.aspx",
    "https://air.tehran.ir/",
)
OPEN_METEO_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

class TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.table, self.row, self.cell = [], None, None, None
    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "table" and self.table is None: self.table = []
        elif tag == "tr" and self.table is not None: self.row = []
        elif tag in ("td", "th") and self.row is not None: self.cell = []
    def handle_data(self, data):
        if self.cell is not None: self.cell.append(data)
    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(" ".join(" ".join(self.cell).split())); self.cell = None
        elif tag == "tr" and self.row is not None and self.table is not None:
            if self.row: self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table); self.table = None; self.row = None; self.cell = None

def clean(value):
    value = str(value).translate(PERSIAN_DIGITS).lower()
    value = value.replace("₂", "2").replace("₅", "5").replace("₁", "1")
    return re.sub(r"\s+", "", value).replace(",", "").replace("،", "")

def number(value):
    match = re.search(r"-?\d+(?:\.\d+)?", str(value).translate(PERSIAN_DIGITS).replace(",", "").replace("،", ""))
    if not match: return None
    result = float(match.group())
    return result if 0 <= result <= 10000 else None

def header_kind(value):
    key = clean(value)
    if "pm2.5" in key or "pm25" in key or "ذراتمعلق2.5" in key: return "pm2_5"
    if "pm10" in key or "ذراتمعلق10" in key: return "pm10"
    if "aqi" in key or ("شاخص" in key and ("کیفیت" in key or "آلودگی" in key)): return "aqi"
    if "نامایستگاه" in key or "ایستگاه" in key or key in ("station", "name"): return "station"
    return None

def aqi_from_concentration(value, pollutant):
    if pollutant == "pm2_5":
        breaks = [(0,12,0,50),(12.1,35.4,51,100),(35.5,55.4,101,150),(55.5,150.4,151,200),(150.5,250.4,201,300),(250.5,350.4,301,400),(350.5,500.4,401,500)]
        value = round(value, 1)
    else:
        breaks = [(0,54,0,50),(55,154,51,100),(155,254,101,150),(255,354,151,200),(355,424,201,300),(425,504,301,400),(505,604,401,500)]
        value = round(value)
    for lo, hi, alo, ahi in breaks:
        if lo <= value <= hi: return round((ahi-alo)/(hi-lo)*(value-lo)+alo)
    return 500 if value > breaks[-1][1] else 0

def parse_official_tables(html):
    parser = TableParser(); parser.feed(html)
    candidates = []
    for table in parser.tables:
        for h, row in enumerate(table):
            mapping = {}
            for i, cell in enumerate(row):
                kind = header_kind(cell)
                if kind and kind not in mapping: mapping[kind] = i
            if "aqi" not in mapping and not ({"pm2_5", "pm10"} & mapping.keys()): continue
            records = []
            for data_row in table[h+1:]:
                rec = {k: data_row[i] for k, i in mapping.items() if i < len(data_row)}
                if any(number(rec.get(k, "")) is not None for k in ("aqi", "pm2_5", "pm10")):
                    rec["station"] = rec.get("station", "")
                    records.append(rec)
            if records: candidates.append((len(mapping)+min(len(records),50)/100, records))
    if not candidates: raise ValueError("No readable AQI table in official Tehran portal")
    _, rows = max(candidates, key=lambda x:x[0])
    city_rows = [r for r in rows if any(t in clean(r.get("station","")) for t in ("تهران","میانگین","کلشهر","average","citywide"))]
    selected = city_rows or rows
    def mean(key):
        vals = [number(r.get(key,"")) for r in selected]
        vals = [v for v in vals if v is not None]
        return sum(vals)/len(vals) if vals else None
    pm25, pm10, aqi = mean("pm2_5"), mean("pm10"), mean("aqi")
    if aqi is None:
        indices = []
        if pm25 is not None: indices.append(aqi_from_concentration(pm25,"pm2_5"))
        if pm10 is not None: indices.append(aqi_from_concentration(pm10,"pm10"))
        if not indices: raise ValueError("Official portal returned no usable measurements")
        aqi = max(indices)
    return {"us_aqi": round(aqi), "pm2_5": round(pm25,1) if pm25 is not None else None,
            "pm10": round(pm10,1) if pm10 is not None else None, "station": "میانگین ایستگاه‌های تهران" if not city_rows else str(city_rows[0].get("station") or "میانگین تهران"),
            "station_rows_used": len(selected)}

def fetch_official():
    errors = []
    for url in OFFICIAL_SOURCES:
        for attempt in range(2):
            try:
                req = Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; TEHRAN-AIR/2.0)","Accept":"text/html,application/xhtml+xml","Accept-Language":"fa,en;q=0.8"})
                with urlopen(req, timeout=18) as response:
                    raw = response.read()
                try: html = raw.decode("utf-8-sig")
                except UnicodeDecodeError: html = raw.decode("cp1256", errors="replace")
                values = parse_official_tables(html)
                return values, url
            except (HTTPError, URLError, TimeoutError, ValueError) as exc:
                errors.append(f"{url}: {exc}")
                if attempt == 0: time.sleep(1)
    raise RuntimeError("Official Tehran sources unavailable: " + " | ".join(errors[-3:]))

def fetch_model_fallback():
    query = urlencode({"latitude":"35.6892","longitude":"51.3890","current":"us_aqi,pm2_5,pm10","timezone":"Asia/Tehran"})
    req = Request(OPEN_METEO_URL+"?"+query, headers={"User-Agent":"TEHRAN-AIR-MANSOURI-GAME/2.0","Accept":"application/json"})
    with urlopen(req, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    current = payload.get("current") or {}
    aqi = current.get("us_aqi")
    if isinstance(aqi, bool) or not isinstance(aqi, (int,float)) or not 0 <= aqi <= 500:
        raise RuntimeError("Open-Meteo fallback returned no valid AQI")
    return {"us_aqi":round(aqi),"pm2_5":current.get("pm2_5"),"pm10":current.get("pm10"),
            "station":"برآورد مدل شبکه‌ای؛ نه اندازه‌گیری ایستگاهی","station_rows_used":0,
            "observed_at":current.get("time")}, "https://air-quality-api.open-meteo.com/"

def main():
    source = "Tehran Air Quality Control Company (official station data)"
    source_url = "https://airnow.tehran.ir/"
    try:
        values, source_url = fetch_official()
    except Exception as official_error:
        print("Official source unavailable; using explicitly labelled model fallback:", official_error)
        values, source_url = fetch_model_fallback()
        source = "Open-Meteo Air Quality API (model fallback; not station measurements)"
    now = datetime.now(timezone.utc)
    local = now.astimezone(ZoneInfo("Asia/Tehran"))
    observed = values.get("observed_at") or local.isoformat()
    if observed and "T" not in observed and "+" not in observed: observed = observed.replace(" ","T")+"+03:30"
    document = {"source":source,"sourceUrl":source_url,"status":"ok","city":"Tehran","timezone":"Asia/Tehran",
        "fetchedAt":now.isoformat(),"fetchedAtTehran":local.isoformat(),
        "data":{"current":{"time":observed,"us_aqi":values["us_aqi"],"pm2_5":values["pm2_5"],"pm10":values["pm10"]}},
        "details":{"station":values["station"],"stationRowsUsed":values["station_rows_used"]}}
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=OUTPUT.parent,delete=False) as handle:
        json.dump(document,handle,ensure_ascii=False,indent=2); handle.write("\n"); temp=Path(handle.name)
    temp.replace(OUTPUT)
    print("Published Tehran AQI:",source,"AQI=",values["us_aqi"],"PM2.5=",values["pm2_5"],"PM10=",values["pm10"],"sourceUrl=",source_url,"fetchedAt=",now.isoformat())

if __name__ == "__main__": main()
