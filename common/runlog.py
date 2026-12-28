"""Pencatatan batch, tahap, memori, dan log. Dipakai kedua pipeline."""
import csv, datetime as dt, threading, time, uuid
from contextlib import contextmanager
import psutil
from . import config, db

FIELDS = ["timestamp", "batch_id", "pipeline", "stage", "source", "format",
          "rows", "cols", "size_mb", "duration_s", "status", "message"]


class MemorySampler(threading.Thread):
    """Puncak memori proses Python (RSS) dan backend PostgreSQL (hanya bila lokal)."""
    def __init__(self, pg_pids):
        super().__init__(daemon=True)
        self.py = psutil.Process()
        self.pg_pids, self.peak_py, self.peak_pg = pg_pids, 0.0, 0.0
        self._halt = threading.Event()

    def _pg_private(self) -> float:
        total = 0
        for pid in list(self.pg_pids):
            try:
                p = psutil.Process(pid)
                if "postgres" not in p.name():
                    continue
                m = p.memory_info()
                total += m.rss - getattr(m, "shared", 0)
            except psutil.Error:
                pass
        return total / 1e6

    def run(self):
        while not self._halt.is_set():
            self.peak_py = max(self.peak_py, self.py.memory_info().rss / 1e6)
            self.peak_pg = max(self.peak_pg, self._pg_private())
            self._halt.wait(0.1)

    def stop(self):
        self._halt.set()
        self.join()


class Run:
    def __init__(self, pipeline: str, files: list, on_event=None):
        self.pipeline = pipeline
        self.batch_id = f"{pipeline}-{dt.datetime.now():%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}"
        self.on_event = on_event or (lambda e: None)
        self.pg_pids: set[int] = set()
        self.durations = {"extract": 0.0, "transform": 0.0, "load": 0.0}
        self.meta = db.connect(autocommit=True)
        self.meta.execute(
            "INSERT INTO meta.pipeline_run(batch_id,pipeline,source_files,status) VALUES (%s,%s,%s,'RUNNING')",
            (self.batch_id, pipeline, ", ".join(f.name for f in files)))
        self.sampler = MemorySampler(self.pg_pids)
        self.sampler.start()
        self.t0 = time.perf_counter()

    def connect(self):
        conn = db.connect()
        self.pg_pids.add(conn.info.backend_pid)
        conn.commit()
        return conn

    def log(self, stage, source="", fmt="", rows=None, cols=None, size_mb=None,
            duration_s=None, status="SUCCESS", message=""):
        row = dict(zip(FIELDS, [dt.datetime.now().isoformat(timespec="seconds"), self.batch_id,
                                self.pipeline, stage, source, fmt, rows, cols,
                                None if size_mb is None else round(size_mb, 3),
                                None if duration_s is None else round(duration_s, 3), status, message]))
        config.LOGS.mkdir(exist_ok=True)
        path = config.LOGS / f"{self.pipeline.lower()}_log.csv"
        new = not path.exists()
        with open(path, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, FIELDS)
            if new:
                w.writeheader()
            w.writerow(row)
        self.meta.execute(
            f"INSERT INTO meta.stage_log({','.join(FIELDS[1:])}) VALUES ({','.join(['%s'] * 11)})",
            [row[k] for k in FIELDS[1:]])
        self.on_event(row)

    @contextmanager
    def stage(self, phase: str, step: str):
        """Ukur satu langkah; isi dict info untuk melengkapi log."""
        info, start = {}, time.perf_counter()
        self.on_event({"stage": f"{phase}:{step}", "status": "RUNNING"})
        try:
            yield info
        except Exception as e:
            self.log(f"{phase}:{step}", duration_s=time.perf_counter() - start,
                     status="FAILED", message=f"{type(e).__name__}: {e}"[:1000])
            raise
        dur = time.perf_counter() - start
        self.durations[phase] += dur
        self.log(f"{phase}:{step}", duration_s=dur, **info)

    def finish(self, status, rows_in=None, rows_out=None, message="") -> dict:
        self.sampler.stop()
        res = dict(batch_id=self.batch_id, pipeline=self.pipeline, status=status,
                   extract_s=self.durations["extract"], transform_s=self.durations["transform"],
                   load_s=self.durations["load"], total_s=time.perf_counter() - self.t0,
                   peak_python_mb=self.sampler.peak_py, peak_postgres_mb=self.sampler.peak_pg,
                   rows_in=rows_in, rows_out=rows_out, message=message[:2000])
        cols = [k for k in res if k not in ("batch_id", "pipeline")]
        self.meta.execute(
            f"UPDATE meta.pipeline_run SET {','.join(c + '=%s' for c in cols)}, finished_at=now() "
            "WHERE batch_id=%s", [res[c] for c in cols] + [self.batch_id])
        self.meta.close()
        return res

    def save_validation(self, phase: str, results: list[dict]):
        for r in results:
            self.meta.execute(
                "INSERT INTO meta.validation_result(batch_id,pipeline,phase,rule,violations,status,detail)"
                " VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (self.batch_id, self.pipeline, phase, r["rule"], r["violations"], r["status"], r["detail"]))
