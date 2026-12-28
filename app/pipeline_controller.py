"""Validasi upload dan eksekusi pipeline. Dipakai UI Streamlit dan pengujian."""
import csv, datetime as dt, json, re
from pathlib import Path
from common import config, sources
from etl.pipeline import run_etl
from elt.pipeline import run_elt

PIPELINES = {"ETL": run_etl, "ELT": run_elt}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")


def known_cities() -> set:
    path, _ = sources.fetch_source2()
    with open(path, encoding="utf-8") as f:
        india = next(c for c in json.load(f) if c["iso2"] == "IN")
    return {c["name"] for s in india["states"] for c in s["cities"]}


def save_upload(name: str, content: bytes) -> Path:
    safe = re.sub(r"[^A-Za-z0-9 _.\-]", "_", Path(name).name)
    folder = config.INCOMING / "uploads" / dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    (folder / safe).write_bytes(content)
    return folder / safe


def validate_upload(path: Path, cities: set | None = None) -> list[str]:
    """Format, struktur kolom, isi tanggal, dan sumber (nama kota dikenal)."""
    problems = sources.check_source1(path)
    if problems:
        return problems
    city = config.city_from_filename(path.name)
    if city not in (cities or known_cities()):
        problems.append(f"Kota '{city}' tidak ada di sumber 2. Nama file harus "
                        "diawali nama kota, mis. delhi_2020.csv")
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        next(reader)
        bad_width = bad_date = total = 0
        for row in reader:
            total += 1
            if len(row) != len(config.SOURCE1_HEADER):
                bad_width += 1
            elif not DATE_RE.match(row[0]):
                bad_date += 1
    if bad_width:
        problems.append(f"{bad_width} baris memiliki jumlah kolom yang salah")
    if bad_date > 0.01 * total:
        problems.append(f"{bad_date} dari {total} baris memiliki date_time tidak valid")
    return problems


def run(pipeline: str, files: list, on_event=None) -> dict:
    return PIPELINES[pipeline](files, on_event)
