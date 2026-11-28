"""
Build full monthly history series for the site chart, table, and CSV.

Uses today's scoring methods:
- Majors: 50% employment trend (fixed 1990-2019 YoY percentiles) + 50% hiring
  pace. Part B history uses ALPA annual totals where monthly hire counts are
  unavailable; the live majors_hiring_pace.json reading covers the current year.
- Regionals: constant-panel BTS base (score_regionals_base_unified); null when
  not computable (plotted as gaps, never coerced to 0)

The newest month is then aligned to the published headline scores (Regionals
may include the live bonus overlay). Older months omit overlays when the
inputs do not exist historically.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

pipeline_dir = Path(__file__).parent
if str(pipeline_dir) not in sys.path:
    sys.path.insert(0, str(pipeline_dir))

from data_loader import load_historical_bts, load_historical_fred
from hiring_pace import (
    hiring_pace_series_for_history,
    score_hiring_pace,
)
from scoring_core import MAJ, agg_change, mom3, panel, score_majors, shutdown_filter
from scoring_regionals_unified import score_regionals_base_unified

REPO_ROOT = Path(__file__).parent.parent
DEFAULT_JSON = REPO_ROOT / 'site' / 'public' / 'data' / 'latest.json'
DEFAULT_CSV = REPO_ROOT / 'site' / 'public' / 'data' / 'history.csv'

HISTORY_CSV_FIELDS = [
    'month',
    'majors_score',
    'regionals_score',
    'bts_majors_yoy_pct',
    'bts_majors_mom3_pct',
    'fred_ces4348100001',
    'regionals_yoy_pct',
    'data_as_of',
    'bts_as_of',
    'fred_as_of',
]


def _round_or_none(value: Any, digits: int = 1) -> Optional[float]:
    """Round a numeric value; return None for NaN/None (never coerce to 0)."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    f = float(value)
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, digits)


def _as_ym(value: Any) -> Optional[str]:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, 'strftime'):
        return value.strftime('%Y-%m')
    s = str(value)
    return s[:7] if len(s) >= 7 else s


def build_full_history(
    bts_df: Optional[pd.DataFrame] = None,
    fred_series: Optional[pd.Series] = None,
) -> List[Dict[str, Any]]:
    """
    Build one row per month that has a computable Majors score (both Part A
    and Part B present).

    Regionals score and regional YoY are null when not computable.
    Months are never fabricated: only dates present in the scored series.
    Newest-last for chart convenience; callers reverse for table/CSV.
    """
    if bts_df is None:
        bts_df = load_historical_bts()
    if fred_series is None:
        fred_series = load_historical_fred()

    live_pace = score_hiring_pace()
    # Temporary Part A index to build Part B series alignment
    from scoring_core import score_majors_employment_trend
    part_a = score_majors_employment_trend(bts_df, fred_series)
    part_b_series = hiring_pace_series_for_history(part_a.index, live_pace=live_pace)

    majors = score_majors(
        bts_df,
        fred_series,
        hiring_pace_by_date=part_b_series,
    )
    regionals = score_regionals_base_unified(bts_df)

    majors_panel = shutdown_filter(panel(bts_df, MAJ, 'EMPFTE'))
    majors_yoy_pct = agg_change(majors_panel, 12) * 100.0
    majors_mom3_pct = mom3(majors_panel) * 100.0

    scored = majors.dropna(subset=['score']).sort_index()
    rows: List[Dict[str, Any]] = []

    for date, maj_row in scored.iterrows():
        month = date.strftime('%Y-%m')
        bts_as_of = _as_ym(maj_row.get('bts_as_of', date)) or month
        fred_as_of = _as_ym(maj_row.get('fred_as_of')) or month

        reg_score = None
        reg_yoy = None
        if date in regionals.index:
            reg_score = _round_or_none(regionals.loc[date, 'base_score'], 1)
            reg_yoy = _round_or_none(regionals.loc[date, 'yoy'], 2)

        # FRED level at the FRED factor month used for this BTS score month
        fred_val = None
        fred_ts = pd.Timestamp(f'{fred_as_of}-01')
        if fred_ts in fred_series.index:
            fred_val = _round_or_none(fred_series.loc[fred_ts], 1)
        elif date in fred_series.index:
            fred_val = _round_or_none(fred_series.loc[date], 1)

        rows.append({
            'date': date.strftime('%Y-%m-%d'),
            'month': month,
            'majors': _round_or_none(maj_row['score'], 1),
            'regionals': reg_score,
            'bts_majors_yoy_pct': _round_or_none(majors_yoy_pct.get(date), 2),
            'bts_majors_mom3_pct': _round_or_none(majors_mom3_pct.get(date), 2),
            'fred_ces4348100001': fred_val,
            'regionals_yoy_pct': reg_yoy,
            'data_as_of': month,
            'bts_as_of': bts_as_of,
            'fred_as_of': fred_as_of,
            'employment_trend': _round_or_none(maj_row.get('employment_trend'), 1),
            'hiring_pace': _round_or_none(maj_row.get('hiring_pace'), 1),
        })

    return rows


