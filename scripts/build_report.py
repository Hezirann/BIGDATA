"""Susun laporan (DOCX) dari hasil nyata di database dan docs/."""
import inspect, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Cm, Pt, RGBColor
from common import config, db
from etl import extract, transform, load

D = config.ROOT / "docs"
J = lambda n: json.loads((D / n).read_text(encoding="utf-8"))
prof, env, ins, queries, noise = (J("data_profile.json"), J("environment.json"), J("insights.json"),
                                  J("query_results.json"), J("noise_summary.json"))
conn = db.connect()


def sql(q):
    cur = conn.execute(q)
    return [c.name for c in cur.description], cur.fetchall()


doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Cm(2.3)
st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11.5)
st.paragraph_format.space_after = Pt(7); st.paragraph_format.line_spacing = 1.2
for n, s in (("Heading 1", 15), ("Heading 2", 13), ("Heading 3", 12)):
    doc.styles[n].font.size = Pt(s); doc.styles[n].font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)

H = lambda t, l=1: doc.add_heading(t, l)
P = lambda t: doc.add_paragraph(t)


def B(items):
    for i in items:
        doc.add_paragraph(i, style="List Bullet")


def fmt(v):
    if v is None:
        return "-"
    if isinstance(v, float) or type(v).__name__ == "Decimal":
        return f"{float(v):,.2f}"
    return f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) and abs(v) >= 10000 else str(v)


def T(header, rows, size=9):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Light Grid Accent 1"
    for i, h in enumerate(header):
        t.rows[0].cells[i].text = str(h)
    for r in rows:
        for c, v in zip(t.add_row().cells, r):
            c.text = fmt(v)
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after = 0; p.paragraph_format.line_spacing = 1
                for run in p.runs:
                    run.font.size = Pt(size)
    doc.add_paragraph()


def CODE(text):
    p = doc.add_paragraph(); p.paragraph_format.line_spacing = 1
    r = p.add_run(text.strip("\n")); r.font.name = "Consolas"; r.font.size = Pt(8.5)


def FIG(name, caption, w=16.4):
    doc.add_picture(str(name), width=Cm(w))
    c = doc.add_paragraph(caption); c.alignment = WD_ALIGN_PARAGRAPH.CENTER; c.runs[0].italic = True


def NEW():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def TODO(t):
    r = doc.add_paragraph().add_run(f"[ISI SENDIRI: {t}]"); r.bold = True; r.font.color.rgb = RGBColor(0xB9, 0x1C, 0x1C)


def part(path, start, end=None):
    s = (config.ROOT / path).read_text(encoding="utf-8")
    a = s.index(start); b = s.index(end, a) if end else len(s)
    return s[a:b]


_, ex = sql("SELECT * FROM meta.v_experiment_summary ORDER BY fraction, pipeline")
cols = [c for c in sql("SELECT * FROM meta.v_experiment_summary LIMIT 0")[0]]
ex = pd.DataFrame(ex, columns=cols)
full = ex[ex.fraction == 100].set_index("pipeline")
E_, L_ = full.loc["ETL"], full.loc["ELT"]
raw_rows, clean_rows = prof["rows"], int(E_.rows_out)
pct = lambda a, b: 100 * abs(float(a) - float(b)) / float(a)
_, fact_cols = sql("SELECT count(*) FROM information_schema.columns WHERE table_schema='etl' AND table_name='fact_weather'")

# 1. Judul
for _ in range(5):
    P("")
for text, size in (("LAPORAN TUGAS BESAR BIG DATA", 18), ("Semester Ganjil 2026/2027", 13),
                   ("Pipeline ETL dan ELT untuk Analitik Cuaca Delapan Kota di India", 16),
                   ("Topik: Analitik Energi dan Lingkungan (cuaca perkotaan)", 12)):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; r = p.add_run(text); r.bold = True; r.font.size = Pt(size)
TODO("nama, NIM, kelas, dan nama dosen")
NEW()

H("1. Pendahuluan")
H("1.1 Konteks permasalahan", 2)
P("Cuaca memengaruhi kebutuhan listrik untuk pendinginan, kesehatan pekerja luar ruang, drainase, dan transportasi. "
  "Pemerintah kota, penyedia energi, dan badan penanggulangan bencana perlu mengetahui kota mana yang paling sering "
  "mengalami panas ekstrem, kapan hujan terkonsentrasi, dan bagaimana pola tersebut berubah dari tahun ke tahun.")
