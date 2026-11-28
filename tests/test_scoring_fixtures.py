"""
Fixture tests to ensure production scoring reproduces backtest results.
Tests M3 majors and RA regionals against r2_variants_monthly.csv and r2_regional.csv.
"""
import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import sys

# Add pipeline to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'pipeline'))

from scoring_core import score_majors_m3, score_regionals_bonus
from data_loader import (
    load_historical_bts,
    load_historical_fred,
    load_historical_bonuses,
    load_fixture_variants,
    load_fixture_regional
)


class TestMajorsM3Fixture:
    """Test that M3 majors scoring reproduces backtest results."""
    
    @pytest.fixture
    def data(self):
        """Load all required data."""
        bts = load_historical_bts()
        fred = load_historical_fred()
        fixture = load_fixture_variants()
        return bts, fred, fixture
    
    def test_m3_scores_match_fixture(self, data):
        """Test that computed M3 scores match backtest fixture within tolerance."""
        bts, fred, fixture = data
        
        # Fixture locks the legacy same-month FRED alignment (fred_lead_months=0).
        # Production uses fred_lead_months=1 (FRED latest / BTS month+1).
        result = score_majors_m3(bts, fred, fred_lead_months=0)
        
        # Get fixture M3 column
        fixture_m3 = fixture['M3_fast_noSpiritAfterShutdown'].dropna()
        
        # Align dates
        common_dates = result.index.intersection(fixture_m3.index)
        result_aligned = result.loc[common_dates, 'score']
        fixture_aligned = fixture_m3.loc[common_dates]
        
        # Check that we have substantial overlap
        assert len(common_dates) >= 100, f"Expected at least 100 overlapping dates, got {len(common_dates)}"
        
        # Compute differences
        diff = (result_aligned - fixture_aligned).abs()
        
        # Tolerance: scores should match within 0.5 points (rounding differences acceptable)
        max_diff = diff.max()
        mean_diff = diff.mean()
        
        print(f"\nM3 Majors Fixture Test:")
        print(f"  Overlapping dates: {len(common_dates)}")
        print(f"  Max difference: {max_diff:.2f}")
        print(f"  Mean difference: {mean_diff:.4f}")
        print(f"  Dates with diff > 1.0: {(diff > 1.0).sum()}")
        
        # Latest values for inspection
        print(f"\nLatest values:")
        for date in common_dates[-5:]:
            r = result_aligned[date]
            f = fixture_aligned[date]
            d = abs(r - f)
            print(f"  {date.strftime('%Y-%m')}: result={r:.1f}, fixture={f:.1f}, diff={d:.1f}")
        
        # Assertions
        assert max_diff < 2.0, f"Max difference {max_diff:.2f} exceeds threshold of 2.0"
        assert mean_diff < 0.5, f"Mean difference {mean_diff:.4f} exceeds threshold of 0.5"
        assert (diff > 1.0).sum() < len(common_dates) * 0.05, "More than 5% of scores differ by >1.0"


class TestRegionalsBonusFixture:
    """Test that RA regional bonus scoring reproduces backtest results."""
    
    @pytest.fixture
    def data(self):
        """Load all required data."""
        bonus = load_historical_bonuses()
        fixture = load_fixture_regional()
        return bonus, fixture
    
    def test_ra_scores_match_fixture(self, data):
        """Test that computed RA scores match backtest fixture within tolerance."""
        bonus, fixture = data
        
        # Compute RA scores
        result = score_regionals_bonus(bonus)
        
        # Get fixture RA column
        fixture_ra = fixture['RA_wayback_bonus'].dropna()
        
        # Align dates
        common_dates = result.index.intersection(fixture_ra.index)
        result_aligned = result.loc[common_dates, 'score']
        fixture_aligned = fixture_ra.loc[common_dates]
        
        # Check that we have substantial overlap
        assert len(common_dates) >= 50, f"Expected at least 50 overlapping dates, got {len(common_dates)}"
        
        # Compute differences
        diff = (result_aligned - fixture_aligned).abs()
        
        # Tolerance: scores should match within 0.5 points
        max_diff = diff.max()
        mean_diff = diff.mean()
        
        print(f"\nRA Regional Bonus Fixture Test:")
        print(f"  Overlapping dates: {len(common_dates)}")
        print(f"  Max difference: {max_diff:.2f}")
        print(f"  Mean difference: {mean_diff:.4f}")
        print(f"  Dates with diff > 1.0: {(diff > 1.0).sum()}")
        
        # Latest values for inspection
        print(f"\nLatest values:")
        for date in common_dates[-5:]:
            r = result_aligned[date]
            f = fixture_aligned[date]
            d = abs(r - f)
            print(f"  {date.strftime('%Y-%m')}: result={r:.1f}, fixture={f:.1f}, diff={d:.1f}")
        
        # Assertions
        assert max_diff < 2.0, f"Max difference {max_diff:.2f} exceeds threshold of 2.0"
        assert mean_diff < 0.5, f"Mean difference {mean_diff:.4f} exceeds threshold of 0.5"


class TestCurrentScores:
    """Test that current scores can be computed and are reasonable."""
    
    def test_compute_current_majors(self):
        """Compute current M3 majors score with FRED lead (production default)."""
        bts = load_historical_bts()
        fred = load_historical_fred()
        
        result = score_majors_m3(bts, fred)  # fred_lead_months=1 default
        current = result.dropna(subset=['score']).iloc[-1]
        bts_month = current.name.strftime('%Y-%m')
        fred_month = current['fred_as_of']
        fred_month_str = (
            fred_month.strftime('%Y-%m') if hasattr(fred_month, 'strftime') else str(fred_month)[:7]
        )
        
        print(f"\nCurrent M3 Majors Score (BTS {bts_month}, FRED {fred_month_str}):")
        print(f"  Score: {current['score']:.1f}")
        print(f"  YoY: {current['yoy']:.1f}")
        print(f"  Mom3: {current['mom3']:.1f}")
        print(f"  FRED YoY: {current['fyoy']:.1f}")
        print(f"  FRED Mom3: {current['fmom3']:.1f}")
        
        # Sanity checks
        assert 0 <= current['score'] <= 100, f"Score {current['score']} out of bounds"
        assert pd.notna(current['score']), "Score is NaN"
        # When FRED leads BTS by a month, fred_as_of should be ahead of BTS
        fred_last = fred.index[-1].strftime('%Y-%m')
        bts_last = bts_month
        if fred_last > bts_last:
            assert fred_month_str == fred_last, (
                f"Expected FRED scored on latest {fred_last}, got {fred_month_str}"
            )
            # Lead-1 score should differ from same-month when FRED moved
            same = score_majors_m3(bts, fred, fred_lead_months=0).dropna(subset=['score']).iloc[-1]
            assert abs(float(current['score']) - float(same['score'])) > 0.05 or (
                float(current['fyoy']) != float(same['fyoy'])
            )
    
    def test_compute_current_regionals(self):
        """Compute current RA regional bonus score."""
        bonus = load_historical_bonuses()
        
        result = score_regionals_bonus(bonus)
        current = result.dropna(subset=['score']).iloc[-1]
        
        print(f"\nCurrent RA Regional Bonus Score (as of {current.name.strftime('%Y-%m')}):")
        print(f"  Score: {current['score']:.1f}")
        print(f"  Bonus Index: ${current['bonus_index_k']:.1f}k")
        print(f"  N Carriers: {current['n_carriers']:.0f}")
        
        # Sanity checks
        assert 0 <= current['score'] <= 100, f"Score {current['score']} out of bounds"
        # Score can be NaN if too few carriers


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
