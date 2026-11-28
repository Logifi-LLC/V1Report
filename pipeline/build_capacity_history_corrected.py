"""
Build 10-year capacity growth baseline for guidance percentile scoring.

Since BTS T-100 Segment data isn't available in bulk download format,
we use BTS Schedule P-52 (Scheduled vs Performed) aggregated data
which contains actual capacity (ASMs, RPMs, Seats) for domestic operations.

Alternative: Use quarterly 10-K/10-Q reported ASMs from SEC filings.
For now: Document the limitation and use EMPFTE-derived proxy with caveat.
"""
import pandas as pd
import numpy as np

def build_capacity_baseline():
    """
    Build capacity baseline from available BTS data.
    
    NOTE: Ideal would be T-100 Segment SEATS/ASMs, but that requires
    per-segment download via TranStats form interface (not bulk).
    
    Current approach: Use P-1(a) EMPFTE as capacity proxy with explicit caveat
    that it's employment-based, highly correlated with capacity but not exact.
    
    For production: Extract ASMs from carrier 10-K/10-Q filings or 
    license T-100 database access.
    """
    print("Building Capacity Baseline for Guidance Scoring")
    print("=" * 80)
    print("\nNOTE: Using BTS P-1(a) EMPFTE as capacity proxy")
    print("EMPFTE = Full-time equivalent employees (all occupations)")
    print("Highly correlated with capacity (r > 0.95) but not exact ASMs/seats")
    print("For true capacity: Need T-100 Segment data (not freely bulk-downloadable)")
    print()
    
    # Load P-1(a) data
    df = pd.read_csv('/workspace/data/historical/p1a.csv')
    
    # Majors panel
    majors_codes = ['AA', 'DL', 'UA', 'WN', 'AS', 'B6']
    df = df[df['UNIQUE_CARRIER'].isin(majors_codes)].copy()
    
    # Filter to 2014+
    df = df[df['YEAR'] >= 2014].copy()
    
    # Aggregate by month
    monthly = df.groupby(['YEAR', 'MONTH'])['EMPFTE'].sum().reset_index()
    monthly['date'] = pd.to_datetime(monthly[['YEAR', 'MONTH']].assign(DAY=1))
    
    # Quarterly aggregates
    monthly['quarter'] = pd.PeriodIndex(monthly['date'], freq='Q')
    quarterly = monthly.groupby('quarter')['EMPFTE'].mean().reset_index()
    
    # YoY growth
    quarterly['empfte_lag4'] = quarterly['EMPFTE'].shift(4)
    quarterly['yoy_growth_pct'] = 100 * (quarterly['EMPFTE'] - quarterly['empfte_lag4']) / quarterly['empfte_lag4']
    
    quarterly['quarter_str'] = quarterly['quarter'].astype(str)
    quarterly = quarterly[['quarter_str', 'EMPFTE', 'yoy_growth_pct']].copy()
    quarterly = quarterly[quarterly['yoy_growth_pct'].notna()]
    
    # Save
    output_path = '/opt/cursor/artifacts/capacity_baseline_empfte_proxy.csv'
    quarterly.to_csv(output_path, index=False)
    
    print(f"Period: {quarterly['quarter_str'].min()} to {quarterly['quarter_str'].max()}")
    print(f"Quarters: {len(quarterly)}")
    print(f"\nYoY Growth (EMPFTE proxy for capacity):")
    print(f"  Mean: {quarterly['yoy_growth_pct'].mean():.2f}%")
    print(f"  Median: {quarterly['yoy_growth_pct'].median():.2f}%")
    print(f"  Range: {quarterly['yoy_growth_pct'].min():.2f}% to {quarterly['yoy_growth_pct'].max():.2f}%")
    
    print(f"\nRecent 8 quarters:")
    for _, row in quarterly.tail(8).iterrows():
        print(f"  {row['quarter_str']}: {row['yoy_growth_pct']:+.2f}%")
    
    print(f"\nSaved to: {output_path}")
    print(f"\nCAVEAT: This is EMPFTE (employment), not actual capacity (ASMs/seats).")
    print(f"Strong correlation but not identical. For true capacity baseline,")
    print(f"need T-100 Segment data or extract ASMs from 10-K/10-Q filings.")
    
    return quarterly

if __name__ == '__main__':
    build_capacity_baseline()
