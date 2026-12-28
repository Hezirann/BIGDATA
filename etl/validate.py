"""Enam aturan kualitas data (pandas)."""
import pandas as pd

REQUIRED = ["city_name", "date_time", "temp_c", "humidity_pct", "pressure_mb", "precip_mm"]
RANGES = {"temp_c": (-10, 60), "humidity_pct": (0, 100), "pressure_mb": (870, 1085), "precip_mm": (0, 500)}
DIST_COLS = ["temp_c", "humidity_pct", "pressure_mb"]
DIST_LIMIT = 0.05  # pergeseran mean maksimum, dalam satuan simpangan baku data mentah


def _res(rule, violations, detail):
    return {"rule": rule, "violations": int(violations),
            "status": "PASS" if violations == 0 else "FAIL", "detail": detail}


def baseline(df: pd.DataFrame) -> dict:
    return {c: (float(df[c].mean()), float(df[c].std(ddof=0))) for c in DIST_COLS}


def validate(df: pd.DataFrame, known_cities: set, base: dict) -> list[dict]:
    out = [_res("uniqueness", df.duplicated(["city_name", "date_time"]).sum(), "duplikat (kota, waktu)")]
    nulls = df[REQUIRED].isna().sum()
    out.append(_res("null_check", nulls.sum(), ", ".join(f"{k}={v}" for k, v in nulls.items() if v) or "0 null"))
    bad = pd.Series(False, index=df.index)
    for c, (lo, hi) in RANGES.items():
        bad |= df[c].notna() & ~df[c].between(lo, hi)
    bad |= df["date_time"].notna() & ~df["date_time"].between("2000-01-01", pd.Timestamp.now())
    out.append(_res("range_check", bad.sum(), "baris di luar rentang"))
    wrong = [c for c in RANGES if not pd.api.types.is_numeric_dtype(df[c])]
    if not pd.api.types.is_datetime64_any_dtype(df["date_time"]):
        wrong.append("date_time")
    out.append(_res("datatype_consistency", len(wrong), ", ".join(wrong) or "tipe sesuai"))
    out.append(_res("referential_integrity", (~df["city_name"].isin(known_cities)).sum(), "kota tanpa dimensi"))
    shifts = {c: abs(df[c].mean() - m) / s if s else 0.0 for c, (m, s) in base.items()}
    out.append(_res("distribution_check", sum(v > DIST_LIMIT for v in shifts.values()),
                    ", ".join(f"{c}={v:.4f}sd" for c, v in shifts.items())))
    return out
