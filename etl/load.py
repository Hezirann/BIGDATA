"""Load ETL: COPY ke tabel sementara lalu upsert (idempoten)."""
import io, time
import pandas as pd

CITY = ["city_name", "state_name", "state_code", "latitude", "longitude", "timezone", "source2_city_id"]
DATE = ["date_id", "full_date", "year", "quarter", "month", "day", "day_of_week", "is_weekend", "season",
        "season_winter", "season_summer", "season_monsoon", "season_post_monsoon"]
FACT = ["date_id", "time_id", "rain_id", "date_time", "temp_c", "max_temp_c", "min_temp_c", "feels_like_c",
        "heat_index_c", "dew_point_c", "wind_chill_c", "humidity_pct", "pressure_mb", "precip_mm",
        "cloud_cover_pct", "visibility_km", "wind_speed_kmph", "wind_gust_kmph", "wind_dir_degree",
        "sun_hour", "uv_index_daily", "uv_index_hourly", "moon_illumination", "total_snow_cm",
        "temp_range_c", "feels_like_diff_c", "daily_precip_mm", "is_rainy", "is_daytime",
        "is_extreme_heat", "comfort_category", "temp_c_norm", "humidity_norm", "wind_speed_norm",
        "is_outlier", "is_imputed"]
CHUNK = 50_000


def _stage(cur, name: str, like: str, df: pd.DataFrame):
    cols = ",".join(df.columns)
    cur.execute(f"CREATE TEMP TABLE {name} ON COMMIT DROP AS SELECT {cols} FROM {like} LIMIT 0")
    with cur.copy(f"COPY {name}({cols}) FROM STDIN WITH (FORMAT csv)") as cp:
        for i in range(0, len(df), CHUNK):
            buf = io.StringIO()
            df.iloc[i:i + CHUNK].to_csv(buf, index=False, header=False)
            cp.write(buf.getvalue())


def load_star(conn, df: pd.DataFrame, batch_id: str, run=None) -> int:
    """Satu transaksi: gagal di tengah berarti tidak ada yang tersimpan."""
    def log(table, rows, start):
        if run:
            run.log(f"load:{table}", source=table, rows=rows, duration_s=time.perf_counter() - start)

    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext('etl_load'))")
        t = time.perf_counter()
        city = df[CITY].drop_duplicates("city_name").astype({"source2_city_id": "Int64"})
        _stage(cur, "s_city", "etl.dim_city", city)
        cur.execute(f"INSERT INTO etl.dim_city({','.join(CITY)}) SELECT {','.join(CITY)} FROM s_city s "
                    "WHERE NOT EXISTS (SELECT 1 FROM etl.dim_city d WHERE d.city_name=s.city_name)")
        log("dim_city", cur.rowcount, t)

        t = time.perf_counter()
        date = df[DATE].drop_duplicates("date_id")
        _stage(cur, "s_date", "etl.dim_date", date)
        cur.execute("INSERT INTO etl.dim_date SELECT * FROM s_date ON CONFLICT DO NOTHING")
        log("dim_date", cur.rowcount, t)

        t = time.perf_counter()
        hours = df[["time_id", "hour", "day_part"]].drop_duplicates("time_id")
        _stage(cur, "s_time", "etl.dim_time", hours)
        cur.execute("INSERT INTO etl.dim_time SELECT * FROM s_time ON CONFLICT DO NOTHING")
        log("dim_time", cur.rowcount, t)

        t = time.perf_counter()
        cols = ",".join(FACT)
        cur.execute(f"CREATE TEMP TABLE s_fact ON COMMIT DROP AS SELECT city_id,{cols},batch_id "
                    "FROM etl.fact_weather LIMIT 0")
        ids = dict(cur.execute("SELECT city_name, city_id FROM etl.dim_city").fetchall())
        fact = df[FACT].assign(batch_id=batch_id)
        fact.insert(0, "city_id", df["city_name"].map(ids))
        allc = ",".join(fact.columns)
        with cur.copy(f"COPY s_fact({allc}) FROM STDIN WITH (FORMAT csv)") as cp:
            for i in range(0, len(fact), CHUNK):
                buf = io.StringIO()
                fact.iloc[i:i + CHUNK].to_csv(buf, index=False, header=False)
                cp.write(buf.getvalue())
        data_cols = [c for c in FACT if c != "date_time"]
        cur.execute(
            f"INSERT INTO etl.fact_weather AS f ({allc}) SELECT {allc} FROM s_fact "
            "ON CONFLICT (city_id, date_time) DO UPDATE SET "
            + ",".join(f"{c}=excluded.{c}" for c in data_cols + ["batch_id"])
            + f" WHERE ({','.join('f.' + c for c in data_cols)}) IS DISTINCT FROM "
              f"({','.join('excluded.' + c for c in data_cols)})")
        changed = cur.rowcount
        log("fact_weather", changed, t)
    conn.execute("ANALYZE etl.fact_weather")
    conn.commit()
    return changed
