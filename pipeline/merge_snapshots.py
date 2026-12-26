"""
Validate and merge fetched BTS / FRED snapshots into data/historical/.

Weekly fetch writes dated files under data/snapshots/. Scoring (publish_data)
reads only the committed historical CSVs, so this step must run after fetch
and before publish. Snapshot values win on overlapping keys (FRED revisions).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence, Tuple

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
SNAPSHOTS_DIR = REPO_ROOT / "data" / "snapshots"
HISTORICAL_DIR = REPO_ROOT / "data" / "historical"

P1A_REQUIRED_COLS = (
    "YEAR",
    "MONTH",
    "UNIQUE_CARRIER",
    "EMPFTE",
)
P1A_DEDUP_KEYS = ("YEAR", "MONTH", "AIRLINE_ID", "UNIQUE_CARRIER")


class SnapshotValidationError(ValueError):
    """Raised when a snapshot fails structural validation."""


def _read_head_bytes(path: Path, n: int = 256) -> bytes:
    with path.open("rb") as f:
        return f.read(n)


def _reject_html(path: Path, head: bytes) -> None:
    lowered = head.lstrip().lower()
    if lowered.startswith(b"<!doctype") or lowered.startswith(b"<html") or b"<html" in lowered[:64]:
        raise SnapshotValidationError(
            f"{path} looks like HTML, not a data snapshot "
            "(BTS often returns an error page instead of a zip/CSV)"
        )


def validate_p1a_csv(path: Path) -> pd.DataFrame:
    """Validate a BTS P-1(a) CSV snapshot; return the DataFrame."""
    if not path.exists():
        raise SnapshotValidationError(f"P-1(a) snapshot not found: {path}")
    if path.stat().st_size == 0:
        raise SnapshotValidationError(f"P-1(a) snapshot is empty: {path}")

    head = _read_head_bytes(path)
    _reject_html(path, head)

    try:
        df = pd.read_csv(path)
    except Exception as exc:
        raise SnapshotValidationError(f"P-1(a) snapshot is not valid CSV: {path}: {exc}") from exc

    if df.empty:
        raise SnapshotValidationError(f"P-1(a) snapshot has no data rows: {path}")

    missing = [c for c in P1A_REQUIRED_COLS if c not in df.columns]
    if missing:
        raise SnapshotValidationError(
            f"P-1(a) snapshot missing columns {missing}: {path}"
        )

    if df["YEAR"].isna().all() or df["MONTH"].isna().all():
        raise SnapshotValidationError(f"P-1(a) YEAR/MONTH are empty: {path}")

    return df


def validate_fred_json(path: Path) -> pd.DataFrame:
    """Validate a FRED CES4348100001 JSON snapshot; return observation DataFrame."""
    if not path.exists():
        raise SnapshotValidationError(f"FRED snapshot not found: {path}")
    if path.stat().st_size == 0:
        raise SnapshotValidationError(f"FRED snapshot is empty: {path}")

    head = _read_head_bytes(path)
    _reject_html(path, head)

    try:
        payload = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise SnapshotValidationError(f"FRED snapshot is not valid JSON: {path}: {exc}") from exc

    if not isinstance(payload, dict) or "observations" not in payload:
        raise SnapshotValidationError(
            f"FRED snapshot missing 'observations' key: {path}"
        )

    observations = payload["observations"]
    if not observations:
        raise SnapshotValidationError(f"FRED snapshot has empty observations: {path}")

    rows = []
    for obs in observations:
        raw = obs.get("value")
        if raw is None or raw == ".":
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError) as exc:
            raise SnapshotValidationError(
                f"FRED observation has non-numeric value {raw!r} on {obs.get('date')}"
            ) from exc
        date = obs.get("date")
        if not date:
            raise SnapshotValidationError("FRED observation missing date")
        rows.append({"observation_date": date, "CES4348100001": value})

    if not rows:
        raise SnapshotValidationError(f"FRED snapshot has no numeric observations: {path}")

    df = pd.DataFrame(rows)
    df["observation_date"] = pd.to_datetime(df["observation_date"])
    return df.sort_values("observation_date").reset_index(drop=True)


def find_latest_snapshot(
    snapshots_dir: Path,
    prefix: str,
    suffixes: Sequence[str],
) -> Optional[Path]:
    """Return the newest dated snapshot matching prefix + suffix, or None."""
    if not snapshots_dir.exists():
        return None
    candidates = []
    for path in snapshots_dir.iterdir():
        if not path.is_file():
            continue
        name = path.name
        if not name.startswith(prefix):
            continue
        if not any(name.endswith(suf) for suf in suffixes):
            continue
        # Skip error HTML dumps from fetch_bts
        if "error" in name:
            continue
        candidates.append(path)
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def merge_p1a_into_historical(
    snapshot_path: Path,
    historical_path: Path,
) -> Tuple[pd.DataFrame, dict]:
    """
    Merge a validated P-1(a) snapshot into historical/p1a.csv.

    Snapshot rows replace historical rows on the same YEAR/MONTH/AIRLINE_ID/
    UNIQUE_CARRIER key.
    """
    snap = validate_p1a_csv(snapshot_path)
    if historical_path.exists() and historical_path.stat().st_size > 0:
        hist = pd.read_csv(historical_path)
    else:
        hist = pd.DataFrame(columns=snap.columns)

    before_max = None
    if not hist.empty and "YEAR" in hist.columns and "MONTH" in hist.columns:
        before_max = (
            int(hist["YEAR"].max()),
            int(hist.loc[hist["YEAR"] == hist["YEAR"].max(), "MONTH"].max()),
        )

    combined = pd.concat([hist, snap], ignore_index=True, sort=False)
    dedup_cols = [c for c in P1A_DEDUP_KEYS if c in combined.columns]
    if not dedup_cols:
        dedup_cols = ["YEAR", "MONTH", "UNIQUE_CARRIER"]
    # Snapshot last → keep latest values for overlapping keys
    combined = combined.drop_duplicates(subset=dedup_cols, keep="last")
    combined = combined.sort_values(["YEAR", "MONTH", "UNIQUE_CARRIER"]).reset_index(drop=True)

    historical_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(historical_path, index=False)

    after_max = (
        int(combined["YEAR"].max()),
        int(combined.loc[combined["YEAR"] == combined["YEAR"].max(), "MONTH"].max()),
    )
    summary = {
        "source": str(snapshot_path),
        "rows_before": int(len(hist)),
        "rows_after": int(len(combined)),
        "month_before": f"{before_max[0]:04d}-{before_max[1]:02d}" if before_max else None,
        "month_after": f"{after_max[0]:04d}-{after_max[1]:02d}",
    }
    return combined, summary


def merge_fred_into_historical(
    snapshot_path: Path,
    historical_path: Path,
) -> Tuple[pd.DataFrame, dict]:
    """
    Merge a validated FRED JSON snapshot into historical/fred.csv.

    Snapshot values replace historical values on the same observation_date
    (so BLS revisions land).
    """
    snap = validate_fred_json(snapshot_path)
    if historical_path.exists() and historical_path.stat().st_size > 0:
        hist = pd.read_csv(historical_path)
        date_col = "observation_date" if "observation_date" in hist.columns else "DATE"
        hist = hist.rename(columns={date_col: "observation_date"})
        if "CES4348100001" not in hist.columns:
            # First non-date column
            value_cols = [c for c in hist.columns if c != "observation_date"]
            if not value_cols:
                raise SnapshotValidationError(f"No value column in {historical_path}")
            hist = hist.rename(columns={value_cols[0]: "CES4348100001"})
        hist["observation_date"] = pd.to_datetime(hist["observation_date"])
        hist = hist[["observation_date", "CES4348100001"]]
    else:
        hist = pd.DataFrame(columns=["observation_date", "CES4348100001"])

    before_last = None
    if not hist.empty:
        before_last = (
            hist.sort_values("observation_date").iloc[-1]["observation_date"].strftime("%Y-%m"),
            float(hist.sort_values("observation_date").iloc[-1]["CES4348100001"]),
        )

    combined = pd.concat([hist, snap], ignore_index=True)
    combined = combined.drop_duplicates(subset=["observation_date"], keep="last")
    combined = combined.sort_values("observation_date").reset_index(drop=True)

    out = combined.copy()
    out["observation_date"] = out["observation_date"].dt.strftime("%Y-%m-%d")
    historical_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(historical_path, index=False)

    after_last = combined.iloc[-1]
    summary = {
        "source": str(snapshot_path),
        "rows_before": int(len(hist)),
        "rows_after": int(len(combined)),
        "last_before": before_last,
        "last_after": (
            after_last["observation_date"].strftime("%Y-%m"),
            float(after_last["CES4348100001"]),
        ),
    }
    return combined, summary


def merge_latest_snapshots(
    snapshots_dir: Path = SNAPSHOTS_DIR,
    historical_dir: Path = HISTORICAL_DIR,
    p1a_path: Optional[Path] = None,
    fred_path: Optional[Path] = None,
    require_both: bool = False,
) -> dict:
    """
    Merge the newest (or explicitly provided) BTS/FRED snapshots into historical.

    Returns a summary dict. Raises SnapshotValidationError on bad input.
    If require_both is True, both sources must be present.
    """
    p1a = p1a_path or find_latest_snapshot(snapshots_dir, "p1a_", (".csv",))
    fred = fred_path or find_latest_snapshot(snapshots_dir, "fred_", (".json",))

    if require_both and (p1a is None or fred is None):
        raise SnapshotValidationError(
            f"Both P-1(a) and FRED snapshots required; found p1a={p1a}, fred={fred}"
        )

    summary: dict = {"p1a": None, "fred": None}

    if p1a is not None:
        _, summary["p1a"] = merge_p1a_into_historical(
            p1a, historical_dir / "p1a.csv"
        )
        print(
            f"Merged P-1(a): {summary['p1a']['month_before']} -> "
            f"{summary['p1a']['month_after']} "
            f"({summary['p1a']['rows_before']} -> {summary['p1a']['rows_after']} rows)"
        )
    else:
        print("No P-1(a) snapshot found to merge")

    if fred is not None:
        _, summary["fred"] = merge_fred_into_historical(
            fred, historical_dir / "fred.csv"
        )
        print(
            f"Merged FRED: {summary['fred']['last_before']} -> "
            f"{summary['fred']['last_after']} "
            f"({summary['fred']['rows_before']} -> {summary['fred']['rows_after']} rows)"
        )
    else:
        print("No FRED snapshot found to merge")

    if summary["p1a"] is None and summary["fred"] is None:
        raise SnapshotValidationError(
            "No BTS or FRED snapshots available to merge into historical"
        )

    return summary


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Merge validated BTS/FRED snapshots into data/historical/"
    )
    parser.add_argument("--p1a", type=Path, help="Path to P-1(a) CSV snapshot")
    parser.add_argument("--fred", type=Path, help="Path to FRED JSON snapshot")
    parser.add_argument(
        "--snapshots-dir",
        type=Path,
        default=SNAPSHOTS_DIR,
        help="Directory to search for dated snapshots",
    )
    parser.add_argument(
        "--historical-dir",
        type=Path,
        default=HISTORICAL_DIR,
        help="Historical data directory",
    )
    parser.add_argument(
        "--require-both",
        action="store_true",
        help="Fail unless both P-1(a) and FRED snapshots are provided/found",
    )
    args = parser.parse_args(argv)

    try:
        merge_latest_snapshots(
            snapshots_dir=args.snapshots_dir,
            historical_dir=args.historical_dir,
            p1a_path=args.p1a,
            fred_path=args.fred,
            require_both=args.require_both,
        )
    except SnapshotValidationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
