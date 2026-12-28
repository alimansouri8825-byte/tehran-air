#!/usr/bin/env python3
"""Publish Tehran air-quality estimates from the public Open-Meteo CAMS API."""
import json, tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/"data"/"air-quality.json"
SOURCE="Open-Meteo Air Quality API (CAMS global model; not station measurements)"
SOURCE_URL="https://open-meteo.com/en/docs/air-quality-api"
API_URL="https://air-quality-api.open-meteo.com/v1/air-quality"

def main():
    query=urlencode({"latitude":"35.6892","longitude":"51.3890","current":"us_aqi,pm2_5,pm10","timezone":"Asia/Tehran","domains":"cams_global"})
    req=Request(f"{API_URL}?{query}",headers={"User-Agent":"TEHRAN-AIR-MANSOURI-GAME/3.0","Accept":"application/json"})
    with urlopen(req,timeout=30) as response:
        payload=json.loads(response.read().decode("utf-8"))
    current=payload.get("current") or {}
    aqi=current.get("us_aqi")
    if isinstance(aqi,bool) or not isinstance(aqi,(int,float)) or not 0<=aqi<=500:
        raise RuntimeError("Open-Meteo returned no valid US AQI for Tehran")
    def num(key):
        value=current.get(key)
        return round(float(value),1) if isinstance(value,(int,float)) and value>=0 else None
    observed=current.get("time")
    if not observed: raise RuntimeError("Open-Meteo response has no model timestamp")
    now=datetime.now(timezone.utc); local=now.astimezone(ZoneInfo("Asia/Tehran"))
    doc={"source":SOURCE,"sourceUrl":SOURCE_URL,"status":"ok","city":"Tehran","timezone":"Asia/Tehran",
         "fetchedAt":now.isoformat(),"fetchedAtTehran":local.isoformat(),
         "data":{"current":{"time":observed,"us_aqi":round(aqi),"pm2_5":num("pm2_5"),"pm10":num("pm10")}}},
         "details":{"station":"برآورد مدل جهانی CAMS؛ نه اندازه‌گیری ایستگاهی","stationRowsUsed":0,
                    "provider":"Open-Meteo","model":"CAMS global atmospheric composition forecast",
                    "latitude":payload.get("latitude"),"longitude":payload.get("longitude")}}
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=OUTPUT.parent,delete=False) as f:
        json.dump(doc,f,ensure_ascii=False,indent=2); f.write("\n"); tmp=Path(f.name)
    tmp.replace(OUTPUT)
    print("Published Tehran CAMS model estimate:",doc["data"]["current"])
if __name__=="__main__": main()