P("Data cuaca per jam selama sebelas tahun terlalu besar untuk diolah manual di lembar kerja. Proyek ini membangun "
  "dua pipeline independen, ETL dan ELT, memuat hasilnya ke PostgreSQL, lalu membandingkan keduanya dengan "
  "pengukuran berulang.")
H("1.2 Tujuan analitik", 2)
B(["Kota mana yang paling sering mengalami suhu 40 °C atau lebih, dan pada bulan apa?",
   "Berapa curah hujan tahunan tiap kota dan seberapa besar porsi musim monsoon?",
   "Bagaimana tren suhu rata-rata tahunan 2009–2019?",
   "Pipeline mana yang lebih cepat, hemat penyimpanan, dan mudah diubah pada data ini?"])
H("1.3 KPI", 2)
T(["KPI", "Definisi dan rumus"], [
    ("Suhu rata-rata (°C)", "AVG(temp_c) pada seluruh jam terfilter"), ("Suhu maksimum (°C)", "MAX(temp_c)"),
    ("Kelembapan rata-rata (%)", "AVG(humidity_pct)"), ("Curah hujan per kota (mm)", "SUM(precip_mm) / jumlah kota"),
    ("Persentase jam hujan", "jam dengan precip_mm > 0 / seluruh jam × 100"),
    ("Jam panas ekstrem", "COUNT(jam dengan temp_c >= 40)")])
H("1.4 Ruang lingkup dan asumsi", 2)
B([f"Periode {prof['period'][0]} sampai {prof['period'][1]}; kota: Bengaluru, Mumbai, Delhi, Hyderabad, Jaipur, Kanpur, Nagpur, Pune.",
   "Waktu dianggap waktu lokal Asia/Kolkata (IST); berkas sumber tidak menyebut zona waktu.",
   "Data 2020 hanya satu hari sehingga dikecualikan dari perbandingan tahunan.",
   "Nilai cuaca berasal dari layanan pihak ketiga dan tidak diverifikasi terhadap stasiun resmi."])

H("2. Deskripsi Dataset")
H("2.1 Sumber", 2)
T(["Aspek", "Sumber 1", "Sumber 2"], [
    ("Nama", "Historical Weather Data for Indian Cities (Kaggle, hiteshsoneji)", "countries-states-cities-database (dr5hn)"),
    ("Asal data", "API worldweatheronline.com", "Repositori GitHub, diambil via HTTP"),
    ("Format", "8 file CSV", "JSON"), ("Ukuran", "±92 MB (8 × 96.432 baris)", "±61,5 MB, 250 negara"),
    ("Lisensi", "Perlu diperiksa di halaman Kaggle", "ODbL"), ("Peran", "Fakta cuaca per jam", "Dimensi kota")])
TODO("lisensi sumber 1 dan tanggal Anda mengunduh kedua sumber")
P("Delapan file cuaca memiliki struktur identik sehingga diperlakukan sebagai satu sumber. Sumber kedua berbeda "
  "penyedia, format, dan isi: ia menambahkan negara bagian, koordinat, dan zona waktu. Sifatnya metadata statis, "
  "sehingga kontribusi analitiknya terbatas pada dimensi wilayah.")
H("2.2 Profil data mentah", 2)
P(f"Data masukan pipeline berisi {raw_rows:,} baris dan {prof['columns']} kolom, dengan {prof['duplicated_key']:,} "
  "duplikat pada kunci (kota, waktu). Tipe: date_time (teks tanggal), kolom cuaca numerik, moonrise/moonset/sunrise/sunset "
  "bertipe teks jam. Kota (kategorikal) diturunkan dari nama file.")
T(["Kolom", "Tipe", "Missing sebelum (%)", "Missing sesudah (%)"],
  [(c["column"], c["dtype"], c["missing_pct_before"], c["missing_pct_after"]) for c in prof["columns_profile"]])
H("2.3 Injeksi noise", 2)
P("Berkas asli tidak memiliki missing value maupun duplikat, sehingga noise diinjeksi sebagaimana diizinkan panduan. "
  f"Metode: pengambilan acak dengan seed {noise['seed']}; sel dikosongkan pada kolom tertentu dan "
  f"{noise['duplicate_rate']*100:.1f}% baris disalin ke akhir file. Berkas asli tidak diubah. Setiap sel dan baris "
  "yang diinjeksi ditandai di docs/noise_manifest.csv, sehingga struktur sumber tidak perlu ditambah kolom is_synthetic.")
