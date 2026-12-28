# Weather Data Analytics — ETL & ELT Pipeline

**Implementasi dan Perbandingan Pipeline ETL dan ELT untuk Analisis Data Cuaca pada 8 Kota di India**

Project ini mengembangkan dua pendekatan pengolahan data, yaitu **Extract, Transform, Load (ETL)** dan **Extract, Load, Transform (ELT)**. Kedua pipeline digunakan untuk mengolah data cuaca dan data referensi wilayah menjadi data warehouse yang dapat digunakan untuk analisis dan visualisasi.

---

## 1. Gambaran Umum Project

Project ini bertujuan untuk:
- Membangun pipeline ETL menggunakan Python dan Pandas.
- Membangun pipeline ELT menggunakan SQL di PostgreSQL.
- Menggabungkan dua sumber data yang berbeda.
- Melakukan pembersihan, transformasi, validasi, dan pemuatan data.
- Membandingkan performa ETL dan ELT berdasarkan waktu pemrosesan, penggunaan memori, ukuran penyimpanan, dan kualitas data.
- Menyediakan dashboard interaktif untuk memantau hasil analisis.

### Teknologi yang Digunakan

| Komponen | Teknologi |
|---|---|
| Bahasa pemrograman | Python |
| Data processing | Pandas, NumPy |
| Database | PostgreSQL |
| SQL transformation | PostgreSQL SQL |
| Dashboard aplikasi | Streamlit |
| Visualisasi analitik | Microsoft Power BI |
| Pengujian | Pytest |
| Version control | Git dan GitHub |

---

## 2. Sumber Data

Project menggunakan dua sumber data:

**Sumber 1 — Historical Weather Data for Indian Cities**

- Format: CSV
- Berisi data cuaca per jam dari 8 kota di India.
- Sumber dataset: Kaggle.
- Data mencakup informasi suhu, kelembapan, tekanan udara, curah hujan, kecepatan angin, dan atribut cuaca lainnya.

**Sumber 2 — Countries, States and Cities Database**

