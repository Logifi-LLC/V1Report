"""
Tests for full-history builder: no fabricated months, nulls preserved,
newest row matches published headline scores.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest

import sys

REPO = Path(__file__).parent.parent
sys.path.insert(0, str(REPO / 'pipeline'))

from build_history import (  # noqa: E402
    HISTORY_CSV_FIELDS,
    apply_headline_scores,
    build_full_history,
    history_csv_rows,
    write_history_csv,
)
from hiring_pace import hiring_pace_series_for_history, score_hiring_pace  # noqa: E402
from scoring_core import score_majors, score_majors_employment_trend  # noqa: E402
from scoring_regionals_unified import score_regionals_base_unified  # noqa: E402
from data_loader import load_historical_bts, load_historical_fred  # noqa: E402

LATEST_JSON = REPO / 'site' / 'public' / 'data' / 'latest.json'
HISTORY_CSV = REPO / 'site' / 'public' / 'data' / 'history.csv'


def _round1(value):
    return round(float(value), 1)


def test_build_full_history_no_fabricated_months():
    """Every history month must exist in the scored Majors series."""
    bts = load_historical_bts()
    fred = load_historical_fred()
    live_pace = score_hiring_pace()
    part_a = score_majors_employment_trend(bts, fred)
    part_b = hiring_pace_series_for_history(part_a.index, live_pace=live_pace)
    majors = score_majors(bts, fred, hiring_pace_by_date=part_b)
    valid_dates = set(
        d.strftime('%Y-%m-%d') for d in majors.dropna(subset=['score']).index
    )

    rows = build_full_history(bts, fred)
    assert len(rows) > 12
    assert len(rows) == len(valid_dates)

    for row in rows:
        assert row['date'] in valid_dates, f"Fabricated month {row['date']}"
        assert row['majors'] is not None
        assert row['month'] == row['date'][:7]
        assert row['data_as_of'] == row['month']


def test_build_full_history_preserves_regionals_nulls(monkeypatch):
    """NaN regionals must stay null in JSON rows and blank in CSV (never 0)."""
    bts = load_historical_bts()
    fred = load_historical_fred()

    real_base = score_regionals_base_unified(bts)
    target = real_base.dropna(subset=['base_score']).index[-3]
    patched = real_base.copy()
    patched.loc[target, 'base_score'] = np.nan
    patched.loc[target, 'yoy'] = np.nan

    import build_history as bh

    monkeypatch.setattr(bh, 'score_regionals_base_unified', lambda *_a, **_k: patched)

    rows = build_full_history(bts, fred)
    by_date = {r['date']: r for r in rows}
    key = target.strftime('%Y-%m-%d')
    assert key in by_date
    assert by_date[key]['regionals'] is None
    assert by_date[key]['regionals_yoy_pct'] is None

    neighbors = [r for r in rows if r['regionals'] is not None]
    assert len(neighbors) > 0

    csv_rows = history_csv_rows(rows)
    csv_by_month = {r['month']: r for r in csv_rows}
    month = target.strftime('%Y-%m')
    assert csv_by_month[month]['regionals_score'] == ''
    assert csv_by_month[month]['regionals_yoy_pct'] == ''


def test_history_csv_newest_first_and_fields(tmp_path):
    rows = build_full_history()
    out = tmp_path / 'history.csv'
    write_history_csv(rows, out)

    with out.open() as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == HISTORY_CSV_FIELDS
        data = list(reader)

    assert len(data) == len(rows)
    assert data[0]['month'] >= data[-1]['month']
    assert data[0]['month'] == rows[-1]['month']


def test_apply_headline_scores_only_changes_newest():
    rows = build_full_history()
    before_prev = dict(rows[-2])
    patched = apply_headline_scores(rows, 30.6, 59.0)
    assert patched[-1]['majors'] == 30.6
    assert patched[-1]['regionals'] == 59.0
    assert patched[-2] == before_prev
    assert patched[-1]['date'] == rows[-1]['date']


def test_newest_history_row_matches_latest_json_scores():
    """Newest history / CSV row must equal published headline gauges."""
    with LATEST_JSON.open() as f:
        data = json.load(f)

    history = data.get('history') or []
    assert len(history) > 12

    headline_majors = _round1(data['majors']['score'])
    headline_regionals = _round1(data['regionals']['score'])
    newest = history[-1]

    assert newest['majors'] == headline_majors, (
        f"history newest majors {newest['majors']} != headline {headline_majors}"
    )
    assert newest['regionals'] == headline_regionals, (
        f"history newest regionals {newest['regionals']} != headline {headline_regionals}"
    )

    history_12m = data.get('history_12m') or []
    assert history_12m[-1]['majors'] == headline_majors
    assert history_12m[-1]['regionals'] == headline_regionals

    assert HISTORY_CSV.exists()
    with HISTORY_CSV.open() as f:
        csv_newest = next(csv.DictReader(f))
    assert csv_newest['month'] == newest['month']
    assert float(csv_newest['majors_score']) == headline_majors
    assert float(csv_newest['regionals_score']) == headline_regionals


def test_committed_latest_history_matches_builder_except_headline():
    """
    Committed history dates and older scores match the base builder.
    Newest row may differ: it is aligned to the headline gauges.
    """
    with LATEST_JSON.open() as f:
        data = json.load(f)

    history = data.get('history') or []
    assert len(history) > 12

    built = build_full_history()
    built_dates = [r['date'] for r in built]
    json_dates = [r['date'] for r in history]
    assert json_dates == built_dates

    for j, b in zip(history[:-1], built[:-1]):
        assert j['majors'] == b['majors']
        if b['regionals'] is None:
            assert j['regionals'] is None
        else:
            assert j['regionals'] == b['regionals']

    # Newest: headline-aligned, not raw base
    headline_majors = _round1(data['majors']['score'])
    headline_regionals = _round1(data['regionals']['score'])
    assert history[-1]['majors'] == headline_majors
    assert history[-1]['regionals'] == headline_regionals
