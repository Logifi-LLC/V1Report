"""
Accuracy backtest: Compare scoring variants against known hot/cold periods.
Tests regionals as co-signal/lead for majors, BTS lag adjustments.
"""
import pandas as pd
import numpy as np
import sys
from pathlib import Path
import matplotlib.pyplot as plt

sys.path.insert(0, '/workspace/pipeline')

from scoring_core import panel, MAJ, REG, shutdown_filter, pct_trailing, agg_change, mom3, score_majors_m3
from scoring_regionals_unified import score_regionals_base_unified
from data_loader import load_historical_bts, load_historical_fred

# Known hot/cold periods for validation (from earlier backtests)
KNOWN_PERIODS = [
    {'date': '2017-09-01', 'label': 'Round 1 (Sep 2017)', 'expected': 50, 'notes': 'AA/UA/WN opened hiring'},
    {'date': '2019-01-01', 'label': 'Round 2 (Jan 2019)', 'expected': 50, 'notes': 'Widespread hiring'},
    {'date': '2020-04-01', 'label': 'COVID Freeze', 'expected': 0, 'notes': 'Industry shutdown'},
    {'date': '2022-06-01', 'label': 'Hot Market (Jun 2022)', 'expected': 90, 'notes': 'Post-COVID hiring surge'},
]

def cross_correlation(majors_series, regionals_series, max_lag=6):
    """
    Calculate cross-correlation between regionals and majors at different lags.
    Positive lag = regionals leads majors.
    """
    # Align series
    combined = pd.DataFrame({'majors': majors_series, 'regionals': regionals_series}).dropna()
    
    correlations = {}
    for lag in range(-max_lag, max_lag + 1):
        if lag == 0:
            corr = combined['majors'].corr(combined['regionals'])
        elif lag > 0:
            # Regionals leads by lag months
            corr = combined['majors'].corr(combined['regionals'].shift(lag))
        else:
            # Majors leads by -lag months
            corr = combined['majors'].shift(-lag).corr(combined['regionals'])
        correlations[lag] = corr
    
    return correlations

def score_majors_bts_only(bts_df, trailing_window=120):
    """Majors scored on BTS YoY/3mo only (no FRED)."""
    maj_panel = panel(bts_df, MAJ, 'EMPFTE')
    maj_filtered = shutdown_filter(maj_panel)
    maj_total = maj_filtered.sum(axis=1, min_count=1)
    
    # Simple pct_change for Series
    yoy = maj_total.pct_change(12) * 100
    mom3_series = maj_total.rolling(3, min_periods=3).mean()
    mom3_val = mom3_series.pct_change(3) * 100
    
    yoy_pct = pct_trailing(yoy, win=trailing_window, minp=60)
    mom3_pct = pct_trailing(mom3_val, win=trailing_window, minp=60)
    
    # Same weights as M3 for BTS components (15% YoY + 30% 3mo = 45% BTS, rest would be FRED)
    score = (yoy_pct * 0.15) + (mom3_pct * 0.30)
    
    return pd.DataFrame({
        'empfte': maj_total,
        'yoy': yoy,
        'mom3': mom3_val,
        'yoy_pct': yoy_pct,
        'mom3_pct': mom3_pct,
        'score': score
    })

def score_majors_with_regional_signal(bts_df, fred_series, trailing_window=120):
    """Majors M3 blended with regional momentum signal."""
    # Get base M3 score
    m3_result = score_majors_m3(bts_df, fred_series)
    m3_score = m3_result['score']
    
    # Get regional base score
    reg_result = score_regionals_base_unified(bts_df, trailing_window=trailing_window)
    reg_score = reg_result['base_score']
    
    # Blend: 85% M3 + 15% regional signal
    blended_score = (m3_score * 0.85) + (reg_score * 0.15)
    
    result = m3_result.copy()
    result['reg_signal'] = reg_score
    result['score_m3_only'] = m3_score
    result['score'] = blended_score
    
    return result

def calculate_accuracy(scores_df, known_periods, tolerance=20):
    """Calculate hit rate for known periods."""
    hits = 0
    total = 0
    errors = []
    
    for period in known_periods:
        date = pd.Timestamp(period['date'])
        if date in scores_df.index:
            actual = scores_df.loc[date]
            expected = period['expected']
            error = abs(actual - expected)
            
            # Hit if within tolerance
            if error <= tolerance:
                hits += 1
            
            errors.append({
                'date': period['date'],
                'label': period['label'],
                'expected': expected,
                'actual': actual,
                'error': error,
                'hit': error <= tolerance
            })
            total += 1
    
    hit_rate = (hits / total * 100) if total > 0 else 0
    
    return {
        'hit_rate': hit_rate,
        'hits': hits,
        'total': total,
        'errors': errors
    }

