#!/usr/bin/env python3
"""
Build quarterly ASM baseline from downloaded BTS T-100 Domestic Segment data.

ASM = SEATS * DISTANCE (per row), summed to carrier-quarter.
Panel YoY = mean across majors carriers with data for that quarter.

Incomplete quarters (fewer than 3 distinct months for any majors carrier)
are dropped before aggregation and before YoY / percentile scoring.

Requires real downloaded data under data/t100_raw/ or data/t100_raw.csv.
Never invents values. Exits non-zero if data is missing.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW_DIR = DATA / "t100_raw"
COMBINED_CSV = DATA / "t100_raw.csv"
META_JSON = DATA / "t100_download_meta.json"
ASM_CSV = DATA / "t100_quarterly_asm.csv"
YOY_CSV = DATA / "t100_yoy_growth.csv"
BASELINE_META = DATA / "t100_baseline_meta.json"
COMPLETENESS_JSON = DATA / "t100_quarter_completeness.json"

SOURCE_URL = (
    "https://www.transtats.bts.gov/DL_SelectFields.aspx"
    "?gnoyr_VQ=FIM&QO_fu146_anzr=Nv4+Pn44vr45"
)

MAJORS = {
    "AA": "American Airlines",
    "UA": "United Airlines",
    "DL": "Delta Air Lines",
    "WN": "Southwest Airlines",
    "AS": "Alaska Airlines",
    "B6": "JetBlue Airways",
}


def load_raw() -> tuple[pd.DataFrame, dict]:
    meta: dict = {}
    if META_JSON.exists():
        meta = json.loads(META_JSON.read_text(encoding="utf-8"))

    if COMBINED_CSV.exists() and COMBINED_CSV.stat().st_size > 0:
        print(f"Loading combined raw CSV: {COMBINED_CSV}")
        df = pd.read_csv(COMBINED_CSV)
        return df, meta

    year_files = sorted(RAW_DIR.glob("t100_*.csv")) if RAW_DIR.exists() else []
    if not year_files:
        raise FileNotFoundError(
            "No real T-100 data found. Expected data/t100_raw.csv or "
            "data/t100_raw/t100_YYYY.csv from download_t100_playwright.py"
        )

    frames = [pd.read_csv(p) for p in year_files]
    df = pd.concat(frames, ignore_index=True)
    print(f"Loaded {len(year_files)} yearly CSVs from {RAW_DIR}")
    return df, meta


def quarter_month_coverage(df: pd.DataFrame) -> pd.DataFrame:
    """YEAR, QUARTER, UNIQUE_CARRIER, n_months, months."""
    return (
        df.groupby(["YEAR", "QUARTER", "UNIQUE_CARRIER"])["MONTH"]
        .agg(
            n_months="nunique",
            months=lambda s: sorted({int(x) for x in s.dropna()}),
        )
        .reset_index()
    )


def drop_incomplete_quarters(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, list[dict], pd.DataFrame]:
    """
    Keep only panel-quarters where every majors carrier has all 3 months.
    """
    coverage = quarter_month_coverage(df)
    majors_present = coverage[coverage["UNIQUE_CARRIER"].isin(MAJORS.keys())]
    panel = majors_present.groupby(["YEAR", "QUARTER"]).agg(
        min_months=("n_months", "min"),
        n_carriers=("UNIQUE_CARRIER", "nunique"),
    )
    complete_idx = panel[
        (panel["min_months"] >= 3) & (panel["n_carriers"] >= len(MAJORS))
    ].index
    complete_set = set(complete_idx.tolist())

    dropped: list[dict] = []
    for (year, quarter), row in panel.iterrows():
        if (year, quarter) in complete_set:
            continue
        months_by_carrier = majors_present[
            (majors_present["YEAR"] == year) & (majors_present["QUARTER"] == quarter)
        ]
        dropped.append(
            {
                "YEAR": int(year),
                "QUARTER": int(quarter),
                "period": f"{int(year)}Q{int(quarter)}",
                "min_months": int(row["min_months"]),
                "n_carriers": int(row["n_carriers"]),
                "per_carrier_months": {
                    r["UNIQUE_CARRIER"]: r["months"]
                    for _, r in months_by_carrier.iterrows()
                },
                "reason": "incomplete_quarter_missing_months",
            }
        )

    if dropped:
        print("Dropping incomplete quarters (require 3 months x all majors):")
        for d in dropped:
            print(
                f"  {d['period']}: min_months={d['min_months']}, "
                f"carriers={d['n_carriers']}, detail={d['per_carrier_months']}"
            )

    keep_mask = [
        (int(y), int(q)) in complete_set
        for y, q in zip(df["YEAR"].tolist(), df["QUARTER"].tolist())
    ]
    filtered = df.loc[keep_mask].copy()
    return filtered, dropped, coverage


def process(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, list[dict], pd.DataFrame]:
    df = df.copy()
    df.columns = [c.strip().upper() for c in df.columns]
    required = {"UNIQUE_CARRIER", "YEAR", "QUARTER", "MONTH", "SEATS", "DISTANCE"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Raw data missing columns: {sorted(missing)}")

    df = df[df["UNIQUE_CARRIER"].isin(MAJORS.keys())].copy()
    if df.empty:
        raise ValueError("No rows for majors carriers after filter")

    for col in ("SEATS", "DISTANCE", "YEAR", "QUARTER", "MONTH"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(
        subset=["SEATS", "DISTANCE", "YEAR", "QUARTER", "MONTH", "UNIQUE_CARRIER"]
    )
    df["YEAR"] = df["YEAR"].astype(int)
    df["QUARTER"] = df["QUARTER"].astype(int)
    df["MONTH"] = df["MONTH"].astype(int)

    df, dropped, coverage = drop_incomplete_quarters(df)
    if df.empty:
        raise ValueError("No complete quarters remain after dropping partial months")

    df["ASM"] = df["SEATS"] * df["DISTANCE"]
    quarterly = (
        df.groupby(["YEAR", "QUARTER", "UNIQUE_CARRIER"], as_index=False)["ASM"].sum()
    )
    quarterly["period"] = (
        quarterly["YEAR"].astype(str) + "Q" + quarterly["QUARTER"].astype(str)
    )

    pivot = quarterly.pivot_table(
        index=["YEAR", "QUARTER", "period"],
        columns="UNIQUE_CARRIER",
        values="ASM",
        aggfunc="sum",
    ).sort_index()

    ordered = pivot.reset_index().set_index("period").sort_index()
    carrier_cols = [c for c in MAJORS if c in ordered.columns]
    ordered = ordered[carrier_cols]

    yoy = ordered.pct_change(periods=4) * 100.0
    panel_yoy = yoy.mean(axis=1, skipna=True)
    return ordered, yoy, panel_yoy, dropped, coverage


def write_outputs(
    asm: pd.DataFrame,
    yoy: pd.DataFrame,
    panel_yoy: pd.Series,
    meta: dict,
    dropped: list[dict],
    coverage: pd.DataFrame,
) -> dict:
    download_date = meta.get("download_date") or datetime.now(timezone.utc).strftime(
        "%Y-%m-%d"
    )
    source = meta.get("source_url") or SOURCE_URL
    header = (
        f"# source_url: {source}\n"
        f"# download_date: {download_date}\n"
        f"# table: T-100 Domestic Segment (U.S. Carriers)\n"
        f"# majors: {','.join(MAJORS.keys())}\n"
        f"# completeness: only quarters with 3 months for every majors carrier\n"
        f"# note: ASM = SEATS * DISTANCE summed to carrier-quarter; "
        f"YoY is percent change vs same quarter prior year\n"
    )

    asm_out = asm.reset_index()
    if "YEAR" not in asm_out.columns:
        parts = asm_out["period"].str.extract(r"(?P<YEAR>\d{4})Q(?P<QUARTER>\d)")
        asm_out.insert(0, "YEAR", parts["YEAR"].astype(int))
        asm_out.insert(1, "QUARTER", parts["QUARTER"].astype(int))

    yoy_out = yoy.copy()
    yoy_out.insert(0, "panel_mean_yoy_pct", panel_yoy.reindex(yoy_out.index))
    yoy_out = yoy_out.reset_index()
    if "YEAR" not in yoy_out.columns:
        parts = yoy_out["period"].str.extract(r"(?P<YEAR>\d{4})Q(?P<QUARTER>\d)")
        yoy_out.insert(0, "YEAR", parts["YEAR"].astype(int))
        yoy_out.insert(1, "QUARTER", parts["QUARTER"].astype(int))

    DATA.mkdir(parents=True, exist_ok=True)
    with ASM_CSV.open("w", encoding="utf-8") as f:
        f.write(header)
        asm_out.to_csv(f, index=False)
    with YOY_CSV.open("w", encoding="utf-8") as f:
        f.write(header)
        yoy_out.to_csv(f, index=False)

    # Completeness sidecar for tests (included quarters only)
    included_periods = set(asm_out["period"].tolist())
    completeness_rows = []
    for _, row in coverage.iterrows():
        period = f"{int(row['YEAR'])}Q{int(row['QUARTER'])}"
        if period not in included_periods:
            continue
        completeness_rows.append(
            {
                "YEAR": int(row["YEAR"]),
                "QUARTER": int(row["QUARTER"]),
                "period": period,
                "UNIQUE_CARRIER": row["UNIQUE_CARRIER"],
                "n_months": int(row["n_months"]),
                "months": row["months"],
            }
        )
    completeness_doc = {
        "rule": "Every included quarter must have n_months==3 for each majors carrier",
        "majors": list(MAJORS.keys()),
        "dropped_incomplete_quarters": dropped,
        "included": completeness_rows,
    }
    COMPLETENESS_JSON.write_text(json.dumps(completeness_doc, indent=2), encoding="utf-8")

    carrier_counts = {c: int(asm[c].notna().sum()) for c in asm.columns}
    quarter_count = int(asm.notna().any(axis=1).sum())
    valid_panel = panel_yoy.dropna()
    mean_yoy = float(valid_panel.mean()) if len(valid_panel) else float("nan")
    median_yoy = float(valid_panel.median()) if len(valid_panel) else float("nan")

    # Typical range years for descriptive stats
    yoy_stats = yoy_out.dropna(subset=["panel_mean_yoy_pct"]).copy()
    typical = yoy_stats[
        ((yoy_stats["YEAR"] >= 2016) & (yoy_stats["YEAR"] <= 2019))
        | ((yoy_stats["YEAR"] >= 2023) & (yoy_stats["YEAR"] <= 2026))
    ]["panel_mean_yoy_pct"]

    summary = {
        "source_url": source,
        "download_date": download_date,
        "quarter_count": quarter_count,
        "panel_mean_yoy_pct": round(mean_yoy, 2) if valid_panel.shape[0] else None,
        "panel_median_yoy_pct": round(median_yoy, 2) if valid_panel.shape[0] else None,
        "panel_yoy_quarter_count": int(valid_panel.shape[0]),
        "typical_range_years": "2016-2019 and 2023-2026",
        "typical_range_yoy_pct": {
            "min": round(float(typical.min()), 2) if len(typical) else None,
            "max": round(float(typical.max()), 2) if len(typical) else None,
            "median": round(float(typical.median()), 2) if len(typical) else None,
            "n_quarters": int(len(typical)),
        },
        "mean_note": "Raw mean is COVID-skewed; prefer median and typical range for description.",
        "dropped_incomplete_quarters": dropped,
        "per_carrier_quarter_counts": carrier_counts,
        "asm_csv": str(ASM_CSV.relative_to(ROOT)),
        "yoy_csv": str(YOY_CSV.relative_to(ROOT)),
        "completeness_json": str(COMPLETENESS_JSON.relative_to(ROOT)),
        "raw_row_meta": {
            k: meta.get(k) for k in ("years_ok", "row_count", "errors") if k in meta
        },
    }
    BASELINE_META.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    print("BTS T-100 Capacity Baseline Builder")
    print("=" * 72)
    try:
        raw, meta = load_raw()
        print(f"Raw rows: {len(raw):,}")
        asm, yoy, panel_yoy, dropped, coverage = process(raw)
        summary = write_outputs(asm, yoy, panel_yoy, meta, dropped, coverage)

        print(f"\nWrote {ASM_CSV}")
        print(f"Wrote {YOY_CSV}")
        print(f"Wrote {BASELINE_META}")
        print(f"Wrote {COMPLETENESS_JSON}")
        print("\nPer-carrier quarter counts:")
        for code, name in MAJORS.items():
            n = summary["per_carrier_quarter_counts"].get(code, 0)
            carrier_yoy = (
                yoy[code].dropna() if code in yoy.columns else pd.Series(dtype=float)
            )
            mean_c = float(carrier_yoy.mean()) if len(carrier_yoy) else float("nan")
            print(f"  {name:20s} ({code}): {n:3d} quarters, mean YoY: {mean_c:+.2f}%")
        print(
            f"\nPanel quarters: {summary['quarter_count']}, "
            f"median YoY: {summary['panel_median_yoy_pct']:+.2f}%, "
            f"typical range: {summary['typical_range_yoy_pct']}, "
            f"YoY quarters: {summary['panel_yoy_quarter_count']}"
        )
        if dropped:
            print(f"Dropped incomplete: {[d['period'] for d in dropped]}")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