T(["Kolom", "Tingkat missing"], [(k, f"{v*100:.1f}%") for k, v in noise["missing_rates"].items()])
orig = pd.concat([pd.read_csv(f) for f in sorted((config.ROOT / "data" / "original").glob("*.csv"))])
noisy = pd.concat([pd.read_csv(f) for f in sorted(config.INCOMING.glob("*.csv"))])
P("Perbandingan statistik deskriptif data asli dan data setelah injeksi:")
T(["Kolom", "Mean asli", "Std asli", "Median asli", "Mean noisy", "Std noisy", "Median noisy"],
  [(c, orig[c].mean(), orig[c].std(), orig[c].median(), noisy[c].mean(), noisy[c].std(), noisy[c].median())
   for c in noise["missing_rates"]])
del orig, noisy
P("Keterbatasan: missing yang diinjeksi bersifat acak sempurna, sedangkan kehilangan data nyata sering berurutan "
  "(gangguan sensor). Hasil uji imputasi karena itu cenderung lebih optimistis daripada kondisi lapangan.")

H("3. Arsitektur Sistem")
FIG(D / "architecture.png", "Gambar 1. Arsitektur sistem")
T(["Komponen", "Peran"], [
    ("Sumber data", "CSV cuaca dan JSON kota"), ("Ingestion", "Menyalin/memuat data tanpa perubahan"),
    ("Penyimpanan mentah", "data/raw (ETL) dan schema raw (ELT)"),
    ("Pemrosesan", "pandas untuk ETL; SQL di PostgreSQL untuk ELT"),
    ("Data warehouse", "schema etl (star), staging dan elt_mart; metadata di meta"),
    ("Penyajian dan orkestrasi", "Power BI; Streamlit memanggil pipeline lewat pipeline_controller")])
P("Kedua pipeline hanya berbagi utilitas netral (konfigurasi, koneksi, pengunduhan file, pencatatan log). Tidak ada "
  "modul transformasi ETL yang dipakai ELT, dan ELT tidak membaca tabel maupun berkas hasil ETL.")

H("3.1 Sistem input dan pengujian data baru", 2)
P("Antarmuka Streamlit (app/main.py) menerima satu atau beberapa CSV, memvalidasi format, 25 nama kolom beserta "
  "urutannya, format tanggal, dan nama kota terhadap sumber 2. Pengguna memilih ETL, ELT, atau keduanya. Status tiap "
  "tahap, jumlah baris, hasil validasi, dan log ditampilkan saat proses berjalan. Setiap eksekusi mendapat batch_id "
  "dan tersimpan di meta.pipeline_run, meta.stage_log, meta.validation_result, dan meta.load_log. Dashboard "
  "diperbarui dengan Refresh karena memakai DirectQuery.")
import app.pipeline_controller as pc
CODE(inspect.getsource(pc.validate_upload))
H("4. Pipeline ETL")
H("4.1 Extract", 2)
P("extract_etl_source1() mengarsipkan berkas ke data/raw/source1_weather/<tanggal>/ dan membaca semua nilai sebagai "
  "teks. extract_etl_source2() mengambil JSON melalui HTTP dengan percobaan ulang, atau memakai salinan lokal bila "
  "ada; asal pengambilan dicatat di log.")
CODE(inspect.getsource(extract.extract_etl_source1))
_, lg = sql("SELECT stage,source,format,rows,cols,size_mb,duration_s,status FROM meta.stage_log WHERE batch_id="
            "(SELECT batch_id FROM meta.pipeline_run WHERE pipeline='ETL' AND rows_in>700000 ORDER BY started_at LIMIT 1) ORDER BY log_id")
P("Potongan log ETL (run penuh):")
T(["Tahap", "Sumber", "Format", "Baris", "Kolom", "MB", "Detik", "Status"], [r for r in lg if r[0].startswith("extract")], 8)
H("4.2 Transform", 2)
H("a. Data cleaning", 3)
P("Duplikat ditentukan oleh kunci (city_name, date_time). Baris yang terakhir masuk dipertahankan karena unggahan "
  f"lebih baru diperlakukan sebagai koreksi. Baris berubah dari {raw_rows:,} menjadi {clean_rows:,} "
  f"(dibuang {raw_rows-clean_rows:,}).")
