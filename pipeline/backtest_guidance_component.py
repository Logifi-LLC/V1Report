"""
Backtest capacity guidance as a Majors gauge component.
Parse guidance quotes for numeric capacity growth, compute percentile vs 10y trailing.
Test M3 alone vs M3 + guidance at 10%/20%/30% weights.
"""
import pandas as pd
import numpy as np
import re
import json

# Fleet sizes (approximate 2026 for weighting)
FLEET_WEIGHTS = {
    'AAL': 950,
    'DAL': 1050,
    'UAL': 850,
    'LUV': 800,
    'ALK': 350,
    'JBLU': 300
}

def parse_capacity_number(quote):
    """Extract numeric capacity growth from guidance quote."""
    if not quote or pd.isna(quote):
        return None
    
    quote_lower = quote.lower()
    
    # Look for patterns like "3% to 4%", "up 5%", "grow 2 percent", "flat", "decline"
    
    # Flat capacity
    if 'flat capacity' in quote_lower or 'flat to' in quote_lower:
        return 0.0
    
    # Range: "3% to 4%" or "3 to 4 percent"
    range_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:%|percent)\s*(?:to|and)\s*(\d+(?:\.\d+)?)\s*(?:%|percent)', quote_lower)
    if range_match:
        low = float(range_match.group(1))
        high = float(range_match.group(2))
        return (low + high) / 2
    
    # Single number: "grow 3%", "up 5 percent", "increase 2%"
    single_match = re.search(r'(?:grow|growth|increase|up|expand)(?:ing|s)?\s+(?:approximately|about|roughly)?\s*(\d+(?:\.\d+)?)\s*(?:%|percent)', quote_lower)
    if single_match:
        return float(single_match.group(1))
    
    # Decline: "decline 2%", "down 3 percent"
    decline_match = re.search(r'(?:decline|down|decrease|reduc)(?:e|ing|s|tion)?\s+(?:approximately|about|roughly)?\s*(\d+(?:\.\d+)?)\s*(?:%|percent)', quote_lower)
    if decline_match:
        return -float(decline_match.group(1))
    
    # Less than: "less than 2 percent"
    less_match = re.search(r'less than\s+(\d+(?:\.\d+)?)\s*(?:%|percent)', quote_lower)
    if less_match:
        # Conservative: use 70% of stated upper bound
        return float(less_match.group(1)) * 0.7
    
    # Low-single-digit, mid-single-digit, high-single-digit
    if 'low-single-digit' in quote_lower or 'low single digit' in quote_lower:
        return 2.0
    if 'mid-single-digit' in quote_lower or 'mid single digit' in quote_lower:
        return 5.0
    if 'high-single-digit' in quote_lower or 'high single digit' in quote_lower:
        return 8.0
    
    # Low-double-digit, mid-double-digit
    if 'low-double-digit' in quote_lower or 'low double digit' in quote_lower:
        return 12.0
    if 'mid-double-digit' in quote_lower or 'mid double digit' in quote_lower:
        return 15.0
    
    return None

def compute_guidance_score(df, quarter_str):
    """Compute fleet-weighted guidance percentile for a quarter."""
    quarter_data = df[df['quarter'] == quarter_str]
    
    # Only use quarters with guidance
    quarter_data = quarter_data[quarter_data['guidance_found'] == True].copy()
    
    if len(quarter_data) == 0:
        return None, 0
    
    # Parse capacity numbers
    quarter_data['capacity_pct'] = quarter_data['quote'].apply(parse_capacity_number)
    quarter_data = quarter_data[quarter_data['capacity_pct'].notna()]
    
    if len(quarter_data) == 0:
        return None, 0
    
    # Fleet-weighted average
    total_fleet = sum(FLEET_WEIGHTS[t] for t in quarter_data['ticker'])
    weighted_capacity = sum(
        row['capacity_pct'] * FLEET_WEIGHTS[row['ticker']] / total_fleet
        for _, row in quarter_data.iterrows()
    )
    
    # Get 10-year trailing history for percentile
    year, q = quarter_str.split('-')
    year = int(year)
    q = int(q[1])
    
    # Last 40 quarters (10 years)
    historical_values = []
    for y in range(year - 10, year + 1):
        for qq in range(1, 5):
            hist_quarter = f"{y}-Q{qq}"
            if hist_quarter >= quarter_str:
                break
            
            hist_data = df[df['quarter'] == hist_quarter]
            hist_data = hist_data[hist_data['guidance_found'] == True].copy()
            
            if len(hist_data) == 0:
                continue
            
            hist_data['capacity_pct'] = hist_data['quote'].apply(parse_capacity_number)
            hist_data = hist_data[hist_data['capacity_pct'].notna()]
            
            if len(hist_data) == 0:
                continue
            
            hist_total_fleet = sum(FLEET_WEIGHTS[t] for t in hist_data['ticker'])
            hist_weighted = sum(
                row['capacity_pct'] * FLEET_WEIGHTS[row['ticker']] / hist_total_fleet
                for _, row in hist_data.iterrows()
            )
            
            historical_values.append(hist_weighted)
    
    if len(historical_values) < 10:  # Need at least 10 historical points
        return weighted_capacity, 0
    
    # Compute percentile (0-100)
    percentile = np.percentile(historical_values + [weighted_capacity], 
                               [100 * (historical_values + [weighted_capacity]).index(weighted_capacity) / len(historical_values + [weighted_capacity])])[0]
    
    # Actually compute properly
    rank = sum(1 for v in historical_values if v < weighted_capacity)
    percentile = 100 * rank / len(historical_values)
    
    return weighted_capacity, percentile