def run_accuracy_backtest():
    """Run comprehensive accuracy backtest."""
    print("="*80)
    print("ACCURACY BACKTEST")
    print("="*80)
    
    # Load data
    print("\nLoading data...")
    bts_raw = load_historical_bts()
    fred_series = load_historical_fred()
    
    # 1. Score all variants
    print("\n--- Scoring Variants ---")
    
    print("Variant 1: Current Production (Majors M3, Regionals Unified)")
    majors_current = score_majors_m3(bts_raw, fred_series)
    regionals_current = score_regionals_base_unified(bts_raw)
    
    print("Variant 2: BTS-Only (No FRED, No Bonus)")
    majors_bts_only = score_majors_bts_only(bts_raw)
    regionals_bts_only = score_regionals_base_unified(bts_raw)
    
    print("Variant 3: Majors M3 + Regional Signal (85/15 blend)")
    majors_with_reg = score_majors_with_regional_signal(bts_raw, fred_series)
    
    # 2. Cross-correlation analysis
    print("\n--- Cross-Correlation: Regionals vs Majors ---")
    maj_score = majors_current['score'].dropna()
    reg_score = regionals_current['base_score'].dropna()
    
    correlations = cross_correlation(maj_score, reg_score, max_lag=6)
    
    print("\nLag (months) | Correlation | Interpretation")
    print("-" * 60)
    for lag in sorted(correlations.keys()):
        corr = correlations[lag]
        if lag == 0:
            interp = "Synchronous"
        elif lag > 0:
            interp = f"Regionals leads by {lag}mo"
        else:
            interp = f"Majors leads by {-lag}mo"
        print(f"{lag:>12} | {corr:>11.3f} | {interp}")
    
    # Find best lag
    best_lag = max(correlations.items(), key=lambda x: abs(x[1]))
    print(f"\nStrongest correlation: lag={best_lag[0]}mo (r={best_lag[1]:.3f})")
    
    # 3. Accuracy vs known periods
    print("\n--- Accuracy vs Known Hot/Cold Periods ---")
    
    variants = {
        'Current (M3)': majors_current['score'],
        'BTS-Only': majors_bts_only['score'],
        'M3 + Regional Signal': majors_with_reg['score']
    }
    
    results = {}
    for name, scores in variants.items():
        accuracy = calculate_accuracy(scores, KNOWN_PERIODS, tolerance=20)
        results[name] = accuracy
        
        print(f"\n{name}:")
        print(f"  Hit Rate: {accuracy['hit_rate']:.1f}% ({accuracy['hits']}/{accuracy['total']})")
        print(f"  Errors:")
        for err in accuracy['errors']:
            status = "✓" if err['hit'] else "✗"
            print(f"    {status} {err['label']}: Expected {err['expected']}, Got {err['actual']:.1f} (error={err['error']:.1f})")
    
    # 4. Latest scores from each variant
    print("\n--- Latest Scores (Sep 2026) ---")
    # Find common latest date across all variants
    latest_m3 = majors_current['score'].dropna().index[-1]
    latest_bts = majors_bts_only['score'].dropna().index[-1]
    latest_reg = regionals_current['base_score'].dropna().index[-1]
    latest_date = min(latest_m3, latest_bts, latest_reg)
    
    print(f"\nMajors (as of {latest_date.strftime('%Y-%m')}):")
    print(f"  Current (M3):              {majors_current.loc[latest_date, 'score']:.1f}")
    print(f"  BTS-Only:                  {majors_bts_only.loc[latest_date, 'score']:.1f}")
    print(f"  M3 + Regional Signal:      {majors_with_reg.loc[latest_date, 'score']:.1f}")
    print(f"  Regional score (for ref):  {regionals_current.loc[latest_date, 'base_score']:.1f}")
    
    print(f"\nRegionals:")
    print(f"  Current (Unified):         {regionals_current.loc[latest_date, 'base_score']:.1f}")
    
    # 5. Recommendation
    print("\n" + "="*80)
    print("RECOMMENDATION")
    print("="*80)
    
    best_variant = max(results.items(), key=lambda x: x[1]['hit_rate'])
    print(f"\nMost accurate variant: {best_variant[0]}")
    print(f"Hit rate: {best_variant[1]['hit_rate']:.1f}%")
    
    if best_variant[0] == 'Current (M3)':
        print("\n✓ Current production scoring (Majors M3) is already optimal.")
        print("  No changes recommended.")
    else:
        print(f"\n⚠ {best_variant[0]} performs better than current production.")
        print(f"  Current reading would change from {majors_current.loc[latest_date, 'score']:.1f} to {variants[best_variant[0]].loc[latest_date]:.1f}")
    
    print(f"\nRegionals as lead indicator:")
    if best_lag[0] > 0:
        print(f"  ✓ Regionals leads majors by {best_lag[0]} months (r={best_lag[1]:.3f})")
        print(f"    Consider adding regional momentum as an early signal.")
    elif best_lag[0] < 0:
        print(f"  Majors leads regionals by {-best_lag[0]} months (r={best_lag[1]:.3f})")
        print(f"    Derek's hypothesis confirmed: majors hiring drives regional hiring.")
    else:
        print(f"  Synchronous movement (r={best_lag[1]:.3f})")
    
    # Save results
    output_dir = Path('/opt/cursor/artifacts')
    output_dir.mkdir(exist_ok=True, parents=True)
    
    summary = []
    for name, acc in results.items():
        for err in acc['errors']:
            summary.append({
                'variant': name,
                'date': err['date'],
                'label': err['label'],
                'expected': err['expected'],
                'actual': err['actual'],
                'error': err['error'],
                'hit': err['hit']
            })
    
    summary_df = pd.DataFrame(summary)
    summary_df.to_csv(output_dir / 'accuracy_backtest_results.csv', index=False)
    print(f"\n✓ Results saved to {output_dir / 'accuracy_backtest_results.csv'}")

if __name__ == '__main__':
    run_accuracy_backtest()
