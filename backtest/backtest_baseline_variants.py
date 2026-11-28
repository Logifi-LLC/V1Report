#!/usr/bin/env python3
"""
Backtest baseline variants for Majors and Regionals gauges.

Variants:
1. Current: Trailing 10-year percentile
2. Trailing 5-year percentile  
3. Trailing 10-year with COVID/boom exclusion (Mar 2020-Jun 2021, Jan 2022-Jun 2023)
4. Trailing 10-year with winsorization (10th/90th percentile clipping)

Output:
- CSV per variant
- Overlay chart (PNG)
- Summary table with key years
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import sys
sys.path.insert(0, '/workspace/pipeline')

from scoring_core import panel, MAJ, REG, agg_change, mom3, shutdown_filter

# Load data
print("Loading data...")
bts_raw = pd.read_csv('/workspace/data/historical/p1a.csv')
bts_raw['date'] = pd.to_datetime(bts_raw[['YEAR', 'MONTH']].assign(DAY=1))
bts_raw = bts_raw.sort_values('date')

fred_df = pd.read_csv('/workspace/data/historical/fred.csv')
fred_df['date'] = pd.to_datetime(fred_df['observation_date'])
fred_df = fred_df.rename(columns={'CES4348100001': 'value'})
fred_df = fred_df.sort_values('date').set_index('date')

print(f"BTS data: {bts_raw['date'].min()} to {bts_raw['date'].max()}")
print(f"FRED data: {fred_df.index.min()} to {fred_df.index.max()}")

# Define outlier periods for exclusion
COVID_COLLAPSE = ('2020-03-01', '2021-06-30')
HIRING_BOOM = ('2022-01-01', '2023-06-30')

def pct_trailing_variant(s: pd.Series, win: int = 120, minp: int = 60,
                          exclude_periods=None, winsorize=False) -> pd.Series:
    """
    Trailing percentile with optional exclusions/winsorization.
    
    Args:
        s: Time series (index = date)
        win: Window size in months
        minp: Minimum observations
        exclude_periods: List of (start, end) date tuples to exclude from baseline
        winsorize: If True, clip baseline at 10th/90th percentiles
    
    Returns:
        Series of percentile ranks (0-100)
    """
    v = s.values
    out = np.full(len(v), np.nan)
    
    for i in range(len(v)):
        # Get trailing window
        w_indices = list(range(max(0, i - win + 1), i + 1))
        w_dates = s.index[w_indices]
        w_vals = v[w_indices]
        
        # Remove NaNs
        valid_mask = ~np.isnan(w_vals)
        w_dates_valid = w_dates[valid_mask]
        w_vals_valid = w_vals[valid_mask]
        
        if len(w_vals_valid) < minp or np.isnan(v[i]):
            continue
        
        # Apply exclusions
        baseline_vals = w_vals_valid.copy()
        if exclude_periods:
            baseline_mask = np.ones(len(w_dates_valid), dtype=bool)
            for start_str, end_str in exclude_periods:
                start_dt = pd.to_datetime(start_str)
                end_dt = pd.to_datetime(end_str)
                in_period = (w_dates_valid >= start_dt) & (w_dates_valid <= end_dt)
                baseline_mask = baseline_mask & ~in_period
            baseline_vals = w_vals_valid[baseline_mask]
        
        if len(baseline_vals) < 6:  # Minimum baseline
            continue
        
        # Apply winsorization
        if winsorize:
            p10 = np.percentile(baseline_vals, 10)
            p90 = np.percentile(baseline_vals, 90)
            baseline_vals = np.clip(baseline_vals, p10, p90)
        
        # Calculate percentile
        # Note: current value v[i] should be compared to baseline (which may exclude it)
        # For consistency with original: use full window minus current for comparison
        comparison_vals = baseline_vals[baseline_vals != v[i]] if len(baseline_vals) > 1 else baseline_vals
        if len(comparison_vals) == 0:
            continue
        
        pct = 100 * (comparison_vals < v[i]).sum() / len(comparison_vals)
        out[i] = pct
    
    return pd.Series(out, index=s.index)

def score_majors_variant(bts_raw, fred_df, variant_name, window_months=120, 
                          exclude_periods=None, winsorize=False):
    """Score Majors gauge with baseline variant."""
    print(f"\nScoring Majors - {variant_name}...")
    
    # Create majors panel
    maj_panel = panel(bts_raw, MAJ, 'EMPFTE')
    maj_filtered = shutdown_filter(maj_panel)
    
    # Calculate momentum
    yoy_bts = agg_change(maj_filtered, 12)
    mom3_bts = mom3(maj_filtered)
    
    # FRED momentum
    fred_emp = fred_df['value']
    yoy_fred = fred_emp.pct_change(12)
    fred_3m = fred_emp.rolling(3, min_periods=3).mean()
    mom3_fred = fred_3m.pct_change(3)
    
    # Calculate percentiles with variant
    yoy_bts_pct = pct_trailing_variant(yoy_bts, window_months, exclude_periods=exclude_periods, winsorize=winsorize)
    mom3_bts_pct = pct_trailing_variant(mom3_bts, window_months, exclude_periods=exclude_periods, winsorize=winsorize)
    yoy_fred_pct = pct_trailing_variant(yoy_fred, window_months, exclude_periods=exclude_periods, winsorize=winsorize)
    mom3_fred_pct = pct_trailing_variant(mom3_fred, window_months, exclude_periods=exclude_periods, winsorize=winsorize)
    
    # Combine
    result = pd.DataFrame({
        'yoy_bts_raw': yoy_bts,
        'mom3_bts_raw': mom3_bts,
        'yoy_fred_raw': yoy_fred,
        'mom3_fred_raw': mom3_fred,
        'yoy_bts_pct': yoy_bts_pct,
        'mom3_bts_pct': mom3_bts_pct,
        'yoy_fred_pct': yoy_fred_pct,
        'mom3_fred_pct': mom3_fred_pct
    })
    
    # Calculate weighted score
    result['score'] = (
        result['yoy_bts_pct'] * 0.15 +
        result['mom3_bts_pct'] * 0.30 +
        result['yoy_fred_pct'] * 0.15 +
        result['mom3_fred_pct'] * 0.40
    )
    
    return result

def score_regionals_variant(bts_raw, variant_name, window_months=120,
                             exclude_periods=None, winsorize=False):
    """Score Regionals gauge (base only, no bonus) with baseline variant."""
    print(f"\nScoring Regionals - {variant_name}...")
    
    sys.path.insert(0, '/workspace/pipeline')
    from scoring_regionals_unified import score_regionals_base_unified, detect_shutdowns, constant_panel_pct_change, constant_panel_mom3
    
    # Create panel
    reg_panel = panel(bts_raw, REG, 'EMPFTE')
    reg_filtered = shutdown_filter(reg_panel)
    shutdowns = detect_shutdowns(reg_filtered)
    
    # Constant-panel momentum
    yoy = constant_panel_pct_change(reg_filtered, shutdowns, 12)
    mom3_val = constant_panel_mom3(reg_filtered, shutdowns)
    
    # Calculate percentiles with variant
    yoy_pct = pct_trailing_variant(yoy, window_months, exclude_periods=exclude_periods, winsorize=winsorize)
    mom3_pct = pct_trailing_variant(mom3_val, window_months, exclude_periods=exclude_periods, winsorize=winsorize)
    
    # EMPFTE total
    empfte_total = reg_filtered.sum(axis=1, min_count=1)
    
    # Combine
    result = pd.DataFrame({
        'empfte': empfte_total,
        'yoy_raw': yoy,
        'mom3_raw': mom3_val,
        'yoy_pct': yoy_pct,
        'mom3_pct': mom3_pct
    })
    
    # Calculate base score (30% YoY + 70% 3-mo)
    result['score'] = (
        result['yoy_pct'] * 0.3 +
        result['mom3_pct'] * 0.7
    )
    
    return result

# Run all variants
variants = {
    'trailing_10y': {
        'name': 'Trailing 10-Year (Current)',
        'window_months': 120,
        'exclude_periods': None,
        'winsorize': False
    },
    'trailing_5y': {
        'name': 'Trailing 5-Year',
        'window_months': 60,
        'exclude_periods': None,
        'winsorize': False
    },
    'trailing_10y_excl': {
        'name': 'Trailing 10-Year (COVID/Boom Excluded)',
        'window_months': 120,
        'exclude_periods': [COVID_COLLAPSE, HIRING_BOOM],
        'winsorize': False
    },
    'trailing_10y_wins': {
        'name': 'Trailing 10-Year (Winsorized 10/90)',
        'window_months': 120,
        'exclude_periods': None,
        'winsorize': True
    }
}

majors_results = {}
regionals_results = {}

for variant_key, variant_config in variants.items():
    # Score Majors
    majors_df = score_majors_variant(
        bts_raw, fred_df, variant_config['name'],
        window_months=variant_config['window_months'],
        exclude_periods=variant_config['exclude_periods'],
        winsorize=variant_config['winsorize']
    )
    majors_results[variant_key] = majors_df
    
    # Save CSV
    csv_path = f'/workspace/backtest/majors_{variant_key}.csv'
    majors_df.to_csv(csv_path)
    print(f"  Saved: {csv_path}")
    
    # Score Regionals
    regionals_df = score_regionals_variant(
        bts_raw, variant_config['name'],
        window_months=variant_config['window_months'],
        exclude_periods=variant_config['exclude_periods'],
        winsorize=variant_config['winsorize']
    )
    regionals_results[variant_key] = regionals_df
    
    # Save CSV
    csv_path = f'/workspace/backtest/regionals_{variant_key}.csv'
    regionals_df.to_csv(csv_path)
    print(f"  Saved: {csv_path}")

# Create overlay charts
print("\nCreating overlay charts...")

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10))

colors = ['#2563eb', '#10b981', '#f59e0b', '#8b5cf6']

# Majors chart
for idx, (variant_key, variant_config) in enumerate(variants.items()):
    df = majors_results[variant_key]
    ax1.plot(df.index, df['score'], label=variant_config['name'], 
             linewidth=2, alpha=0.8, color=colors[idx])

ax1.axhline(y=50, color='gray', linestyle='--', linewidth=1, alpha=0.5, label='50 (Decade Average)')
ax1.set_title('Majors Gauge - Baseline Variant Comparison', fontsize=14, fontweight='bold')
ax1.set_xlabel('Month')
ax1.set_ylabel('Score (0-100)')
ax1.legend(loc='best', fontsize=9)
ax1.grid(True, alpha=0.3)
ax1.set_ylim(0, 100)

# Regionals chart
for idx, (variant_key, variant_config) in enumerate(variants.items()):
    df = regionals_results[variant_key]
    ax2.plot(df.index, df['score'], label=variant_config['name'], 
             linewidth=2, alpha=0.8, color=colors[idx])

ax2.axhline(y=50, color='gray', linestyle='--', linewidth=1, alpha=0.5, label='50 (Decade Average)')
ax2.set_title('Regionals Gauge - Baseline Variant Comparison (Base Score Only)', fontsize=14, fontweight='bold')
ax2.set_xlabel('Month')
ax2.set_ylabel('Score (0-100)')
ax2.legend(loc='best', fontsize=9)
ax2.grid(True, alpha=0.3)
ax2.set_ylim(0, 100)

plt.tight_layout()
plt.savefig('/opt/cursor/artifacts/backtest_baseline_variants.png', dpi=150, bbox_inches='tight')
print("  Saved: /opt/cursor/artifacts/backtest_baseline_variants.png")

# Generate summary table
print("\n" + "="*110)
print("SUMMARY TABLE - KEY YEARS")
print("="*110)

key_dates = [
    '2019-12-01',  # 2019 (pre-COVID baseline)
    '2020-04-01',  # 2020 COVID collapse
    '2022-06-01',  # 2022 hiring boom peak
    '2024-06-01',  # 2024 slowdown
    '2025-12-01',  # 2025 recent
    None           # Latest (will find)
]

def get_score_at_date(df, date_str):
    """Get score at specific date or closest."""
    if date_str is None:
        # Latest non-NaN score
        valid_scores = df['score'].dropna()
        return valid_scores.iloc[-1] if len(valid_scores) > 0 else np.nan
    
    target_date = pd.to_datetime(date_str)
    if target_date in df.index:
        return df.loc[target_date, 'score']
    
    # Find closest
    idx = (df.index - target_date).abs().argmin()
    return df['score'].iloc[idx]

print("\nMAJORS GAUGE:")
print(f"{'Variant':<50} {'2019':<8} {'2020':<8} {'2022':<8} {'2024':<8} {'2025':<8} {'Latest':<8}")
print("-" * 110)

for variant_key, variant_config in variants.items():
    df = majors_results[variant_key]
    scores = [get_score_at_date(df, d) for d in key_dates]
    name = variant_config['name']
    print(f"{name:<50} {scores[0]:>7.1f} {scores[1]:>7.1f} {scores[2]:>7.1f} {scores[3]:>7.1f} {scores[4]:>7.1f} {scores[5]:>7.1f}")

print("\nREGIONALS GAUGE (Base Score Only, no bonus):")
print(f"{'Variant':<50} {'2019':<8} {'2020':<8} {'2022':<8} {'2024':<8} {'2025':<8} {'Latest':<8}")
print("-" * 110)

for variant_key, variant_config in variants.items():
    df = regionals_results[variant_key]
    scores = [get_score_at_date(df, d) for d in key_dates]
    name = variant_config['name']
    print(f"{name:<50} {scores[0]:>7.1f} {scores[1]:>7.1f} {scores[2]:>7.1f} {scores[3]:>7.1f} {scores[4]:>7.1f} {scores[5]:>7.1f}")

print("\n" + "="*110)
print("BACKTEST CHECK: 50-Line Test (Hiring Rounds Pass at ~50)")
print("="*110)
print("From earlier backtests:")
print("- Round 1: Sep 2017 (expected ~50) - American, United, Southwest opened hiring")
print("- Round 2: Jan 2019 (expected ~50) - Widespread hiring across majors")
print("\nChecking if variants still pass...")

round1_date = '2017-09-01'
round2_date = '2019-01-01'

print(f"\n{'Variant':<50} {'Round 1 (Sep 2017)':<20} {'Round 2 (Jan 2019)':<20} {'Pass?'}")
print("-" * 110)

for variant_key, variant_config in variants.items():
    df = majors_results[variant_key]
    r1_score = get_score_at_date(df, round1_date)
    r2_score = get_score_at_date(df, round2_date)
    
    # Pass if both are 40-60 (within reasonable range of 50)
    r1_pass = 40 <= r1_score <= 60 if not np.isnan(r1_score) else False
    r2_pass = 40 <= r2_score <= 60 if not np.isnan(r2_score) else False
    overall_pass = r1_pass and r2_pass
    
    name = variant_config['name']
    pass_str = "✓ PASS" if overall_pass else "✗ FAIL"
    print(f"{name:<50} {r1_score:>7.1f} {'✓' if r1_pass else '✗':<12} {r2_score:>7.1f} {'✓' if r2_pass else '✗':<12} {pass_str}")

print("\n" + "="*110)
print("CURRENT PRODUCTION SCORES (Nov 2026):")
print(f"  Majors: 17.4 (trailing 10y)")
print(f"  Regionals: 13.5 base + 0.5 bonus = 14.0 (trailing 10y)")
print(f"\nDerek's concern: 'Majors 17 / Regionals 14 reads too cold'")
print("="*110)

print("\n✅ Backtest complete. See:")
print("  - CSVs in /workspace/backtest/")
print("  - Chart: /opt/cursor/artifacts/backtest_baseline_variants.png")
print("  - Log: /opt/cursor/artifacts/backtest_output.txt")