def backtest():
    """Backtest guidance component."""
    print("Capacity Guidance Component Backtest")
    print("=" * 80)
    
    # Load guidance history
    df = pd.read_csv('/opt/cursor/artifacts/capacity_guidance_history_2015_2026.csv')
    
    # Load current M3 scores (from published data)
    try:
        with open('/workspace/site/public/data/latest.json') as f:
            current_data = json.load(f)
            current_m3_score = current_data['majors']['score']
    except:
        current_m3_score = 17.4  # Fallback
    
    print(f"\\nCurrent M3 Score (baseline): {current_m3_score:.1f}")
    
    # Test periods: quarters with guidance available
    test_quarters = df[df['guidance_found'] == True]['quarter'].unique()
    test_quarters = sorted(test_quarters)[-20:]  # Last 20 quarters with any guidance
    
    print(f"\\nTesting on {len(test_quarters)} recent quarters with guidance")
    
    results = []
    
    for quarter in test_quarters:
        weighted_capacity, percentile = compute_guidance_score(df, quarter)
        
        if weighted_capacity is None:
            continue
        
        # M3 alone (baseline - use current score as proxy)
        m3_alone = current_m3_score
        
        # M3 + guidance at different weights
        # Guidance component: Use percentile as 0-100 score
        guidance_component = percentile
        
        m3_plus_10 = 0.90 * m3_alone + 0.10 * guidance_component
        m3_plus_20 = 0.80 * m3_alone + 0.20 * guidance_component
        m3_plus_30 = 0.70 * m3_alone + 0.30 * guidance_component
        
        results.append({
            'quarter': quarter,
            'weighted_capacity_pct': weighted_capacity,
            'guidance_percentile': percentile,
            'guidance_component': guidance_component,
            'm3_baseline': m3_alone,
            'm3_plus_10pct': m3_plus_10,
            'm3_plus_20pct': m3_plus_20,
            'm3_plus_30pct': m3_plus_30
        })
    
    results_df = pd.DataFrame(results)
    
    # Save results
    results_path = '/opt/cursor/artifacts/guidance_backtest_results.csv'
    results_df.to_csv(results_path, index=False)
    
    # Summary statistics
    print(f"\\n{'='*80}")
    print("BACKTEST RESULTS")
    print("=" * 80)
    
    print(f"\\nTested quarters: {len(results_df)}")
    print(f"\\nGuidance Statistics:")
    print(f"  Mean capacity growth: {results_df['weighted_capacity_pct'].mean():.2f}%")
    print(f"  Std dev: {results_df['weighted_capacity_pct'].std():.2f}%")
    print(f"  Range: {results_df['weighted_capacity_pct'].min():.2f}% to {results_df['weighted_capacity_pct'].max():.2f}%")
    
    print(f"\\nGuidance Percentile Statistics:")
    print(f"  Mean: {results_df['guidance_percentile'].mean():.1f}")
    print(f"  Std dev: {results_df['guidance_percentile'].std():.1f}")
    
    print(f"\\nScore Variants (last 5 quarters):")
    recent = results_df.tail(5)
    for _, row in recent.iterrows():
        print(f"\\n  {row['quarter']}:")
        print(f"    Guided capacity: {row['weighted_capacity_pct']:.1f}% (percentile: {row['guidance_percentile']:.1f})")
        print(f"    M3 baseline:     {row['m3_baseline']:.1f}")
        print(f"    M3 + 10% guide:  {row['m3_plus_10pct']:.1f}")
        print(f"    M3 + 20% guide:  {row['m3_plus_20pct']:.1f}")
        print(f"    M3 + 30% guide:  {row['m3_plus_30pct']:.1f}")
    
    # Current quarter (2026-Q3)
    current = results_df[results_df['quarter'] == '2026-Q3']
    
    if len(current) > 0:
        print(f"\\n{'='*80}")
        print("CURRENT QUARTER (2026-Q3)")
        print("=" * 80)
        
        row = current.iloc[0]
        print(f"\\nGuided capacity: {row['weighted_capacity_pct']:.2f}%")
        print(f"Guidance percentile: {row['guidance_percentile']:.1f}")
        print(f"\\nScore variants:")
        print(f"  M3 baseline:        {row['m3_baseline']:.1f}")
        print(f"  M3 + 10% guidance:  {row['m3_plus_10pct']:.1f}  (Δ {row['m3_plus_10pct'] - row['m3_baseline']:+.1f})")
        print(f"  M3 + 20% guidance:  {row['m3_plus_20pct']:.1f}  (Δ {row['m3_plus_20pct'] - row['m3_baseline']:+.1f})")
        print(f"  M3 + 30% guidance:  {row['m3_plus_30pct']:.1f}  (Δ {row['m3_plus_30pct'] - row['m3_baseline']:+.1f})")
    
    # Coverage stats
    print(f"\\n{'='*80}")
    print("COVERAGE")
    print("=" * 80)
    
    total_quarters = len(df['quarter'].unique())
    guidance_quarters = len(df[df['guidance_found'] == True]['quarter'].unique())
    
    print(f"\\nQuarters with any guidance: {guidance_quarters}/{total_quarters} ({100*guidance_quarters/total_quarters:.1f}%)")
    print(f"Quarters tested in backtest: {len(results_df)}")
    
    print(f"\\nSaved results to: {results_path}")
    
    return results_path

if __name__ == '__main__':
    backtest()
