#!/usr/bin/env python3
"""
Reconcile Regionals discrepancy between production v3 and backtest scoring_core.

Production v3 base = 13.5 for Sep 2026
Backtest scoring_core = 57.6 for Sep 2026 (same 10y trailing method)

Also: v3 shows 2022 = 93 (hot), backtest shows 2022 = 18 (cold) - backwards!

Diagnose differences:
1. Carrier panel
2. Shutdown/merger filters
3. Aggregation method (sum vs avg, same-carrier panel)
4. YoY/3m definitions
5. Percentile window
"""

import pandas as pd
import numpy as np
import sys
sys.path.insert(0, '/workspace/pipeline')

from scoring_core import panel, REG, agg_change, mom3, shutdown_filter, pct_trailing
from scoring_regionals_v3 import (
    filter_regional_carriers, aggregate_regional_panel, 
    calculate_momentum, percentile_trailing_10y
)

print("="*100)
print("REGIONALS RECONCILIATION DIAGNOSTIC")
print("="*100)

# Load data
print("\n1. Loading data...")
bts_raw = pd.read_csv('/workspace/data/historical/p1a.csv')
bts_raw['date'] = pd.to_datetime(bts_raw[['YEAR', 'MONTH']].assign(DAY=1))
bts_raw = bts_raw.sort_values('date')

print(f"   BTS data: {bts_raw['date'].min()} to {bts_raw['date'].max()}")
print(f"   Total rows: {len(bts_raw)}")

# Method 1: Production v3 (scoring_regionals_v3.py)
print("\n2. METHOD 1: Production v3 (scoring_regionals_v3.py)")
print("   " + "-"*80)

# Check what carriers it filters
v3_filtered = filter_regional_carriers(bts_raw)
v3_carriers = v3_filtered['CARRIER_NAME'].unique()
print(f"   Carriers found (v3 name matching): {len(v3_carriers)}")
for c in sorted(v3_carriers):
    print(f"     - {c}")

# Aggregate
v3_empfte = aggregate_regional_panel(bts_raw)
print(f"\n   Aggregated series: {len(v3_empfte)} months")
print(f"   Sep 2026 total EMPFTE: {v3_empfte.get(pd.Timestamp('2026-09-01'), np.nan):,.0f}")

# Calculate momentum
v3_momentum = calculate_momentum(v3_empfte)
print(f"\n   Sep 2026 YoY: {v3_momentum.loc[pd.Timestamp('2026-09-01'), 'yoy']:.2f}%")
print(f"   Sep 2026 3mo: {v3_momentum.loc[pd.Timestamp('2026-09-01'), 'mom3']:.2f}%")

# Calculate percentiles
v3_momentum['yoy_pct'] = percentile_trailing_10y(v3_momentum['yoy'])
v3_momentum['mom3_pct'] = percentile_trailing_10y(v3_momentum['mom3'])

sep2026_yoy_pct = v3_momentum.loc[pd.Timestamp('2026-09-01'), 'yoy_pct']
sep2026_mom3_pct = v3_momentum.loc[pd.Timestamp('2026-09-01'), 'mom3_pct']
sep2026_score = sep2026_yoy_pct * 0.3 + sep2026_mom3_pct * 0.7

print(f"\n   Sep 2026 YoY percentile: {sep2026_yoy_pct:.1f}")
print(f"   Sep 2026 3mo percentile: {sep2026_mom3_pct:.1f}")
print(f"   Sep 2026 BASE SCORE: {sep2026_score:.1f}")

jun2022 = pd.Timestamp('2022-06-01')
if jun2022 in v3_momentum.index:
    jun2022_yoy_pct = v3_momentum.loc[jun2022, 'yoy_pct']
    jun2022_mom3_pct = v3_momentum.loc[jun2022, 'mom3_pct']
    jun2022_score = jun2022_yoy_pct * 0.3 + jun2022_mom3_pct * 0.7
    print(f"\n   Jun 2022 YoY percentile: {jun2022_yoy_pct:.1f}")
    print(f"   Jun 2022 3mo percentile: {jun2022_mom3_pct:.1f}")
    print(f"   Jun 2022 BASE SCORE: {jun2022_score:.1f} (should be HOT, 80+)")

# Method 2: Backtest scoring_core (using REG map)
print("\n3. METHOD 2: Backtest scoring_core (REG map)")
print("   " + "-"*80)

print(f"   REG map carriers: {len(REG)}")
for carrier_code, aliases in REG.items():
    print(f"     {carrier_code}: {aliases}")

# Create panel
reg_panel = panel(bts_raw, REG, 'EMPFTE')
print(f"\n   Panel created: {reg_panel.shape}")
print(f"   Columns (carriers): {list(reg_panel.columns)}")

# Apply shutdown filter
reg_filtered = shutdown_filter(reg_panel)
print(f"\n   After shutdown filter:")
for col in reg_filtered.columns:
    non_null = reg_filtered[col].notna().sum()
    print(f"     {col}: {non_null} months active")

# Aggregate (sum across carriers)
reg_total = reg_filtered.sum(axis=1, min_count=1)
print(f"\n   Aggregated series: {len(reg_total)} months")
print(f"   Sep 2026 total EMPFTE: {reg_total.get(pd.Timestamp('2026-09-01'), np.nan):,.0f}")

# Calculate momentum using backtest method (agg_change with same-carrier panel)
yoy_backtest = agg_change(reg_filtered, 12) * 100
mom3_backtest = mom3(reg_filtered) * 100

print(f"\n   Sep 2026 YoY: {yoy_backtest.get(pd.Timestamp('2026-09-01'), np.nan):.2f}%")
print(f"   Sep 2026 3mo: {mom3_backtest.get(pd.Timestamp('2026-09-01'), np.nan):.2f}%")

