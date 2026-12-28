"""Extract-Load ELT: data mentah langsung ke schema raw, tanpa preprocessing."""
import time
from pathlib import Path
from common import config, sources

COLS = ['uvIndex_1' if i == 6 else c for i, c in enumerate(config.SOURCE1_HEADER)]


def _log_load(conn, batch, table, source, fmt, rows, cols, size_mb, digest, status):
    types = conn.execute(
        "SELECT string_agg(column_name||':'||data_type, ', ' ORDER BY ordinal_position) "
        "FROM information_schema.columns WHERE table_schema='raw' AND table_name=%s",
        (table.split(".")[1],)).fetchone()[0]
    conn.execute(
        "INSERT INTO meta.load_log(batch_id,table_name,source,format,row_count,column_count,size_mb,"
        "columns_and_types,file_sha256,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (batch, table, source, fmt, rows, cols, size_mb, types, digest, status))


def extract(files: list, run):
    """Extract: arsipkan file apa adanya, hitung sidik jari, ambil sumber 2."""
    start = time.perf_counter()
    archived = [(f.name, a := sources.archive_raw(f, "source1_weather"), sources.sha256(a)) for f in files]
    path2, how = sources.fetch_source2()
    src2 = (path2, how, sources.sha256(path2))
    run.durations["extract"] = time.perf_counter() - start
    run.log("extract:sources", source="source1_weather + source2_cities", fmt="CSV+JSON",
            duration_s=run.durations["extract"], message=f"sumber 2 dari {how}")
    return archived, src2


def load_source1(conn, name: str, archived: Path, digest: str, run) -> int:
    """COPY byte CSV apa adanya. File identik (nama + sha256) tidak dimuat dua kali."""
    start = time.perf_counter()
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext('elt_raw'))")
        done = cur.execute("SELECT count(*) FROM raw.source1_weather WHERE _file_sha256=%s "
                           "AND _source_file=%s", (digest, name)).fetchone()[0]
        if done:
            rows, status = 0, "SKIPPED"
        else:
            cur.execute("CREATE TEMP TABLE s1 (LIKE raw.source1_weather) ON COMMIT DROP")
            cur.execute("ALTER TABLE s1 DROP _row_num, DROP _loaded_at, DROP _source_file, "
                        "DROP _file_sha256, DROP _batch_id")
            names = ",".join(f'"{c}"' for c in COLS)
            with cur.copy(f"COPY s1({names}) FROM STDIN WITH (FORMAT csv, HEADER true)") as cp, \
                    open(archived, "rb") as f:
                while chunk := f.read(1 << 20):
                    cp.write(chunk)
            cur.execute(f"INSERT INTO raw.source1_weather({names},_source_file,_file_sha256,_batch_id) "
                        f"SELECT {names},%s,%s,%s FROM s1", (name, digest, run.batch_id))
            rows, status = cur.rowcount, "SUCCESS"
            cur.execute("DROP TABLE s1")  # beberapa file dimuat dalam satu transaksi
        size = archived.stat().st_size / 1e6
        _log_load(conn, run.batch_id, "raw.source1_weather", name, "CSV", rows, len(COLS),
                  size, digest, status)
    run.log("load:raw.source1_weather", source=name, fmt="CSV", rows=rows, cols=len(COLS),
            size_mb=size, duration_s=time.perf_counter() - start, status=status,
            message="file sudah pernah dimuat" if status == "SKIPPED" else "")
    return rows


def load_source2(conn, src2: tuple, run) -> int:
    """JSON kota dimuat sebagai JSONB, satu baris per elemen (negara)."""
    start = time.perf_counter()
    path, how, digest = src2
    with conn.transaction(), conn.cursor() as cur:
        rows = cur.execute("SELECT count(*) FROM raw.source2_cities WHERE _file_sha256=%s",
                           (digest,)).fetchone()[0]
        status = "SKIPPED"
        if not rows:
            cur.execute("INSERT INTO raw.source2_cities(payload,_source_file,_file_sha256,_batch_id) "
                        "SELECT e,%s,%s,%s FROM jsonb_array_elements(%s::jsonb) e",
                        (path.name, digest, run.batch_id, path.read_text(encoding="utf-8")))
            rows, status = cur.rowcount, "SUCCESS"
        size = path.stat().st_size / 1e6
        _log_load(conn, run.batch_id, "raw.source2_cities", "countries_states_cities", "JSON",
                  rows, 1, size, digest, status)
    run.log("load:raw.source2_cities", source="countries_states_cities", fmt="JSON", rows=rows, cols=1,
            size_mb=size, duration_s=time.perf_counter() - start, status=status,
            message=f"diambil dari {how}")
    return rows