P("Kolom numerik kosong diisi dengan interpolasi linear per kota menurut urutan waktu, karena data per jam "
  "berubah halus. Median dipakai hanya bila satu kota tidak punya nilai sama sekali. Teks jam yang kosong menjadi "
  "'unknown'. Baris tanpa tanggal valid dibuang karena tanggal adalah bagian kunci. Semua waktu disimpan dalam "
  "format ISO 8601, zona Asia/Kolkata.")
P("Outlier dideteksi dengan IQR per kota dan ditangani dengan capping pada suhu, tekanan, kecepatan angin, dan "
  "hembusan angin; baris ditandai is_outlier. Curah hujan tidak di-cap: sebagian besar jam bernilai nol, sehingga "
  "IQR akan menghapus hampir semua hujan. Akibatnya, puncak suhu asli di atas batas IQR ikut terpotong, sehingga "
  "suhu maksimum dan jam panas ekstrem dapat lebih rendah daripada data mentah.")
FIG(D / "figures" / "boxplot_outlier.png", "Gambar 2. Boxplot sebelum dan sesudah capping")
CODE(inspect.getsource(transform.cap_outliers))
P("Kode deduplikasi dan imputasi:")
CODE(inspect.getsource(transform.deduplicate))
CODE(inspect.getsource(transform.impute))
H("b. Standardisasi", 3)
B(["Nama kolom menjadi snake_case (mis. tempC menjadi temp_c, precipMM menjadi precip_mm).",
   "Normalisasi Min-Max dengan batas tetap agar konsisten antar-batch: temp_c_norm=(temp_c+10)/70, humidity_norm=humidity_pct/100, wind_speed_norm=wind_speed_kmph/150.",
   "Encoding: one-hot untuk musim (4 kategori), ordinal untuk kategori hujan (0–3), label (city_id) untuk kota.",
   "Tipe: ID integer, pengukuran numerik, date_time timestamp, penanda boolean."])
H("c. Enrichment dan rekayasa fitur", 3)
P(f"LEFT JOIN data cuaca dengan data kota pada city_name (banyak-ke-satu); 'bombay' dipetakan ke Mumbai. Jumlah "
  f"baris sebelum dan sesudah join sama ({clean_rows:,}); baris tak cocok 0. LEFT JOIN dipilih agar kota tak dikenal "
  "terlihat pada validasi integritas, bukan hilang diam-diam.")
T(["Fitur", "Rumus", "Alasan"], [
    ("temp_range_c", "max_temp_c − min_temp_c", "Rentang harian; tekanan termal"),
    ("feels_like_diff_c", "feels_like_c − temp_c", "Efek kelembapan dan angin"),
    ("daily_precip_mm", "SUM(precip_mm) per kota-hari", "Indikasi risiko genangan"),
    ("is_daytime", "sunrise ≤ jam ≤ sunset", "Membedakan siang dan malam"),
    ("season", "dari bulan (Jan–Feb, Mar–Mei, Jun–Sep, Okt–Des)", "Analisis musiman"),
    ("is_extreme_heat", "temp_c ≥ 40", "Peringatan panas"),
    ("comfort_category", "feels_like_c: <20, <30, <40, lainnya", "Kenyamanan warga"),
    ("is_weekend, day_part", "dari date_time", "Pola waktu aktivitas")])
P("Kode join:")
CODE(inspect.getsource(transform.enrich).split('t = df["date_time"]')[0])
_, steps = sql("SELECT stage,rows,duration_s,message FROM meta.stage_log WHERE batch_id=(SELECT batch_id FROM meta.pipeline_run "
               "WHERE pipeline='ETL' AND rows_in>700000 ORDER BY started_at LIMIT 1) AND stage LIKE 'transform%' ORDER BY log_id")
P("Jumlah baris dan catatan tiap langkah transform pada run penuh:")
T(["Langkah", "Baris", "Detik", "Catatan"], steps, 7.5)
H("d. Validasi kualitas", 3)


def quality(p):
    _, rows = sql(f"SELECT phase,rule,violations,status,detail FROM meta.validation_result WHERE batch_id="
                  f"(SELECT batch_id FROM meta.pipeline_run WHERE pipeline='{p}' AND rows_in>700000 ORDER BY started_at LIMIT 1) "
                  "ORDER BY phase DESC, rule")
    T(["Fase", "Aturan", "Pelanggaran", "Hasil", "Detail"], rows, 8)


