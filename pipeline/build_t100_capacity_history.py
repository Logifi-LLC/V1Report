"""
Build 10-year actual capacity growth history from BTS T-100 Segment data.
Use SEATS (or ASMs) for domestic + international, majors panel only.
"""
import pandas as pd
import requests
import time
from datetime import datetime

# Majors panel (excluding shutdown carriers like Spirit)
MAJORS_CARRIERS = {
    'AA': 'American Airlines Inc.',
    'DL': 'Delta Air Lines Inc.',
    'UA': 'United Air Lines Inc.',
    'WN': 'Southwest Airlines Co.',
    'AS': 'Alaska Airlines Inc.',
    'B6': 'JetBlue Airways'
}

USER_AGENT = 'V1Report derek.farmer@logifi.io'

def fetch_t100_segment(year):
    """
    Fetch BTS T-100 Segment data for a year.
    Free data from https://www.transtats.bts.gov/
    """
    # T-100 Domestic Segment (All Carriers) - Form 41 Schedule T-100
    # Fields: UNIQUE_CARRIER, YEAR, QUARTER, SEATS, DEPARTURES_PERFORMED, PAYLOAD, RAMP_TO_RAMP, AIR_TIME, DISTANCE
    
    url = f"https://www.transtats.bts.gov/PREZIP/T_T100D_SEGMENT_ALL_CARRIER_{year}.zip"
    
    print(f"  Fetching T-100 Domestic Segment {year}...")
    time.sleep(0.2)  # Rate limit
    
    try:
        headers = {'User-Agent': USER_AGENT}
        resp = requests.get(url, headers=headers, timeout=60)
        resp.raise_for_status()
        
        # Read CSV from zip
        import zipfile
        import io
        
        z = zipfile.ZipFile(io.BytesIO(resp.content))
        csv_files = [n for n in z.namelist() if n.endswith('.csv')]
        
        if not csv_files:
            print(f"    No CSV found in {year}")
            return None
        
        df = pd.read_csv(z.open(csv_files[0]))
        return df
        
    except Exception as e:
        print(f"    Error fetching {year}: {e}")
        return None

def build_t100_capacity_history():
    """Build 10-year T-100 capacity history."""
    print("Building 10-Year T-100 Capacity History (Majors Panel)")
    print("=" * 80)
    
    all_data = []
    
    # Fetch last 12 years (2014-2026)
    for year in range(2014, 2027):
        df = fetch_t100_segment(year)
        
        if df is None:
            continue
        
        # Filter to majors panel
        df = df[df['UNIQUE_CARRIER'].isin(MAJORS_CARRIERS.keys())].copy()
        
        # Aggregate by quarter: sum SEATS across all segments
        quarterly = df.groupby(['YEAR', 'QUARTER']).agg({
            'SEATS': 'sum',
            'DISTANCE': 'sum'
        }).reset_index()
        
        # Compute ASMs (seats * distance)
        quarterly['ASM'] = quarterly['SEATS'] * quarterly['DISTANCE']
        
        all_data.append(quarterly)
    
    # Combine all years
    history = pd.concat(all_data, ignore_index=True)
    history = history.sort_values(['YEAR', 'QUARTER'])
    
    # Create quarter string
    history['quarter'] = history['YEAR'].astype(str) + '-Q' + history['QUARTER'].astype(str)
    
    # Compute YoY growth (compare to 4 quarters ago)
    history['seats_lag4'] = history['SEATS'].shift(4)
    history['yoy_growth_pct'] = 100 * (history['SEATS'] - history['seats_lag4']) / history['seats_lag4']
    
    # Drop first year (no lag)
    history = history[history['yoy_growth_pct'].notna()].copy()
    
    # Keep only needed columns
    history = history[['quarter', 'YEAR', 'QUARTER', 'SEATS', 'ASM', 'yoy_growth_pct']].copy()
    
    # Save
    output_path = '/opt/cursor/artifacts/t100_capacity_history_majors.csv'
    history.to_csv(output_path, index=False)
    
    print(f"\n{'='*80}")
    print("T-100 CAPACITY HISTORY")
    print("=" * 80)
    
    print(f"\nPeriod: {history['quarter'].min()} to {history['quarter'].max()}")
    print(f"Quarters: {len(history)}")
    
    print(f"\nYoY Capacity Growth (%):")
    print(f"  Mean: {history['yoy_growth_pct'].mean():.2f}%")
    print(f"  Median: {history['yoy_growth_pct'].median():.2f}%")
    print(f"  Std: {history['yoy_growth_pct'].std():.2f}%")
    print(f"  Range: {history['yoy_growth_pct'].min():.2f}% to {history['yoy_growth_pct'].max():.2f}%")
    
    print(f"\nRecent 8 quarters:")
    recent = history.tail(8)
    for _, row in recent.iterrows():
        print(f"  {row['quarter']}: {row['yoy_growth_pct']:+.2f}%")
    
    print(f"\nSaved to: {output_path}")
    
    return history

if __name__ == '__main__':
    build_t100_capacity_history()
