"""
Build 10-year actual capacity growth history for Majors panel.
Use BTS P-1(a) EMPFTE as proxy for capacity (highly correlated).
Compute quarterly YoY growth for the majors panel.
"""
import pandas as pd
import numpy as np
from datetime import datetime

# Majors panel (excluding shutdown carriers)
MAJORS_CARRIERS = ['AA', 'DL', 'UA', 'WN', 'AS', 'B6']

# Map to BTS codes
BTS_CODE_MAP = {
    'AA': 'AA',      # American
    'DL': 'DL',      # Delta
    'UA': 'UA',      # United
    'WN': 'WN',      # Southwest
    'AS': 'AS',      # Alaska
    'B6': 'B6'       # JetBlue
}

def build_capacity_history():
    """Build actual capacity growth history from BTS P-1(a) EMPFTE."""
    print("Building 10-Year Actual Capacity Growth History")
    print("=" * 80)
    
    # Load BTS P-1(a) data
    df = pd.read_csv('/workspace/data/historical/p1a.csv')
    
    # Filter to majors panel
    majors_codes = list(BTS_CODE_MAP.values())
    df = df[df['UNIQUE_CARRIER'].isin(majors_codes)].copy()
    
    # Create date column
    df['date'] = pd.to_datetime(df[['YEAR', 'MONTH']].assign(DAY=1))
    
    # Filter to last 10+ years (2014-2026)
    df = df[df['YEAR'] >= 2014].copy()
    
    # Aggregate by month (sum across carriers)
    monthly = df.groupby(['YEAR', 'MONTH'])['EMPFTE'].sum().reset_index()
    monthly['date'] = pd.to_datetime(monthly[['YEAR', 'MONTH']].assign(DAY=1))
    
    # Compute quarterly aggregates (Q1 = Jan-Mar avg, etc.)
    monthly['quarter'] = pd.PeriodIndex(monthly['date'], freq='Q')
    quarterly = monthly.groupby('quarter')['EMPFTE'].mean().reset_index()
    
    # Compute YoY growth
    quarterly['empfte_lag4'] = quarterly['EMPFTE'].shift(4)  # 4 quarters ago
    quarterly['yoy_growth_pct'] = 100 * (quarterly['EMPFTE'] - quarterly['empfte_lag4']) / quarterly['empfte_lag4']
    
    # Format quarter as string
    quarterly['quarter_str'] = quarterly['quarter'].astype(str)
    
    # Clean up
    quarterly = quarterly[['quarter_str', 'EMPFTE', 'yoy_growth_pct']].copy()
    quarterly = quarterly[quarterly['yoy_growth_pct'].notna()]  # Drop first year (no lag)
    
    # Save
    output_path = '/opt/cursor/artifacts/actual_capacity_history_majors.csv'
    quarterly.to_csv(output_path, index=False)
    
    print(f"\nActual Capacity Growth (Quarterly YoY %)")
    print("=" * 60)
    print(quarterly.tail(20).to_string(index=False))
    
    print(f"\n{'='*80}")
    print("SUMMARY STATISTICS")
    print("=" * 80)
    
    print(f"\nPeriod: {quarterly['quarter_str'].min()} to {quarterly['quarter_str'].max()}")
    print(f"Quarters: {len(quarterly)}")
    print(f"\nYoY Growth (%):")
    print(f"  Mean: {quarterly['yoy_growth_pct'].mean():.2f}%")
    print(f"  Median: {quarterly['yoy_growth_pct'].median():.2f}%")
    print(f"  Std: {quarterly['yoy_growth_pct'].std():.2f}%")
    print(f"  Min: {quarterly['yoy_growth_pct'].min():.2f}%")
    print(f"  Max: {quarterly['yoy_growth_pct'].max():.2f}%")
    
    # Recent quarters
    recent = quarterly.tail(8)
    print(f"\nRecent 2 years:")
    for _, row in recent.iterrows():
        print(f"  {row['quarter_str']}: {row['yoy_growth_pct']:+.2f}%")
    
    print(f"\nSaved to: {output_path}")
    
    return quarterly

if __name__ == '__main__':
    build_capacity_history()
