
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
from app import pipeline_controller as pc
from common import db

st.set_page_config(page_title="Weather Analytics", page_icon="🌦️", layout="wide")

# Tema visual: navy, teal, biru, dan aksen amber dengan panel yang terpisah.
st.markdown("""
<style>
:root {
  --navy: #10243A;
  --teal: #12B8A6;
  --blue: #3977D5;
  --amber: #F4B544;
  --ink: #172B43;
  --muted: #64748B;
  --panel: #FFFFFF;
}
.stApp {
  background: linear-gradient(135deg, #F3F7FC 0%, #EEF5F8 48%, #F7F8FC 100%);
  color: var(--ink);
}
.block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1500px; }
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #10243A 0%, #173B55 58%, #126B70 120%);
  border-right: 1px solid rgba(255,255,255,.10);
}
[data-testid="stSidebar"] * { color: #F4F8FC; }
[data-testid="stSidebar"] [data-testid="stRadio"] label { padding: 7px 10px; border-radius: 9px; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background: rgba(255,255,255,.12); }
[data-testid="stSidebar"] button { border: 1px solid rgba(255,255,255,.28); border-radius: 10px; }
h1, h2, h3 { color: #153451 !important; letter-spacing: -.025em; }
h1 { font-weight: 800 !important; }
h2, h3 { font-weight: 750 !important; }
/* Setiap kolom menjadi panel terpisah, bukan satu bidang polos. */
div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
  background: rgba(255,255,255,.94);
  border: 1px solid #DCE6F0;
  border-radius: 16px;
  padding: 15px 16px;
  box-shadow: 0 5px 18px rgba(25, 55, 85, .055);
}
/* KPI cards */
div[data-testid="stMetric"] {
  background: linear-gradient(145deg, #FFFFFF 0%, #F1F8FC 100%);
  border: 1px solid #D8E7F1;
  border-left: 4px solid var(--teal);
  border-radius: 13px;
  padding: 13px 15px;
  min-height: 105px;
}
div[data-testid="stMetric"] label { color: #52677D !important; font-weight: 650; }
div[data-testid="stMetric"] [data-testid="stMetricValue"] { color: #123B5A; font-weight: 800; }
/* Panel Streamlit yang memiliki border */
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: #FFFFFF;
  border: 1px solid #DCE6F0;
  border-radius: 16px;
  box-shadow: 0 6px 20px rgba(25, 55, 85, .06);
}
[data-testid="stDataFrame"], [data-testid="stTable"] {
  border: 1px solid #DCE6F0;
  border-radius: 12px;
  overflow: hidden;
}
[data-testid="stAlert"] { border-radius: 12px; }
.stButton > button, [data-testid="stDownloadButton"] button {
  border-radius: 10px; font-weight: 700; border: 0;
  background: linear-gradient(100deg, #087F8C, #16A394);
  color: white;
}
.stButton > button:hover, [data-testid="stDownloadButton"] button:hover {
  background: linear-gradient(100deg, #086B78, #0D897D); color: white;
  border: 0;
}
[data-testid="stFileUploader"] section {
  background: #F6FAFD; border: 1px dashed #80A9C4; border-radius: 14px;
}
hr { border-color: #D9E4EE; }
[data-testid="stCaptionContainer"] { color: #647A90; }
</style>
""", unsafe_allow_html=True)


def query(sql: str, params=None) -> pd.DataFrame:
    with db.connect() as conn:
        cur = conn.execute(sql, params)
        rows = cur.fetchall()
        cols = [c.name for c in cur.description] if cur.description else []
    return pd.DataFrame(rows, columns=cols)


def fmt_num(value) -> str:
    return f"{int(value or 0):,}".replace(",", ".")


