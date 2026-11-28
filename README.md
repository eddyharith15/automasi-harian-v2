# 📋 Automasi Harian v2

Sistem automasi harian yang menghantar **Taklimat Pagi** ke Telegram setiap jam 7:00 pagi MYT.

## 📡 Sumber Data

| Data | Sumber | Parameter |
|------|--------|-----------|
| Waktu Solat | [e-Solat JAKIM](https://www.e-solat.gov.my/) | Zon `NGS02` (Nilai, N. Sembilan) |
| Ramalan Cuaca | [Open-Meteo](https://open-meteo.com/) | Lat `2.815`, Lon `101.797` |

## 🚀 Cara Guna

### Jalankan Secara Manual

```bash
export TELEGRAM_TOKEN="your_bot_token"
export TELEGRAM_CHAT_ID="your_chat_id"
python main.py
```

### Automatik via GitHub Actions

Workflow berjalan setiap hari pada **7:00 AM MYT** (23:00 UTC).

Tetapkan secrets di repo GitHub:
- `TELEGRAM_TOKEN` — Token bot Telegram anda
- `TELEGRAM_CHAT_ID` — ID chat penerima

## 📁 Struktur Projek

```
automasi-harian-v2/
├── main.py                              # Skrip utama
├── .github/workflows/daily-briefing.yml # Workflow GitHub Actions
├── .gitignore
└── README.md
```

## 🛡️ Keselamatan

- Token Telegram disimpan sebagai GitHub Secrets
- `.strip()` digunakan untuk membersihkan input
- Token tidak dicetak dalam log

## 📄 Lesen

MIT
