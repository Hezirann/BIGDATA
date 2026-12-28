"""Transform ETL sepenuhnya dengan pandas."""
import numpy as np
import pandas as pd
from common import config

RENAME = {"date_time": "date_time", "maxtempC": "max_temp_c", "mintempC": "min_temp_c",
          "totalSnow_cm": "total_snow_cm", "sunHour": "sun_hour", "uvIndex": "uv_index_daily",
          "uvIndex.1": "uv_index_hourly", "moon_illumination": "moon_illumination",
          "moonrise": "moonrise", "moonset": "moonset", "sunrise": "sunrise", "sunset": "sunset",
          "DewPointC": "dew_point_c", "FeelsLikeC": "feels_like_c", "HeatIndexC": "heat_index_c",
          "WindChillC": "wind_chill_c", "WindGustKmph": "wind_gust_kmph", "cloudcover": "cloud_cover_pct",
          "humidity": "humidity_pct", "precipMM": "precip_mm", "pressure": "pressure_mb",
          "tempC": "temp_c", "visibility": "visibility_km", "winddirDegree": "wind_dir_degree",
          "windspeedKmph": "wind_speed_kmph"}
NUMERIC = [v for v in RENAME.values() if v not in ("date_time", "moonrise", "moonset", "sunrise", "sunset")]
CAP_COLS = ["temp_c", "pressure_mb", "wind_speed_kmph", "wind_gust_kmph"]
# Min-max memakai batas tetap agar hasil antar-batch konsisten
NORM = {"temp_c": ("temp_c_norm", -10, 60), "humidity_pct": ("humidity_norm", 0, 100),
        "wind_speed_kmph": ("wind_speed_norm", 0, 150)}
SEASON = {1: "Winter", 2: "Winter", 3: "Summer", 4: "Summer", 5: "Summer", 6: "Monsoon", 7: "Monsoon",
          8: "Monsoon", 9: "Monsoon", 10: "Post-Monsoon", 11: "Post-Monsoon", 12: "Post-Monsoon"}


def standardize(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """snake_case, tipe data konsisten, tanggal ISO (waktu lokal Asia/Kolkata)."""
    parts = []
    for f in frames:
        d = f.rename(columns=RENAME)
        d["city_name"] = config.city_from_filename(f.attrs["source_file"])
        parts.append(d)
    df = pd.concat(parts, ignore_index=True)
    df["date_time"] = pd.to_datetime(df["date_time"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
    for c in NUMERIC:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    """PK = (city_name, date_time). Baris yang paling akhir masuk dipertahankan."""
    df = df.dropna(subset=["date_time"])
    return df.drop_duplicates(subset=["city_name", "date_time"], keep="last")


def impute(df: pd.DataFrame) -> pd.DataFrame:
    """Numerik: interpolasi waktu per kota (deret per jam). Teks: 'unknown'."""
    df = df.sort_values(["city_name", "date_time"]).reset_index(drop=True)
    df["is_imputed"] = df[NUMERIC].isna().any(axis=1)
    for c in NUMERIC:
        if df[c].isna().any():
            df[c] = df.groupby("city_name")[c].transform(
                lambda s: s.interpolate(limit_direction="both"))
            df[c] = df[c].fillna(df[c].median())
    for c in ("moonrise", "moonset", "sunrise", "sunset"):
        df[c] = df[c].fillna("unknown")
    return df


def cap_outliers(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """IQR per kota, winsorizing. Curah hujan TIDAK di-cap (hujan lebat adalah kejadian nyata)."""
    df = df.copy()
    flag = np.zeros(len(df), dtype=bool)
    stats = {}
    for c in CAP_COLS:
        g = df.groupby("city_name")[c]
        q1, q3 = g.transform("quantile", 0.25), g.transform("quantile", 0.75)
        lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        out = ((df[c] < lo) | (df[c] > hi)).to_numpy()
        stats[c] = int(out.sum())
        flag |= out
        df[c] = df[c].clip(lo, hi)
    df["is_outlier"] = flag
    return df, stats


def cities_from_source2(countries: pd.DataFrame) -> pd.DataFrame:
    states = countries.loc[countries["iso2"] == "IN", "states"].iloc[0]
    rows = [{"city_name": c["name"], "state_name": s["name"], "state_code": s.get("iso2"),
             "latitude": float(c["latitude"]), "longitude": float(c["longitude"]),
             "timezone": c.get("timezone") or "Asia/Kolkata", "source2_city_id": c["id"]}
            for s in states for c in s["cities"]]
    return (pd.DataFrame(rows).sort_values("source2_city_id")
            .drop_duplicates("city_name", keep="first"))


def enrich(df: pd.DataFrame, cities: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """LEFT JOIN pada city_name, lalu rekayasa fitur."""
    before = len(df)
    df = df.merge(cities, on="city_name", how="left", validate="many_to_one")
    unmatched = int(df["source2_city_id"].isna().sum())
    df["state_name"] = df["state_name"].fillna("Unknown")
    t = df["date_time"]
    df["full_date"] = t.dt.date
    df["date_id"] = t.dt.year * 10000 + t.dt.month * 100 + t.dt.day
    df["year"], df["quarter"], df["month"], df["day"] = t.dt.year, t.dt.quarter, t.dt.month, t.dt.day
    df["day_of_week"] = t.dt.dayofweek + 1
    df["is_weekend"] = df["day_of_week"] >= 6
    df["season"] = df["month"].map(SEASON)
    for name, col in (("Winter", "season_winter"), ("Summer", "season_summer"),
                      ("Monsoon", "season_monsoon"), ("Post-Monsoon", "season_post_monsoon")):
        df[col] = (df["season"] == name).astype("int8")
    df["hour"] = df["time_id"] = t.dt.hour
    df["day_part"] = np.select([df.hour < 6, df.hour < 12, df.hour < 18],
                               ["Dini hari", "Pagi", "Siang"], "Malam")
    df["temp_range_c"] = df["max_temp_c"] - df["min_temp_c"]
    df["feels_like_diff_c"] = df["feels_like_c"] - df["temp_c"]
    df["daily_precip_mm"] = df.groupby(["city_name", "date_id"])["precip_mm"].transform("sum")
    df["is_rainy"] = df["precip_mm"] > 0
    df["rain_id"] = np.select([df.precip_mm <= 0, df.precip_mm <= 2.5, df.precip_mm <= 7.6], [0, 1, 2], 3)

    def minutes(s: pd.Series) -> pd.Series:
        p = pd.to_datetime(s, format="%I:%M %p", errors="coerce")
        return p.dt.hour * 60 + p.dt.minute

    now = df["hour"] * 60
    df["is_daytime"] = (now >= minutes(df["sunrise"])) & (now <= minutes(df["sunset"]))
    df["is_extreme_heat"] = df["temp_c"] >= 40
    df["comfort_category"] = np.select(
        [df.feels_like_c < 20, df.feels_like_c < 30, df.feels_like_c < 40],
        ["Sejuk", "Nyaman", "Panas"], "Sangat panas")
    for col, (out, lo, hi) in NORM.items():
        df[out] = ((df[col] - lo) / (hi - lo)).clip(0, 1)
    return df, {"rows_before_join": before, "rows_after_join": len(df), "unmatched": unmatched}