def load_weather(pipeline: str) -> pd.DataFrame:
    view = "etl.v_dashboard" if pipeline == "ETL" else "elt_mart.v_dashboard"
    return query(f"""SELECT city_name, date_time, full_date, year, month, season,
        temp_c, feels_like_c, humidity_pct, precip_mm, wind_speed_kmph,
        is_rainy, is_extreme_heat, rain_category, comfort_category
        FROM {view} ORDER BY date_time""")


def apply_filters(df: pd.DataFrame, key: str) -> pd.DataFrame:
    if df.empty:
        return df
    df = df.copy()
    df["date_time"] = pd.to_datetime(df["date_time"])
    min_date, max_date = df["date_time"].min().date(), df["date_time"].max().date()
    c1, c2, c3 = st.columns([1.5, 1, 1])
    with c1:
        date_range = st.date_input("Rentang tanggal", value=(min_date, max_date), min_value=min_date,
                                   max_value=max_date, key=f"date_{key}")
    with c2:
        cities = sorted(df.city_name.dropna().unique().tolist())
        selected_cities = st.multiselect("Kota", cities, default=cities, key=f"city_{key}")
    with c3:
        years = sorted(df.year.dropna().astype(int).unique().tolist())
        selected_years = st.multiselect("Tahun", years, default=years, key=f"year_{key}")
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start, end = date_range
        df = df[df.date_time.dt.date.between(start, end)]
    if selected_cities:
        df = df[df.city_name.isin(selected_cities)]
    else:
        df = df.iloc[0:0]
    if selected_years:
        df = df[df.year.isin(selected_years)]
    else:
        df = df.iloc[0:0]
    return df


def render_weather_dashboard(pipeline: str):
    st.subheader(f"Dashboard {pipeline}")
    try:
        raw = load_weather(pipeline)
        if raw.empty:
            st.warning(f"Data {pipeline} belum tersedia di warehouse.")
            return
        view = apply_filters(raw, pipeline.lower())
        if view.empty:
            st.info("Tidak ada data untuk filter yang dipilih.")
            return
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Jumlah observasi", fmt_num(len(view)))
        k2.metric("Suhu rata-rata", f"{view.temp_c.mean():.2f} °C")
        k3.metric("Kelembapan rata-rata", f"{view.humidity_pct.mean():.2f}%")
        k4.metric("Total curah hujan", f"{view.precip_mm.sum():,.1f} mm")
        k5.metric("Jam hujan", fmt_num(view.is_rainy.fillna(False).astype(bool).sum()))
        st.divider()
        g1, g2 = st.columns(2)
        with g1:
            st.markdown("#### Tren suhu rata-rata")
            granularity = st.radio("Granularitas", ["Harian", "Bulanan"], horizontal=True, key=f"gran_{pipeline}")
            view["periode"] = view.date_time.dt.to_period("D" if granularity == "Harian" else "M").astype(str)
            trend = view.groupby("periode", as_index=False).temp_c.mean().rename(columns={"temp_c": "Suhu (°C)"})
            st.line_chart(trend.set_index("periode"), use_container_width=True)
        with g2:
            st.markdown("#### Perbandingan suhu rata-rata per kota")
            city_temp = view.groupby("city_name", as_index=False).temp_c.mean().sort_values("temp_c", ascending=False)
            st.bar_chart(city_temp.set_index("city_name"), use_container_width=True)
        g3, g4 = st.columns(2)
        with g3:
            st.markdown("#### Distribusi suhu")
            hist = view["temp_c"].dropna()
            if len(hist):
                bins = pd.cut(hist, bins=12)
                counts = bins.value_counts(sort=False)
                hist_df = pd.DataFrame({"Rentang suhu": counts.index.astype(str), "Jumlah": counts.values})
                st.bar_chart(hist_df.set_index("Rentang suhu"), use_container_width=True)
        with g4:
            st.markdown("#### Sebaran suhu per kota (boxplot)")
            box = view[["city_name", "temp_c"]].dropna()
            spec = {
                "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
                "data": {"values": box.to_dict(orient="records")},
                "mark": {"type": "boxplot", "extent": 1.5},
                "encoding": {
                    "x": {"field": "city_name", "type": "nominal", "title": "Kota", "sort": "-y"},
                    "y": {"field": "temp_c", "type": "quantitative", "title": "Suhu (°C)"},
                    "color": {"field": "city_name", "type": "nominal", "legend": None},
                },
                "width": "container", "height": 300,
            }
            st.vega_lite_chart(spec, use_container_width=True)
        g5, g6 = st.columns(2)
        with g5:
            st.markdown("#### Curah hujan total per kota")
            rain = view.groupby("city_name", as_index=False).precip_mm.sum().sort_values("precip_mm", ascending=False)
            st.bar_chart(rain.set_index("city_name"), use_container_width=True)
        with g6:
            st.markdown("#### Komposisi kategori hujan")
            rain_cat = view.rain_category.fillna("Tidak diketahui").value_counts().rename_axis("Kategori").to_frame("Jumlah")
            st.bar_chart(rain_cat, use_container_width=True)
        st.markdown("#### Ringkasan per kota")
        summary = view.groupby("city_name").agg(
            observasi=("temp_c", "size"), suhu_rata2=("temp_c", "mean"),
            suhu_maks=("temp_c", "max"), kelembapan_rata2=("humidity_pct", "mean"),
            curah_hujan_mm=("precip_mm", "sum"), kecepatan_angin=("wind_speed_kmph", "mean"),
        ).reset_index()
        st.dataframe(summary.round(2), use_container_width=True, hide_index=True)
        hottest = view.groupby("city_name").temp_c.mean().idxmax()
        wettest = view.groupby("city_name").precip_mm.sum().idxmax()
        st.info(f"**Insight:** {hottest} memiliki suhu rata-rata tertinggi pada filter ini; "
                f"{wettest} memiliki akumulasi curah hujan tertinggi.")
    except Exception as exc:
        st.error(f"Gagal memuat dashboard {pipeline}. Periksa view dan koneksi database.")
        st.exception(exc)