- Format: JSON
- Berisi referensi negara, negara bagian, dan kota.
- Digunakan untuk melengkapi informasi geografis dan membantu proses penggabungan data.
- Sumber: [dr5hn/countries-states-cities-database](https://github.com/dr5hn/countries-states-cities-database).

---

## 3. Arsitektur Pipeline

### ETL Pipeline

Pada pendekatan ETL, transformasi dilakukan sebelum data dimuat ke data warehouse.

1. **Extract:** Mengambil data dari sumber CSV dan JSON.
2. **Transform:** Membersihkan data, menangani missing values dan duplikasi, melakukan standardisasi, encoding, normalisasi, serta feature engineering.
3. **Load:** Memuat data hasil transformasi ke dalam data warehouse PostgreSQL.

### ELT Pipeline

Pada pendekatan ELT, data dimuat terlebih dahulu sebelum transformasi dilakukan.

1. **Extract:** Mengambil data dari sumber CSV dan JSON.
2. **Load:** Memuat data mentah ke dalam skema `raw`.
3. **Transform:** Melakukan pembersihan, penggabungan, feature engineering, dan agregasi menggunakan SQL.
4. **Validation:** Memastikan hasil transformasi memenuhi aturan kualitas data.

Struktur pemrosesan ELT:

`raw → staging → mart`

---

## 4. Struktur Repository

```text
BIGDATA/
├── app/
│   ├── main.py
│   └── pipeline_controller.py
├── common/
│   ├── config.py
│   ├── db.py
│   ├── runlog.py
│   └── sources.py
├── dashboard/
│   ├── measures.dax
│   ├── theme.json
│   └── POWERBI_GUIDE.md
├── data/
│   ├── incoming/
│   ├── raw/
│   └── processed/
├── docs/
│   ├── figures/
│   ├── data_dictionary.xlsx
│   ├── experiment_summary.csv
│   ├── experiment_runs.csv
│   ├── architecture.png
│   ├── erd.png
│   └── AUDIT.md
├── elt/
│   ├── sql/
│   ├── extract_load.py
│   └── pipeline.py
├── etl/
│   ├── extract.py
│   ├── transform.py
│   ├── validate.py
│   ├── load.py
│   └── pipeline.py
├── logs/
├── scripts/
├── sql/
├── tests/
├── .env.example
├── requirements.txt
└── README.md
```

---

## 5. Persyaratan Sistem

Sebelum menjalankan project, pastikan perangkat telah memiliki:

- Python 3.10 atau lebih baru.
- PostgreSQL 14 atau lebih baru.
- Git.
- Koneksi internet untuk pengambilan sumber data referensi.

---

## 6. Instalasi dan Konfigurasi

### A. Clone Repository

```bash
git clone https://github.com/Hezirann/BIGDATA.git
cd BIGDATA
```

### B. Buat Virtual Environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### C. Instalasi Dependencies

```bash
pip install -r requirements.txt
```

### D. Membuat Database PostgreSQL

Buat tiga database berikut:

- `tubes_bigdata` — database utama.
- `tubes_bench` — database pengujian performa.
- `tubes_test` — database pengujian otomatis.

Database dapat dibuat melalui pgAdmin atau perintah:

```sql
CREATE DATABASE tubes_bigdata;
CREATE DATABASE tubes_bench;
CREATE DATABASE tubes_test;
```

### E. Konfigurasi Environment

Salin file `.env.example` menjadi `.env`.

Windows:

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

Sesuaikan konfigurasi database pada `.env`:

```env
DATABASE_URL=postgresql://postgres:PASSWORD@localhost:5432/tubes_bigdata

SOURCE2_URL=https://raw.githubusercontent.com/dr5hn/countries-states-cities-database/master/json/countries%2Bstates%2Bcities.json

SOURCE2_REFRESH=0

BENCH_DATABASE_URL=postgresql://postgres:PASSWORD@localhost:5432/tubes_bench
```

Ganti `PASSWORD` dengan password PostgreSQL milik masing-masing.

**Penting:** Jangan mengunggah file `.env` ke GitHub karena berisi informasi koneksi dan kredensial database.

---

## 7. Menyiapkan Dataset

Letakkan file ZIP dataset cuaca pada direktori utama project.

Jalankan:

```bash
python scripts/prepare_data.py "archive (2).zip"
```

Script akan mempersiapkan file CSV ke direktori:

```text
data/incoming/
```

Sumber data referensi kota dalam format JSON akan diunduh otomatis saat pertama kali pipeline dijalankan dan disimpan dalam cache lokal.

---

## 8. Menjalankan Pipeline

### A. Menjalankan ETL

```bash
python -m etl.pipeline "data/incoming/*.csv"
```

Pipeline ETL menjalankan proses ekstraksi, transformasi menggunakan Python, validasi, dan pemuatan data ke warehouse.

### B. Menjalankan ELT

```bash
python -m elt.pipeline "data/incoming/*.csv"
```

Pipeline ELT memuat data mentah terlebih dahulu, kemudian menjalankan transformasi SQL pada PostgreSQL.

### C. Menjalankan Aplikasi Streamlit

```bash
streamlit run app/main.py
```

Aplikasi menyediakan fitur:

- Upload data CSV.
- Pemilihan pipeline ETL, ELT, atau keduanya.
- Menjalankan pemrosesan data.
- Melihat riwayat dan log pipeline.
- Melihat hasil data warehouse.

---

## 9. Pengujian dan Evaluasi

Pengujian dilakukan untuk memastikan pipeline menghasilkan data yang benar dan memenuhi kebutuhan analisis.

### A. Pengujian Data

Pengujian dilakukan menggunakan data tambahan, termasuk skenario pengujian dengan file berisi **500 baris data**.

Aspek yang diperiksa:

- Apakah file berhasil diunggah.
- Apakah pipeline berhasil dijalankan.
- Apakah jumlah baris yang diproses sesuai.
- Apakah data masuk ke tabel tujuan.
- Apakah hasil transformasi sesuai dengan aturan yang ditentukan.
- Apakah data duplikat dan missing values ditangani dengan benar.
- Apakah hasil dashboard berubah setelah data diperbarui.

### B. Pengujian Kualitas Data

Validasi mencakup enam aturan kualitas data yang diterapkan pada pipeline ETL dan ELT.

### C. Pengujian Performa

Eksperimen membandingkan ETL dan ELT pada beberapa skala data:

| Skala Pengujian | Jumlah Pengulangan |
|---|---:|
| 25% | 3 kali |
| 50% | 3 kali |
| 75% | 3 kali |
| 100% | 3 kali |

Parameter evaluasi:

- Waktu ekstraksi.
- Waktu transformasi.
- Waktu pemuatan.
- Total waktu pemrosesan.
- Penggunaan memori Python.
- Penggunaan memori PostgreSQL.
- Ukuran penyimpanan.
- Kualitas hasil pemrosesan.

---

## 10. Menjalankan Pengujian dan Query Analitik

| Perintah | Fungsi |
|---|---|
| `python scripts/run_queries.py` | Menjalankan 8 query analitik |
| `python scripts/run_experiments.py` | Menjalankan eksperimen perbandingan ETL dan ELT |
| `python scripts/make_docs.py` | Membuat diagram, data dictionary, dan grafik |
| `python scripts/build_report.py` | Menyusun laporan DOCX |
| `python -m pytest` | Menjalankan pengujian otomatis |

**Perhatian:** Script eksperimen menggunakan database `tubes_bench` dan membangun ulang skema pengujiannya. Script pengujian otomatis juga dapat menghapus skema pada database pengujian yang dikonfigurasi. Jangan arahkan keduanya ke database utama yang berisi data penting.

---

## 11. Dashboard dan Visualisasi

### Streamlit

Streamlit digunakan sebagai antarmuka untuk mengunggah data, menjalankan pipeline, dan memantau hasil pemrosesan.

### Microsoft Power BI

Power BI digunakan untuk menyajikan hasil analisis dalam bentuk dashboard interaktif, meliputi:

- Ringkasan performa data cuaca.
- Tren suhu dan curah hujan.
- Perbandingan kondisi cuaca antar kota.
- Distribusi kategori curah hujan.
- Perbandingan performa ETL dan ELT.
- Penggunaan memori dan penyimpanan.
- Hasil pengujian kualitas data.

Dashboard dapat diperbarui melalui proses refresh data setelah database memperoleh data baru. Ketersediaan refresh otomatis dan akses online bergantung pada konfigurasi deployment serta koneksi database.

---

## 12. Deployment

Aplikasi Streamlit direncanakan untuk di-deploy agar dapat diakses melalui tautan publik.

Komponen deployment:

- **Repository:** GitHub.
- **Aplikasi web:** Streamlit Community Cloud.
- **Database:** PostgreSQL cloud.
- **Dashboard analitik:** Power BI Service.

Konfigurasi kredensial dan koneksi database untuk deployment dilakukan melalui pengaturan Secrets pada platform hosting, bukan dengan mengunggah file `.env`.

---

## 13. Catatan dan Batasan

- ETL melakukan transformasi menggunakan Python sebelum data dimuat ke warehouse.
- ELT melakukan transformasi menggunakan SQL setelah data mentah dimuat.
- Hasil kedua pipeline dapat memiliki perbedaan karena pendekatan transformasi dan penanganan data yang berbeda.
- Pengunggahan ulang file yang identik dapat dilewati berdasarkan mekanisme idempotensi aplikasi.
- Penambahan kolom baru pada tabel warehouse yang sudah ada mungkin memerlukan penyesuaian struktur tabel.
- Dashboard Power BI memerlukan koneksi dan refresh terhadap sumber data yang digunakan.

---

## 14. Dokumentasi

Dokumentasi pendukung project tersedia pada direktori `docs/`, antara lain:

- Arsitektur sistem.
- Entity Relationship Diagram (ERD).
- Data dictionary.
- Hasil eksperimen.
- Hasil profiling data.
- Grafik evaluasi.
- Laporan project.

---

## 15. Repository

Source code project:

[GitHub — BIGDATA](https://github.com/Hezirann/BIGDATA)