quality("ETL")
P("Kriteria distribusi: pergeseran rata-rata suhu, kelembapan, dan tekanan tidak lebih dari 0,05 simpangan baku "
  "data mentah. Uniqueness dan null check gagal sebelum perbaikan dan lolos sesudah deduplikasi serta imputasi. "
  "Jika ada aturan gagal pada fase sesudah, data tidak dimuat.")
from etl import validate
P("Fungsi validasi ETL:")
CODE(inspect.getsource(validate.validate))
H("4.3 Load", 2)
P("Data dimuat dengan COPY per 50.000 baris ke tabel sementara lalu di-upsert dalam satu transaksi. Kendala "
  "UNIQUE (city_id, date_time) dan ON CONFLICT membuat proses idempoten: menjalankan ulang berkas yang sama "
  "menghasilkan 0 baris berubah.")
T(["Tahap", "Sumber", "Format", "Baris", "Kolom", "MB", "Detik", "Status"], [r for r in lg if r[0].startswith("load")], 8)

CODE(inspect.getsource(load.load_star).split("t = time.perf_counter()\n        _stage(cur, \"s_date\"")[0])
P("Potongan penting upsert tabel fakta:")
CODE(part("etl/load.py", "        data_cols = [c for c in FACT", "        changed = cur.rowcount"))
H("5. Desain Data Warehouse")
FIG(D / "erd.png", "Gambar 3. ERD star schema")
P(f"Tabel fakta memiliki {fact_cols[0][0]} kolom dengan butir satu kota per jam. Empat dimensi: dim_city, dim_date, "
  "dim_time, dim_rain. Data dictionary lengkap ada di docs/data_dictionary.xlsx dan DDL di sql/ddl_etl.sql.")
H("5.1 DDL utama", 2)
CODE(part("sql/ddl_etl.sql", "CREATE TABLE IF NOT EXISTS etl.dim_city", "CREATE OR REPLACE VIEW"))
H("Data dictionary tabel fakta", 3)
dd = pd.read_excel(D / "data_dictionary.xlsx")
dd = dd[(dd.Schema == "etl") & (dd.Tabel == "fact_weather")].fillna("")
T(["Kolom", "Tipe", "Deskripsi", "Contoh"],
  [(a, b, c, str(d)) for a, b, c, d in dd[["Kolom", "Tipe", "Deskripsi", "Contoh nilai"]].values.tolist()], 8)
H("5.2 Delapan query analitik", 2)
notes = {
    1: "Jumlah baris fakta sama dengan keluaran transform; dimensi sesuai 8 kota, 24 jam, dan 4 kategori hujan.",
    2: "Seluruh penghitung orphan bernilai 0.",
    3: "KPI bulanan menjadi dasar tren; bulan-bulan awal tahun hampir tanpa hujan.",
    4: "Peringkat kota menurut jam panas ekstrem; kota pesisir dan dataran tinggi berada di bawah.",
    5: "Persentase MoM sangat besar setelah bulan yang hampir kering, sehingga selisih mm lebih informatif.",
    6: "Menunjukkan bulan terpanas tiap kota beserta tahunnya.",
    7: "Rata-rata bergerak 12 bulan meredam musim; 11 bulan pertama memakai jendela yang belum penuh.",
    8: "Monsoon mendominasi hujan di sebagian besar kota."}
src = (config.ROOT / "sql" / "analytics_queries.sql").read_text(encoding="utf-8").split("-- Q")[1:]
for q, block in zip(queries, src):
    H(f"Q{q['q']}. {q['title']}", 3)
    CODE(block.split("\n", 1)[1])
    T(q["columns"], q["rows"], 8)
    P(f"Total {q['total_rows']} baris. Interpretasi: {notes[q['q']]}")

H("6. Pipeline ELT")
H("6.1 Extract dan Load", 2)
P("CSV di-COPY apa adanya ke raw.source1_weather (25 kolom bertipe teks ditambah _loaded_at, _source_file, sidik "
  "jari file, dan ID batch). Header ganda uvIndex diberi nama uvIndex_1. JSON dimuat ke raw.source2_cities sebagai "
  "JSONB, satu baris per negara. Berkas identik tidak dimuat dua kali. Load dan transform berada dalam satu "
  "transaksi sehingga data yang gagal validasi tidak tertinggal.")
