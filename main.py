#!/usr/bin/env python3
"""Taklimat pagi peribadi Eddy, menggunakan JAKIM dan Open-Meteo."""
import argparse
import json
import math
import os
import sys
import time
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta
from html import escape

MYT = timezone(timedelta(hours=8))
ZONE = "NGS02"
LAT, LON = 2.815, 101.797
DAYS = ("Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad")
MONTHS = ("Januari", "Februari", "Mac", "April", "Mei", "Jun", "Julai",
          "Ogos", "September", "Oktober", "November", "Disember")
PRAYERS = (("Imsak", "imsak"), ("Subuh", "fajr"), ("Syuruk", "syuruk"),
           ("Zohor", "dhuhr"), ("Asar", "asr"), ("Maghrib", "maghrib"), ("Isyak", "isha"))
WEATHER = {0:"☀️ Cerah", 1:"🌤️ Kebanyakannya cerah", 2:"⛅ Separa berawan",
           3:"☁️ Mendung", 45:"🌫️ Kabus", 48:"🌫️ Kabus", 51:"🌦️ Renyai",
           53:"🌦️ Renyai", 55:"🌧️ Renyai lebat", 61:"🌧️ Hujan ringan",
           63:"🌧️ Hujan sederhana", 65:"🌧️ Hujan lebat", 80:"🌦️ Hujan seketika",
           81:"🌧️ Hujan seketika", 82:"⛈️ Hujan lebat seketika", 95:"⛈️ Ribut petir",
           96:"⛈️ Ribut petir dan hujan batu", 99:"⛈️ Ribut petir dan hujan batu"}


def get_json(url):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent":"AutomasiHarian/3.0"})
            with urllib.request.urlopen(req, timeout=12) as response:
                return json.load(response)
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def prayer_times(today):
    query = urllib.parse.urlencode({"r":"esolatApi/takwimsolat", "period":"month", "zone":ZONE})
    data = get_json("https://www.e-solat.gov.my/index.php?" + query)
    for row in data.get("prayerTime", []):
        try:
            day, month, year = row["date"].split("-")
            aliases = {"mac":"Mar", "mei":"May", "ogo":"Aug", "okt":"Oct", "dis":"Dec"}
            row_date = datetime.strptime(f"{day}-{aliases.get(month.lower(), month)}-{year}", "%d-%b-%Y").date()
            if row_date != today:
                continue
            return {name: datetime.strptime(row[key], "%H:%M:%S").strftime("%H:%M")
                    for name, key in PRAYERS}
        except (KeyError, TypeError, ValueError):
            continue
    raise ValueError("Tiada data solat sah untuk tarikh ini")


def number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return value
    return None


def forecast(today):
    query = urllib.parse.urlencode({"latitude":LAT, "longitude":LON,
        "daily":"temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,wind_speed_10m_max,weather_code",
        "current":"temperature_2m,weather_code", "timezone":"Asia/Kuala_Lumpur", "forecast_days":1})
    data = get_json("https://api.open-meteo.com/v1/forecast?" + query)
    daily = data["daily"]
    i = daily["time"].index(today.isoformat())
    def field(key):
        values = daily.get(key) or []
        return number(values[i]) if len(values) > i else None
    current = data.get("current") or {}
    return {"low":field("temperature_2m_min"), "high":field("temperature_2m_max"),
        "rain":field("precipitation_probability_max"), "mm":field("precipitation_sum"),
        "wind":field("wind_speed_10m_max"), "code":field("weather_code"),
        "current":number(current.get("temperature_2m")) if str(current.get("time","")).startswith(today.isoformat()) else None}


def safe_fetch(fetch, today, label):
    try:
        return fetch(today)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        print(f"{label}: data tidak tersedia ({type(exc).__name__})", file=sys.stderr)
        return None


def fmt(value, unit):
    return f"{value:g}{unit}" if value is not None else "Tidak tersedia"


def build_message(now, prayers, weather):
    date = f"{DAYS[now.weekday()]}, {now.day} {MONTHS[now.month-1]} {now.year}"
    lines = ["🌅 <b>TAKLIMAT PAGI EDDY</b>", f"📅 {date}", "📍 Nilai, Negeri Sembilan",
             "", "🕌 <b>Waktu solat | NGS02</b>"]
    if prayers:
        lines += [f"• {name}: <b>{escape(prayers[name])}</b>" for name, _ in PRAYERS]
    else:
        lines += ["⚠️ Data JAKIM hari ini belum tersedia.",
                  'Semak <a href="https://www.e-solat.gov.my/">e-Solat JAKIM</a>.']
    lines += ["", "🌦️ <b>Ramalan cuaca hari ini</b>"]
    if weather and any(v is not None for v in weather.values()):
        lines += [WEATHER.get(weather["code"], "Keadaan tidak tersedia").replace("&","&amp;"),
                  f"• Suhu sekarang: {fmt(weather['current'], '°C')}",
                  f"• Minimum: {fmt(weather['low'], '°C')} | Maksimum: {fmt(weather['high'], '°C')}",
                  f"• Kebarangkalian hujan tertinggi: {fmt(weather['rain'], '%')}",
                  f"• Jumlah hujan diramal: {fmt(weather['mm'], ' mm')}",
                  f"• Angin maksimum: {fmt(weather['wind'], ' km/j')}"]
        if weather["rain"] is not None and weather["rain"] >= 60:
            lines += ["☔ Bawa payung kalau keluar hari ini."]
    else:
        lines += ["⚠️ Ramalan cuaca hari ini belum tersedia."]
    lines += ["", "✨ Semoga urusan hari ini dipermudahkan.",
              f"<i>Dikemas kini {now:%H:%M} MYT · JAKIM &amp; Open-Meteo</i>"]
    return "\n".join(lines)


def send_telegram(message):
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram secrets tidak lengkap.", file=sys.stderr)
        return False
    payload = json.dumps({"chat_id":chat_id, "text":message, "parse_mode":"HTML",
                          "link_preview_options":{"is_disabled":True}}).encode()
    request = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
              data=payload, headers={"Content-Type":"application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            result = json.load(response)
        if result.get("ok") is True:
            print("Telegram: mesej berjaya dihantar.")
            return True
    except (OSError, ValueError) as exc:
        # Never log exception URLs (which may contain the token), or blindly retry a send.
        print(f"Telegram: penghantaran gagal atau tidak pasti ({type(exc).__name__}).", file=sys.stderr)
        return False
    print("Telegram: API menolak mesej.", file=sys.stderr)
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true", help="Paparkan tanpa menghantar")
    args = parser.parse_args()
    now = datetime.now(MYT)
    prayers = safe_fetch(prayer_times, now.date(), "JAKIM")
    weather = safe_fetch(forecast, now.date(), "Open-Meteo")
    message = build_message(now, prayers, weather)
    if not args.preview:
        from project_monitor import project_lines
        message += "\n\n" + "\n".join(project_lines())
        from quota_report import quota_lines
        message += "\n\n" + "\n".join(quota_lines())
    if args.preview:
        print(message)
        return 0
    return 0 if send_telegram(message) else 1


if __name__ == "__main__":
    sys.exit(main())
