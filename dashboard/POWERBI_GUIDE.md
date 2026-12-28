# Panduan membangun dashboard Power BI (±1–2 jam)

File `.pbix` **belum ada**: Power BI Desktop hanya berjalan di Windows dan tidak tersedia saat proyek ini dibuat.
Ikuti langkah ini, lalu simpan sebagai `dashboard/cuaca_etl_elt.pbix`.

## 1. Koneksi (bukti untuk laporan)
1. Jalankan kedua pipeline lebih dulu.
2. Get data > PostgreSQL database. Server `localhost:5432`, database `tubes_bigdata`,
   **Data Connectivity mode: DirectQuery**.
3. Pilih: `etl.v_dashboard`, `elt_mart.v_dashboard`, `meta.v_experiment_summary`,
   `meta.v_latest_run`, `meta.v_latest_quality`, `meta.v_storage`.
4. Screenshot jendela koneksi dan Data source settings.

## 2. Model
- Buat tabel `Tanggal` dan `Kota` serta measure dari `measures.dax`.
- Relasi (1 ke banyak, satu arah): `Tanggal[Date]` → `full_date` kedua view; `Kota[city_name]` → `city_name` kedua view.
- Jika DAX menolak tabel terhitung pada DirectQuery, set tabel `Tanggal`/`Kota` sebagai Import (mode Composite).
- View > Themes > Browse > `theme.json`.

## 3. Halaman 1 — Analisis ETL (hanya kolom `etl v_dashboard` dan measure ETL)
| Visual | Isi | Judul (menyatakan temuan) |
|---|---|---|
| 6 Card | Suhu Rata2, Suhu Maks, Kelembapan, Hujan per Kota, Jam Hujan %, Jam Panas Ekstrem; pembanding: Suhu vs Tahun Lalu | — |
| Line | Tanggal hierarchy (Tahun > Bulan, bisa drill ke hari) × ETL Suhu Rata2, legend Kota | "Suhu memuncak April–Juni" |
| Column (histogram) | grup bin 2 °C dari temp_c × ETL Baris | "Sebaran suhu per jam" |
| Clustered bar | Kota × ETL Hujan per Kota | "Mumbai menerima hujan terbanyak" |
| Matrix | Kota × season × ETL Jam Hujan % | "Hujan terkonsentrasi saat monsoon" |
| Slicer (3+) | Tanggal (between), Kota, season, day_part | — |

## 4. Halaman 2 — Analisis ELT
Duplikasi halaman 1, ganti semua field ke `elt_mart v_dashboard` dan measure ELT.

## 5. Halaman 3 — Perbandingan
| Visual | Sumber (`meta v_experiment_summary` kecuali disebut) |
|---|---|
| Clustered column: waktu tahap | pipeline × extract_s, transform_s, load_s (filter fraction=100) |
| Line: skalabilitas | rows_out × total_s, legend pipeline |
| Column: memori | python_mb, postgres_mb |
| Column: penyimpanan | storage_mb (atau `v_storage` untuk rincian tabel) |
| Card | quality_pct, rows_out, Selisih Baris, Selisih Suhu %, Selisih Hujan % |
| Table | `v_latest_quality` (rule, phase, status) dan `v_latest_run` |
| Slicer | pipeline, fraction, phase |

Gunakan biru untuk ETL dan oranye untuk ELT di semua visual.

## 6. Memperbarui setelah upload data baru
Proses file lewat Streamlit, lalu klik **Home > Refresh**. ELT membangun ulang view dalam satu transaksi,
sehingga Refresh saat pipeline berjalan hanya menunggu atau melihat data lama.
