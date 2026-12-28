"""Extract ETL: tanpa cleaning, rename, ubah tipe, atau buang baris."""
import json, time
from pathlib import Path
import pandas as pd
from common import config, sources


def extract_etl_source1(src_path: str, raw_dir: str | None = None, run=None) -> pd.DataFrame:
    """Sumber 1: file CSV cuaca per jam. Semua nilai dibaca sebagai teks apa adanya."""
    start = time.perf_counter()
    src = Path(src_path)
    out = sources.archive_raw(src, "source1_weather", Path(raw_dir) if raw_dir else None)
    df = pd.read_csv(out, dtype=str, encoding="utf-8-sig")  # header ganda uvIndex -> uvIndex.1
    df.attrs["source_file"] = src.name
    if run:
        run.log("extract:source1", source=src.name, fmt="CSV", rows=len(df), cols=df.shape[1],
                size_mb=out.stat().st_size / 1e6, duration_s=time.perf_counter() - start)
    return df


def extract_etl_source2(run=None) -> pd.DataFrame:
    """Sumber 2: JSON negara-negara bagian-kota via HTTP. Satu baris per negara."""
    start = time.perf_counter()
    path, how = sources.fetch_source2()
    with open(path, encoding="utf-8") as f:
        df = pd.DataFrame(json.load(f))
    if run:
        run.log("extract:source2", source="countries_states_cities", fmt="JSON", rows=len(df),
                cols=df.shape[1], size_mb=path.stat().st_size / 1e6,
                duration_s=time.perf_counter() - start, message=f"diambil dari {how}")
    return df
