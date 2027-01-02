"""Konfigurasi dan konstanta bersama. Tidak berisi logika transformasi."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

INCOMING = ROOT / "data" / "incoming"
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
LOGS = ROOT / "logs"
SOURCE2_URL = os.getenv(
    "SOURCE2_URL",
    "https://raw.githubusercontent.com/dr5hn/countries-states-cities-database/"
    "master/json/countries%2Bstates%2Bcities.json")

# Header asli file cuaca (uvIndex memang muncul dua kali di sumbernya).
SOURCE1_HEADER = ("date_time,maxtempC,mintempC,totalSnow_cm,sunHour,uvIndex,uvIndex,"
                  "moon_illumination,moonrise,moonset,sunrise,sunset,DewPointC,FeelsLikeC,"
                  "HeatIndexC,WindChillC,WindGustKmph,cloudcover,humidity,precipMM,pressure,"
                  "tempC,visibility,winddirDegree,windspeedKmph").split(",")

# Alias nama file -> nama kota di sumber 2
CITY_ALIAS = {"bombay": "Mumbai", "bengaluru": "Bengaluru", "bangalore": "Bengaluru"}


def database_url() -> str:
    url = os.getenv("DATABASE_URL")

    if not url:
        try:
            import streamlit as st
            url = st.secrets.get("DATABASE_URL")
        except Exception:
            url = None

    if not url:
        raise RuntimeError("DATABASE_URL belum dikonfigurasi.")

    return url

def city_from_filename(name: str) -> str:
    """'data/bombay_2020.csv' -> 'Mumbai'. Nama kota = bagian sebelum '_' pertama."""
    key = Path(name).stem.split("_")[0].strip().lower()
    return CITY_ALIAS.get(key, key.title())