_, ll = sql("SELECT table_name,source,format,row_count,column_count,size_mb,status,loaded_at::timestamp(0) FROM meta.load_log "
            "WHERE status='SUCCESS' AND (row_count>50000 OR format='JSON') ORDER BY load_id LIMIT 9")
T(["Tabel", "Sumber", "Format", "Baris", "Kolom", "MB", "Status", "Waktu"], ll, 7.5)
H("6.2 Transform di warehouse", 2)
T(["Aspek", "ETL", "ELT"], [
    ("Deduplikasi", "drop_duplicates(keep='last')", "ROW_NUMBER() berdasarkan _loaded_at, _row_num"),
    ("Missing value", "Interpolasi waktu per kota", "COALESCE rata-rata kota-bulan-jam"),
    ("Outlier", "quantile pandas + clip", "PERCENTILE_CONT + CASE"),
    ("Fitur", "Kolom DataFrame", "Ekspresi SQL dan SUM() OVER"), ("Hasil", "Star schema", "Staging, tabel lebar, agregat")])
P("Deduplikasi dan casting (01_staging_clean.sql):")
CODE(part("elt/sql/01_staging_clean.sql", "SELECT city_name, date_time, max_temp_c", "    SELECT CASE"))
P("Imputasi dan batas IQR:")
CODE(part("elt/sql/01_staging_clean.sql", "CREATE TABLE staging.weather_clean", "SELECT f.city_name"))
P("Join (02_join.sql):")
CODE(part("elt/sql/02_join.sql", "CREATE TABLE staging.cities", "ANALYZE"))
P("Fitur (03_features.sql) dan agregat (04_mart_aggregates.sql):")
CODE(part("elt/sql/03_features.sql", "  max_temp_c - min_temp_c", "  COALESCE(date_time::time"))
CODE(part("elt/sql/04_mart_aggregates.sql", "CREATE TABLE elt_mart.agg_monthly_city", "CREATE OR REPLACE VIEW"))
H("6.3 Validasi dengan SQL", 2)
quality("ELT")

H("7. Dashboard")
P("Dashboard Power BI terdiri atas tiga halaman: Analisis ETL (etl.v_dashboard), Analisis ELT "
  "(elt_mart.v_dashboard), dan Perbandingan (view pada schema meta), terhubung dengan DirectQuery. Rancangan visual "
  "dan measure ada di dashboard/POWERBI_GUIDE.md.")
for t in ("screenshot pengaturan koneksi DirectQuery", "screenshot halaman Analisis ETL",
          "screenshot halaman Analisis ELT", "screenshot halaman Perbandingan"):
    TODO(t)
H("7.1 Insight", 2)
P("Grafik berikut dibuat dengan Python dari data warehouse sebagai dasar insight (bukan screenshot Power BI).")
FIG(D / "figures" / "insights.png", "Gambar 4. Hujan per kota, jam panas ekstrem per bulan, dan tren suhu")
city = pd.DataFrame(ins["city"]); month = pd.DataFrame(ins["month"]); year = pd.DataFrame(ins["year"])
T(["Kota", "Suhu rata-rata", "Hujan/tahun (mm)", "Jam ≥40 °C", "Porsi monsoon (%)"],
  [(r.city_name, r.t, r.rain, int(r.hot), r.monsoon_pct) for r in city.itertuples()])
hk, wet = city.loc[city.hot.idxmax()], city.loc[city.rain.idxmax()]
peak = month.loc[month.hot.idxmax()]
B([f"Panas ekstrem paling sering di {hk.city_name} ({int(hk.hot):,} jam selama 2009–2019). Di tingkat bulan, puncaknya bulan ke-{int(peak.month)}. Implikasi: peringatan dan kesiapan beban listrik sebaiknya disiapkan sebelum April.",
   f"Curah hujan tahunan tertinggi di {wet.city_name} ({wet.rain:,.0f} mm), dengan {wet.monsoon_pct:.0f}% jatuh pada musim monsoon. Pemeliharaan drainase perlu selesai sebelum Juni.",
   f"Suhu rata-rata tahunan bergerak dari {year.t.iloc[0]:.2f} °C ({int(year.year.iloc[0])}) menjadi {year.t.iloc[-1]:.2f} °C ({int(year.year.iloc[-1])}). Ini belum dapat disimpulkan sebagai perubahan iklim karena sumber berupa estimasi pihak ketiga yang metodenya dapat berubah."])

