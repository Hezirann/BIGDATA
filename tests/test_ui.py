"""Uji antarmuka: tombol Jalankan benar-benar menjalankan pipeline.
File uploader diganti objek tiruan karena AppTest belum mendukung upload."""
import itertools, os, shutil
import psycopg
import pytest
import streamlit
from streamlit.testing.v1 import AppTest
from common import config

SRC = config.INCOMING / "delhi.csv"
TEST_URL = os.getenv("TEST_DATABASE_URL")


@pytest.mark.skipif(not (TEST_URL and SRC.exists()), reason="butuh TEST_DATABASE_URL dan data")
def test_run_button_executes_both_pipelines(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", TEST_URL)
    monkeypatch.setattr(config, "LOGS", tmp_path / "logs")
    with psycopg.connect(TEST_URL, autocommit=True) as c:
        c.execute("DROP SCHEMA IF EXISTS etl, raw, staging, elt_mart, meta CASCADE")
    with open(SRC, "rb") as f:
        content = b"".join(itertools.islice(f, 241))

    class Upload:
        name = "delhi_ui.csv"

        def getvalue(self):
            return content

    monkeypatch.setattr(streamlit, "file_uploader", lambda *a, **k: [Upload()])
    before = set((config.INCOMING / "uploads").glob("*"))
    app = AppTest.from_file(str(config.ROOT / "app" / "main.py"), default_timeout=120).run()
    app.radio[0].set_value("Keduanya (berurutan, independen)")
    app.button[0].click().run()
    for new in set((config.INCOMING / "uploads").glob("*")) - before:
        shutil.rmtree(new)
    assert not app.exception
    assert len(app.success) == 2, [e.value for e in app.error]
    with psycopg.connect(TEST_URL) as c:
        assert c.execute("SELECT count(*) FROM etl.fact_weather").fetchone()[0] == 240
        assert c.execute("SELECT count(*) FROM elt_mart.weather_hourly").fetchone()[0] == 240
