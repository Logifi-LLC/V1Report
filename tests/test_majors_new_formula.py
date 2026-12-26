"""
Tests for the production Majors formula:
  50% employment trend (fixed 1990-2019 YoY) + 50% hiring pace (ALPA).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
import sys

import pytest

REPO = Path(__file__).parent.parent
sys.path.insert(0, str(REPO / 'pipeline'))

from data_loader import load_historical_bts, load_historical_fred  # noqa: E402
from hiring_pace import (  # noqa: E402
    annualize_ytd,
    load_hiring_pace,
    percentile_vs_reference,
    score_hiring_pace,
    score_hiring_pace_from_payload,
)
from scoring_core import (  # noqa: E402
    score_majors,
    score_majors_employment_trend,
)


class TestEmploymentTrendPartA:
    def test_current_near_expected_60(self):
        bts = load_historical_bts()
        fred = load_historical_fred()
        result = score_majors_employment_trend(bts, fred)
        current = result.dropna(subset=['score']).iloc[-1]
        score = float(current['score'])
        print(f"\nPart A employment trend: {score:.1f}")
        print(f"  BTS pctile: {current['bts_yoy_pctile']:.1f}")
        print(f"  FRED pctile: {current['fred_yoy_pctile']:.1f}")
        assert 0 <= score <= 100
        # Dec 26 2026 vintage (BTS through Oct 2026, FRED through Nov 2026)
        assert abs(score - 60.2) < 1.5, f"Expected ~60.2, got {score:.1f}"

    def test_equal_weight_of_bts_and_fred(self):
        bts = load_historical_bts()
        fred = load_historical_fred()
        result = score_majors_employment_trend(bts, fred)
        current = result.dropna(subset=['score']).iloc[-1]
        expected = (float(current['bts_yoy_pctile']) + float(current['fred_yoy_pctile'])) / 2.0
        assert abs(float(current['score']) - expected) < 1e-9

    def test_shutdown_filter_keeps_spirit_from_dragging(self):
        """Spirit shutdown mask is still applied (score remains computable)."""
        bts = load_historical_bts()
        fred = load_historical_fred()
        result = score_majors_employment_trend(bts, fred)
        assert result.dropna(subset=['score']).shape[0] > 100


class TestHiringPacePartB:
    def test_annualize_ytd(self):
        ann = annualize_ytd(1869, date(2026, 11, 10), year=2026)
        assert abs(ann - 1869 * 365 / 314) < 0.1

    def test_seeded_pace_near_expected_78(self):
        scored = score_hiring_pace()
        print(f"\nPart B hiring pace: {scored['score']}")
        print(f"  Annualized: {scored['annualized_hires']}")
        assert scored['score'] is not None
        assert abs(float(scored['score']) - 78.0) < 2.0
        assert scored['annualized_hires'] > 4000

    def test_forum_source_excluded(self):
        payload = load_hiring_pace()
        payload = json.loads(json.dumps(payload))  # deep copy via json
        payload['carriers'][2]['source_type'] = 'forum'
        scored = score_hiring_pace_from_payload(payload)
        assert any('forum' in f.lower() for f in scored['flags'])
        assert len(scored['carriers']) == 2

    def test_percentile_vs_reference_monotonic(self):
        ref = [1000, 2000, 3000, 4000]
        assert percentile_vs_reference(500, ref) == 0.0
        assert percentile_vs_reference(2500, ref) == 50.0
        assert percentile_vs_reference(5000, ref) == 100.0


class TestMajorsBlend:
    def test_blend_is_average(self):
        bts = load_historical_bts()
        fred = load_historical_fred()
        part_b = score_hiring_pace()
        result = score_majors(bts, fred, hiring_pace_score=part_b['score'])
        current = result.dropna(subset=['score']).iloc[-1]
        expected = (
            float(current['employment_trend']) + float(current['hiring_pace'])
        ) / 2.0
        assert abs(float(current['score']) - expected) < 1e-9
        print(f"\nMajors blend: {current['score']:.1f}")
        print(f"  Part A: {current['employment_trend']:.1f}")
        print(f"  Part B: {current['hiring_pace']:.1f}")
        # Expected ~ (60.2 + 77.8) / 2 = 69.0
        assert abs(float(current['score']) - 69.0) < 2.0

    def test_requires_both_halves(self):
        bts = load_historical_bts()
        fred = load_historical_fred()
        # No Part B provided → no score
        result = score_majors(bts, fred, hiring_pace_score=None)
        assert result['score'].dropna().empty