def history_for_chart(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Slim points for the chart (date, majors, regionals, as-of months)."""
    return [
        {
            'date': r['date'],
            'majors': r['majors'],
            'regionals': r['regionals'],
            'bts_as_of': r.get('bts_as_of'),
            'fred_as_of': r.get('fred_as_of'),
        }
        for r in rows
    ]


def history_csv_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Newest-first rows for CSV / table export."""
    out = []
    for r in reversed(rows):
        out.append({
            'month': r['month'],
            'majors_score': '' if r['majors'] is None else r['majors'],
            'regionals_score': '' if r['regionals'] is None else r['regionals'],
            'bts_majors_yoy_pct': '' if r['bts_majors_yoy_pct'] is None else r['bts_majors_yoy_pct'],
            'bts_majors_mom3_pct': '' if r['bts_majors_mom3_pct'] is None else r['bts_majors_mom3_pct'],
            'fred_ces4348100001': '' if r['fred_ces4348100001'] is None else r['fred_ces4348100001'],
            'regionals_yoy_pct': '' if r['regionals_yoy_pct'] is None else r['regionals_yoy_pct'],
            'data_as_of': r['data_as_of'],
            'bts_as_of': r.get('bts_as_of') or '',
            'fred_as_of': r.get('fred_as_of') or '',
        })
    return out


def apply_headline_scores(
    rows: List[Dict[str, Any]],
    majors_score: Any,
    regionals_score: Any,
) -> List[Dict[str, Any]]:
    """
    Set the newest history row to the published headline scores.

    Older rows stay on the recomputed base series (Part A + annual Part B).
    """
    if not rows:
        return rows
    majors = _round_or_none(majors_score, 1)
    regionals = _round_or_none(regionals_score, 1)
    if majors is None and regionals is None:
        return rows
    out = [dict(r) for r in rows]
    newest = dict(out[-1])
    if majors is not None:
        newest['majors'] = majors
    if regionals is not None:
        newest['regionals'] = regionals
    out[-1] = newest
    return out


def write_history_csv(rows: List[Dict[str, Any]], output_path: Path = DEFAULT_CSV) -> Path:
    """Write newest-first history.csv next to latest.json."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    csv_rows = history_csv_rows(rows)
    with output_path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=HISTORY_CSV_FIELDS)
        writer.writeheader()
        writer.writerows(csv_rows)
    return output_path


def merge_history_into_latest(
    rows: List[Dict[str, Any]],
    latest_path: Path = DEFAULT_JSON,
    csv_path: Path = DEFAULT_CSV,
) -> Path:
    """
    Update latest.json with full history + history_12m slice; write history.csv.
    Preserves all other fields in latest.json. Aligns the newest row to the
    published headline Majors / Regionals scores when present.
    """
    if latest_path.exists():
        data = json.loads(latest_path.read_text())
    else:
        data = {}

    majors_score = (data.get('majors') or {}).get('score')
    regionals_score = (data.get('regionals') or {}).get('score')
    if majors_score is not None or regionals_score is not None:
        rows = apply_headline_scores(rows, majors_score, regionals_score)

    chart = history_for_chart(rows)
    history_12m = chart[-12:] if len(chart) >= 12 else chart

    data['history'] = rows
    data['history_12m'] = history_12m

    latest_path.parent.mkdir(parents=True, exist_ok=True)
    latest_path.write_text(json.dumps(data, indent=2) + '\n')
    write_history_csv(rows, csv_path)
    return latest_path


if __name__ == '__main__':
    print('Building full history...')
    full = build_full_history()
    path = merge_history_into_latest(full)
    data = json.loads(path.read_text())
    hist = data.get('history') or []
    print(f'  Months: {len(hist)} ({hist[0]["month"]} .. {hist[-1]["month"]})')
    null_reg = sum(1 for r in hist if r['regionals'] is None)
    print(f'  Regionals null months: {null_reg}')
    print(f'  Last majors={hist[-1]["majors"]} regionals={hist[-1]["regionals"]} '
          f'(headline majors={data["majors"]["score"]} '
          f'regionals={data["regionals"]["score"]})')
    print(f'  Updated {path}')
    print(f'  Wrote {DEFAULT_CSV}')
