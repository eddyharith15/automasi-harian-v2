#!/usr/bin/env python3
"""
Taklimat Pagi — Automasi Harian
================================
Skrip ini mengambil data harian sebenar dan menghantar ringkasan ke Telegram.

Sumber data:
  1. Waktu Solat  — API e-Solat JAKIM (zon NGS02, Nilai, Negeri Sembilan)
  2. Ramalan Cuaca — Open-Meteo (lat 2.815, lon 101.797)

Pemboleh ubah persekitaran yang diperlukan:
  TELEGRAM_TOKEN   — Token bot Telegram
  TELEGRAM_CHAT_ID — ID chat Telegram penerima
"""

import json
import os
import sys
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta

# ─── Konfigurasi ────────────────────────────────────────────────────
ZONA_SOLAT = "NGS02"               # Nilai, Negeri Sembilan
LATITUD    = 2.815
LONGITUD   = 101.797
MYT        = timezone(timedelta(hours=8))  # Malaysia Time UTC+8


# ─── Fungsi Bantuan ─────────────────────────────────────────────────

def http_get_json(url: str) -> dict:
    """Buat HTTP GET dan pulangkan respons JSON."""
    req = urllib.request.Request(url, headers={"User-Agent": "AutomasiHarian/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def ambil_waktu_solat() -> dict | None:
    """Ambil waktu solat hari ini dari API e-Solat JAKIM."""
    try:
        url = (
            "https://www.e-solat.gov.my/index.php"
            f"?r=esolatApi/takwimsolat&period=today&zone={ZONA_SOLAT}"
        )
        data = http_get_json(url)

        # API e-Solat memulangkan senarai dalam 'prayerTime'
        if data.get("status") == "OK!" and data.get("prayerTime"):
            solat = data["prayerTime"][0]
            return {
                "Imsak":   solat.get("imsak",   "-"),
                "Subuh":   solat.get("fajr",    "-"),
                "Syuruk":  solat.get("syuruk",  "-"),
                "Zohor":   solat.get("dhuhr",   "-"),
                "Asar":    solat.get("asr",     "-"),
                "Maghrib": solat.get("maghrib", "-"),
                "Isyak":   solat.get("isha",    "-"),
            }
        print(f"⚠️  Respons e-Solat tidak dijangka: {data.get('status', 'UNKNOWN')}")
        return None
    except Exception as e:
        print(f"⚠️  Gagal ambil waktu solat: {e}")
        return None


def ambil_ramalan_cuaca() -> dict | None:
    """Ambil ramalan cuaca harian dari Open-Meteo."""
    try:
        params = urllib.parse.urlencode({
            "latitude":       LATITUD,
            "longitude":      LONGITUD,
            "daily":          "temperature_2m_max,temperature_2m_min,precipitation_sum,"
                              "windspeed_10m_max,weathercode",
            "current_weather": "true",
            "timezone":       "Asia/Kuala_Lumpur",
            "forecast_days":  1,
        })
        url = f"https://api.open-meteo.com/v1/forecast?{params}"
        data = http_get_json(url)

        cuaca_semasa = data.get("current_weather", {})
        harian = data.get("daily", {})

        return {
            "suhu_semasa":  cuaca_semasa.get("temperature", "-"),
            "angin_semasa": cuaca_semasa.get("windspeed", "-"),
            "kod_cuaca":    cuaca_semasa.get("weathercode", -1),
            "suhu_max":     harian.get("temperature_2m_max", ["-"])[0],
            "suhu_min":     harian.get("temperature_2m_min", ["-"])[0],
            "hujan":        harian.get("precipitation_sum", [0])[0],
            "angin_max":    harian.get("windspeed_10m_max", ["-"])[0],
        }
    except Exception as e:
        print(f"⚠️  Gagal ambil ramalan cuaca: {e}")
        return None


def tafsir_kod_cuaca(kod: int) -> str:
    """Tafsirkan kod cuaca WMO kepada deskripsi ringkas."""
    peta = {
        0: "☀️ Cerah",
        1: "🌤️ Sebahagian cerah",
        2: "⛅ Berawan separa",
        3: "☁️ Mendung",
        45: "🌫️ Berkabut",
        48: "🌫️ Berkabut tebal",
        51: "🌦️ Renyai ringan",
        53: "🌦️ Renyai sederhana",
        55: "🌧️ Renyai lebat",
        61: "🌧️ Hujan ringan",
        63: "🌧️ Hujan sederhana",
        65: "🌧️ Hujan lebat",
        80: "🌦️ Hujan seketika",
        81: "🌧️ Hujan seketika sederhana",
        82: "⛈️ Hujan seketika lebat",
        95: "⛈️ Ribut petir",
        96: "⛈️ Ribut petir & hujan batu",
        99: "⛈️ Ribut petir & hujan batu lebat",
    }
    return peta.get(kod, f"🌈 Kod {kod}")


def bina_mesej(solat: dict | None, cuaca: dict | None) -> str:
    """Susun mesej 'Taklimat Pagi' yang kemas."""
    sekarang = datetime.now(MYT)
    tarikh = sekarang.strftime("%A, %d %B %Y")
    masa = sekarang.strftime("%I:%M %p")

    baris = []
    baris.append("╔══════════════════════════════╗")
    baris.append("║     📋 TAKLIMAT PAGI         ║")
    baris.append("╚══════════════════════════════╝")
    baris.append("")
    baris.append(f"📅 {tarikh}")
    baris.append(f"🕐 Dijana pada {masa} MYT")
    baris.append(f"📍 Nilai, Negeri Sembilan")
    baris.append("")

    # ── Waktu Solat ──
    baris.append("🕌 ── WAKTU SOLAT (Zon NGS02) ──")
    baris.append("")
    if solat:
        for nama, waktu in solat.items():
            baris.append(f"   🔹 {nama:<8} :  {waktu}")
    else:
        baris.append("   ⚠️ Data waktu solat tidak tersedia.")
    baris.append("")

    # ── Ramalan Cuaca ──
    baris.append("🌤️ ── RAMALAN CUACA ──")
    baris.append("")
    if cuaca:
        keadaan = tafsir_kod_cuaca(cuaca["kod_cuaca"])
        baris.append(f"   Keadaan   : {keadaan}")
        baris.append(f"   Suhu      : {cuaca['suhu_semasa']}°C (↓{cuaca['suhu_min']}° ↑{cuaca['suhu_max']}°)")
        baris.append(f"   Hujan     : {cuaca['hujan']} mm")
        baris.append(f"   Angin     : {cuaca['angin_semasa']} km/j (maks {cuaca['angin_max']} km/j)")
    else:
        baris.append("   ⚠️ Data cuaca tidak tersedia.")
    baris.append("")

    baris.append("─" * 32)
    baris.append("🤖 Dijana oleh Automasi Harian v2")

    return "\n".join(baris)


def hantar_telegram(mesej: str) -> bool:
    """Hantar mesej ke Telegram melalui Bot API."""
    token = os.environ.get("TELEGRAM_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

    if not token or not chat_id:
        print("❌ TELEGRAM_TOKEN atau TELEGRAM_CHAT_ID tidak ditetapkan.")
        return False

    # Jangan cetak token dalam log
    print(f"📤 Menghantar ke Telegram (chat: {chat_id[:4]}****) ...")

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": mesej,
        "parse_mode": "HTML",
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "AutomasiHarian/1.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            hasil = json.loads(resp.read().decode("utf-8"))
            if hasil.get("ok"):
                print("✅ Mesej berjaya dihantar!")
                return True
            else:
                print(f"❌ Telegram API ralat: {hasil}")
                return False
    except Exception as e:
        print(f"❌ Gagal hantar ke Telegram: {e}")
        return False


# ─── Utama ───────────────────────────────────────────────────────────

def main():
    print("🚀 Memulakan Taklimat Pagi ...\n")

    solat = ambil_waktu_solat()
    cuaca = ambil_ramalan_cuaca()
    mesej = bina_mesej(solat, cuaca)

    print("─" * 40)
    print(mesej)
    print("─" * 40)
    print()

    berjaya = hantar_telegram(mesej)
    sys.exit(0 if berjaya else 1)


if __name__ == "__main__":
    main()
