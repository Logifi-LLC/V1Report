"""Unit tests for BTS/FRED snapshot validation and historical merge."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

import sys

PIPELINE = Path(__file__).resolve().parent.parent / "pipeline"
if str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))

from merge_snapshots import (  # noqa: E402
    SnapshotValidationError,
    merge_fred_into_historical,
    merge_latest_snapshots,
    merge_p1a_into_historical,
    validate_fred_json,
    validate_p1a_csv,
)


def _write_p1a(path: Path, rows: list[dict]) -> None:
    cols = [
        "YEAR",
        "MONTH",
        "AIRLINE_ID",
        "UNIQUE_CARRIER",
        "UNIQUE_CARRIER_NAME",
        "CARRIER",
        "CARRIER_NAME",
        "CARRIER_GROUP",
        "CARRIER_GROUP_NEW",
        "EMPFULL",
        "EMPPART",
        "EMPTOTAL",
        "EMPFTE",
    ]
    pd.DataFrame(rows)[cols].to_csv(path, index=False)


def _p1a_row(year: int, month: int, carrier: str, empfte: float, airline_id: int = 1) -> dict:
    return {
        "YEAR": year,
        "MONTH": month,
        "AIRLINE_ID": airline_id,
        "UNIQUE_CARRIER": carrier,
        "UNIQUE_CARRIER_NAME": carrier,
        "CARRIER": carrier,
        "CARRIER_NAME": carrier,
        "CARRIER_GROUP": 3,
        "CARRIER_GROUP_NEW": 3,
        "EMPFULL": empfte,
        "EMPPART": 0,
        "EMPTOTAL": empfte,
        "EMPFTE": empfte,
    }


def test_validate_p1a_rejects_html(tmp_path: Path):
    path = tmp_path / "p1a_bad.csv"
    path.write_text("<!DOCTYPE html><html><body>error</body></html>")
    with pytest.raises(SnapshotValidationError, match="HTML"):
        validate_p1a_csv(path)


def test_validate_p1a_rejects_missing_columns(tmp_path: Path):
    path = tmp_path / "p1a_bad.csv"
    pd.DataFrame({"YEAR": [2026], "MONTH": [10]}).to_csv(path, index=False)
    with pytest.raises(SnapshotValidationError, match="missing columns"):
        validate_p1a_csv(path)


def test_validate_fred_rejects_empty_observations(tmp_path: Path):
    path = tmp_path / "fred_bad.json"
    path.write_text(json.dumps({"observations": []}))
    with pytest.raises(SnapshotValidationError, match="empty observations"):
        validate_fred_json(path)


def test_merge_p1a_appends_new_month_and_replaces_overlap(tmp_path: Path):
    hist = tmp_path / "p1a.csv"
    snap = tmp_path / "p1a_20261226.csv"
    _write_p1a(
        hist,
        [
            _p1a_row(2026, 9, "YX", 1000, airline_id=10),
            _p1a_row(2026, 9, "9E", 2000, airline_id=11),
        ],
    )
    _write_p1a(
        snap,
        [
            # Revised September value for YX
            _p1a_row(2026, 9, "YX", 1100, airline_id=10),
            _p1a_row(2026, 9, "9E", 2000, airline_id=11),
            # New October month
            _p1a_row(2026, 10, "YX", 1050, airline_id=10),
            _p1a_row(2026, 10, "9E", 2100, airline_id=11),
        ],
    )

    merged, summary = merge_p1a_into_historical(snap, hist)
    assert summary["month_before"] == "2026-09"
    assert summary["month_after"] == "2026-10"
    assert summary["rows_after"] == 4
    yx_sep = merged[(merged["YEAR"] == 2026) & (merged["MONTH"] == 9) & (merged["UNIQUE_CARRIER"] == "YX")]
    assert float(yx_sep.iloc[0]["EMPFTE"]) == 1100.0
    assert (merged["MONTH"] == 10).any()


def test_merge_fred_applies_revisions_and_new_month(tmp_path: Path):
    hist = tmp_path / "fred.csv"
    snap = tmp_path / "fred_20261226.json"
    pd.DataFrame(
        {
            "observation_date": ["2026-09-01", "2026-10-01"],
            "CES4348100001": [570.5, 574.0],
        }
    ).to_csv(hist, index=False)
    snap.write_text(
        json.dumps(
            {
                "observations": [
                    {"date": "2026-09-01", "value": "571.4"},
                    {"date": "2026-10-01", "value": "575.2"},
                    {"date": "2026-11-01", "value": "576.8"},
                ]
            }
        )
    )

    merged, summary = merge_fred_into_historical(snap, hist)
    assert summary["last_before"] == ("2026-10", 574.0)
    assert summary["last_after"] == ("2026-11", 576.8)
    by_date = {
        pd.Timestamp(r["observation_date"]).strftime("%Y-%m"): float(r["CES4348100001"])
        for _, r in merged.iterrows()
    }
    assert by_date["2026-09"] == 571.4
    assert by_date["2026-10"] == 575.2
    assert by_date["2026-11"] == 576.8


def test_merge_latest_snapshots_require_both(tmp_path: Path):
    snaps = tmp_path / "snapshots"
    hist = tmp_path / "historical"
    snaps.mkdir()
    hist.mkdir()
    with pytest.raises(SnapshotValidationError, match="Both"):
        merge_latest_snapshots(
            snapshots_dir=snaps,
            historical_dir=hist,
            require_both=True,
        )