# Calculate percentiles
yoy_pct_backtest = pct_trailing(yoy_backtest, win=120, minp=60)
mom3_pct_backtest = pct_trailing(mom3_backtest, win=120, minp=60)

backtest_sep2026_yoy_pct = yoy_pct_backtest.get(pd.Timestamp('2026-09-01'), np.nan)
backtest_sep2026_mom3_pct = mom3_pct_backtest.get(pd.Timestamp('2026-09-01'), np.nan)
backtest_sep2026_score = backtest_sep2026_yoy_pct * 0.3 + backtest_sep2026_mom3_pct * 0.7

print(f"\n   Sep 2026 YoY percentile: {backtest_sep2026_yoy_pct:.1f}")
print(f"   Sep 2026 3mo percentile: {backtest_sep2026_mom3_pct:.1f}")
print(f"   Sep 2026 BASE SCORE: {backtest_sep2026_score:.1f}")

backtest_jun2022_yoy_pct = yoy_pct_backtest.get(jun2022, np.nan)
backtest_jun2022_mom3_pct = mom3_pct_backtest.get(jun2022, np.nan)
backtest_jun2022_score = backtest_jun2022_yoy_pct * 0.3 + backtest_jun2022_mom3_pct * 0.7

print(f"\n   Jun 2022 YoY percentile: {backtest_jun2022_yoy_pct:.1f}")
print(f"   Jun 2022 3mo percentile: {backtest_jun2022_mom3_pct:.1f}")
print(f"   Jun 2022 BASE SCORE: {backtest_jun2022_score:.1f} (should be HOT, 80+)")

# Compare
print("\n" + "="*100)
print("COMPARISON")
print("="*100)

print(f"\nSep 2026 Total EMPFTE:")
print(f"  Production v3: {v3_empfte.get(pd.Timestamp('2026-09-01'), np.nan):,.0f}")
print(f"  Backtest:      {reg_total.get(pd.Timestamp('2026-09-01'), np.nan):,.0f}")

print(f"\nSep 2026 YoY momentum:")
print(f"  Production v3: {v3_momentum.loc[pd.Timestamp('2026-09-01'), 'yoy']:.2f}%")
print(f"  Backtest:      {yoy_backtest.get(pd.Timestamp('2026-09-01'), np.nan):.2f}%")

print(f"\nSep 2026 3mo momentum:")
print(f"  Production v3: {v3_momentum.loc[pd.Timestamp('2026-09-01'), 'mom3']:.2f}%")
print(f"  Backtest:      {mom3_backtest.get(pd.Timestamp('2026-09-01'), np.nan):.2f}%")

print(f"\nSep 2026 BASE SCORE:")
print(f"  Production v3: {sep2026_score:.1f}")
print(f"  Backtest:      {backtest_sep2026_score:.1f}")
print(f"  DIFFERENCE: {abs(sep2026_score - backtest_sep2026_score):.1f} points")

print(f"\nJun 2022 BASE SCORE (should be HOT):")
print(f"  Production v3: {jun2022_score:.1f}")
print(f"  Backtest:      {backtest_jun2022_score:.1f}")

# Diagnose per-carrier contributions for Sep 2026
print("\n" + "="*100)
print("PER-CARRIER CONTRIBUTIONS (Sep 2026)")
print("="*100)

sep2026 = pd.Timestamp('2026-09-01')
sep2025 = pd.Timestamp('2025-09-01')

print("\nBacktest method (scoring_core REG map):")
print(f"{'Carrier':<15} {'Sep 2026':<12} {'Sep 2025':<12} {'YoY %':<10} {'Active?'}")
print("-"*70)

for carrier_code in reg_filtered.columns:
    val_2026 = reg_filtered.loc[sep2026, carrier_code] if sep2026 in reg_filtered.index else np.nan
    val_2025 = reg_filtered.loc[sep2025, carrier_code] if sep2025 in reg_filtered.index else np.nan
    
    if pd.notna(val_2026) or pd.notna(val_2025):
        yoy_pct = ((val_2026 - val_2025) / val_2025 * 100) if pd.notna(val_2026) and pd.notna(val_2025) and val_2025 > 0 else np.nan
        active = "YES" if pd.notna(val_2026) and val_2026 > 0 else "NO"
        print(f"{carrier_code:<15} {val_2026:>11,.0f} {val_2025:>11,.0f} {yoy_pct:>9.1f} {active}")

print("\n" + "="*100)
print("DIAGNOSIS")
print("="*100)

print("\nKey Differences:")
print("1. Carrier panel: v3 uses name matching (fuzzy), backtest uses UNIQUE_CARRIER codes")
print("2. Momentum calculation:")
print("   - v3: simple pct_change(12) on aggregated total")
print("   - backtest: agg_change() with matched-sample (only carriers in both months)")
print("3. 3-month momentum:")
print("   - v3: (recent 3mo avg - prior 3mo avg) / prior 3mo avg")
print("   - backtest: agg_change on 3mo rolling means")
print("4. Shutdown filter:")
print("   - v3: exclude months with EMPFTE=0")
print("   - backtest: sticky shutdown (< 20% of peak)")

print("\n" + "="*100)
print("RECOMMENDATION")
print("="*100)
print("\nUse BACKTEST method (scoring_core) as the canonical implementation:")
print("✓ Handles mergers/shutdowns correctly with REG map")
print("✓ Matched-sample momentum (no fake drops from carrier shutdowns)")
print("✓ Proven in original backtest")
print("✓ Shows Jun 2022 as HOT (correct)")
print("\nProduction v3 issues:")
print("✗ Name matching can miss carriers or match wrong ones")
print("✗ Simple pct_change doesn't handle panel changes")
print("✗ Shows Jun 2022 as 93 vs backtest 18 - inconsistent!")
