"""Bangun diagram, ERD, data dictionary, profil data, dan grafik dari hasil nyata."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from common import config, db
from etl import extract, transform

DOCS = config.ROOT / "docs"
FIG = DOCS / "figures"
FIG.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE = "#2563a8", "#d97706"


def box(ax, x, y, w, h, text, color="#eaf1fb", fs=9):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05", fc=color, ec="#334155"))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs)


def arrow(ax, a, b):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="->", color="#334155", lw=1.2))


def architecture():
    fig, ax = plt.subplots(figsize=(14, 7)); ax.set_xlim(0, 14); ax.set_ylim(0, 7); ax.axis("off")
    for x, t in ((0.2, "1. Sumber data"), (2.8, "2. Ingestion / Extract"), (5.4, "3. Penyimpanan mentah"),
                 (8.0, "4. Pemrosesan"), (10.6, "5. Data warehouse"), (12.6, "6. Penyajian")):
        ax.text(x, 6.7, t, fontsize=10, weight="bold")
    box(ax, .2, 4.4, 2, 1, "Sumber 1: CSV\ncuaca per jam\n(8 kota)")
    box(ax, .2, 1.9, 2, 1, "Sumber 2: JSON\nvia HTTP\n(data kota)")
    box(ax, 2.8, 4.4, 2, 1, "etl/extract.py")
    box(ax, 2.8, 1.9, 2, 1, "elt/extract_load.py")
    box(ax, 5.4, 4.4, 2, 1, "data/raw/\n(format asli)")
    box(ax, 5.4, 1.9, 2, 1, "PostgreSQL\nschema raw", "#fef3e2")
    box(ax, 8.0, 4.4, 2, 1, "Python / pandas\nclean, fitur,\nvalidasi")
    box(ax, 8.0, 1.9, 2, 1, "SQL: staging\nclean, join,\nfitur, validasi", "#fef3e2")
    box(ax, 10.6, 4.4, 1.6, 1, "schema etl\n(star schema)")
    box(ax, 10.6, 1.9, 1.6, 1, "schema\nelt_mart", "#fef3e2")
    box(ax, 12.6, 3.0, 1.3, 1.3, "Power BI\n3 halaman")
    for y in (4.9, 2.4):
        for x1, x2 in ((4.85, 5.35), (7.45, 7.95), (10.05, 10.55)):
            arrow(ax, (x1, y), (x2, y))
    for src in (4.9, 2.4):  # kedua sumber dipakai oleh kedua pipeline
        for dst in (4.9, 2.4):
            arrow(ax, (2.25, src), (2.75, dst))
    arrow(ax, (12.25, 4.9), (12.6, 3.9)); arrow(ax, (12.25, 2.4), (12.6, 3.3))
    box(ax, 2.8, .3, 7.2, .8, "Orkestrasi: Streamlit (app/main.py) + pipeline_controller  |  log: meta.* dan logs/*.csv",
        "#eef2f5")
    ax.text(.2, 5.7, "Jalur ETL (atas)", color=BLUE); ax.text(.2, 3.2, "Jalur ELT (bawah)", color=ORANGE)
    fig.savefig(DOCS / "architecture.png", dpi=150, bbox_inches="tight"); plt.close(fig)


def erd():
    fig, ax = plt.subplots(figsize=(13, 8)); ax.set_xlim(0, 13); ax.set_ylim(0, 8); ax.axis("off")
    box(ax, 4.7, 1.3, 3.6, 5.4, "etl.fact_weather\n\nPK weather_id\nFK city_id\nFK date_id\nFK time_id\n"
        "FK rain_id\ndate_time\ntemp_c, feels_like_c\nhumidity_pct, pressure_mb\nprecip_mm, wind_speed_kmph\n"
        "... fitur & flag, batch_id\n\nUNIQUE (city_id, date_time)", "#fef3e2", 10)
    dims = [(0.3, 5.0, "etl.dim_city\nPK city_id\ncity_name, state_name\nlatitude, longitude, timezone"),
            (9.4, 5.0, "etl.dim_date\nPK date_id\nfull_date, year, month\nseason, is_weekend, one-hot"),
            (0.3, 1.3, "etl.dim_time\nPK time_id\nhour, day_part"),
            (9.4, 1.3, "etl.dim_rain\nPK rain_id\nrain_category\nordinal_code")]
    for x, y, t in dims:
        box(ax, x, y, 3.2, 1.8, t)
        arrow(ax, (4.65 if x < 4 else 8.35, y + .9), (x + 3.25 if x < 4 else x - .05, y + .9))
    ax.text(6.5, .5, "Panah = foreign key (banyak-ke-satu). ELT: tabel lebar elt_mart.weather_hourly "
            "PK (city_name, date_time)", ha="center", fontsize=9)
    fig.savefig(DOCS / "erd.png", dpi=150, bbox_inches="tight"); plt.close(fig)


DESC = {"city_name": "Nama kota", "state_name": "Negara bagian", "state_code": "Kode negara bagian",
        "latitude": "Lintang", "longitude": "Bujur", "timezone": "Zona waktu", "date_time": "Waktu observasi (waktu lokal, IST)",
        "temp_c": "Suhu udara (°C), di-cap IQR", "feels_like_c": "Suhu terasa (°C)", "humidity_pct": "Kelembapan (%)",
        "pressure_mb": "Tekanan udara (mb), di-cap IQR", "precip_mm": "Curah hujan per jam (mm)",
        "wind_speed_kmph": "Kecepatan angin (km/jam), di-cap IQR", "wind_gust_kmph": "Hembusan angin (km/jam)",
        "temp_range_c": "max_temp_c - min_temp_c", "feels_like_diff_c": "feels_like_c - temp_c",
        "daily_precip_mm": "Jumlah precip_mm per kota per hari", "is_rainy": "precip_mm > 0",
        "is_daytime": "sunrise <= jam <= sunset", "is_extreme_heat": "temp_c >= 40",
        "comfort_category": "<20 Sejuk, <30 Nyaman, <40 Panas, lainnya Sangat panas",
        "temp_c_norm": "(temp_c+10)/70", "humidity_norm": "humidity_pct/100", "wind_speed_norm": "wind_speed_kmph/150",
        "is_outlier": "Ada nilai yang di-cap IQR", "is_imputed": "Ada nilai hasil imputasi",
        "season": "Winter 1-2, Summer 3-5, Monsoon 6-9, Post-Monsoon 10-12", "batch_id": "ID batch pemuat"}


def dictionary(conn):
    wb = Workbook(); ws = wb.active; ws.title = "Data Dictionary"
    ws.append(["Schema", "Tabel", "Kolom", "Tipe", "Deskripsi", "Contoh nilai", "Sumber"])
    cols = conn.execute("SELECT table_schema, table_name, column_name, data_type FROM information_schema.columns "
                        "WHERE table_schema IN ('etl','raw','elt_mart','meta') AND table_name NOT LIKE 'v\\_%' "
                        "ORDER BY 1,2,ordinal_position").fetchall()
    cache = {}
    for s, t, c, typ in cols:
        if (s, t) not in cache:
            cur = conn.execute(f'SELECT * FROM {s}."{t}" LIMIT 1')
            row = cur.fetchone()
            cache[s, t] = dict(zip([d.name for d in cur.description], row)) if row else {}
        source = ("Sumber 2 (JSON)" if c in ("state_name", "state_code", "latitude", "longitude", "timezone",
                  "source2_city_id", "payload") else "Sistem" if s == "meta" or c.startswith("_") or c == "batch_id"
                  else "Sumber 1 (CSV) / turunan")
        example = str(cache[s, t].get(c, ""))[:60]
        ws.append([s, t, c, typ, DESC.get(c, DESC.get(c.lower(), c.replace("_", " "))), example, source])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="1F4E79")
    for i, w in enumerate((11, 22, 24, 24, 52, 30, 24)):
        ws.column_dimensions["ABCDEFG"[i]].width = w
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
    wb.save(DOCS / "data_dictionary.xlsx")


def profile_and_boxplots():
    frames = [extract.extract_etl_source1(str(f)) for f in sorted(config.INCOMING.glob("*.csv"))]
    raw = pd.concat(frames, ignore_index=True)
    keys = pd.concat([f.assign(_f=f.attrs["source_file"])[["_f", "date_time"]] for f in frames])
    typed = transform.standardize(frames)
    clean = transform.impute(transform.deduplicate(typed))
    after, _ = transform.cap_outliers(clean)
    missing_after = after[transform.NUMERIC].isna().sum()
    inv = {v: k for k, v in transform.RENAME.items()}
    profile = {"rows": len(raw), "columns": raw.shape[1], "duplicated_full_rows_per_file":
               int(sum(f.duplicated().sum() for f in frames)), "duplicated_key": int(keys.duplicated().sum()),
               "period": [str(typed.date_time.min()), str(typed.date_time.max())],
               "columns_profile": [{"column": inv[c], "dtype": str(typed[c].dtype),
                                    "missing_pct_before": round(100 * typed[c].isna().mean(), 3),
                                    "missing_pct_after": round(100 * missing_after[c] / len(after), 3)}
                                   for c in transform.NUMERIC]}
    (DOCS / "data_profile.json").write_text(json.dumps(profile, indent=1))
    fig, axes = plt.subplots(2, 4, figsize=(13, 6))
    for ax, c in zip(axes[0], transform.CAP_COLS):
        ax.boxplot([clean[c], after[c]], tick_labels=["sebelum", "sesudah"], flierprops={"markersize": 1})
        ax.set_title(f"{c} (semua kota)")
    delhi0, delhi1 = clean[clean.city_name == "Delhi"], after[after.city_name == "Delhi"]
    for ax, c in zip(axes[1], transform.CAP_COLS):
        ax.boxplot([delhi0[c], delhi1[c]], tick_labels=["sebelum", "sesudah"], flierprops={"markersize": 1})
        ax.set_title(f"{c} (Delhi)")
    fig.tight_layout(); fig.savefig(FIG / "boxplot_outlier.png", dpi=130); plt.close(fig)


def experiment_charts(conn):
    cur = conn.execute("SELECT * FROM meta.v_experiment_summary ORDER BY fraction, pipeline")
    df = pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])
    df.to_csv(DOCS / "experiment_summary.csv", index=False)
    raw = conn.execute("SELECT * FROM meta.experiment_result ORDER BY fraction, repetition, pipeline")
    pd.DataFrame(raw.fetchall(), columns=[d.name for d in raw.description]).to_csv(
        DOCS / "experiment_runs.csv", index=False)
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    for p, color in (("ETL", BLUE), ("ELT", ORANGE)):
        d = df[df.pipeline == p]
        axes[0].errorbar(d.rows_out.astype(int), d.total_s.astype(float), yerr=d.total_sd.astype(float),
                         marker="o", label=p, color=color, capsize=3)
        axes[1].plot(d.rows_out.astype(int), d.storage_mb.astype(float), marker="o", label=p, color=color)
        axes[2].plot(d.rows_out.astype(int), d.python_mb.astype(float), marker="o", label=f"{p} Python", color=color)
        axes[2].plot(d.rows_out.astype(int), d.postgres_mb.astype(float), marker="s", ls="--",
                     label=f"{p} PostgreSQL", color=color)
    for ax, t, y in zip(axes, ("Waktu end-to-end", "Ukuran penyimpanan", "Memori puncak"),
                        ("detik", "MB", "MB")):
        ax.set_title(t); ax.set_ylabel(y); ax.set_xlabel("baris hasil"); ax.legend(fontsize=8); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(FIG / "experiment.png", dpi=130); plt.close(fig)


def insights(conn):
    def q(sql):
        cur = conn.execute(sql)
        return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])
    city = q("SELECT city_name, avg(temp_c)::float t, (sum(precip_mm)/count(DISTINCT year))::float rain, "
             "count(*) FILTER (WHERE is_extreme_heat) hot, 100*sum(precip_mm) FILTER (WHERE season='Monsoon')"
             "/sum(precip_mm) monsoon_pct FROM etl.v_dashboard WHERE year<2020 GROUP BY 1 ORDER BY 1")
    month = q("SELECT month, avg(temp_c)::float t, count(*) FILTER (WHERE is_extreme_heat) hot, "
              "sum(precip_mm)::float rain FROM etl.v_dashboard WHERE year<2020 GROUP BY 1 ORDER BY 1")
    year = q("SELECT year, avg(temp_c)::float t FROM etl.v_dashboard WHERE year<2020 GROUP BY 1 ORDER BY 1")
    (DOCS / "insights.json").write_text(json.dumps({k: v.to_dict("records") for k, v in
        (("city", city), ("month", month), ("year", year))}, indent=1, default=float))
    fig, ax = plt.subplots(1, 3, figsize=(15, 4))
    ax[0].bar(city.city_name, city.rain, color=BLUE); ax[0].set_title("Curah hujan rata-rata per tahun (mm)")
    ax[1].bar(month.month, month.hot.astype(int), color=ORANGE); ax[1].set_title("Jam >= 40 °C per bulan (2009-2019)")
    ax[2].plot(year.year, year.t, marker="o", color=BLUE); ax[2].set_title("Suhu rata-rata tahunan (°C)")
    ax[0].tick_params(axis="x", rotation=45)
    fig.tight_layout(); fig.savefig(FIG / "insights.png", dpi=130); plt.close(fig)
    print(city.to_string(), month.to_string(), year.to_string(), sep="\n")


if __name__ == "__main__":
    architecture(); erd(); profile_and_boxplots()
    with db.connect() as conn:
        dictionary(conn); experiment_charts(conn); insights(conn)
        print(pd.read_csv(DOCS / "experiment_summary.csv").T.to_string())
