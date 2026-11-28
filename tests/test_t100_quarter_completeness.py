"""
Fail if any T-100 baseline quarter is partial (missing months).

T-100 publishes with ~3-month lag; the latest quarter can be incomplete
(e.g. 2026Q3 with only Jul+Aug). Incomplete quarters must be dropped from
ASM history and from the guidance percentile.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
COMPLETENESS = ROOT / "data" / "t100_quarter_completeness.json"
YOY_CSV = ROOT / "data" / "t100_yoy_growth.csv"
ASM_CSV = ROOT / "data" / "t100_quarterly_asm.csv"
RAW_CSV = ROOT / "data" / "t100_raw.csv"
MAJORS = ["AA", "UA", "DL", "WN", "AS", "B6"]


def test_completeness_sidecar_exists():
    assert COMPLETENESS.exists(), (
        "Missing data/t100_quarter_completeness.json — rebuild with "
        "pipeline/build_t100_capacity_baseline.py"
    )


def test_included_quarters_have_three_months_per_carrier():
    doc = json.loads(COMPLETENESS.read_text())
    included = doc.get("included") or []
    assert included, "completeness sidecar has no included quarters"

    by_period: dict[str, dict[str, int]] = {}
    for row in included:
        period = row["period"]
        by_period.setdefault(period, {})[row["UNIQUE_CARRIER"]] = int(row["n_months"])

    failures = []
    for period, carriers in sorted(by_period.items()):
        for code in MAJORS:
            n = carriers.get(code)
            if n is None:
                failures.append(f"{period}: missing carrier {code}")
            elif n < 3:
                failures.append(f"{period}: {code} has only {n} months")
    assert not failures, "Partial quarters in baseline:\n  " + "\n  ".join(failures)


def test_dropped_incomplete_recorded_and_absent_from_csvs():
    doc = json.loads(COMPLETENESS.read_text())
    dropped = doc.get("dropped_incomplete_quarters") or []
    # At least document the rule; dropped may be empty if download was complete
    yoy = pd.read_csv(YOY_CSV, comment="#")
    asm = pd.read_csv(ASM_CSV, comment="#")
    yoy_periods = set(yoy["period"].astype(str))
    asm_periods = set(asm["period"].astype(str))
    for d in dropped:
        period = d["period"]
        assert period not in asm_periods, f"Dropped incomplete {period} still in ASM CSV"
        assert period not in yoy_periods, f"Dropped incomplete {period} still in YoY CSV"
        assert int(d.get("min_months", 3)) < 3


def test_raw_csv_agrees_when_present():
    """If local raw is available, re-check that included quarters are complete."""
    if not RAW_CSV.exists():
        pytest.skip("data/t100_raw.csv not present in this environment")

    doc = json.loads(COMPLETENESS.read_text())
    included_periods = {r["period"] for r in doc.get("included") or []}
    df = pd.read_csv(
        RAW_CSV, usecols=["UNIQUE_CARRIER", "YEAR", "QUARTER", "MONTH"]
    )
    df = df[df["UNIQUE_CARRIER"].isin(MAJORS)].copy()
    g = (
        df.groupby(["YEAR", "QUARTER", "UNIQUE_CARRIER"])["MONTH"]
        .nunique()
        .reset_index(name="n_months")
    )
    failures = []
    for _, row in g.iterrows():
        period = f"{int(row['YEAR'])}Q{int(row['QUARTER'])}"
        if period not in included_periods:
            continue
        if int(row["n_months"]) < 3:
            failures.append(
                f"{period} {row['UNIQUE_CARRIER']}: {int(row['n_months'])} months"
            )
    assert not failures, "Raw data shows partial months in included quarters:\n  " + "\n  ".join(
        failures
    )
