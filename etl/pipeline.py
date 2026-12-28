"""Orkestrasi ETL: extract -> transform (pandas) -> validasi -> load."""
import argparse, glob, sys, time
from pathlib import Path
from common import db, sources
from common.runlog import Run
from . import extract, load, transform, validate


def run_etl(files: list, on_event=None) -> dict:
    files = [Path(f) for f in files]
    db.init_database()
    run = Run("ETL", files, on_event)
    rows_in = None
    try:
        for f in files:
            if problems := sources.check_source1(f):
                raise ValueError(f"{f.name}: {'; '.join(problems)}")
        t = time.perf_counter()
        frames = [extract.extract_etl_source1(str(f), run=run) for f in files]
        countries = extract.extract_etl_source2(run=run)
        run.durations["extract"] = time.perf_counter() - t
        rows_in = sum(map(len, frames))

        with run.stage("transform", "standardize") as info:
            df = transform.standardize(frames)
            cities = transform.cities_from_source2(countries)
            del frames, countries
            info.update(rows=len(df), cols=df.shape[1])
        with run.stage("transform", "validate_before") as info:
            base = validate.baseline(df)
            known = set(cities["city_name"])
            before = validate.validate(df, known, base)
            run.save_validation("before", before)
            info["message"] = f"{sum(r['status'] == 'PASS' for r in before)}/6 PASS"
            missing = df[transform.NUMERIC].isna().sum()
        with run.stage("transform", "deduplicate") as info:
            n = len(df)
            df = transform.deduplicate(df)
            info.update(rows=len(df), message=f"{n} -> {len(df)} (dibuang {n - len(df)})")
        with run.stage("transform", "impute_missing") as info:
            n_missing = int(df[transform.NUMERIC].isna().sum().sum())
            df = transform.impute(df)
            info.update(rows=len(df), message=f"{n_missing} nilai diinterpolasi; mentah: "
                        f"{ {k: int(v) for k, v in missing.items() if v} }")
        with run.stage("transform", "outlier_iqr") as info:
            df, stats = transform.cap_outliers(df)
            info.update(rows=len(df), message=f"di-cap per kolom: {stats}")
        with run.stage("transform", "enrich_join_features") as info:
            df, join = transform.enrich(df, cities)
            info.update(rows=len(df), cols=df.shape[1], message=str(join))
        with run.stage("transform", "validate_after") as info:
            after = validate.validate(df, known, base)
            run.save_validation("after", after)
            failed = [r for r in after if r["status"] == "FAIL"]
            info["message"] = f"{6 - len(failed)}/6 PASS"
            if failed:
                raise ValueError("Validasi gagal, data tidak dimuat: "
                                 + "; ".join(f"{r['rule']} ({r['detail']})" for r in failed))
        t = time.perf_counter()
        conn = run.connect()
        try:
            changed = load.load_star(conn, df, run.batch_id, run)
        finally:
            conn.close()
        run.durations["load"] = time.perf_counter() - t
        return run.finish("SUCCESS", rows_in, len(df), f"baris fakta baru/berubah: {changed}")
    except Exception as e:
        run.log("pipeline", status="FAILED", message=str(e)[:1000])
        return run.finish("FAILED", rows_in, None, str(e))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    # PowerShell tidak mengembangkan *.csv sendiri
    paths = [m for a in ap.parse_args().files for m in (sorted(glob.glob(a)) or [a])]
    result = run_etl(paths, lambda e: print(e, flush=True))
    print(result)
    sys.exit(result["status"] != "SUCCESS")
