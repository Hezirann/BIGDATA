"""Jalankan 8 query, simpan 10 baris pertama ke docs/query_results.json."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import config, db

blocks = (config.ROOT / "sql" / "analytics_queries.sql").read_text(encoding="utf-8").split("-- Q")[1:]
out = []
with db.connect() as conn:
    for b in blocks:
        head, sql = b.split("\n", 1)
        num, title = head.split("|")
        t = time.perf_counter()
        cur = conn.execute(sql.strip().rstrip(";"))
        rows = cur.fetchall()
        out.append({"q": int(num), "title": title.strip(), "columns": [c.name for c in cur.description],
                    "total_rows": len(rows), "seconds": round(time.perf_counter() - t, 3),
                    "rows": [[str(v) for v in r] for r in rows[:10]]})
        print(f"Q{num.strip()} {title.strip()}: {len(rows)} baris")
        for r in rows[:4]:
            print("   ", [str(v) for v in r])
(config.ROOT / "docs" / "query_results.json").write_text(json.dumps(out, indent=1))
