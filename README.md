# Pipeline ETL & ELT — Cuaca 8 Kota India

Sumber 1: CSV cuaca per jam (Kaggle "Historical Weather Data for Indian Cities", data dari worldweatheronline).
Sumber 2: JSON negara–negara bagian–kota (github.com/dr5hn/countries-states-cities-database, ODbL).

## Jalankan dari kondisi bersih
Butuh Python 3.10+ dan PostgreSQL 14+ lokal (diuji: Python 3.12, PostgreSQL 16).
**Jangan pakai Neon paket gratis**: hasil penuh ±1,1 GB.

```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
createdb -U postgres tubes_bigdata   # atau buat lewat pgAdmin
createdb -U postgres tubes_bench
createdb -U postgres tubes_test
copy .env.example .env            # Linux/macOS: cp; lalu isi password
python scripts/prepare_data.py "archive (2).zip"
python -m etl.pipeline data/incoming/*.csv
python -m elt.pipeline data/incoming/*.csv
streamlit run app/main.py         # upload & pantau pipeline
```
Sumber 2 diunduh otomatis (±62 MB) pada run pertama lalu disimpan di `data/raw/source2_cities/`.

## Demo data baru
```bash
python scripts/make_demo_data.py
```
Pada database kosong: proses `data/demo/awal/*.csv`, lalu unggah file dari `data/demo/baru/` lewat Streamlit
dan klik Refresh di Power BI. Jika data penuh sudah dimuat, unggahan ulang tidak menambah baris (idempoten).

## Aturan file upload
CSV UTF-8, 25 kolom dengan urutan sama seperti sumber, `date_time` = `YYYY-MM-DD HH:MM:SS`,
nama file diawali nama kota (`delhi_2020.csv`, `bombay.csv`) yang ada di sumber 2.

## Lainnya
| Perintah | Fungsi |
|---|---|
| `python scripts/run_queries.py` | 8 query analitik |
| `python scripts/run_experiments.py` | eksperimen 25–100%, 3 ulangan (menghapus skema di `tubes_bench`) |
| `python scripts/make_docs.py` | diagram, data dictionary, grafik |
| `python scripts/build_report.py` | susun ulang laporan DOCX |
| `python -m pytest` | pengujian; isi env `TEST_DATABASE_URL` (skema database itu dihapus) |

## Struktur
`etl/` extract, transform, validate, load · `elt/` extract_load + `sql/01–05` · `sql/` DDL dan query ·
`app/` UI · `common/` konfigurasi dan log · `dashboard/` panduan Power BI · `docs/` diagram, hasil · `logs/`

## Batasan
- ETL memproses per batch (imputasi dan IQR dihitung dari file yang diunggah); ELT membangun ulang dari seluruh raw.
  Untuk data tambahan, hasil keduanya bisa sedikit berbeda.
- ELT melewati file yang identik (nama + isi) dengan yang pernah dimuat, jadi mengunggah ulang versi lama
  tidak menimpa koreksi yang lebih baru.
- Kolom baru pada tabel ETL yang sudah ada perlu `ALTER TABLE`.

## Pengakuan penggunaan AI
Kode dan draf dokumentasi proyek ini disusun dengan bantuan Claude (Anthropic). Sesuai panduan §12,
sesuaikan pernyataan ini dan pastikan setiap anggota memahami seluruh kode.
