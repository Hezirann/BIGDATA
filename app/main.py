"""Antarmuka pengujian:  streamlit run app/main.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
from app import pipeline_controller as pc
from common import db

st.set_page_config(page_title="Pipeline Cuaca India", layout="wide")


def query(sql, params=None) -> pd.DataFrame:
    with db.connect() as conn:
        cur = conn.execute(sql, params)
        return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


@st.cache_data(show_spinner="Memuat daftar kota (sumber 2)...")
def cities():
    return pc.known_cities()


db.init_database()
st.title("Pipeline ETL & ELT: Cuaca Kota-kota India")
upload_tab, history_tab, result_tab = st.tabs(["Proses data", "Riwayat & log", "Hasil warehouse"])

with upload_tab:
    files = st.file_uploader("File CSV cuaca (25 kolom; nama diawali nama kota)", type=["csv"],
                             accept_multiple_files=True)
    choice = st.radio("Pipeline", ["ETL", "ELT", "Keduanya (berurutan, independen)"], horizontal=True)
    if st.button("Jalankan", type="primary", disabled=not files):
        paths, errors = [], []
        for f in files:
            p = pc.save_upload(f.name, f.getvalue())
            errors += [f"{f.name}: {m}" for m in pc.validate_upload(p, cities())]
            paths.append(p)
        if errors:
            st.error("Upload ditolak:\n\n" + "\n\n".join(errors))
        else:
            for name in (["ETL", "ELT"] if choice.startswith("Kedua") else [choice]):
                with st.status(f"{name} berjalan...", expanded=True) as status:
                    def show(e):
                        if e["status"] != "RUNNING":
                            rows = "" if e.get("rows") is None else f" | baris: {e['rows']:,}"
                            st.write(f"{e['status']} · {e['stage']}{rows} · {e.get('duration_s') or 0}s "
                                     f"{e.get('message') or ''}")
                    res = pc.run(name, paths, show)
                    ok = res["status"] == "SUCCESS"
                    status.update(label=f"{name}: {res['status']}", state="complete" if ok else "error")
                if ok:
                    st.success(f"Batch {res['batch_id']} berhasil. Klik Refresh di Power BI.")
                    a, b, c = st.columns(3)
                    a.metric("Baris masuk", f"{res['rows_in']:,}")
                    b.metric("ETL: baris batch / ELT: total mart", f"{res['rows_out']:,}")
                    c.metric("Waktu total (detik)", f"{res['total_s']:.1f}")
                else:
                    st.error(res["message"])
                st.dataframe(query("SELECT phase,rule,violations,status,detail FROM meta.validation_result "
                                   "WHERE batch_id=%s ORDER BY phase DESC, rule", (res["batch_id"],)),
                             hide_index=True)

with history_tab:
    runs = query("SELECT * FROM meta.pipeline_run ORDER BY started_at DESC LIMIT 100")
    st.dataframe(runs, hide_index=True)
    if len(runs):
        batch = st.selectbox("Lihat log batch", runs["batch_id"])
        st.dataframe(query("SELECT * FROM meta.stage_log WHERE batch_id=%s ORDER BY log_id", (batch,)),
                     hide_index=True)

with result_tab:
    for label, view in (("ETL", "etl.v_dashboard"), ("ELT", "elt_mart.v_dashboard")):
        if query("SELECT to_regclass(%s) IS NOT NULL AS ok", (view,))["ok"][0]:
            st.subheader(label)
            st.dataframe(query(
                f"SELECT city_name, count(*) AS baris, max(date_time) AS data_terakhir, "
                f"round(avg(temp_c)::numeric,2) AS suhu_rata2, round(sum(precip_mm)::numeric,1) AS hujan_mm "
                f"FROM {view} GROUP BY 1 ORDER BY 1"), hide_index=True)
