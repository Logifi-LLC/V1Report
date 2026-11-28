"""
Part B: Majors hiring-pace scoring from dated YTD pilot-hire inputs.

Inputs live in data/majors_hiring_pace.json (per-carrier YTD hires, as-of,
source URL, source_type). Reference distribution is ALPA/FAPA published
annual major-hiring totals in data/alpa_majors_hiring_annual.json.

Never invents numbers. Carry-forward + loud flags are handled by
draft_hiring_pace.py for the monthly approval email.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PACE_PATH = REPO_ROOT / 'data' / 'majors_hiring_pace.json'
DEFAULT_ALPA_PATH = REPO_ROOT / 'data' / 'alpa_majors_hiring_annual.json'

VALID_SOURCE_TYPES = frozenset({'official', 'union', 'recruiter', 'forum'})
# Forum figures must never enter the scored total.
SCORED_SOURCE_TYPES = frozenset({'official', 'union', 'recruiter'})


def _parse_date(value: str) -> date:
    return datetime.strptime(value[:10], '%Y-%m-%d').date()


def day_of_year(d: date) -> int:
    return d.timetuple().tm_yday


def annualize_ytd(hires: float, as_of: date, year: Optional[int] = None) -> float:
    """Annualize year-to-date hires by day-of-year of the as-of date."""
    y = year or as_of.year
    # Use the as-of calendar year's day count for leap handling.
    doy = day_of_year(as_of)
    if as_of.year != y:
        # If as_of is outside the hiring year, treat as full year.
        return float(hires)
    if doy <= 0:
        return float('nan')
    days_in_year = 366 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 365
    return float(hires) * float(days_in_year) / float(doy)


def load_alpa_reference(path: Path = DEFAULT_ALPA_PATH) -> List[float]:
    data = json.loads(path.read_text())
    totals = []
    for row in data.get('annual_totals') or []:
        if row.get('hires') is None:
            continue
        totals.append(float(row['hires']))
    if not totals:
        raise ValueError(f'No ALPA annual totals in {path}')
    return totals


def percentile_vs_reference(value: float, reference: List[float]) -> float:
    if not reference:
        return float('nan')
    return 100.0 * float(sum(1 for r in reference if r < value)) / float(len(reference))


def load_hiring_pace(path: Path = DEFAULT_PACE_PATH) -> dict:
    return json.loads(path.read_text())


def score_hiring_pace_from_payload(
    payload: dict,
    alpa_path: Path = DEFAULT_ALPA_PATH,
) -> Dict[str, Any]:
    """
    Score current YTD Big-3 (DL/UA/AA) hiring pace.

    Annualizes each carrier by its own as-of day-of-year, sums, then takes
    the empirical percentile against ALPA published annual major-hiring totals.
    """
    reference = load_alpa_reference(alpa_path)
    carriers = payload.get('carriers') or []
    year = int(payload.get('year') or date.today().year)

    scored_rows = []
    flags = list(payload.get('flags') or [])
    annualized_total = 0.0
    latest_as_of: Optional[date] = None

    for row in carriers:
        code = (row.get('carrier') or row.get('code') or '').upper()
        source_type = (row.get('source_type') or '').lower()
        hires = row.get('ytd_hires')
        as_of_raw = row.get('as_of')
        carried = bool(row.get('carried_forward'))

        if source_type == 'forum':
            flags.append(f'{code}: forum source excluded from score')
            continue
        if source_type not in SCORED_SOURCE_TYPES:
            flags.append(f'{code}: invalid or missing source_type={source_type!r}')
            continue
        if hires is None or as_of_raw is None:
            flags.append(f'{code}: missing ytd_hires or as_of')
            continue

        as_of = _parse_date(str(as_of_raw))
        ann = annualize_ytd(float(hires), as_of, year=year)
        annualized_total += ann
        if latest_as_of is None or as_of > latest_as_of:
            latest_as_of = as_of
        if carried:
            flags.append(f'{code}: CARRIED FORWARD from prior draft (no newer sourced figure)')

        scored_rows.append({
            'carrier': code,
            'ytd_hires': float(hires),
            'as_of': as_of.isoformat(),
            'annualized': round(ann, 1),
            'source_url': row.get('source_url'),
            'source_type': source_type,
            'carried_forward': carried,
            'notes': row.get('notes'),
        })

    if len(scored_rows) < 3:
        flags.append(
            f'LOUD: only {len(scored_rows)}/3 carriers scored; '
            'hiring-pace component may be incomplete'
        )

    score = percentile_vs_reference(annualized_total, reference) if scored_rows else float('nan')

    return {
        'score': None if score != score else round(float(score), 1),
        'annualized_hires': round(annualized_total, 1) if scored_rows else None,
        'as_of': latest_as_of.isoformat() if latest_as_of else None,
        'year': year,
        'carriers': scored_rows,
        'reference_n': len(reference),
        'flags': flags,
        'status': payload.get('status', 'approved'),
        'source_article_url': (
            (json.loads(alpa_path.read_text()).get('source_url'))
            if alpa_path.exists() else None
        ),
    }


def score_hiring_pace(
    pace_path: Path = DEFAULT_PACE_PATH,
    alpa_path: Path = DEFAULT_ALPA_PATH,
) -> Dict[str, Any]:
    return score_hiring_pace_from_payload(load_hiring_pace(pace_path), alpa_path=alpa_path)


def alpa_annual_score_by_year(
    alpa_path: Path = DEFAULT_ALPA_PATH,
) -> Dict[int, float]:
    """
    Part B history helper: percentile of each published annual total vs the
    full fixed reference set. Used for months where monthly hire counts are
    unavailable (document: annual from ALPA).
    """
    data = json.loads(alpa_path.read_text())
    reference = load_alpa_reference(alpa_path)
    out: Dict[int, float] = {}
    for row in data.get('annual_totals') or []:
        year = int(row['year'])
        hires = float(row['hires'])
        # Skip partial trailing windows for year-label history assignment when
        # marked; they still sit in the reference distribution.
        if row.get('partial'):
            continue
        out[year] = round(percentile_vs_reference(hires, reference), 1)
    return out


def hiring_pace_series_for_history(
    index: pd.DatetimeIndex,
    live_pace: Optional[Dict[str, Any]] = None,
    alpa_path: Path = DEFAULT_ALPA_PATH,
) -> pd.Series:
    """
    Monthly Part B series aligned to ``index``.

    Years with published ALPA annual totals get that year's percentile for
    every month. The live hiring-pace reading (from majors_hiring_pace.json)
    overwrites months in the live year up through the live as-of month.
    """
    by_year = alpa_annual_score_by_year(alpa_path)
    values = []
    for ts in index:
        values.append(by_year.get(int(ts.year), float('nan')))
    series = pd.Series(values, index=index, dtype=float)

    if live_pace and live_pace.get('score') is not None and live_pace.get('as_of'):
        live_score = float(live_pace['score'])
        live_year = int(live_pace.get('year') or _parse_date(live_pace['as_of']).year)
        live_as_of = _parse_date(live_pace['as_of'])
        for ts in index:
            if ts.year == live_year and ts.to_period('M') <= pd.Timestamp(live_as_of).to_period('M'):
                series.loc[ts] = live_score
    return series
