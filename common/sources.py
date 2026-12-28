"""Pengambilan file sumber apa adanya (dipakai ETL dan ELT)."""
import csv, datetime as dt, hashlib, os, shutil, time, urllib.request
from pathlib import Path
from . import config


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def archive_raw(src: Path, source_name: str, raw_root: Path | None = None) -> Path:
    """Salin byte-per-byte ke data/raw/<sumber>/<tanggal>/. File lama tidak ditimpa."""
    out_dir = (raw_root or config.RAW) / source_name / dt.date.today().isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / src.name
    if out.exists() and sha256(out) != sha256(src):
        out = out_dir / f"{src.stem}_{sha256(src)[:8]}{src.suffix}"
    if not out.exists():
        shutil.copy2(src, out)
    return out


def fetch_source2(retries: int = 3) -> tuple[Path, str]:
    """Ambil JSON kota lewat HTTP. Mengembalikan (path, 'http' | 'cache')."""
    cached = sorted((config.RAW / "source2_cities").glob("*/cities.json"))
    if cached and os.getenv("SOURCE2_REFRESH", "0") != "1":
        return cached[-1], "cache"
    out_dir = config.RAW / "source2_cities" / dt.date.today().isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    out, tmp = out_dir / "cities.json", out_dir / "cities.json.part"
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(config.SOURCE2_URL, timeout=120) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            tmp.replace(out)
            return out, "http"
        except Exception:
            if attempt == retries:
                if cached:
                    return cached[-1], "cache"
                raise
            time.sleep(2 ** attempt)


def check_source1(path: Path) -> list[str]:
    """Validasi format dan struktur file cuaca. Mengembalikan daftar masalah."""
    if Path(path).suffix.lower() != ".csv":
        return ["Format harus .csv"]
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader, [])
            first = next(reader, None)
    except (UnicodeDecodeError, csv.Error) as e:
        return [f"File bukan CSV UTF-8 yang valid: {e}"]
    if header != config.SOURCE1_HEADER:
        missing = sorted(set(config.SOURCE1_HEADER) - set(header))
        extra = sorted(set(header) - set(config.SOURCE1_HEADER))
        return [f"Struktur kolom tidak sesuai. Kurang: {missing or '-'}; berlebih: {extra or '-'}; "
                "urutan 25 kolom harus sama dengan spesifikasi."]
    if first is None:
        return ["File tidak memiliki baris data"]
    return []
