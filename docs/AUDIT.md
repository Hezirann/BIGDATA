# Laporan audit awal (27 Desember 2026)

## Yang diterima
- Panduan tugas (PDF) dan spesifikasi pengerjaan.
- `archive (2).zip`: 8 CSV cuaca per jam, masing-masing 96.432 baris × 25 kolom, 2009-01-01 s.d. 2020-01-01.
- **Tidak ada folder/kode proyek sebelumnya**, sehingga proyek dibangun dari awal.

## Temuan pada data
| Temuan | Dampak | Perbaikan |
|---|---|---|
| 8 file berstruktur identik = satu sumber | Syarat 2 sumber tidak terpenuhi | Tambah sumber 2: JSON negara–kota (dr5hn, ODbL) via HTTP |
| 0 missing value, 0 duplikat | Syarat no. 5 tidak terpenuhi | Injeksi noise terdokumentasi (`scripts/prepare_data.py`, seed 42) |
| Header `uvIndex` muncul dua kali | Nama kolom ambigu | `uv_index_daily` / `uv_index_hourly` (interpretasi dari pola nilai; periksa sumber) |
| `totalSnow_cm` selalu 0 | Tidak informatif | Disimpan, tidak dianalisis |
| Tidak ada kolom ID/kota | Tidak bisa join | Kota dari nama file; kunci (kota, waktu) |
| Lisensi sumber 1 tidak ada di ZIP | Wajib dicantumkan | **Perlu Anda cek di halaman Kaggle** |

## Kesesuaian dan yang masih harus Anda kerjakan
- Selesai dan diuji: ETL, ELT, warehouse, 8 query, upload, validasi, eksperimen, diagram, data dictionary.
- Belum ada: file `.pbix` dan screenshot-nya, video demo, slide, tautan repository, nama/NIM, konfirmasi topik.
- Panduan merujuk "enam komponen arsitektur" pada Bagian 5, tetapi Bagian 5 tidak ada di PDF yang diterima;
  enam komponen di diagram adalah asumsi. Cocokkan dengan dosen.