H("8. Analisis Komparatif ETL vs ELT")
H("8.1 Lingkungan dan protokol", 2)
T(["Item", "Nilai"], list(env.items()))
P("Tiap ukuran data (25, 50, 75, 100% rentang waktu per kota) dijalankan tiga kali per pipeline pada database "
  "benchmark yang dikosongkan sebelum setiap run; urutan ETL/ELT diselang-seling. Memori Python adalah puncak RSS; "
  "memori PostgreSQL adalah puncak memori privat proses backend (disampel tiap 0,1 detik). Sumber 2 dibaca dari "
  "salinan lokal sehingga waktu unduh tidak ikut diukur.")
H("8.2 Hasil", 2)
T(["Data", "Pipeline", "Baris", "Extract (s)", "Transform (s)", "Load (s)", "Total (s)", "Std (s)"],
  [(f"{r.fraction}%", r.pipeline, int(r.rows_out), r.extract_s, r.transform_s, r.load_s, r.total_s, r.total_sd) for r in ex.itertuples()], 8)
T(["Data", "Pipeline", "Memori Python (MB)", "Memori PostgreSQL (MB)", "Penyimpanan (MB)", "Kualitas (%)"],
  [(f"{r.fraction}%", r.pipeline, r.python_mb, r.postgres_mb, r.storage_mb, r.quality_pct) for r in ex.itertuples()], 8)
FIG(D / "figures" / "experiment.png", "Gambar 5. Waktu, penyimpanan, dan memori terhadap ukuran data")
H("8.3 Kesamaan hasil", 2)
T(["Metrik (100%)", "ETL", "ELT", "Selisih (%)"], [
    (n, float(E_[c]), float(L_[c]), f"{pct(E_[c], L_[c]):.4f}") for n, c in (("Jumlah baris", "rows_out"),
    ("Suhu rata-rata", "avg_temp_c"), ("Total hujan (mm)", "total_precip_mm"), ("Jam hujan (%)", "rainy_hour_pct"))])
P("Jumlah baris identik. Suhu dan total hujan hampir sama. Persentase jam hujan paling berbeda: ELT mengisi curah "
  "hujan kosong dengan rata-rata kelompok yang bernilai sedikit di atas nol, sehingga baris itu terhitung sebagai "
  "jam hujan; ETL menginterpolasi dari jam tetangga yang umumnya nol. Ini akibat pilihan metode imputasi.")
H("8.4 Kemudahan perubahan", 2)
P("Diukur dengan benar-benar menambah fitur dew_spread_c = temp_c − dew_point_c pada salinan proyek, lalu "
  "menjalankan kedua pipeline. ETL membutuhkan 4 baris tambah/ubah di 3 berkas (transform.py, load.py, ddl_etl.sql). "
  "ELT membutuhkan 1 baris di 1 berkas (03_features.sql). Menampilkannya di dashboard butuh tambahan pada view "
  "masing-masing.")
H("8.5 Pembahasan", 2)
fast = "ETL" if E_.total_s < L_.total_s else "ELT"
P(f"Pada data penuh, {fast} lebih cepat: ETL {float(E_.total_s):.1f} s dan ELT {float(L_.total_s):.1f} s. Waktu ETL "
  f"didominasi load ({float(E_.load_s):.1f} s), karena upsert ke tabel fakta harus memeriksa kunci dan foreign key. "
  f"Waktu ELT didominasi transform ({float(L_.transform_s):.1f} s), karena setiap lapisan ditulis ulang sebagai "
  "tabel dan validasi SQL memindai raw serta mart. Mesin uji hanya memiliki satu CPU logis dan konfigurasi "
  "PostgreSQL bawaan, yang tidak menguntungkan pemrosesan di dalam database.")
P(f"Penyimpanan ELT {float(L_.storage_mb)/float(E_.storage_mb):.1f} kali ETL ({float(L_.storage_mb):,.0f} MB vs "
  f"{float(E_.storage_mb):,.0f} MB) karena menyimpan raw, staging, dan mart. Sebagai gantinya ELT lebih mudah "
  "diaudit (data mentah dapat ditanyakan dengan SQL) dan dapat diproses ulang tanpa membaca berkas. ELT memakai "
  f"memori Python lebih kecil tetapi memori backend PostgreSQL lebih besar ({float(L_.postgres_mb):,.0f} MB vs "
  f"{float(E_.postgres_mb):,.0f} MB). Dari sisi pemeliharaan, logika ELT terkumpul di SQL, sedangkan ETL tersebar "
  "di kode transform, load, dan DDL tetapi lebih mudah diuji per fungsi.")
