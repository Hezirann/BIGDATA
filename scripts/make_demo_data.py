"""Bagi data sumber menjadi 'awal' dan 'data baru' untuk demonstrasi upload (tanpa data karangan).
   data/demo/awal  : s.d. 2019-11-30     data/demo/baru : 2019-12-01 ke atas"""
import csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import config

CUT = "2019-12-01"
for part in ("awal", "baru"):
    (config.ROOT / "data" / "demo" / part).mkdir(parents=True, exist_ok=True)
for src in sorted(config.INCOMING.glob("*.csv")):
    with open(src, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    for part, keep in (("awal", lambda t: t < CUT), ("baru", lambda t: t >= CUT)):
        with open(config.ROOT / "data" / "demo" / part / src.name, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([rows[0]] + [r for r in rows[1:] if keep(r[0])])
    print(src.name, "siap")
