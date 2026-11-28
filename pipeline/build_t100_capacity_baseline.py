#!/usr/bin/env python3
"""
Build quarterly ASM baseline from downloaded BTS T-100 Domestic Segment data.

ASM = SEATS * DISTANCE (per row), summed to carrier-quarter.
Panel YoY = mean across majors carriers with data for that quarter.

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


def process(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    df = df.copy()
    df.columns = [c.strip().upper() for c in df.columns]
    required = {"UNIQUE_CARRIER", "YEAR", "QUARTER", "SEATS", "DISTANCE"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Raw data missing columns: {sorted(missing)}")

    df = df[df["UNIQUE_CARRIER"].isin(MAJORS.keys())].copy()
    if df.empty:
        raise ValueError("No rows for majors carriers after filter")

    for col in ("SEATS", "DISTANCE", "YEAR", "QUARTER"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["SEATS", "DISTANCE", "YEAR", "QUARTER", "UNIQUE_CARRIER"])
    df["YEAR"] = df["YEAR"].astype(int)
    df["QUARTER"] = df["QUARTER"].astype(int)

    df["ASM"] = df["SEATS"] * df["DISTANCE"]
    quarterly = (
        df.groupby(["YEAR", "QUARTER", "UNIQUE_CARRIER"], as_index=False)["ASM"]
        .sum()
    )
    quarterly["period"] = (
        quarterly["YEAR"].astype(str)
        + "Q"
        + quarterly["QUARTER"].astype(str)
    )

    pivot = quarterly.pivot_table(
        index=["YEAR", "QUARTER", "period"],
        columns="UNIQUE_CARRIER",
        values="ASM",
        aggfunc="sum",
    ).sort_index()

    # YoY % growth: same quarter prior year (4 quarters back in ordered index)
    # Build period-ordered frame first for pct_change(4)
    ordered = pivot.reset_index().set_index("period").sort_index()
    carrier_cols = [c for c in MAJORS if c in ordered.columns]
    ordered = ordered[carrier_cols]

    # Ensure chronological by year/quarter not lexical period alone for safety
    # period like 2016Q1 sorts correctly for 2016-2029
    yoy = ordered.pct_change(periods=4) * 100.0

    # Panel mean across carriers with data that quarter
    panel_yoy = yoy.mean(axis=1, skipna=True)
    return ordered, yoy, panel_yoy


def write_outputs(
    asm: pd.DataFrame,
    yoy: pd.DataFrame,
    panel_yoy: pd.Series,
    meta: dict,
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
        f"# note: ASM = SEATS * DISTANCE summed to carrier-quarter; "
        f"YoY is percent change vs same quarter prior year\n"
    )

    asm_out = asm.reset_index()
    # recover YEAR/QUARTER if present in index levels from earlier — here index is period
    if "YEAR" not in asm_out.columns:
        # parse from period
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

    # Per-carrier quarter counts (non-null ASM)
    carrier_counts = {c: int(asm[c].notna().sum()) for c in asm.columns}
    # Quarters with at least one carrier
    quarter_count = int(asm.notna().any(axis=1).sum())
    # Mean of panel YoY over quarters where panel_mean is defined
    valid_panel = panel_yoy.dropna()
    mean_yoy = float(valid_panel.mean()) if len(valid_panel) else float("nan")

    summary = {
        "source_url": source,
        "download_date": download_date,
        "quarter_count": quarter_count,
        "panel_mean_yoy_pct": mean_yoy,
        "panel_yoy_quarter_count": int(valid_panel.shape[0]),
        "per_carrier_quarter_counts": carrier_counts,
        "asm_csv": str(ASM_CSV.relative_to(ROOT)),
        "yoy_csv": str(YOY_CSV.relative_to(ROOT)),
        "raw_row_meta": {
            k: meta.get(k)
            for k in ("years_ok", "row_count", "errors")
            if k in meta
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
        asm, yoy, panel_yoy = process(raw)
        summary = write_outputs(asm, yoy, panel_yoy, meta)

        print(f"\nWrote {ASM_CSV}")
        print(f"Wrote {YOY_CSV}")
        print(f"Wrote {BASELINE_META}")
        print("\nPer-carrier quarter counts:")
        for code, name in MAJORS.items():
            n = summary["per_carrier_quarter_counts"].get(code, 0)
            carrier_yoy = yoy[code].dropna() if code in yoy.columns else pd.Series(dtype=float)
            mean_c = float(carrier_yoy.mean()) if len(carrier_yoy) else float("nan")
            print(f"  {name:20s} ({code}): {n:3d} quarters, mean YoY: {mean_c:+.2f}%")
        print(
            f"\nPanel quarters: {summary['quarter_count']}, "
            f"panel mean YoY: {summary['panel_mean_yoy_pct']:+.2f}% "
            f"(over {summary['panel_yoy_quarter_count']} YoY quarters)"
        )
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