# Inisialisasi schema metadata dan view sesuai proyek.
try:
    db.init_database()
except Exception as exc:
    st.error("Tidak dapat menginisialisasi database. Periksa DATABASE_URL / Streamlit Secrets.")
    st.exception(exc)
    st.stop()

st.title("🌦️ Weather Analytics")
st.markdown("<div style='height:5px;width:110px;background:linear-gradient(90deg,#12B8A6,#3977D5,#F4B544);border-radius:8px;margin:-5px 0 10px 0;'></div>", unsafe_allow_html=True)
st.caption("Analisis cuaca 8 kota di India · PostgreSQL · Perbandingan ETL dan ELT")

with st.sidebar:
    st.header("Navigasi")
    page = st.radio("Halaman", ["Overview", "Dashboard ETL", "Dashboard ELT", "Perbandingan",
                                  "Kualitas Data & Pipeline", "Upload & Processing", "Riwayat & Log"])
    if st.button("🔄 Refresh data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    st.caption("Sumber: Neon PostgreSQL")

if page == "Overview":
    st.subheader("Ringkasan Eksekutif")
    try:
        etl = query("SELECT COUNT(*) n, COUNT(DISTINCT city_name) cities, AVG(temp_c) avg_temp FROM etl.v_dashboard")
        elt = query("SELECT COUNT(*) n, COUNT(DISTINCT city_name) cities, AVG(temp_c) avg_temp FROM elt_mart.v_dashboard")
        a, b, c, d = st.columns(4)
        a.metric("Observasi ETL", fmt_num(etl.iloc[0].n))
        b.metric("Observasi ELT", fmt_num(elt.iloc[0].n))
        c.metric("Kota tercakup", fmt_num(etl.iloc[0].cities))
        d.metric("Suhu rata-rata ETL", f"{etl.iloc[0].avg_temp:.2f} °C" if pd.notna(etl.iloc[0].avg_temp) else "—")
        st.divider()
        st.markdown("#### Status pipeline terbaru")
        runs = query("""SELECT pipeline, status, rows_in, rows_out, total_s, peak_python_mb, started_at
                        FROM meta.v_latest_run ORDER BY pipeline""")
        st.dataframe(runs, use_container_width=True, hide_index=True)
        st.markdown("#### Tren suhu gabungan")
        trend = query("""SELECT full_date, AVG(temp_c) AS avg_temp_c FROM etl.v_dashboard
                        GROUP BY full_date ORDER BY full_date""")
        if not trend.empty:
            st.line_chart(trend.set_index("full_date"), use_container_width=True)
    except Exception as exc:
        st.error("Data ringkasan belum bisa dibaca.")
        st.exception(exc)

elif page == "Dashboard ETL":
    render_weather_dashboard("ETL")

elif page == "Dashboard ELT":
    render_weather_dashboard("ELT")

elif page == "Perbandingan":
    st.subheader("Perbandingan Kinerja ETL vs ELT")
    try:
        latest = query("""SELECT pipeline, extract_s, transform_s, load_s, total_s, peak_python_mb,
                               peak_postgres_mb, rows_in, rows_out, started_at
                        FROM meta.v_latest_run ORDER BY pipeline""")
        if not latest.empty:
            st.markdown("#### Hasil eksekusi pipeline terakhir")
            st.dataframe(latest, use_container_width=True, hide_index=True)
            x, y = st.columns(2)
            with x:
                st.markdown("**Waktu proses total (detik)**")
                st.bar_chart(latest.set_index("pipeline")[["total_s"]], use_container_width=True)
            with y:
                st.markdown("**Memori Python puncak (MB)**")
                st.bar_chart(latest.set_index("pipeline")[["peak_python_mb"]], use_container_width=True)
        exp = query("SELECT * FROM meta.v_experiment_summary ORDER BY fraction, pipeline")
        st.markdown("#### Hasil eksperimen bertingkat 25%–100%")
        if exp.empty:
            st.info("Belum ada data eksperimen pada meta.experiment_result. Tabel di atas menampilkan run deployment terakhir.")
        else:
            st.dataframe(exp, use_container_width=True, hide_index=True)
            if "fraction" in exp and "total_s" in exp:
                st.markdown("**Skalabilitas: waktu total berdasarkan fraksi data**")
                st.line_chart(exp.pivot(index="fraction", columns="pipeline", values="total_s"), use_container_width=True)
            if "storage_mb" in exp:
                st.markdown("**Ukuran penyimpanan berdasarkan fraksi data**")
                st.line_chart(exp.pivot(index="fraction", columns="pipeline", values="storage_mb"), use_container_width=True)
    except Exception as exc:
        st.error("Data perbandingan belum dapat dibaca.")
        st.exception(exc)

elif page == "Kualitas Data & Pipeline":
    st.subheader("Kualitas Data dan Pipeline")
    try:
        quality = query("""SELECT pipeline, phase, rule, violations, status, detail, checked_at
                          FROM meta.validation_result ORDER BY checked_at DESC LIMIT 100""")
        if quality.empty:
            st.info("Belum ada hasil validasi.")
        else:
            passed = int((quality.status.astype(str).str.upper() == "PASS").sum())
            failed = int((quality.status.astype(str).str.upper() == "FAIL").sum())
            a, b, c = st.columns(3)
            a.metric("Pemeriksaan ditampilkan", fmt_num(len(quality)))
            b.metric("PASS", fmt_num(passed))
            c.metric("FAIL", fmt_num(failed))
            st.dataframe(quality, use_container_width=True, hide_index=True)
        st.markdown("#### Jumlah baris per tabel utama")
        counts = []
        for label, table in [("ETL fact", "etl.fact_weather"), ("ELT raw", "raw.source1_weather"),
                             ("ELT staging", "staging.weather_clean"), ("ELT mart", "elt_mart.weather_hourly")]:
            try:
                counts.append({"Tabel": label, "Jumlah baris": int(query(f"SELECT COUNT(*) n FROM {table}").iloc[0].n)})
            except Exception:
                counts.append({"Tabel": label, "Jumlah baris": None})
        st.dataframe(pd.DataFrame(counts), use_container_width=True, hide_index=True)
        storage = query("SELECT pipeline, schema_name, table_name, size_mb FROM meta.v_storage ORDER BY pipeline, size_mb DESC")
        if not storage.empty:
            st.markdown("#### Ukuran penyimpanan warehouse")
            st.dataframe(storage, use_container_width=True, hide_index=True)
    except Exception as exc:
        st.error("Informasi kualitas data belum dapat dibaca.")
        st.exception(exc)

elif page == "Upload & Processing":
    st.subheader("Upload Data dan Jalankan Pipeline")
    st.write("Unggah CSV cuaca dengan struktur sumber pertama (25 kolom). Nama file diawali nama kota, misalnya `delhi_2020.csv`.")
    files = st.file_uploader("Pilih satu atau beberapa CSV", type=["csv"], accept_multiple_files=True)
    choice = st.radio("Pipeline", ["ETL", "ELT", "Keduanya (berurutan)"], horizontal=True)
    if st.button("▶ Jalankan pipeline", type="primary", disabled=not files):
        paths, errors = [], []
        with st.spinner("Memvalidasi file..."):
            for file in files:
                path = pc.save_upload(file.name, file.getvalue())
                errors.extend([f"{file.name}: {msg}" for msg in pc.validate_upload(path)])
                paths.append(path)
        if errors:
            st.error("Upload ditolak:\n\n" + "\n".join(errors))
        else:
            for pipeline in (["ETL", "ELT"] if choice.startswith("Keduanya") else [choice]):
                with st.status(f"Menjalankan {pipeline}...", expanded=True) as status:
                    def show(event):
                        if event.get("status") != "RUNNING":
                            rows = "" if event.get("rows") is None else f" · {fmt_num(event['rows'])} baris"
                            st.write(f"{event.get('status')} · {event.get('stage')}{rows} · {event.get('duration_s') or 0:.2f} detik")
                    result = pc.run(pipeline, paths, show)
                    ok = result.get("status") == "SUCCESS"
                    status.update(label=f"{pipeline}: {result.get('status')}", state="complete" if ok else "error")
                if ok:
                    st.success(f"Batch {result['batch_id']} berhasil.")
                    a, b, c = st.columns(3)
                    a.metric("Baris masuk", fmt_num(result.get("rows_in")))
                    b.metric("Baris keluar", fmt_num(result.get("rows_out")))
                    c.metric("Waktu total", f"{result.get('total_s', 0):.2f} detik")
                else:
                    st.error(result.get("message", "Pipeline gagal."))

elif page == "Riwayat & Log":
    st.subheader("Riwayat Eksekusi dan Log")
    try:
        runs = query("SELECT * FROM meta.pipeline_run ORDER BY started_at DESC LIMIT 100")
        if runs.empty:
            st.info("Belum ada riwayat pipeline.")
        else:
            st.dataframe(runs, use_container_width=True, hide_index=True)
            batch = st.selectbox("Pilih batch", runs.batch_id.tolist())
            st.markdown("#### Detail tahapan")
            logs = query("SELECT * FROM meta.stage_log WHERE batch_id=%s ORDER BY log_id", (batch,))
            st.dataframe(logs, use_container_width=True, hide_index=True)
            st.markdown("#### Validasi batch")
            validation = query("""SELECT phase, rule, violations, status, detail
                                FROM meta.validation_result WHERE batch_id=%s ORDER BY phase DESC, rule""", (batch,))
            st.dataframe(validation, use_container_width=True, hide_index=True)
    except Exception as exc:
        st.error("Riwayat pipeline belum dapat dibaca.")
        st.exception(exc)
