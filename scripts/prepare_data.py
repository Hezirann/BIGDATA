"""Siapkan data mentah: ekstrak arsip Kaggle lalu injeksi noise yang terdokumentasi.
File asli disimpan di data/original/, file sumber pipeline di data/incoming/."""
import argparse, csv, json, random, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MISSING = {"tempC": 0.01, "humidity": 0.01, "pressure": 0.01, "windspeedKmph": 0.01,
           "visibility": 0.01, "precipMM": 0.005}
DUP_RATE, SEED = 0.015, 42


def inject(src: Path, dst: Path, manifest) -> dict:
    rng = random.Random(f"{SEED}-{src.name}")
    with open(src, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    header, data = rows[0], rows[1:]
    counts = {"rows_original": len(data)}
    for col, rate in MISSING.items():
        j = header.index(col)
        picked = rng.sample(range(len(data)), int(len(data) * rate))
        for i in picked:
            manifest.writerow([dst.name, "missing", data[i][0], col, data[i][j]])
            data[i][j] = ""
        counts[f"missing_{col}"] = len(picked)
    dups = rng.sample(range(len(data)), int(len(data) * DUP_RATE))
    for i in dups:
        manifest.writerow([dst.name, "duplicate_row", data[i][0], "", ""])
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(data)
        w.writerows(data[i] for i in dups)  # duplikat ditambahkan di akhir file
    counts["duplicates_added"] = len(dups)
    counts["rows_after"] = len(data) + len(dups)
    return counts


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("zip_path")
    args = ap.parse_args()
    orig, inc = ROOT / "data" / "original", ROOT / "data" / "incoming"
    orig.mkdir(parents=True, exist_ok=True)
    inc.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.zip_path) as z:
        z.extractall(orig)
    summary = {}
    with open(ROOT / "docs" / "noise_manifest.csv", "w", newline="", encoding="utf-8") as m:
        manifest = csv.writer(m)
        manifest.writerow(["file", "type", "date_time", "column", "original_value"])
        for src in sorted(orig.glob("*.csv")):
            summary[src.name] = inject(src, inc / src.name, manifest)
    (ROOT / "docs" / "noise_summary.json").write_text(
        json.dumps({"seed": SEED, "missing_rates": MISSING, "duplicate_rate": DUP_RATE,
                    "files": summary}, indent=2))
    print(json.dumps(summary, indent=1))
