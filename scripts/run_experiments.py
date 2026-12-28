"""Eksperimen ETL vs ELT pada database terpisah (BENCH_DATABASE_URL).
   python scripts/run_experiments.py --fractions 25 50 75 100 --reps 1 2 3
PERINGATAN: skema pada database benchmark dihapus sebelum setiap percobaan."""
import argparse, csv, json, os, platform, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import psutil, psycopg
from common import config

SAMPLE = ROOT / "data" / "processed" / "bench"
CUTS = {}


def sample_files(fraction: int) -> list[str]:
    """Ambil fraction% pertama dari rentang waktu setiap kota (utuh per waktu)."""
    out_dir = SAMPLE / str(fraction)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for src in sorted(config.INCOMING.glob("*.csv")):
        dst = out_dir / src.name
        if not dst.exists():
            with open(src, newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            times = sorted({r[0] for r in rows[1:]})
            cut = times[int(len(times) * fraction / 100) - 1]
            with open(dst, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows([rows[0]] + [r for r in rows[1:] if r[0] <= cut])
        files.append(str(dst))
    return files


def one(pipeline: str, fraction: int, rep: int, bench: str, main: str):
    with psycopg.connect(bench, autocommit=True) as c:
        c.execute("DROP SCHEMA IF EXISTS etl, raw, staging, elt_mart, meta CASCADE")
        c.execute("CHECKPOINT")
    proc = subprocess.run(
        [sys.executable, "-m", f"{pipeline.lower()}.pipeline", *sample_files(fraction)], cwd=ROOT,
        env={**os.environ, "DATABASE_URL": bench}, capture_output=True, text=True)
    if proc.returncode:
        raise SystemExit(proc.stdout[-2000:] + proc.stderr[-2000:])
    schemas = ["etl"] if pipeline == "ETL" else ["raw", "staging", "elt_mart"]
    view = "etl.v_dashboard" if pipeline == "ETL" else "elt_mart.v_dashboard"
    with psycopg.connect(bench) as c:
        r = c.execute("SELECT extract_s,transform_s,load_s,total_s,peak_python_mb,peak_postgres_mb,rows_out "
                      "FROM meta.pipeline_run").fetchone()
        size = c.execute("SELECT sum(pg_total_relation_size(c.oid))/1e6 FROM pg_class c JOIN pg_namespace n "
                         "ON n.oid=c.relnamespace WHERE n.nspname=ANY(%s) AND c.relkind='r'",
                         (schemas,)).fetchone()[0]
        checks = c.execute("SELECT count(*) FILTER (WHERE status='PASS'), count(*) FROM meta.validation_result "
                           "WHERE phase='after'").fetchone()
        kpi = c.execute(f"SELECT avg(temp_c), sum(precip_mm), 100.0*avg(is_rainy::int) FROM {view}").fetchone()
    with psycopg.connect(main) as c:
        c.execute("DELETE FROM meta.experiment_result WHERE pipeline=%s AND fraction=%s AND repetition=%s",
                  (pipeline, fraction, rep))
        c.execute("INSERT INTO meta.experiment_result(pipeline,fraction,repetition,extract_s,transform_s,load_s,"
                  "total_s,peak_python_mb,peak_postgres_mb,rows_out,storage_mb,checks_passed,checks_total,"
                  "avg_temp_c,total_precip_mm,rainy_hour_pct) VALUES (" + ",".join(["%s"] * 16) + ")",
                  (pipeline, fraction, rep, *r, size, *checks, *kpi))
    print(pipeline, fraction, rep, f"total={r[3]:.1f}s rows={r[6]} size={float(size):.0f}MB", flush=True)


def environment(main: str):
    with psycopg.connect(main) as c:
        pg = c.execute("SHOW server_version").fetchone()[0]
        settings = {k: c.execute(f"SHOW {k}").fetchone()[0] for k in ("shared_buffers", "work_mem")}
    cpu = platform.processor()
    if Path("/proc/cpuinfo").exists():
        cpu = next((l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), cpu)
    info = {"cpu": cpu, "logical_cpu": os.cpu_count(), "ram_gb": round(psutil.virtual_memory().total / 1e9, 1),
            "os": platform.platform(), "python": platform.python_version(), "postgresql": pg, **settings}
    (ROOT / "docs" / "environment.json").write_text(json.dumps(info, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fractions", nargs="+", type=int, default=[25, 50, 75, 100])
    ap.add_argument("--reps", nargs="+", type=int, default=[1, 2, 3])
    a = ap.parse_args()
    main_url = config.database_url()
    bench_url = os.getenv("BENCH_DATABASE_URL")
    if not bench_url or bench_url == main_url:
        raise SystemExit("Isi BENCH_DATABASE_URL dengan database TERPISAH.")
    environment(main_url)
    for frac in a.fractions:
        for rep in a.reps:
            for p in (["ETL", "ELT"] if rep % 2 else ["ELT", "ETL"]):  # urutan diselang-seling
                one(p, frac, rep, bench_url, main_url)
