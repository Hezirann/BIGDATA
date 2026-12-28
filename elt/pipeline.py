"""Orkestrasi ELT: extract-load ke raw, lalu transformasi SQL di warehouse."""
import argparse, glob, sys, time
from pathlib import Path
from common import config, db, sources
from common.runlog import Run
from . import extract_load

SQL_DIR = Path(__file__).parent / "sql"
STEPS = ["01_staging_clean", "02_join", "03_features", "04_mart_aggregates"]


def run_elt(files: list, on_event=None) -> dict:
    files = [Path(f) for f in files]
    db.init_database()
    run = Run("ELT", files, on_event)
    rows_in = None
    try:
        for f in files:
            if problems := sources.check_source1(f):
                raise ValueError(f"{f.name}: {'; '.join(problems)}")
        archived, src2 = extract_load.extract(files, run)
        conn = run.connect()
        try:
            # Load + transform dalam SATU transaksi: bila validasi gagal, data buruk tidak
            # tertinggal di raw dan dashboard tidak pernah melihat mart setengah jadi.
            with conn.transaction():
                conn.execute("SELECT pg_advisory_xact_lock(hashtext('elt_pipeline'))")
                t = time.perf_counter()
                rows_in = sum(extract_load.load_source1(conn, *a, run) for a in archived)
                extract_load.load_source2(conn, src2, run)
                run.durations["load"] = time.perf_counter() - t
                for step in STEPS:
                    with run.stage("transform", step):
                        db.run_sql_file(conn, SQL_DIR / f"{step}.sql")
                with run.stage("transform", "05_validate") as info:
                    cur = conn.execute((SQL_DIR / "05_validate.sql").read_text(encoding="utf-8"))
                    res = [dict(zip([c.name for c in cur.description], r)) for r in cur.fetchall()]
                    for phase in ("before", "after"):
                        run.save_validation(phase, [r for r in res if r["phase"] == phase])
                    failed = [r["rule"] for r in res if r["phase"] == "after" and r["status"] == "FAIL"]
                    info["message"] = f"{6 - len(failed)}/6 PASS"
                    if failed:
                        raise ValueError(f"Validasi gagal, mart dibatalkan (rollback): {failed}")
                rows_out = conn.execute("SELECT count(*) FROM elt_mart.weather_hourly").fetchone()[0]
            conn.commit()
        finally:
            conn.close()
        return run.finish("SUCCESS", rows_in, rows_out, f"baris raw baru: {rows_in}")
    except Exception as e:
        run.log("pipeline", status="FAILED", message=str(e)[:1000])
        return run.finish("FAILED", rows_in, None, str(e))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    # PowerShell tidak mengembangkan *.csv sendiri
    paths = [m for a in ap.parse_args().files for m in (sorted(glob.glob(a)) or [a])]
    result = run_elt(paths, lambda e: print(e, flush=True))
    print(result)
    sys.exit(result["status"] != "SUCCESS")
