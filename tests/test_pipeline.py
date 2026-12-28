"""Pengujian. Unit: tanpa database. Integrasi: butuh TEST_DATABASE_URL (skemanya DIHAPUS)."""
import itertools, os
from pathlib import Path
import psycopg
import pytest
from common import config
from app import pipeline_controller as pc
from etl import extract, transform, validate

SRC = config.INCOMING / "delhi.csv"
TEST_URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not SRC.exists(), reason="jalankan scripts/prepare_data.py dulu")
CITIES = {"Delhi", "Mumbai"}


def sample(tmp_path, name, start, n, edit=None) -> Path:
    with open(SRC, encoding="utf-8") as f:
        header = next(f)
        rows = list(itertools.islice(f, start, start + n))
    if edit:
        rows = edit(rows)
    p = tmp_path / name
    p.write_text(header + "".join(rows), encoding="utf-8")
    return p


def set_field(row: str, column: str, value: str) -> str:
    cells = row.rstrip("\n").split(",")
    cells[config.SOURCE1_HEADER.index(column)] = value
    return ",".join(cells) + "\n"


def test_upload_rejects_bad_files(tmp_path):
    bad = tmp_path / "delhi_x.csv"
    bad.write_text("a,b\n1,2\n")
    assert pc.validate_upload(bad, CITIES)
    assert pc.validate_upload(tmp_path / "delhi.json", CITIES)
    assert pc.validate_upload(sample(tmp_path, "atlantis.csv", 0, 24), CITIES)
    assert pc.validate_upload(sample(tmp_path, "delhi_ok.csv", 0, 24), CITIES) == []


def test_extract_keeps_raw_bytes(tmp_path):
    p = sample(tmp_path, "delhi_a.csv", 0, 100)
    df = extract.extract_etl_source1(str(p), str(tmp_path / "raw"))
    assert df.shape == (100, 25)
    assert next((tmp_path / "raw").rglob("*.csv")).read_bytes() == p.read_bytes()


def test_transform_dedup_impute(tmp_path):
    p = sample(tmp_path, "delhi_b.csv", 0, 48,
               lambda r: [r[0], set_field(r[1], "tempC", "")] + r[2:] + [r[0]])
    df = transform.standardize([extract.extract_etl_source1(str(p), str(tmp_path / "raw"))])
    df = transform.deduplicate(df)
    assert len(df) == 48
    assert not transform.impute(df)["temp_c"].isna().any()


def test_validation_detects_violation(tmp_path):
    p = sample(tmp_path, "delhi_c.csv", 0, 24, lambda r: [set_field(r[0], "humidity", "150")] + r[1:])
    df = transform.standardize([extract.extract_etl_source1(str(p), str(tmp_path / "raw"))])
    res = {r["rule"]: r["status"] for r in validate.validate(df, CITIES, validate.baseline(df))}
    assert res["range_check"] == "FAIL" and res["uniqueness"] == "PASS"


@pytest.fixture
def clean_db(monkeypatch, tmp_path):
    if not TEST_URL:
        pytest.skip("TEST_DATABASE_URL belum diisi")
    assert TEST_URL != os.getenv("DATABASE_URL")
    monkeypatch.setenv("DATABASE_URL", TEST_URL)
    monkeypatch.setattr(config, "LOGS", tmp_path / "logs")
    with psycopg.connect(TEST_URL, autocommit=True) as c:
        c.execute("DROP SCHEMA IF EXISTS etl, raw, staging, elt_mart, meta CASCADE")

    def one(sql):
        with psycopg.connect(TEST_URL) as c:
            return c.execute(sql).fetchone()[0]
    return one


@pytest.mark.parametrize("name,table", [("ETL", "etl.fact_weather"), ("ELT", "elt_mart.weather_hourly")])
def test_load_idempotent_and_new_data(clean_db, tmp_path, name, table):
    first = sample(tmp_path, "delhi_1.csv", 0, 240)
    for _ in range(2):
        assert pc.run(name, [first])["status"] == "SUCCESS"
        assert clean_db(f"SELECT count(*) FROM {table}") == 240
    newer = sample(tmp_path, "delhi_2.csv", 240, 48)
    assert pc.run(name, [newer])["status"] == "SUCCESS"
    assert clean_db(f"SELECT count(*) FROM {table}") == 288  # dashboard view ikut bertambah
    view = "etl.v_dashboard" if name == "ETL" else "elt_mart.v_dashboard"
    assert clean_db(f"SELECT count(*) FROM {view}") == 288


@pytest.mark.parametrize("name", ["ETL", "ELT"])
def test_bad_data_is_not_loaded(clean_db, tmp_path, name):
    bad = sample(tmp_path, "delhi_bad.csv", 0, 48, lambda r: [set_field(r[0], "humidity", "150")] + r[1:])
    assert pc.run(name, [bad])["status"] == "FAILED"
    assert clean_db("SELECT to_regclass('elt_mart.weather_hourly') IS NULL")
    assert clean_db("SELECT count(*) FROM etl.fact_weather") == 0
    assert clean_db("SELECT count(*) FROM raw.source1_weather") == 0
    assert clean_db("SELECT count(*) FROM meta.pipeline_run WHERE status='FAILED'") == 1


def test_etl_and_elt_agree(clean_db, tmp_path):
    f = sample(tmp_path, "delhi_eq.csv", 0, 720)
    assert pc.run("ETL", [f])["status"] == "SUCCESS" and pc.run("ELT", [f])["status"] == "SUCCESS"
    diff = clean_db("SELECT count(*) FROM etl.v_dashboard a FULL JOIN elt_mart.v_dashboard b "
                    "USING (city_name, date_time) WHERE a.city_name IS NULL OR b.city_name IS NULL")
    assert diff == 0
    assert clean_db("SELECT abs((SELECT avg(temp_c) FROM etl.v_dashboard) - "
                    "(SELECT avg(temp_c) FROM elt_mart.v_dashboard))") < 0.05


@pytest.mark.parametrize("name", ["ETL", "ELT"])
def test_multi_file_batch(clean_db, tmp_path, name):
    files = [sample(tmp_path, "delhi_m.csv", 0, 48), sample(tmp_path, "bombay_m.csv", 0, 48)]
    res = pc.run(name, files)
    assert res["status"] == "SUCCESS", res["message"]
    assert res["rows_out"] == 96