P("Rekomendasi untuk studi kasus ini: ETL untuk pembaruan rutin data cuaca berstruktur tetap, karena lebih cepat "
  "dan hemat ruang serta hanya memproses batch baru. ELT lebih tepat ketika definisi fitur sering berubah atau "
  "riwayat mentah harus dapat ditelusuri.")
H("8.6 Keterbatasan", 2)
B(["Satu mesin kecil dengan database lokal; data masih muat di memori.",
   "ELT membangun ulang seluruh mart pada setiap batch, sedangkan ETL inkremental; untuk unggahan kecil ELT akan jauh lebih lambat.",
   "Sampel bertingkat memakai periode awal, sehingga komposisi tahun berbeda antar ukuran.",
   "Tiga ulangan memberi gambaran variasi yang terbatas."])

H("8.7 Pengujian sistem", 2)
T(["Pengujian", "Cara", "Hasil"], [
    ("Upload file salah", "Format, kolom, dan kota tidak dikenal", "Ditolak"),
    ("Extract", "Byte arsip sama dengan berkas asal", "Lulus"),
    ("Data tidak valid (humidity=150)", "Dijalankan di ETL dan ELT", "FAILED, tidak ada data dimuat"),
    ("Idempotensi", "Berkas sama dijalankan dua kali", "Jumlah baris tetap"),
    ("Data baru", "Unggah lanjutan periode", "Baris dan view dashboard bertambah"),
    ("Banyak file", "Dua kota sekaligus", "Lulus"),
    ("Kesamaan ETL vs ELT", "Kunci dan rata-rata suhu", "Lulus"),
    ("Antarmuka", "Tombol Jalankan dengan uploader tiruan", "Kedua pipeline berjalan")])
P("Seluruh 12 pengujian otomatis lulus (Lampiran A). Refresh Power BI belum diuji karena file .pbix belum dibuat.")
H("9. Kesimpulan dan Saran")
P(f"Kedua pipeline berhasil mengolah {raw_rows:,} baris mentah menjadi {clean_rows:,} baris analitik dari dua sumber "
  "dan dua format, serta lolos enam aturan kualitas. Sistem menerima file baru lewat antarmuka, menolak struktur "
  "yang tidak sesuai, dan tidak menggandakan data saat dijalankan ulang.")
B(["Tambahkan sumber kedua yang berubah menurut waktu, misalnya konsumsi listrik atau kualitas udara, agar analisis dampak cuaca dapat dilakukan.",
   "Jadikan transformasi ELT inkremental (materialized view atau dbt) untuk data yang terus bertambah.",
   "Verifikasi nilai cuaca terhadap data stasiun resmi."])
H("10. Pembagian Kerja")
TODO("kontribusi tiap anggota (persen dan tugas); hapus bab ini bila individu")
H("Daftar Pustaka")
B(["hiteshsoneji. Historical Weather Data for Indian Cities. Kaggle.",
   "dr5hn. countries-states-cities-database. GitHub. Lisensi ODbL.",
   "Dokumentasi PostgreSQL, pandas, psycopg, dan Streamlit."])
P("Alat bantu: kode dan draf laporan disusun dengan bantuan AI generatif Claude (Anthropic).")
NEW()
H("Lampiran")
H("A. Pengujian otomatis", 2)
CODE((D / "test_results.txt").read_text(encoding="utf-8"))
H("B. Log ELT run penuh", 2)
_, lg2 = sql("SELECT stage,source,rows,duration_s,status,message FROM meta.stage_log WHERE batch_id="
             "(SELECT batch_id FROM meta.pipeline_run WHERE pipeline='ELT' AND status='SUCCESS' AND rows_in>700000 ORDER BY started_at LIMIT 1) ORDER BY log_id")
T(["Tahap", "Sumber", "Baris", "Detik", "Status", "Pesan"], lg2, 7.5)
H("C. Tautan", 2)
TODO("tautan repository Git dan video demo")

fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
fld = OxmlElement("w:fldSimple"); fld.set(qn("w:instr"), "PAGE"); fp._p.append(fld)
out = D / "TUBES_BIGDATA_NIM1_NIM2.docx"
doc.save(out)
print(out)
